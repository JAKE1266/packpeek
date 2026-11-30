"""packpeek 命令行入口。

::

    packpeek list backup.zip
    packpeek test backup.tar.gz --json
    packpeek extract backup.zip out/ --strict
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core.inspector import detect_format, list_entries, test_integrity
from .core.safe import safe_extract
from packpeek._vendor.cjktable import table as cjk_table


def _configure_standard_streams() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def _fmt_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def _load(path) -> tuple:
    fmt = detect_format(path)
    return fmt, list_entries(path)


def cmd_list(args) -> int:
    try:
        fmt, entries = _load(args.archive)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"format": fmt, "count": len(entries), "entries": entries},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"格式:{fmt} · 条目 {len(entries)} 个")
    rows = [[e["name"], _fmt_size(e["size"]), "目录" if e["is_dir"] else "文件",
             e["time"]] for e in entries]
    print(cjk_table(["名称", "大小", "类型", "修改时间"], rows, max_col_width=40))
    return 0


def cmd_test(args) -> int:
    try:
        result = test_integrity(args.archive)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    if result["ok"]:
        print(f"[OK] 完整性校验通过:{result['entries']} 个条目({result['format']})")
        return 0
    detail = result.get("error") or "CRC 不匹配:" + ", ".join(result["bad_files"])
    print(f"[!!] 完整性校验失败:{detail}", file=sys.stderr)
    return 1


def cmd_extract(args) -> int:
    try:
        report = safe_extract(args.archive, args.dest,
                              overwrite=args.overwrite, strict=args.strict)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"[OK] 解压 {report['extracted']} 个文件 → {report['dest']}"
          f"(跳过 {report['skipped']} 个已存在)"
          + (f",拒绝 {len(report['rejected'])} 个不安全条目" if report["rejected"] else ""))
    for item in report["rejected"]:
        print(f"  [拒绝] {item['name']} —— {item['reason']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="packpeek",
        description="packpeek —— 零依赖的压缩包检查与安全解压"
                    "(zip / tar / tar.gz / tar.bz2 / tar.xz,防 Zip-Slip)",
    )
    parser.add_argument("--version", action="version", version=f"packpeek {__version__}")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("list", help="列出全部条目")
    p.add_argument("archive", help="压缩包路径")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("test", help="完整性校验(zip CRC / tar 全量读取)")
    p.add_argument("archive", help="压缩包路径")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    p.set_defaults(func=cmd_test)

    p = sub.add_parser("extract", help="安全解压(拒绝路径逃逸/链接/设备条目)")
    p.add_argument("archive", help="压缩包路径")
    p.add_argument("dest", help="目标目录(自动创建)")
    p.add_argument("--overwrite", action="store_true", help="覆盖已存在的文件(默认跳过)")
    p.add_argument("--strict", action="store_true",
                   help="存在不安全条目时中止解压(默认拒绝这些条目并继续)")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    p.set_defaults(func=cmd_extract)

    return parser


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, TypeError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
