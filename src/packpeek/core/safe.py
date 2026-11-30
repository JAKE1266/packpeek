"""安全解压:防 Zip-Slip(路径逃逸)、绝对路径、盘符与链接条目。

策略:默认**安全优先**——不安全的条目被拒绝并记录原因,绝不写入包外;
``strict=True`` 时改为直接抛错。已存在的目标文件默认跳过(``overwrite=True``
覆盖),不静默覆盖用户数据。
"""

from __future__ import annotations

import os
import shutil
import stat
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Optional

from packpeek.core.inspector import detect_format


def _target_for(dest: Path, name: str) -> Optional[Path]:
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

    with tempfile.TemporaryDirectory(prefix=".packpeek-", dir=dest) as tmp:
        staging = Path(tmp)
        extracted = 0
        skipped = 0
        rejected: list = []
        staged: list = []
        directories: list = []

        def reject(name: str, reason: str) -> None:
            rejected.append({"name": name, "reason": reason})

        def place(target: Optional[Path], name: str, writer) -> None:
            nonlocal extracted, skipped
            if target is None:
                reject(name, "路径逃逸(绝对路径、盘符或 .. 越界)")
                return
            if target.exists() and not overwrite:
                skipped += 1
                return
            entry_dir = Path(tempfile.mkdtemp(prefix="entry-", dir=staging))
            temp_target = entry_dir / "payload"
            writer(temp_target)
            mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else None
            staged.append((temp_target, target, mode))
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
                                directories.append(target)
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
                                directories.append(target)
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

        file_targets = {target for _, target, _ in staged}

        def check_parent(path: Path) -> None:
            parent = path.parent
            while not parent.exists() and parent != dest:
                parent = parent.parent
            if not parent.is_dir():
                raise NotADirectoryError(f"目标父路径不是目录:{parent}")
            if not os.access(parent, os.W_OK | os.X_OK):
                raise PermissionError(f"目标父路径不可写:{parent}")

        for directory in directories:
            if directory == dest:
                continue
            if directory.exists() and not directory.is_dir():
                raise NotADirectoryError(f"目录目标已被文件占用:{directory}")
            if directory in file_targets or any(
                    target in directory.parents for target in file_targets):
                raise IsADirectoryError(f"归档条目目录与文件冲突:{directory}")
            check_parent(directory)

        for target in file_targets:
            if target.exists():
                if target.is_dir():
                    raise IsADirectoryError(f"文件目标已被目录占用:{target}")
                if not os.access(target, os.W_OK):
                    raise PermissionError(f"已存在目标不可写:{target}")
            check_parent(target)
            if any(other != target and other in target.parents
                   for other in file_targets):
                raise ValueError(f"归档条目路径冲突:{target}")

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
        for temp_target, target, mode in staged:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp_target, target)
            if mode is not None:
                os.chmod(target, mode)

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
