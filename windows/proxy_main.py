import os
import sys
from pathlib import Path


def main():
    here = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))
    from mitmproxy.tools.main import mitmdump
    return mitmdump(["-s", str(here / "core" / "oncord.py")] + sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
