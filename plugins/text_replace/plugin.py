# SPDX-License-Identifier: GPL-3.0-or-later
"""Replaces text in the messages you send by your own rules.

String rules are case-sensitive, and a space at either end of find also matches the message's start or end. Regex rules
are JS regexes, `/pattern/flags` or a bare pattern (flag g). Older versions stored stringRules, regexRules and "rules"
([find, replace] pairs) in the config; those run after the Rules setting.
"""

import re

from oncord_api import SEND_MESSAGE, config, define_settings, json_body, log_line, set_json_body

NAME = "TextReplace"
DESCRIPTION = "Replaces words in the messages you send by your own rules"
SETUP = "write your rules in its settings"
CATEGORY = "Chat"
RULES_CHANNEL_ID = "1102784112584040479"  # Vencord's #textreplace-rules
NEW_POST = re.compile(r"^/channels/(\d+)/threads$")  # in a forum, with its first message inside
BAD_REGEX = (re.error, ValueError, OverflowError)


SETTINGS = define_settings(
    NAME,
    {
        "replacements": {
            "type": "string",
            "label": "Rules",
            "description": "Written as brb => be right back, separated by semicolons",
            "default": "",
        },
    },
)


def written_rules():
    """The Rules setting's string rules. Parts without "=>" are skipped."""
    pairs = (part.partition("=>") for part in SETTINGS.store.replacements.split(";"))
    return [_rule(_part(find), _part(repl)) for find, arrow, repl in pairs if arrow]


def _part(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == "`":
        return text[1:-1]
    return text


def _rule(find, replace, only_if=None):
    find, replace, only_if = ("" if text is None else str(text) for text in (find, replace, only_if))
    return {"find": find, "replace": replace.replace("\\n", "\n"), "onlyIfIncludes": only_if}


def stored_rules(kind):
    """The stringRules or regexRules saved by an older version."""
    rules = config(NAME).get(kind)
    return [
        _rule(r.get("find"), r.get("replace"), r.get("onlyIfIncludes"))
        for r in (rules if isinstance(rules, list) else [])
        if isinstance(r, dict)
    ]


def stored_pairs():
    """The [find, replace] rules from before stringRules."""
    pairs = config(NAME).get("rules")
    return [_rule(*r) for r in (pairs if isinstance(pairs, list) else []) if isinstance(r, list) and len(r) == 2]


# JS regexes and replacement strings, in Python's re

_W = "A-Za-z0-9_"
_B = f"(?:(?<![{_W}])(?=[{_W}])|(?<=[{_W}])(?![{_W}]))"
_NB = f"(?:(?<=[{_W}])(?=[{_W}])|(?<![{_W}])(?![{_W}]))"


def js_pattern(src, multiline=False):
    """A JS RegExp source as a Python `re` pattern: named groups, \\k<name>, \\u{...}, [^] and [],
    ASCII-only \\d \\w \\b, and $ = end of input without m."""
    out, i, in_class, n = [], 0, False, len(src)
    while i < n:
        c = src[i]
        if c == "\\" and i + 1 < n:
            e = src[i + 1]
            simple = {
                "d": ("[0-9]", "0-9"),
                "w": ("[" + _W + "]", _W),
                "D": ("[^0-9]", None),
                "W": ("[^" + _W + "]", None),
                "b": (_B, "\\x08"),
                "B": (_NB, None),
                "/": ("/", "/"),
            }
            if e in simple and simple[e][in_class] is not None:
                out.append(simple[e][in_class])
            elif e == "k" and src.startswith("<", i + 2) and ">" in src[i + 3 :]:
                end = src.index(">", i + 3)
                out.append(f"(?P={src[i + 3 : end]})")
                i = end + 1
                continue
            elif e == "u" and src.startswith("{", i + 2) and "}" in src[i + 3 :]:
                end = src.index("}", i + 3)
                out.append(f"\\U{int(src[i + 3 : end], 16):08x}")
                i = end + 1
                continue
            else:
                out.append(src[i : i + 2])
            i += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
            out.append("\\[" if c == "[" else c)
        elif c == "[":
            if src.startswith("[^]", i):
                out.append("[\\s\\S]")
                i += 3
                continue
            if src.startswith("[]", i):
                out.append("(?!)")
                i += 2
                continue
            in_class = True
            out.append(c)
            if src.startswith("^", i + 1):
                out.append("^")
                i += 1
        elif src.startswith("(?<", i) and not src.startswith(("(?<=", "(?<!"), i):
            out.append("(?P<")
            i += 3
            continue
        elif c == "$":
            out.append("$" if multiline else "\\Z")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def string_to_regex(text):
    """(compiled pattern, global, sticky), read the way Vencord's stringToRegex does."""
    source, flags = text, ""
    if text and "\n" not in text:
        # "/source/flags": the leading slash and the flags are optional (no flags: "g"). The source ends at
        # the last slash, if only flag letters follow it.
        body = text[1:] if text.startswith("/") and len(text) > 1 else text
        cut = body.rfind("/")
        if cut > 0 and set(body[cut + 1 :]) <= set("gimsuyv"):
            source, flags = body[:cut], "".join(dict.fromkeys(body[cut + 1 :]))
        else:
            source, flags = body, "g"
    py = (re.I if "i" in flags else 0) | (re.S if "s" in flags else 0) | (re.M if "m" in flags else 0)
    return re.compile(js_pattern(source, "m" in flags), py), "g" in flags, "y" in flags


def expand(repl, m):
    """A JS replacement string for match m: $$ $& $` $' $1..$99 $<name>."""
    s, out, i, n, groups = m.string, [], 0, len(repl), m.re.groups
    while i < n:
        c = repl[i]
        if c != "$" or i + 1 >= n:
            out.append(c)
            i += 1
            continue
        e = repl[i + 1]
        if e == "$":
            out.append("$")
        elif e == "&":
            out.append(m.group(0))
        elif e == "`":
            out.append(s[: m.start()])
        elif e == "'":
            out.append(s[m.end() :])
        elif e.isdigit():
            two = repl[i + 1 : i + 3]
            if len(two) == 2 and two.isdigit() and 1 <= int(two) <= groups:
                out.append(m.group(int(two)) or "")
                i += 3
                continue
            out.append((m.group(int(e)) or "") if 1 <= int(e) <= groups else "$" + e)
        elif e == "<" and m.re.groupindex and ">" in repl[i + 2 :]:
            end = repl.index(">", i + 2)
            key = repl[i + 2 : end]
            out.append((m.group(key) or "") if key in m.re.groupindex else "")
            i = end + 1
            continue
        else:
            out.append("$" + e)
        i += 2
    return "".join(out)


def js_replace(text, regex, repl, is_global=True, sticky=False):
    """String.prototype.replace / replaceAll with a JS replacement string."""
    if not sticky:
        return regex.sub(lambda m: expand(repl, m), text, count=0 if is_global else 1)
    out, pos = [], 0  # sticky (y): each match must start where the last ended
    while pos <= len(text):
        m = regex.match(text, pos)
        if not m:
            break
        out.append(expand(repl, m))
        if m.end() == m.start():
            out.append(text[pos : pos + 1])
            pos += 1
        else:
            pos = m.end()
        if not is_global:
            break
    return "".join(out) + text[pos:]


def literal_pattern(find):
    """A pattern for exactly this text, where a space at its ends also stands for the message's edge."""
    if find.isspace():
        return re.compile(re.escape(find))
    before = "(?:^| )" if find[0] == " " else ""
    after = r"(?: |\Z)" if find[-1] == " " else ""
    return re.compile(before + re.escape(find[len(before and " ") : len(find) - len(after and " ")]) + after)


def usable_rules():
    """(rule, js_replace's arguments after the text) for every rule that can run, in running order."""
    for rule in written_rules() + stored_rules("stringRules") + stored_pairs():
        if rule["find"]:
            yield rule, (literal_pattern(rule["find"]), rule["replace"])
    for number, rule in enumerate(stored_rules("regexRules"), 1):
        if not rule["find"]:
            continue
        try:
            pattern, *how = string_to_regex(rule["find"])
        except BAD_REGEX:
            log_line(f"TextReplace: skipped regex rule {number}, it doesn't work")
        else:
            yield rule, (pattern, rule["replace"], *how)


def apply_rules(content):
    """The message after every rule had its turn. An empty one (only a file) stays empty."""
    if content:
        for rule, change in usable_rules():
            if rule["onlyIfIncludes"] in content:  # "" is in every text
                content = js_replace(content, *change).strip(" ")
    return content.strip()


def on_request(req):
    post = NEW_POST.match(req.oncord_path)
    m = post or SEND_MESSAGE.match(req.oncord_path)
    if req.method != "POST" or not m or m.group(1) == RULES_CHANNEL_ID:
        return
    body = json_body(req)
    message = body.get("message") if post and isinstance(body, dict) else body
    if isinstance(message, dict) and isinstance(message.get("content"), str):
        new = apply_rules(message["content"])
        if new != message["content"]:
            message["content"] = new
            set_json_body(req, body)
