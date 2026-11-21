"""格式探测、列表、完整性、安全解压与 CLI 端到端测试。"""

import contextlib
import io
import json
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from packpeek import detect_format, list_entries, safe_extract, test_integrity
from packpeek.cli import main


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)


def make_tar(path, entries, mode="w"):
    import io
    with tarfile.open(path, mode) as tf:
        for name, data in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))


class TempPack(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def zip_path(self, name="ok.zip", entries=None):
        path = self.dir / name
        make_zip(path, entries or {"normal.txt": b"hello",
                                   "nested/deep.txt": b"deep",
                                   "empty_dir/": b""})
        return path

    def tar_path(self, name="ok.tar.gz", entries=None):
        path = self.dir / name
        make_tar(path, entries or {"normal.txt": b"hello",
                                   "nested/deep.txt": b"deep"}, mode="w:gz")
        return path


class DetectTest(TempPack):
    def test_by_suffix(self):
        self.assertEqual(detect_format(self.zip_path()), "zip")
        self.assertEqual(detect_format(self.tar_path()), "tar")
        self.assertEqual(detect_format(self.tar_path("plain.tar", {})), "tar")

    def test_by_magic_fallback(self):
        renamed = self.dir / "mystery.bin"
        renamed.write_bytes(b"PK\x03\x04" + b"rest")
        self.assertEqual(detect_format(renamed), "zip")
        gz = self.dir / "mystery2.bin"
        gz.write_bytes(b"\x1f\x8b" + b"rest")
        self.assertEqual(detect_format(gz), "tar")

    def test_unknown(self):
        unknown = self.dir / "weird.bin"
        unknown.write_bytes(b"\x00" * 300)
        with self.assertRaises(ValueError):
            detect_format(unknown)

    def test_missing(self):
        with self.assertRaises(FileNotFoundError):
            detect_format(self.dir / "ghost.zip")


class ListTest(TempPack):
    def test_zip_entries(self):
        entries = list_entries(self.zip_path())
        names = {e["name"] for e in entries}
        self.assertEqual(names, {"normal.txt", "nested/deep.txt", "empty_dir/"})
        normal = next(e for e in entries if e["name"] == "normal.txt")
        self.assertEqual(normal["size"], 5)
        self.assertFalse(normal["is_dir"])

    def test_tar_entries(self):
        entries = list_entries(self.tar_path())
        names = {e["name"] for e in entries}
        self.assertEqual(names, {"normal.txt", "nested/deep.txt"})

    def test_corrupt_zip(self):
        bad = self.dir / "bad.zip"
        bad.write_bytes(b"PK\x03\x04garbage")
        with self.assertRaises(ValueError):
            list_entries(bad)


class IntegrityTest(TempPack):
    def test_healthy(self):
        for path in (self.zip_path(), self.tar_path()):
            result = test_integrity(path)
            self.assertTrue(result["ok"], result)
            self.assertGreaterEqual(result["entries"], 2)

    def test_corrupted_zip(self):
        path = self.zip_path()
        data = bytearray(path.read_bytes())
        data[-20] ^= 0xFF  # 破坏尾部(中央目录/CRC)
        path.write_bytes(bytes(data))
        result = test_integrity(path)
        self.assertFalse(result["ok"])

    def test_corrupted_tar(self):
        path = self.tar_path(name="bad.tar.gz", entries={"f.txt": b"payload" * 20})
        data = bytearray(path.read_bytes())
        data[len(data) // 2] ^= 0xFF  # 翻转中段字节,破坏 gzip/数据校验
        path.write_bytes(bytes(data))
        result = test_integrity(path)
        self.assertFalse(result["ok"])


class SafeExtractTest(TempPack):
    def test_normal_zip(self):
        dest = self.dir / "out"
        report = safe_extract(self.zip_path(), dest)
        self.assertEqual(report["extracted"], 2)  # 空目录不计文件
        self.assertTrue((dest / "normal.txt").is_file())
        self.assertTrue((dest / "nested" / "deep.txt").is_file())
        self.assertEqual(report["rejected"], [])

    def test_normal_tar_gz(self):
        dest = self.dir / "out"
        report = safe_extract(self.tar_path(), dest)
        self.assertEqual(report["extracted"], 2)
        self.assertTrue((dest / "nested" / "deep.txt").is_file())

    def test_zip_slip_rejected(self):
        evil = self.zip_path("evil.zip", {"../evil.txt": b"boom",
                                          "ok.txt": b"fine"})
        outside = self.dir / "evil.txt"
        report = safe_extract(evil, self.dir / "out")
        reasons = {item["name"]: item["reason"] for item in report["rejected"]}
        self.assertIn("../evil.txt", reasons)
        self.assertIn("路径逃逸", reasons["../evil.txt"])
        self.assertFalse(outside.exists())     # 包外文件绝不存在
        self.assertTrue((self.dir / "out" / "ok.txt").is_file())

    def test_absolute_and_drive_rejected(self):
        evil = self.zip_path("evil2.zip", {"/abs.txt": b"a", "C:\\win.txt": b"b"})
        report = safe_extract(evil, self.dir / "out")
        self.assertEqual(len(report["rejected"]), 2)

    def test_tar_slip_rejected(self):
        evil = self.dir / "evil.tar"
        make_tar(evil, {"../evil.txt": b"boom", "ok.txt": b"fine"})
        report = safe_extract(evil, self.dir / "out2")
        self.assertEqual([item["name"] for item in report["rejected"]],
                         ["../evil.txt"])
        self.assertFalse((self.dir / "evil.txt").exists())

    def test_symlink_entry_rejected(self):
        evil = self.dir / "link.tar"
        with tarfile.open(evil, "w") as tf:
            info = tarfile.TarInfo("sneaky")
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            tf.addfile(info)
        report = safe_extract(evil, self.dir / "out3")
        self.assertIn("链接条目", report["rejected"][0]["reason"])

    def test_overwrite_policy(self):
        dest = self.dir / "out"
        dest.mkdir()
        (dest / "normal.txt").write_bytes(b"original")
        report = safe_extract(self.zip_path(), dest)
        self.assertEqual(report["skipped"], 1)  # 已存在 → 跳过
        self.assertEqual((dest / "normal.txt").read_bytes(), b"original")
        report = safe_extract(self.zip_path(), dest, overwrite=True)
        self.assertEqual((dest / "normal.txt").read_bytes(), b"hello")

    def test_strict_mode(self):
        evil = self.zip_path("evil3.zip", {"../evil.txt": b"boom"})
        with self.assertRaises(ValueError):
            safe_extract(evil, self.dir / "out4", strict=True)


class CliTest(TempPack):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_list_human_and_json(self):
        archive = self.zip_path()
        code, out, _ = self.run_cli("list", str(archive))
        self.assertEqual(code, 0)
        self.assertIn("格式:zip", out)
        self.assertIn("normal.txt", out)
        code, out, _ = self.run_cli("list", str(archive), "--json")
        data = json.loads(out)
        self.assertEqual(data["count"], 3)

    def test_test_command(self):
        archive = self.zip_path()
        code, out, _ = self.run_cli("test", str(archive))
        self.assertEqual(code, 0)
        self.assertIn("[OK]", out)
        bad = self.dir / "bad.zip"
        bad.write_bytes(b"PK\x03\x04broken")
        code, _, err = self.run_cli("test", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("完整性校验失败", err)

    def test_extract_command(self):
        dest = self.dir / "out"
        code, out, _ = self.run_cli("extract", str(self.zip_path()), str(dest))
        self.assertEqual(code, 0)
        self.assertIn("解压 2 个文件", out)
        self.assertTrue((dest / "nested" / "deep.txt").is_file())

    def test_extract_reject_report(self):
        evil = self.zip_path("evil.zip", {"../evil.txt": b"boom"})
        code, out, _ = self.run_cli("extract", str(evil), str(self.dir / "out"))
        self.assertEqual(code, 0)
        self.assertIn("[拒绝]", out)
        self.assertIn("路径逃逸", out)

    def test_extract_strict_exit(self):
        evil = self.zip_path("evil2.zip", {"../evil.txt": b"boom"})
        code, _, err = self.run_cli("extract", str(evil), str(self.dir / "out"),
                                    "--strict")
        self.assertEqual(code, 1)
        self.assertIn("不安全条目", err)

    def test_json_extract(self):
        dest = self.dir / "out"
        code, out, _ = self.run_cli("extract", str(self.zip_path()), str(dest),
                                    "--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["extracted"], 2)

    def test_unknown_format_exit(self):
        weird = self.dir / "weird.bin"
        weird.write_bytes(b"\x00" * 300)
        code, _, err = self.run_cli("list", str(weird))
        self.assertEqual(code, 1)
        self.assertIn("无法识别", err)


if __name__ == "__main__":
    unittest.main()
