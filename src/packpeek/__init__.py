"""packpeek —— 零依赖的压缩包检查与安全解压(zip / tar / tar.gz / tar.bz2 / tar.xz)。

::

    from packpeek import detect_format, list_entries, safe_extract, test_integrity

    print(detect_format("backup.zip"))
    report = safe_extract("backup.zip", "out/")
"""

from packpeek.core.inspector import detect_format, list_entries, test_integrity
from packpeek.core.safe import safe_extract

__version__ = "1.0.0"

__all__ = [
    "detect_format",
    "list_entries",
    "safe_extract",
    "test_integrity",
    "__version__",
]
