"""支持 ``python -m packpeek`` 直接运行。"""

import sys

from packpeek.cli import main

if __name__ == "__main__":
    sys.exit(main())
