# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/ci/licences.py: the Windows version brings oncord's licence and those of what is built into it."""

import subprocess
import sys
import tempfile
from email.message import Message
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
out = Path(tempfile.mkdtemp(prefix="oncord-licences-")) / "new"
subprocess.run([sys.executable, str(ROOT / "tools/ci/licences.py"), str(out)], check=True)
assert (out / "LICENSE.txt").read_text(encoding="utf-8") == (ROOT / "LICENSE").read_text(encoding="utf-8")
text = (out / "THIRD-PARTY.txt").read_text(encoding="utf-8")
for d in metadata.distributions():
    assert f"\n{d.name} {d.version}\n" in text, d.name
for words in (
    "PYTHON SOFTWARE FOUNDATION LICENSE",
    "Copyright (c) 2013, Aldo Cortesi",
    "GNU LESSER GENERAL PUBLIC LICENSE",
):
    assert words in text, words


class Silent:
    """mitmproxy_rs on Windows and ARM, mitmproxy_linux on ARM."""

    name, version, metadata, files = "mitmproxy_rs", "1", Message(), []


sys.path.insert(0, str(ROOT / "tools/ci"))
import licences  # noqa: E402

for name in ("mitmproxy_rs", "mitmproxy_linux"):
    Silent.name = name
    assert "Maximilian Hils" in licences.package(Silent)[2][0]
Silent.name = "unknown"
try:
    licences.package(Silent)
except SystemExit as e:
    assert "unknown" in str(e)
else:
    raise AssertionError("a package without a licence has to stop the build")
print("licences ok")
