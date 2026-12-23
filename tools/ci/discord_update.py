# SPDX-License-Identifier: GPL-3.0-or-later
"""Looks for a new Phoenix, and says in our Discord server what of oncord fits it (.github/workflows/discord-update.yml).

    python tools/ci/discord_update.py versions DIR      for GITHUB_OUTPUT: check=the systems with a new Phoenix
    python tools/ci/discord_update.py check linux DIR   compare it with the newest build oncord knows
    python tools/ci/discord_update.py webhook           is there a webhook at $WEBHOOK? Posts nothing
    python tools/ci/discord_update.py post DIR          one message with every result in DIR ($WEBHOOK; without it: print)

DIR has one file per system with a new Phoenix, and told.json: the versions that were posted before.
It never runs Discord's program. It only reads it.
"""

import hashlib
import json
import os
import re
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools" / "re"))

MANIFEST = "https://updates.discord.com/distributions/phoenix/manifests/latest?channel=stable&platform={}&arch={}"
# Discord's name for the system: (name, arch, oncord's table, the program in the package)
SYSTEMS = {
    "linux": ("Linux", "x64", "preload/core/builds_linux.h", "discord-phoenix"),
    "win": ("Windows", "x64", "windows/native_builds.h", "Discord.exe"),
    "osx": ("Mac", "arm64", "macos/native_builds.h", "Discord"),
}
SMALLEST = 50_000_000  # bytes of the program: a small file of the same name can come first
MOST = 2000  # characters in a Discord message
MOST_NAMES = 15
TRIES = 3


def order(version):
    return [int(n) for n in version.split(".")]


def known(system):
    """The newest build in oncord's own table."""
    text = (ROOT / SYSTEMS[system][2]).read_text(encoding="utf-8")
    return max(re.findall(r'\{"(\d+(?:\.\d+)+)"', text), key=order)


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "oncord"}), timeout=60)


def parsed(full):
    """(version, address, sha256) from Discord's answer. An error if it looks different than it always did."""
    if not all(type(n) is int for n in full["host_version"]) or len(full["host_version"]) != 3:
        raise ValueError("unexpected version")
    version = ".".join(map(str, full["host_version"]))
    url = urllib.parse.urlsplit(full["url"])
    if url.scheme != "https" or not (url.hostname or "").endswith((".discordapp.net", ".discord.com")):
        raise ValueError("unexpected address")
    if url.path.count(f"/{version}/") != 1 or not re.fullmatch("[0-9a-f]{64}", full["package_sha256"]):
        raise ValueError("unexpected address or checksum")
    return version, full["url"], full["package_sha256"]


def latest(system):
    for left in reversed(range(TRIES)):
        try:
            with get(MANIFEST.format(system, SYSTEMS[system][1])) as r:
                return parsed(json.load(r)["full"])
        except Exception:
            if not left:
                raise
            time.sleep(10)


def load(file):
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def versions(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    told = load(folder / "told.json")
    new, unread = [], []
    for s in SYSTEMS:
        try:
            now, url, sha256 = latest(s)
        except Exception as e:  # the others can still have an update
            print(f"::error::{s}: can't read Discord's newest version: {type(e).__name__}: {e}", file=sys.stderr)
            unread.append(s)
            continue
        was = known(s)
        print(f"{s}: oncord knows {was}, Discord has {now}, posted {told.get(s)}", file=sys.stderr)
        if order(now) > max(order(was), order(told.get(s, "0"))):
            new.append(s)
            # counts as failed until a check wrote its result, also if that one gets killed
            result = {"system": s, "was": was, "now": now, "url": url, "sha256": sha256, "failed": True}
            (folder / f"{s}.json").write_text(json.dumps(result), encoding="utf-8")
    print("check=" + " ".join(new))
    print("unread=" + " ".join(unread))


class Unpacked:
    """A .distro's tar, unpacked while it's read."""

    def __init__(self, file):
        import brotli

        self.file, self.brotli, self.have = file, brotli.Decompressor(), b""

    def read(self, n):
        out = [self.have]
        size = len(self.have)
        while size < n and (part := self.file.read(1 << 20)):
            out.append(self.brotli.process(part))
            size += len(out[-1])
        whole = b"".join(out)
        self.have = whole[n:]
        return whole[:n]


def program(package, name, to):
    """Takes the program out of a package."""
    with open(package, "rb") as f, tarfile.open(fileobj=Unpacked(f), mode="r|", bufsize=1 << 20) as tar:
        for m in tar:
            if m.isfile() and m.name.rsplit("/", 1)[-1] == name and m.size > SMALLEST:
                with open(to, "wb") as out:
                    source = tar.extractfile(m)
                    while part := source.read(1 << 20):
                        out.write(part)
                return to
    raise FileNotFoundError(f"no {name} in the package")


def download(url, to, sha256=None):
    seen = hashlib.sha256()
    with get(url) as r, open(to, "wb") as f:
        while part := r.read(1 << 20):
            seen.update(part)
            f.write(part)
    if sha256 and seen.hexdigest() != sha256:
        raise ValueError("the download isn't what Discord's list says")
    return to


def compare(old, new, version):
    """What tools/re/port.py finds again: {"found": .., "all": .., "look": [names], "hand": [names], "page": ..}"""
    from port import port

    porter = port(old, new, ROOT, version)
    names = {state: [t.name for t in porter.tables if t.state == state] for state in ("ready", "check", "missing")}
    return {
        "found": len(names["ready"]),
        "all": len(porter.tables),
        "look": names["check"],
        "hand": names["missing"],
        "page": "oncord" in names["ready"],
    }


def check(system, folder):
    file = Path(folder, f"{system}.json")
    result = load(file)
    was, now, url = result["was"], result["now"], result["url"]
    try:
        # beside the results: /tmp can be in memory, and this takes 1.5 GB
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            programs = []
            for v, sha256 in ((was, None), (now, result["sha256"])):
                package = download(url.replace(f"/{now}/", f"/{v}/"), f"{tmp}/package", sha256)
                programs.append(program(package, SYSTEMS[system][3], f"{tmp}/{v}"))
                os.remove(package)
            result.update(compare(*programs, now), failed=False)
    except (Exception, SystemExit) as e:  # port.py stops with SystemExit
        raise SystemExit(f"::error::{system}: the check failed: {type(e).__name__}: {e}") from e
    file.write_text(json.dumps(result), encoding="utf-8")


def listed(names, most):
    rest = len(names) - most
    return ", ".join(names[:most]) + (f" and {rest} more" if rest > 0 else "")


def message(results, most=MOST_NAMES):
    newest = sorted({r["now"] for r in results}, key=order)
    lines = [
        f"**Discord updated: {' / '.join(newest)}**",
        "oncord doesn't know it yet. What oncord adds inside the app (buttons, pictures, our settings pages) "
        "stays off there until we update oncord.",
    ]
    for r in results:
        lines.append(f"\n**{SYSTEMS[r['system']][0]}** ({r['was']} → {r['now']})")
        if r["failed"]:
            lines.append("The check failed, so we don't know yet what still fits. The log is on GitHub.")
            continue
        lines.append(f"{r['found']} of {r['all']} parts found again")
        if not r["page"]:
            lines.append("oncord's own part changed too. None of the others can run before that one is fixed.")
        for title, names in (("Needs a look", r["look"]), ("Needs to be fixed by hand", r["hand"])):
            if names := [n for n in names if n != "oncord"]:
                lines.append(f"{title}: {listed(names, most)}")
    lines.append("\n-# This only checks the parts inside the app. Plugins that only change data weren't checked.")
    text = "\n".join(lines)
    return message(results, most - 1) if len(text) > MOST and most > 1 else text[:MOST]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A followed redirect turns the post into a plain look at another page, and that would count as posted."""

    def redirect_request(self, *_):
        return None


def webhook(text=None):
    """Posts text, or only asks whether the webhook is there. Its address is a secret and some errors contain it."""
    hook = os.environ.get("WEBHOOK", "").strip()
    if not hook:
        raise SystemExit("::error::the repo's secret DISCORD_WEBHOOK isn't set")
    data = text and json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode()
    try:
        # with wait=true Discord only says yes once the message is there
        request = urllib.request.Request(hook + ("?wait=true" if text else ""), data)
        request.add_header("User-Agent", "oncord")
        request.add_header("Content-Type", "application/json")
        urllib.request.build_opener(NoRedirect).open(request, timeout=60).close()
        return
    except urllib.error.HTTPError as e:
        problem = f"it answered {e.code}"
    except Exception as e:
        problem = type(e).__name__
    raise SystemExit(f"::error::the webhook doesn't work: {problem}")


def post(folder):
    results = [r for s in SYSTEMS if (r := load(Path(folder, f"{s}.json")))]
    if not results:
        raise SystemExit("nothing to post")
    text = message(results)
    print(text)
    if "WEBHOOK" in os.environ:  # empty on GitHub if the secret is missing
        webhook(text)
        told = Path(folder, "told.json")
        told.write_text(json.dumps(load(told) | {r["system"]: r["now"] for r in results}), encoding="utf-8")


if __name__ == "__main__":
    what, *args = sys.argv[1:] or ["?"]
    wanted = {"versions": 1, "check": 2, "webhook": 0, "post": 1}
    if wanted.get(what) != len(args) or (what == "check" and args[0] not in SYSTEMS):
        raise SystemExit(__doc__)
    {"versions": versions, "check": check, "webhook": webhook, "post": post}[what](*args)
