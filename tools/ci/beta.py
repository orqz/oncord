# SPDX-License-Identifier: GPL-3.0-or-later
"""The numbers, texts and clean-up of the betas (.github/workflows/beta.yml).

    python tools/ci/beta.py next          the next beta's version and release text, for
                                          GITHUB_OUTPUT. No version: only docs changed
    python tools/ci/beta.py clean-up TAG  delete the betas before TAG

VERSION names the coming release, and the git tags are the betas that exist.
"""

import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "core"))
from updater import SUMS, is_beta, order

FULL = re.compile(r"v\d+(\.\d+)+")
MOST_TITLES = 100

TEXT = """\
**New and barely tested. Discord could break or not start.**

**Get it:** in Discord's Settings, under oncord, open **Updater** and switch on **Get beta versions**OLD_NAME. \
Restart Discord when oncord says the beta is installed. \
New betas then come by themselves.

**Go back:** switch it off, and restart Discord when oncord says the normal version is installed.

**Discord doesn't start any more?** Download the oncord-installer for your system from this page, open it and \
press **Leave the beta**. It installs the normal version and switches betas off. On Linux and Mac this does the \
same: `curl -fsSL https://oncord.dev/install.sh | bash`
"""


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout


def next_tag(version, tags):
    """The tag of the next beta of `version`."""
    if not FULL.fullmatch("v" + version):
        raise SystemExit(f"VERSION is {version!r}, but it should name the coming release, like 0.2.3")
    known = [t for t in tags if FULL.fullmatch(t) or is_beta(t)]
    numbers = [order(t)[2] for t in known if is_beta(t) and order(t)[0] == order(version)[0]]
    tag = f"v{version}-beta.{max(numbers, default=0) + 1}"
    newest = max(known, key=order, default=None)
    if newest and order(newest) > order(tag):
        raise SystemExit(f"{newest} is out, so nobody would get {tag}. Put the coming release's number into VERSION")
    return tag


def only_docs(files):
    return all(f.endswith(".md") or f.startswith(("docs/", "site/")) for f in files)


def text(titles, last):
    """The release text: the warning, then what changed since the last full release."""
    # no @name: GitHub would tell that person about every beta
    lines = ["- " + t.replace("<", "&lt;").replace("@", "@\u2060") for t in titles[:MOST_TITLES]]
    if len(titles) > MOST_TITLES:
        lines.append(f"- and {len(titles) - MOST_TITLES} more")
    old_name = " (v0.2.2 calls it **Get test versions**)" if last == "v0.2.2" else ""
    return f"{TEXT.replace('OLD_NAME', old_name)}\n## Changes since {last}\n\n" + "\n".join(lines) + "\n"


def next_beta():
    """(version, release text), or ("", "") if nothing but docs changed since the newest version."""
    tags = [t for t in git("tag").split() if FULL.fullmatch(t) or is_beta(t)]
    tag = next_tag((ROOT / "VERSION").read_text(encoding="utf-8").strip(), tags)
    newest = max(tags, key=order)
    if only_docs(git("diff", "--name-only", newest, "HEAD").splitlines()):
        return "", ""
    last = max((t for t in tags if not is_beta(t)), key=order)
    titles = git("log", "--no-merges", "--format=%s", f"{last}..HEAD").splitlines()
    return tag[1:], text(titles, last)


def gh(method, path):
    out = subprocess.run(
        ["gh", "api", "--method", method, f"repos/{os.environ['GH_REPO']}/{path}"],
        check=True,
        capture_output=True,
        encoding="utf-8",
    ).stdout
    return json.loads(out) if out.strip() else None


def old_betas(releases, tags, tag):
    """(release ids, tags) to delete now that `tag` is out: only betas before it, and drafts of stopped
    builds."""
    if not is_beta(tag):
        raise SystemExit(f"{tag} isn't a beta")
    out = next((r for r in releases if r["tag_name"] == tag and not r["draft"]), None)
    if not out or SUMS not in [a["name"] for a in out["assets"]]:
        raise SystemExit(f"{tag} isn't out with its files, so the older ones stay")
    old = [r["id"] for r in releases if is_beta(r["tag_name"]) and r is not out and order(r["tag_name"]) <= order(tag)]
    return old, [t for t in tags if is_beta(t) and order(t) < order(tag)]


def clean_up(tag, gh=gh):
    # a page of 100 is enough: this runs after every beta
    releases = gh("GET", "releases?per_page=100")
    tags = [ref["ref"].removeprefix("refs/tags/") for ref in gh("GET", "git/matching-refs/tags/v")]
    ids, old_tags = old_betas(releases, tags, tag)
    for number in ids:
        gh("DELETE", f"releases/{number}")
    for old in old_tags:  # after its release, which would turn into a draft without it
        gh("DELETE", f"git/refs/tags/{old}")
    print(f"deleted {len(ids)} releases and the tags {old_tags}")


def main(args):
    if args == ["next"]:
        version, notes = next_beta()
        end = uuid.uuid4().hex  # no commit title can end the text early
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"version={version}\nnotes<<{end}\n{notes}\n{end}\n")
        print(version or "only docs changed: no beta")
    elif len(args) == 2 and args[0] == "clean-up":
        clean_up(args[1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
