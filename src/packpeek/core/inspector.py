"""格式探测、条目列表与完整性检查(标准库 zipfile / tarfile)。"""

from __future__ import annotations

import tarfile
import zipfile
from datetime import datetime
from pathlib import Path

_MAGIC_CHECKS = (
    (b"PK\x03\x04", "zip"),
    (b"\x1f\x8b", "tar"),      # gzip
    (b"BZh", "tar"),           # bzip2
    (b"\xfd7zXZ", "tar"),      # xz
)

_SUFFIX_MAP = {
    ".zip": "zip",
    ".tar": "tar",
    ".tar.gz": "tar",
    ".tgz": "tar",
    ".tar.bz2": "tar",
    ".tbz2": "tar",
    ".tar.xz": "tar",
    ".txz": "tar",
}


def detect_format(path) -> str:
    """探测压缩包格式:返回 ``zip`` 或 ``tar``(tar 含 gzip/bzip2/xz 变体)。"""
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"文件不存在:{file}")
    suffix = "".join(file.suffixes[-2:]).lower()
    if suffix in _SUFFIX_MAP or file.suffix.lower() in _SUFFIX_MAP:
        return _SUFFIX_MAP.get(suffix) or _SUFFIX_MAP[file.suffix.lower()]
    with open(file, "rb") as fp:
        head = fp.read(262)
    for magic, fmt in _MAGIC_CHECKS:
        if head.startswith(magic):
            return fmt
    if len(head) >= 262 and head[257:262] == b"ustar":
        return "tar"
    raise ValueError(f"无法识别的压缩包格式:{file}(支持 zip / tar / tar.gz / tar.bz2 / tar.xz)")


def _zip_datetime(info: zipfile.ZipInfo) -> str:
    try:
        return datetime(*info.date_time).isoformat(sep=" ", timespec="seconds")
    except ValueError:
        return ""


def list_entries(path) -> list:
    """列出全部条目,返回可 JSON 化的字典列表(名称/大小/是否目录/时间等)。"""
    file = Path(path)
    fmt = detect_format(file)
    entries: list = []
    if fmt == "zip":
        try:
            with zipfile.ZipFile(file) as zf:
                for info in zf.infolist():
                    entries.append({
                        "name": info.filename,
                        "size": info.file_size,
                        "compressed": info.compress_size,
                        "is_dir": info.is_dir(),
                        "time": _zip_datetime(info),
                    })
        except zipfile.BadZipFile as exc:
            raise ValueError(f"ZIP 文件损坏:{file}({exc})") from exc
    else:
        try:
            with tarfile.open(file, "r:*") as tf:
                for member in tf.getmembers():
                    modified = ""
                    if member.mtime:
                        modified = datetime.fromtimestamp(member.mtime).isoformat(
                            sep=" ", timespec="seconds")
                    entries.append({
                        "name": member.name,
                        "size": member.size,
                        "compressed": None,
                        "is_dir": member.isdir(),
                        "time": modified,
                    })
        except (tarfile.TarError, OSError) as exc:
            raise ValueError(f"TAR 文件损坏或不可读:{file}({exc})") from exc
    return sorted(entries, key=lambda e: e["name"])


def test_integrity(path) -> dict:
    """完整性检查:ZIP 逐条 CRC 校验;TAR 逐成员读取校验头部与数据。"""
    file = Path(path)
    fmt = detect_format(file)
    result = {"format": fmt, "ok": True, "bad_files": [], "entries": 0}
    if fmt == "zip":
        try:
            with zipfile.ZipFile(file) as zf:
                result["entries"] = len(zf.infolist())
                bad = zf.testzip()
                if bad is not None:
                    result["ok"] = False
                    result["bad_files"] = [bad]
        except (zipfile.BadZipFile, OSError) as exc:
            result["ok"] = False
            result["bad_files"] = []
            result["error"] = str(exc)
    else:
        try:
            with tarfile.open(file, "r:*") as tf:
                members = [m for m in tf.getmembers() if m.isfile()]
                result["entries"] = len(members)
                for member in members:
                    stream = tf.extractfile(member)
                    if stream is None:
                        continue
                    while stream.read(64 * 1024):
                        pass
        except (tarfile.TarError, OSError) as exc:
            result["ok"] = False
            result["error"] = str(exc)
    return result
