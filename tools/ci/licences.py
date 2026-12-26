# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts oncord's licence and those of everything built into a Windows program into FOLDER/LICENSE.txt and
THIRD-PARTY.txt.

python tools/ci/licences.py FOLDER, with the Python that builds the program
"""

import re
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LINE = "=" * 78
TOP = """\
oncord itself is under the GNU GPL, version 3 or later: see LICENSE.txt. Its source code is at
https://github.com/orqz/oncord. The programs below come with it, each under its own licence.
"""


def python_licence():
    for folder in (Path(sys.base_prefix), Path(metadata.__file__).parent.parent.parent):
        for name in ("LICENSE.txt", "LICENSE"):
            if (folder / name).is_file():
                return (folder / name).read_text(encoding="utf-8", errors="replace")
    raise SystemExit(f"no licence of Python in {sys.base_prefix}")


def package(dist):
    about = dist.metadata
    kinds = [c.split(" :: ")[-1] for c in about.get_all("Classifier") or [] if c.startswith("License ::")]
    named = about.get("License-Expression") or ", ".join(kinds) or (about.get("License") or "").split("\n")[0]
    files = [f for f in dist.files or [] if re.match(r"(LICEN[CS]E|COPYING|NOTICE)", f.name, re.I)]
    texts = [
        Path(dist.locate_file(f)).read_text(encoding="utf-8", errors="replace")
        for f in sorted(files, key=lambda f: (len(f.parts), f))
    ]
    ours = ROOT / "tools" / "ci" / f"licence-{dist.name.lower().replace('_', '-')}.txt"
    if not texts and ours.is_file():  # its Windows package forgets the text
        texts = [ours.read_text(encoding="utf-8")]
    if not (named or texts):
        raise SystemExit(f"{dist.name} doesn't say what its licence is")
    return f"{dist.name} {dist.version}", f"{named}\nhttps://pypi.org/project/{dist.name}/", texts


def third_party():
    dists = {d.name.lower(): d for d in metadata.distributions()}  # one can be listed twice
    parts = [(f"Python {sys.version.split()[0]}", "https://www.python.org", [python_licence()])]
    parts += [package(dists[name]) for name in sorted(dists)]
    rules = ROOT / "plugins" / "clear_urls" / "LGPL-3.0.txt"
    parts.append(
        (
            "ClearURLs rules (clear_urls_rules.json)",
            "LGPL-3.0\nhttps://github.com/ClearURLs/Rules",
            [rules.read_text(encoding="utf-8")],
        )
    )
    return TOP + "".join(
        f"\n{LINE}\n{name}\n{about.strip()}\n{LINE}\n\n" + "\n\n".join(t.strip() for t in texts) + "\n"
        for name, about, texts in parts
    )


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "LICENSE.txt").write_text((ROOT / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "THIRD-PARTY.txt").write_text(third_party(), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
