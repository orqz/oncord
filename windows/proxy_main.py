import os
import sys
from pathlib import Path


def use_system_certificates():
    try:
        import truststore
        truststore.inject_into_ssl()
    except Exception:
        pass


def main():
    here = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w"))
    use_system_certificates()     # the updater, badges and plugins download with urllib
    from mitmproxy.tools.main import mitmdump
    return mitmdump(["-s", str(here / "core" / "oncord.py")] + sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
