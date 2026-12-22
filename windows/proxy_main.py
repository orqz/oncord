# SPDX-License-Identifier: GPL-3.0-or-later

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
    if sys.stdout is None or sys.stderr is None:
        log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "oncord"
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            log = open(log_dir / "proxy.log", "a", encoding="utf-8", buffering=1)
        except OSError:
            log = open(os.devnull, "w")
        if sys.stdout is None:
            sys.stdout = log
        if sys.stderr is None:
            sys.stderr = log
    use_system_certificates()  # the updater, badges and plugins download with urllib
    os.environ.pop("SSLKEYLOGFILE", None)
    os.environ.pop("MITMPROXY_SSLKEYLOGFILE", None)
    from mitmproxy.tools.main import mitmdump

    return mitmdump(["-s", str(here / "core" / "oncord.py")] + sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
