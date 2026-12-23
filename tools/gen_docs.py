# SPDX-License-Identifier: GPL-3.0-or-later
"""Write the generated parts of the docs.

    python tools/gen_docs.py           rewrite them
    python tools/gen_docs.py --check   only report what is out of date (exit 1)

  * CHANGELOG.md, from core/changelog.txt (which the Updater page reads);
  * the plugin numbers in README.md and the tables in docs/plugins.md, between markers
    such as <!-- gen:plugins -->120<!-- /gen -->, from plugins/*/plugin.py. The links to
    Vencord come from docs/vencord-plugins.md, the only place that has them;
  * site/: every "120 plugins", the text of each plugin the main page shows, and the list on site/plugins
    with its buttons.

Plugins are read with `ast`, so no plugin code runs.
"""

import ast
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG_TXT = ROOT / "core" / "changelog.txt"
CHANGELOG_MD = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
PLUGINS_MD = ROOT / "docs" / "plugins.md"
VENCORD_MD = ROOT / "docs" / "vencord-plugins.md"
SITE = ROOT / "site" / "index.html"
SITE_PLUGINS = ROOT / "site" / "plugins" / "index.html"
SITE_PAGES = [ROOT / "site" / name / "index.html" for name in ("vencord", "install", "safety")]
PLUGIN_INFO = ROOT / "core" / "plugin_info.py"
SYSTEMS = {"LINUX": "Linux", "WINDOWS": "Windows", "MAC": "macOS"}
# a plugin's SYSTEMS = ("linux",): where it can work at all (core/plugin_info.py works_here)
SYSTEM_KEYS = {"linux": "LINUX", "windows": "WINDOWS", "mac": "MAC"}
# Python only, but what they do shows through another plugin's native half
THROUGH_NATIVE = {"BetterRoleContext", "BetterRoleDot", "ClientTheme"}
RELEASES = "https://github.com/orqz/oncord/releases/tag/"
# a port's row in docs/vencord-plugins.md: | [noTrack](link to it in Vencord) | NoTrack | ...
PORT = re.compile(
    r"^\| (\[\w+\]\(https://github\.com/Vendicated/Vencord/(?:tree|blob)/main/src/plugins/[^\s)]+\)) \| (\w+) \|", re.M
)


def constants(path):
    """A file's module-level constants (NAME, DESCRIPTION, NATIVE, ...)."""
    info = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            key = node.targets[0].id
            if key.isupper():
                try:
                    info[key] = ast.literal_eval(node.value)
                except ValueError:  # built at run time
                    pass
    return info


def plugin_info(path):
    """A plugin's constants, and PORTED: where its native half works, None if it needs none.
    WHERE: the systems it works on, from its own SYSTEMS and PORTED."""
    info = constants(path)
    info["PORTED"] = systems(path.parent.name, info)
    named = [SYSTEMS[SYSTEM_KEYS[k]] for k in info.get("SYSTEMS", SYSTEM_KEYS)]
    info["WHERE"] = [name for name in named if info["PORTED"] is None or name in info["PORTED"]]
    return info


def systems(stem, info):
    folder = ROOT / "plugins" / stem
    built_in = (folder / "native.c").exists() and not (folder / "native.addr.h").exists()
    if built_in or info.get("NAME") in THROUGH_NATIVE:
        return list(SYSTEMS.values())
    if not info.get("NATIVE"):
        return None
    table = (folder / "native.addr.h").read_text(encoding="utf-8")
    shared = re.search(r'^#include "\.\./\.\./(preload/native/\w+\.addr\.h)"', table, re.M)
    if shared:
        table = (ROOT / shared.group(1)).read_text(encoding="utf-8")
    parts = re.split(r"#(?:el)?if NATIVE_(LINUX|WINDOWS|MAC)\b", table)
    return [
        SYSTEMS[name]
        for name in SYSTEMS
        if any('{"2.' in text for key, text in zip(parts[1::2], parts[2::2], strict=False) if key == name)
    ]


def plugins():
    """Every plugin the proxy loads: plugins/*/plugin.py with a NAME."""
    out = []
    for path in sorted((ROOT / "plugins").glob("*/plugin.py")):
        info = plugin_info(path)
        if info.get("NAME"):
            out.append(info)
    return out


def counts():
    ps = plugins()
    native = sum(1 for p in ps if p["PORTED"])
    some = [f"{p['NAME']} ({', '.join(p['WHERE'])} only)" for p in ps if len(p["WHERE"]) < len(SYSTEMS)]
    return {"plugins": len(ps), "native": native, "proxy": len(ps) - native, "some": ", ".join(some) or "none"}


def originals():
    """{plugin: link to the Vencord plugin it's a port of}"""
    return {name: link for link, name in PORT.findall(VENCORD_MD.read_text(encoding="utf-8"))}


def table(category):
    """docs/plugins.md: one group's plugins."""
    links = originals()
    out = ["", "| Plugin | What it does | Vencord's | Notes |", "|---|---|---|---|"]
    for p in sorted(plugins(), key=lambda p: p["NAME"].lower()):
        if p.get("CATEGORY") != category:
            continue
        notes = [] if not p["PORTED"] else ["native"]
        if len(p["WHERE"]) < len(SYSTEMS):
            notes.append(", ".join(p["WHERE"]) + " only")
        if p.get("RESTART_NEEDED"):
            notes.append("restart")
        if p.get("ENABLED_BY_DEFAULT"):
            notes.append("on by default")
        if p.get("SETUP"):
            notes.append("first " + p["SETUP"])
        what = ". ".join(p[k] for k in ("DESCRIPTION", "HOW", "DOCS_NOTE") if p.get(k))  # DOCS_NOTE: docs only
        out.append(f"| **{p['NAME']}** | {what} | {links.get(p['NAME'], '')} | {', '.join(notes)} |")
    return "\n".join(out) + "\n"


def site_list(category):
    """site/plugins: one group's plugins."""
    group = sorted((p for p in plugins() if p.get("CATEGORY") == category), key=lambda p: p["NAME"].lower())
    text = {p["NAME"]: html.escape(p["DESCRIPTION"], quote=False) for p in group}
    return "".join(f'\n<dt id="{name}">{name}</dt><dd>{what}.</dd>' for name, what in text.items()) + "\n"


def site_types():
    """site/plugins: a button for each group, in the app's order."""
    types = {"": "All types"} | {n: n for n in map(html.escape, constants(PLUGIN_INFO)["CATEGORIES"])}
    button = '\n<button type="button" value="{}" aria-pressed="{}">{}</button>'
    return "".join(button.format(value, "false" if value else "true", name) for value, name in types.items()) + "\n"


def tables(table=table):
    return {re.sub(r"\W+", "_", c.lower()): table(c) for c in {p.get("CATEGORY") for p in plugins()}}


# changelog


def parse_changelog(text):
    """[(version, [change, ...])], in file order (newest first)."""
    versions = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if re.fullmatch(r"v\d+(\.\d+)+", line):
            versions.append((line, []))
        elif versions:
            versions[-1][1].append(line)
        else:
            raise ValueError("core/changelog.txt: a change before any version line: " + line)
    return versions


def changelog_md(text):
    out = [
        "# Changelog",
        "",
        "What changed in each oncord release, newest first. This file is generated from",
        "`core/changelog.txt` (the list the Updater page shows) by `tools/gen_docs.py`:",
        "edit that file, then run the script.",
        "",
    ]
    for version, changes in parse_changelog(text):
        out += [f"## [{version}]({RELEASES}{version})", ""]
        out += ["- " + c for c in changes] or ["- (no notes)"]
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


# README, docs/plugins.md, the site

MARKER = re.compile(r"(<!-- gen:(\w+) -->)(.*?)(<!-- /gen -->)", re.S)


def fill_readme(text, numbers):
    def repl(m):
        key = m.group(2)
        if key not in numbers:
            raise KeyError("unknown generated value " + key)
        return m.group(1) + str(numbers[key]) + m.group(4)

    return MARKER.sub(repl, text)


def fill_site(text, count, descriptions):
    """A page can't hide markers in its <meta> tags, so the site is filled by its wording."""
    text = re.sub(r"\b\d+(?= plugins\b)", str(count), text)
    return re.sub(
        r"<dt>([^<]*)</dt><dd>[^<]*</dd>",
        lambda m: f"<dt>{m.group(1)}</dt><dd>{html.escape(descriptions[m.group(1)], quote=False)}.</dd>",
        text,
    )


# main


def outputs():
    """{path: wanted text} for every generated file."""
    count = counts()["plugins"]
    site = {p: fill_site(p.read_text(encoding="utf-8"), count, {}) for p in (SITE_PLUGINS, *SITE_PAGES)}
    site[SITE_PLUGINS] = fill_readme(site[SITE_PLUGINS], {**tables(site_list), "types": site_types()})
    return {
        **site,
        CHANGELOG_MD: changelog_md(CHANGELOG_TXT.read_text(encoding="utf-8")),
        README: fill_readme(README.read_text(encoding="utf-8"), counts()),
        PLUGINS_MD: fill_readme(PLUGINS_MD.read_text(encoding="utf-8"), tables()),
        SITE: fill_site(
            SITE.read_text(encoding="utf-8"), counts()["plugins"], {p["NAME"]: p["DESCRIPTION"] for p in plugins()}
        ),
    }


def stale():
    return [p for p, want in outputs().items() if not p.exists() or p.read_text(encoding="utf-8") != want]


def main(argv):
    if "--check" in argv:
        bad = stale()
        for p in bad:
            print("out of date:", p.relative_to(ROOT), "(run python tools/gen_docs.py)")
        return 1 if bad else 0
    for p, want in outputs().items():
        if not p.exists() or p.read_text(encoding="utf-8") != want:
            p.write_text(want, encoding="utf-8")
            print("wrote", p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
