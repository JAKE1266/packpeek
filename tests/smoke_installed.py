import os
import subprocess
import sys
import sysconfig
import tempfile
import zipfile
from importlib.metadata import distribution
from pathlib import Path

import packpeek
from packpeek import safe_extract
from packpeek._vendor.cjktable import table


dist = distribution("packpeek")
assert dist.version == packpeek.__version__ == "1.0.1"
assert dist.metadata["Requires-Python"] == ">=3.9"
assert not dist.requires
assert dist.read_text("top_level.txt").split() == ["packpeek"]
assert Path(packpeek.__file__).resolve() == Path(
    dist.locate_file("packpeek/__init__.py")).resolve()
files = {str(path).replace("\\", "/") for path in dist.files or []}
assert "packpeek/_vendor/cjktable/__init__.py" in files
assert not any(path.startswith("cjktable/") for path in files)
assert "名称" in table(["名称", "大小"], [["中文文件.txt", "5 B"]])

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    archive = root / "smoke.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("中文文件.txt", "hello".encode("utf-8"))
    dest = root / "out"
    report = safe_extract(archive, dest)
    assert report["extracted"] == 1
    assert (dest / "中文文件.txt").read_bytes() == b"hello"

    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    result = subprocess.run([sys.executable, "-m", "packpeek", "list", str(archive)],
                            capture_output=True, env=env)
    assert result.returncode == 0, result.stderr.decode("utf-8")
    assert "中文文件.txt" in result.stdout.decode("utf-8")

    script = Path(sysconfig.get_path("scripts")) / (
        "packpeek.exe" if os.name == "nt" else "packpeek")
    assert script.is_file(), script
    result = subprocess.run([str(script), "--version"], capture_output=True, env=env)
    assert result.returncode == 0, result.stderr.decode("utf-8")
    assert "packpeek 1.0.1" in result.stdout.decode("utf-8")

print("installed smoke: OK")
