# SPDX-License-Identifier: GPL-3.0-or-later
"""The docs tools/gen_docs.py writes match core/changelog.txt and plugins/."""

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_docs as G

sample = "# comment\nv1.2.0\nNew thing\nFixed thing\n\nv1.1.0\nFirst\n"
assert G.parse_changelog(sample) == [("v1.2.0", ["New thing", "Fixed thing"]), ("v1.1.0", ["First"])]
md = G.changelog_md(sample)
assert md.index("## [v1.2.0]") < md.index("## [v1.1.0]") and "- Fixed thing\n" in md
try:
    G.parse_changelog("orphan line\nv1.0.0\n")
    raise AssertionError("a change before any version must fail")
except ValueError:
    pass

# the Updater page draws 24 lines of a version at most, and nothing is a heading there
for version, changes in G.parse_changelog(G.CHANGELOG_TXT.read_text(encoding="utf-8")):
    assert 0 < len(changes) <= 24, f"{version}: {len(changes)} lines"
    assert all(c[0] not in "*-!#" and len(c) <= 100 for c in changes), version

assert (
    G.fill_readme("a <!-- gen:plugins -->7<!-- /gen --> b", {"plugins": 9}) == "a <!-- gen:plugins -->9<!-- /gen --> b"
)

pages = {"" if p.parent == G.SITE.parent else p.parent.name + "/" for p in G.SITE.parent.rglob("index.html")}
sitemap = (G.SITE.parent / "sitemap.xml").read_text(encoding="utf-8")
assert set(re.findall(r"<loc>https://oncord\.dev/([^<]*)</loc>", sitemap)) == pages

assert (
    G.fill_site("<b>38 plugins</b> <dt>A</dt><dd>old</dd>", 9, {"A": "Does <x>"})
    == "<b>9 plugins</b> <dt>A</dt><dd>Does &lt;x&gt;.</dd>"
)

c = G.counts()
names = [p["NAME"] for p in G.plugins()]
assert len(names) == len(set(names)) == c["plugins"] and c["proxy"] + c["native"] == c["plugins"]
assert c["plugins"] == len(list((ROOT / "plugins").glob("*/plugin.py")))

stale = G.stale()
assert not stale, "generated docs out of date, run `python tools/gen_docs.py`: " + ", ".join(
    str(p.relative_to(ROOT)) for p in stale
)
readme = G.README.read_text(encoding="utf-8")
assert "<!-- gen:plugins -->{}<!-- /gen -->".format(c["plugins"]) in readme
site = G.SITE.read_text(encoding="utf-8")
assert f"{c['plugins']} plugins" in site and "<dt>" in site
on_site = re.findall(r"<dt>(\w+)</dt>", site)
assert on_site and set(on_site) <= set(names), "the site shows a plugin that doesn't exist"
listed = re.findall(r'<dt id="(\w+)">', G.SITE_PLUGINS.read_text(encoding="utf-8"))
assert sorted(listed) == sorted(names), "site/plugins has a group missing"
page = G.SITE_PLUGINS.read_text(encoding="utf-8")
kinds = re.findall(r'<button type="button" value="([^"]+)" aria-pressed="false">\1</button>', page)
assert kinds == [html.escape(k) for k in G.constants(G.PLUGIN_INFO)["CATEGORIES"]]
assert kinds == re.findall(r"<h2>([^<]+)</h2>", page), "site/plugins: a type's button and heading differ"
listed = re.findall(r"^\| \*\*(\w+)\*\* \|", G.PLUGINS_MD.read_text(encoding="utf-8"), re.M)
assert sorted(listed) == sorted(names), "docs/plugins.md has a group missing"
print(
    "generated docs ok ({} plugins, {} native; {} changelog versions)".format(
        c["plugins"], c["native"], len(G.parse_changelog(G.CHANGELOG_TXT.read_text(encoding="utf-8")))
    )
)
