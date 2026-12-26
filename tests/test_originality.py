# SPDX-License-Identifier: GPL-3.0-or-later
"""No text, regex, table, comment or document in oncord may be a copy or near-copy of Vencord, phoecord or Sunbird
(docs/originality.md)."""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import originality as O

# findings that are fine, with the reason
ALLOW = {
    ("updater.py", "Check for Updates"): "a button many apps have",
    ("show_connections.py", "League of Legends"): "a product's own name, as Discord shows it",
    ("message_logger.py", "Message Edit History"): "a menu entry's name, kept so people find it",
    ("message_logger.py", "Toggle Deleted Highlight"): "a menu entry's name, kept so people find it",
    ("message_logger.py", "Clear Message History"): "a menu entry's name, kept so people find it",
    ("message_logger.py", "Clear Message Log"): "a menu entry's name, kept so people find it",
    ("friend_invites.py", "create friend"): "a command's name, kept so people find it",
    ("friend_invites.py", "view friend"): "a command's name, kept so people find it",
    ("friend_invites.py", "revoke friend"): "a command's name, kept so people find it",
    ("downloads.py", "Software\\Microsoft\\Windows"): "a registry key of Windows",
}
# comment/document runs that are facts, by (file, start of the matched words): reason
ALLOW_DOCS = {}


def test_text_regex_and_table_detector():
    """On made-up reference text (nothing of theirs)."""
    fake = Path(tempfile.mkdtemp())
    for proj in O.PROJECTS:
        (fake / proj / "src" / "plugins").mkdir(parents=True)
    (fake / "vencord" / "src" / "plugins" / "made_up.ts").write_text(
        'export default { description: "Turns every purple teapot into a singing lighthouse at noon", '
        'extra: "Whether to paint the moon green on Tuesdays", '
        "link: /^https?:\\/\\/teapots\\.example\\.org\\/pots\\/(\\d{5,9})\\/lid$/, "
        "table: [17, 4, 99, 23, 61, 8, 45], "
        'names: ["Ostrich Feather", "Blue Comet", "Quiet Harbour", "Old Lantern", "Red Kite", "Paper Moon"] };\n'
    )
    ref = O.Index(O.build(fake))
    assert ref.prose_copy("Turns every purple teapot into a singing lighthouse at noon") == "identical"
    assert ref.prose_copy("turns every PURPLE teapot into a singing lighthouse, at noon!") == "identical"
    assert ref.prose_copy("Turns every purple teapot into a singing lighthouse at midnight")  # near-copy
    assert ref.prose_copy("At noon, purple teapots sing like lighthouses") is None  # reworded
    assert ref.prose_copy("Note: it turns every purple teapot into a singing lighthouse at noon, see docs")  # quoted
    assert ref.prose_copy("Whether to paint the moon green on {}") is not None  # placeholders
    assert ref.regex_copy(r"^https?://teapots\.example\.org/pots/(\d{5,9})/lid$") == "identical"
    assert ref.regex_copy(r"^https?://teapots\.example\.org/pots/(\d{5,10})/lid$")  # near-copy
    assert ref.regex_copy(r"teapot id: ([0-9]+)") is None
    assert ref.table_copy(["3", "17", "4", "99", "23", "61", "8"])
    assert ref.table_copy(["0", "1", "2", "3", "4", "5", "6"]) is None  # just counting
    assert ref.table_copy(["Blue Comet", "Quiet Harbour", "Old Lantern", "Red Kite", "Paper Moon"])
    assert ref.table_copy(["Paper Moon", "Red Kite", "Old Lantern", "Quiet Harbour", "Blue Comet"]) is None


def test_shingle_detector():
    """On made-up reference text and an oncord tree in a temp folder."""
    fake = Path(tempfile.mkdtemp())
    (fake / "phoecord" / "docs").mkdir(parents=True, exist_ok=True)
    (fake / "phoecord" / "docs" / "notes.md").write_text(
        "The violet heron folds its paper umbrella whenever the third lighthouse keeper sings off key.\n"
        "mov x0, x1; mov x1, x2; mov x2, x3; mov x3, x4; mov x4, x5; mov x5, x6\n"
    )
    (fake / "phoecord" / "src").mkdir(parents=True, exist_ok=True)
    (fake / "phoecord" / "src" / "lib.rs").write_text(
        "// Each `copper_kettle` hums twice before the marmalade train leaves the quiet station at dawn.\nfn f() {}\n"
    )
    shingle_ref = O.ref_shingle_keys(fake)
    tree = Path(tempfile.mkdtemp())
    (tree / "preload" / "native").mkdir(parents=True)
    (tree / "docs").mkdir()
    (tree / "preload" / "native" / "copied.c").write_text(
        "// Here the violet heron folds its paper umbrella whenever the third lighthouse keeper sings.\n"
        "static int x;  // copper_kettle hums twice before the marmalade train leaves the quiet station\n"
        'static const char *s = "the violet heron folds its paper umbrella whenever the third lighthouse";\n'
    )
    (tree / "preload" / "native" / "own.c").write_text(
        "// A heron in violet closes its umbrella when keepers sing badly, now and then.\n"
        "// mov x0, x1; mov x1, x2; mov x2, x3; mov x3, x4; mov x4, x5; mov x5, x6\n"
    )
    (tree / "docs" / "own.md").write_text("Lighthouse keepers who sing off key make the violet heron fold up.\n")
    (tree / "README.md").write_text(
        "# x\n\nNotes: the violet heron folds its paper umbrella whenever the third lighthouse keeper sings!\n"
    )
    hits = {(f, a) for f, a, _b, _n, _t in O.scan_comments(shingle_ref, tree)}
    assert ("preload/native/copied.c", 1) in hits
    assert ("preload/native/copied.c", 2) in hits  # backticks and underscores don't hide it
    assert ("README.md", 3) in hits
    assert not any(f.endswith(("own.c", "own.md")) for f, _ in hits), hits  # reworded; asm is a fact
    assert len([h for h in hits if h[0] == "preload/native/copied.c"]) == 2, hits  # C string literals: not this channel
    bloom = O.Bloom(len(shingle_ref) * O.BLOOM_BITS_PER_ITEM + 64)
    for k in shingle_ref:
        bloom.add(k)
    again = O.Bloom.load(bloom.dump())
    assert {(f, a) for f, a, *_ in O.scan_comments(again, tree)} == hits


def test_originality():
    fp, where = O.load_refs()
    index = O.Index(fp)
    found = O.scan(index)
    fail = []
    for name, line, kind, why, text in found:
        if any(name == f and text.startswith(t) for f, t in ALLOW):
            continue
        fail.append(f"{name}:{line}: {kind} ({why}): {text}")
    assert not fail, "near-copies of Vencord/phoecord/Sunbird text (rewrite them in oncord's words):\n" + "\n".join(
        fail
    )
    shingles, swhere = O.load_shingles()
    spans = O.scan_comments(shingles)
    doc_fail = [
        f"{f}:{a}-{b}: {n} words in a row: {t[:110]}"
        for f, a, b, n, t in spans
        if not any(f == af and t.startswith(at) for af, at in ALLOW_DOCS)
    ]
    assert not doc_fail, (
        "comments or docs that repeat Vencord/phoecord/Sunbird text (rewrite them in oncord's words):\n"
        + "\n".join(doc_fail)
    )
    print(
        f"Originality ok ({len(O.plugin_files())} plugin and core files, compared with {where}; "
        f"{len(O.comment_files())} comment and doc files, compared with {swhere})"
    )


if __name__ == "__main__":
    test_text_regex_and_table_detector()
    test_shingle_detector()
    test_originality()
