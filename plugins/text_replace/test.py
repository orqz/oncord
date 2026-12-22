# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api


def test_parity_text_replace():
    N = "TextReplace"
    tr = P[N]

    def cmd(a):
        return oncord.plugin_command(N, a)

    MSG = "/api/v9/channels/9/messages"

    def rules(string=(), regex=()):
        def mk(r):
            r = dict(r) if isinstance(r, dict) else {"find": r[0], "replace": r[1]}
            return {"name": "", "onlyIfIncludes": "", "id": "x", **r}

        oncord_api.save_config(N, {"stringRules": [mk(r) for r in string], "regexRules": [mk(r) for r in regex]})

    def sent_text(text, path=MSG, method="POST"):
        return send(method, path, {"content": text})[1]["content"]

    turn_on(N)
    assert tr.DESCRIPTION

    cfg = tr.load()
    assert [len(cfg["stringRules"]), len(cfg["regexRules"])] == [1, 1] and cfg["stringRules"][0]["find"] == ""
    assert set(cfg["stringRules"][0]) == {"name", "find", "replace", "onlyIfIncludes", "id"}
    assert sent_text("  hi  ") == "hi"  # always trimmed

    oncord_api.save_config(N, {"rules": [["brb", "be right back"], ["", "x"]]})
    cfg = tr.load()
    assert "rules" not in oncord_api.config(N)
    assert [(r["find"], r["replace"]) for r in cfg["stringRules"]] == [("brb", "be right back")], cfg

    # string rules: case-sensitive, replace-all, substring
    assert sent_text("brb, BRB! abrbc") == "be right back, BRB! abe right backc"
    # padding: a find with spaces hits the start and end of the message too
    rules([(" u ", " you ")])
    assert sent_text("u ok u") == "you ok you"
    assert sent_text("menu up") == "menu up"
    assert sent_text("u\nu u") == "u\nu you", "a new line is not a space"
    rules([(" u", " you"), ("ok ", "fine ")])
    assert sent_text("u up ok") == "you youp fine"
    rules([("  ", " ")])
    assert sent_text("a  b") == "a b"
    rules([(" u ", " you ")], [("/^you$/", "me")])
    assert sent_text("u") == "me", "the next rule sees no spaces left over at the edges"
    # literal \n in replace, JS $& / $$ in a string replace, $1 stays literal (no groups)
    rules([("a", "1\\n2"), ("b", "[$&]"), ("c", "$$"), ("d", "$1")])
    assert sent_text("abcd") == "1\n2[b]$$1"
    # onlyIfIncludes, checked against the text so far
    rules([{"find": "x", "replace": "y", "onlyIfIncludes": "go"}, ("go", "stop")])
    assert sent_text("x go") == "y stop"
    assert sent_text("x no") == "x no"
    # string rules run before regex rules
    rules([("cat", "dog")], [("/dog/g", "wolf")])
    assert sent_text("cat") == "wolf"

    # regex rules: /pattern/flags; bare pattern = global; no g = first only
    rules(regex=[("/a/", "b")])
    assert sent_text("aaa") == "baa"
    rules(regex=[("a", "b")])
    assert sent_text("aaa") == "bbb"
    rules(regex=[("/A/gi", "b")])
    assert sent_text("aAa") == "bbb"
    rules(regex=[(r"/(\w+)@(\w+)/g", "$2 at $1 ($&) $$ $3")])
    assert sent_text("me@host") == "host at me (me@host) $ $3"
    rules(regex=[(r"/(?<word>\w+)!/g", "<$<word>>")])
    assert sent_text("hi! yo!") == "<hi> <yo>"
    rules(regex=[(r"/\bu\b/g", "you")])
    assert sent_text("u and menu, u") == "you and menu, you"
    rules(regex=[(r"/\d+/g", "#")])
    assert sent_text("a1b22 ٣") == "a#b# ٣"  # JS \d is ASCII only
    rules(regex=[("/^x$/m", "y")])
    assert sent_text("a\nx\nb") == "a\ny\nb"
    rules(regex=[("/x$/", "y")])
    assert sent_text("x\nx") == "x\ny"  # $ without m: end of input only
    rules(regex=[("/a/y", "b")])
    assert sent_text("aab") == "bab" and sent_text("ba") == "ba"
    rules(regex=[("/a/gy", "b")])
    assert sent_text("aaba") == "bbba"
    rules(regex=[("/x/g", "1\\n2"), ("/(/g", "bad"), ("/[^]/g", "?")])  # broken regex is skipped
    assert sent_text("x") == "???"
    lines = []
    real_log, tr.log_line = tr.log_line, lines.append
    try:
        assert sent_text("secret") == "??????"
    finally:
        tr.log_line = real_log
    assert len(lines) == 1 and "rule 2" in lines[0] and "secret" not in lines[0], lines
    assert send("POST", MSG, {"content": ""})[1]["content"] == ""
    rules(regex=[{"find": "/o/g", "replace": "0", "onlyIfIncludes": "leet"}])
    assert sent_text("leet foo") == "leet f00" and sent_text("foo") == "foo"

    # send only, not edits, and never in Vencord's rules channel
    rules([("brb", "be right back")])
    assert sent_text("brb", MSG + "/77", "PATCH") == "brb"
    assert sent_text("brb", "/api/v9/channels/1102784112584040479/messages") == "brb"
    assert sent_text("brb") == "be right back"

    rules()
    assert "No TextReplace rules" in cmd("list")
    assert "Added" in cmd("add brb => be right back")
    assert len(tr.load()["stringRules"]) == 1
    assert "Added regex" in cmd(r"addregex /\bu\b/gi => you")
    assert "doesn't work" in cmd("addregex /(/ => x")
    assert "Added" in cmd("add ` u ` => ` you `")
    lst = cmd("list")
    assert "1. `brb` → `be right back`" in lst and "3. regex `/\\bu\\b/gi` → `you`" in lst, lst
    assert "2. ` u ` → ` you `" in lst, lst
    cfg = tr.load()
    assert cfg["stringRules"][1]["find"] == " u " and cfg["regexRules"][0]["find"] == r"/\bu\b/gi"
    assert "**short**" in cmd("name 1 short") and tr.load()["stringRules"][0]["name"] == "short"
    assert "only if it includes `ok`" in cmd("onlyif 3 ok")
    assert cmd("test brb U ok") == "`be right back you ok`"
    assert cmd("test brb U") == "`be right back U`"
    assert "Removed `brb`" in cmd("remove 1")
    assert "There's no rule 9" in cmd("remove 9")
    assert "Use" in cmd("add nothing") and "Use" in cmd("remove x")
    assert oncord.is_enabled(tr, oncord.settings())
    assert "Removed" in cmd("remove 2") and "Removed" in cmd("remove 1")
    assert tr.load()["stringRules"][0]["find"] == "" and tr.load()["regexRules"][0]["find"] == ""

    # the Rules setting: string rules on one line, before the stored ones
    rules([("way", "road")])
    set_setting(N, "replacements", "brb => be right back; omw=>on my way;; no arrow; ` u ` => ` you `")
    assert sent_text("brb, omw u ok") == "be right back, on my road you ok"
    set_setting(N, "replacements", "")
    assert sent_text("brb") == "brb"
    print("TextReplace parity ok")


if __name__ == "__main__":
    test_parity_text_replace()
