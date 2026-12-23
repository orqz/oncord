# SPDX-License-Identifier: GPL-3.0-or-later
"""oncord-proxy.exe: runs mitmdump with `-s core/oncord.py` and the launcher's arguments. core/oncord.py is
an addon, not a program: bundled on its own, the .exe would exit at once."""

import os
import sys
from pathlib import Path


def use_system_certificates():
    """Checks HTTPS with Windows' own certificate store. The bundled Python has no CA list, and a fresh
    Windows only fetches a root certificate when Windows itself verifies: plain urllib fails with
    CERTIFICATE_VERIFY_FAILED."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass


def main():
    here = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    # A windowless build may have no stdout/stderr, and mitmproxy's first print would kill the proxy. A
    # console build would open a Terminal window on every Discord start.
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
    # SSLKEYLOGFILE (set system-wide by some apps): mitmproxy would write every TLS key there, a leak, and if
    # the file can't be opened every connection fails. It is read on import, so drop it first.
    os.environ.pop("SSLKEYLOGFILE", None)
    os.environ.pop("MITMPROXY_SSLKEYLOGFILE", None)
    from mitmproxy.tools.main import mitmdump

    return mitmdump(["-s", str(here / "core" / "oncord.py")] + sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
