"""安全解压:防 Zip-Slip(路径逃逸)、绝对路径、盘符与链接条目。

策略:默认**安全优先**——不安全的条目被拒绝并记录原因,绝不写入包外;
``strict=True`` 时改为直接抛错。已存在的目标文件默认跳过(``overwrite=True``
覆盖),不静默覆盖用户数据。
"""

from __future__ import annotations

import shutil
import tarfile
import zipfile
from pathlib import Path

from packpeek.core.inspector import detect_format


def _target_for(dest: Path, name: str) -> Path | None:
    """把包内条目名解析为解压目标路径;不安全返回 None。"""
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
        return None  # 绝对路径 / Windows 盘符
    candidate = dest / normalized
    try:
        resolved = candidate.resolve()
        resolved.relative_to(dest)
    except (ValueError, OSError):
        return None  # ../ 越界(Zip-Slip)
    return resolved


def safe_extract(path, dest, *, overwrite: bool = False,
                 strict: bool = False) -> dict:
    """把 ``path`` 解压到 ``dest``,拒绝一切可能写出包外的条目。

    :param overwrite: 目标已存在时是否覆盖(默认跳过)
    :param strict: 有被拒绝的条目时直接抛 ``ValueError``(默认只记录)
    :returns: ``{"format", "dest", "extracted", "skipped", "rejected"}``,
        ``rejected`` 为 ``[{"name", "reason"}]``
    """
    file = Path(path)
    fmt = detect_format(file)
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    extracted = 0
    skipped = 0
    rejected: list = []

    def reject(name: str, reason: str) -> None:
        rejected.append({"name": name, "reason": reason})

    def place(target: Path | None, name: str, writer) -> None:
        nonlocal extracted, skipped
        if target is None:
            reject(name, "路径逃逸(绝对路径、盘符或 .. 越界)")
            return
        if target.exists() and not overwrite:
            skipped += 1
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        writer(target)
        extracted += 1

    if fmt == "zip":
        try:
            with zipfile.ZipFile(file) as zf:
                for info in zf.infolist():
                    target = _target_for(dest, info.filename)
                    if info.is_dir():
                        if target is None:
                            reject(info.filename, "路径逃逸(绝对路径、盘符或 .. 越界)")
                        else:
                            target.mkdir(parents=True, exist_ok=True)
                        continue
                    place(target, info.filename,
                          lambda t, _info=info: _write_zip_member(zf, _info, t))
        except zipfile.BadZipFile as exc:
            raise ValueError(f"ZIP 文件损坏:{file}({exc})") from exc
    else:
        try:
            with tarfile.open(file, "r:*") as tf:
                for member in tf.getmembers():
                    if member.issym() or member.islnk():
                        reject(member.name, "链接条目(链接目标可能指向包外)")
                        continue
                    if member.isdev():
                        reject(member.name, "设备/特殊文件,拒绝解包")
                        continue
                    target = _target_for(dest, member.name)
                    if member.isdir():
                        if target is None:
                            reject(member.name, "路径逃逸(绝对路径、盘符或 .. 越界)")
                        else:
                            target.mkdir(parents=True, exist_ok=True)
                        continue
                    if not member.isfile():
                        reject(member.name, "非常规文件条目")
                        continue
                    place(target, member.name,
                          lambda t, _tf=tf, _m=member: _write_tar_member(_tf, _m, t))
        except (tarfile.TarError, OSError) as exc:
            raise ValueError(f"TAR 文件损坏或不可读:{file}({exc})") from exc

    if strict and rejected:
        raise ValueError(
            "包含 " + str(len(rejected)) + " 个不安全条目,已中止解压:"
            + "、".join(item["name"] for item in rejected))

    return {"format": fmt, "dest": str(dest), "extracted": extracted,
            "skipped": skipped, "rejected": rejected}


def _write_zip_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo, target: Path) -> None:
    with zf.open(info) as src, open(target, "wb") as out:
        shutil.copyfileobj(src, out)


def _write_tar_member(tf: tarfile.TarFile, member: tarfile.TarInfo, target: Path) -> None:
    stream = tf.extractfile(member)
    if stream is None:
        raise ValueError(f"条目无法读取:{member.name}")
    with open(target, "wb") as out:
        shutil.copyfileobj(stream, out)
