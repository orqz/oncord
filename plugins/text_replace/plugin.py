# SPDX-License-Identifier: GPL-3.0-or-later

import re
import uuid

from oncord_api import SEND_MESSAGE, config, define_settings, json_body, log_line, save_config, set_json_body

NAME = "TextReplace"
DESCRIPTION = "Replaces words in the messages you send by your own rules"
SETUP = "write your rules in its settings"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RULES_CHANNEL_ID = "1102784112584040479"  # Vencord's #textreplace-rules
NEW_POST = re.compile(r"^/channels/(\d+)/threads$")  # in a forum, with its first message inside
KINDS = ("stringRules", "regexRules")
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


def empty_rule():
    return {"name": "", "find": "", "replace": "", "onlyIfIncludes": "", "id": str(uuid.uuid4())}


def written_rules():
    """The Rules setting's string rules. Parts without "=>" are skipped."""
    pairs = (part.partition("=>") for part in SETTINGS.store.replacements.split(";"))
    return [{**empty_rule(), "find": _part(find), "replace": _part(repl)} for find, arrow, repl in pairs if arrow]


def _normalize(rule):
    if not isinstance(rule, dict):
        return None
    rule = dict(rule)
    for key in ("name", "find", "replace", "onlyIfIncludes"):
        if not isinstance(rule.get(key), str):
            rule[key] = "" if rule.get(key) is None else str(rule[key])
    if not rule.get("id"):
        rule["id"] = str(uuid.uuid4())
    return rule


def load():
    cfg = config(NAME)
    before = repr(cfg)
    for kind in KINDS:
        if not isinstance(cfg.get(kind), list):
            cfg[kind] = [empty_rule()]
    old = cfg.pop("rules", None)
    if isinstance(old, list):
        pairs = [r for r in old if isinstance(r, list) and len(r) == 2 and r[0]]
        if pairs:
            rules = [r for r in cfg["stringRules"] if isinstance(r, dict) and r.get("find")]
            for find, repl in pairs:
                rule = empty_rule()
                rule["find"], rule["replace"] = str(find), str(repl)
                rules.append(rule)
            cfg["stringRules"] = rules
    for kind in KINDS:
        cfg[kind] = [r for r in map(_normalize, cfg[kind]) if r is not None] or [empty_rule()]
    if repr(cfg) != before:
        save_config(NAME, cfg)
    return cfg


_W = "A-Za-z0-9_"
_B = f"(?:(?<![{_W}])(?=[{_W}])|(?<=[{_W}])(?![{_W}]))"
_NB = f"(?:(?<=[{_W}])(?=[{_W}])|(?<![{_W}])(?![{_W}]))"


def js_pattern(src, multiline=False):
    """A JS RegExp source as a Python `re` pattern: named groups, \\k<name>,
    \\u{...}, [^] and [], ASCII-only \\d \\w \\b, and $ = end of input without m."""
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
        # "/source/flags": the leading slash and the flags are optional (no flags: "g").
        # The source ends at the last slash, if only flag letters follow it.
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


def usable_rules(cfg):
    """(rule, js_replace's arguments after the text) for every rule that can run, in running order."""
    for rule in written_rules() + cfg["stringRules"]:
        if rule["find"]:
            yield rule, (literal_pattern(rule["find"]), _new_lines(rule))
    for number, kind, _i, rule in _numbered(cfg):
        if kind != "regexRules" or not rule["find"]:
            continue
        try:
            pattern, *how = string_to_regex(rule["find"])
        except BAD_REGEX:
            log_line(f"TextReplace: skipped rule {number}, its regex doesn't work")
        else:
            yield rule, (pattern, _new_lines(rule), *how)


def _new_lines(rule):
    return rule["replace"].replace("\\n", "\n")


def apply_rules(content, cfg=None):
    """The message after every rule had its turn. An empty one (only a file) stays empty."""
    if content:
        for rule, change in usable_rules(cfg or load()):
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


def _numbered(cfg):
    out = []
    for kind in KINDS:
        for i, r in enumerate(cfg[kind]):
            if r["find"] or r["replace"] or r["name"] or r["onlyIfIncludes"]:
                out.append((len(out) + 1, kind, i, r))
    return out


def _part(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == "`":
        return text[1:-1]
    return text


def _show(n, kind, r):
    line = "{}. {}{}`{}` → `{}`".format(
        n,
        "regex " if kind == "regexRules" else "",
        "**{}** ".format(r["name"]) if r["name"] else "",
        r["find"],
        r["replace"],
    )
    if r["onlyIfIncludes"]:
        line += " (only if it includes `{}`)".format(r["onlyIfIncludes"])
    return line


USAGE = (
    "Use `textreplace add brb => be right back`, `textreplace addregex /pattern/flags => text`, "
    "`textreplace remove 1`, `textreplace name 1 <name>`, `textreplace onlyif 1 <text>` "
    "or `textreplace test <message>`."
)


def on_command(args):
    words = args.split(maxsplit=1)
    if not words:
        return None
    cmd, rest = words[0].lower(), (words[1] if len(words) > 1 else "")
    if cmd not in ("list", "test", "add", "addregex", "remove", "name", "onlyif"):
        return None
    cfg = load()
    numbered = _numbered(cfg)
    if cmd == "list":
        if not numbered:
            return "No TextReplace rules yet. Add one: `textreplace add brb => be right back`"
        return "\n".join(_show(n, k, r) for n, k, _i, r in numbered)
    if cmd == "test" and rest:
        return f"`{apply_rules(rest, cfg)}`"
    if cmd in ("add", "addregex") and "=>" in rest:
        a, b = (_part(x) for x in rest.split("=>", 1))
        if not a:
            return "The part before `=>` can't be empty."
        kind = "regexRules" if cmd == "addregex" else "stringRules"
        if kind == "regexRules":
            try:
                string_to_regex(a)
            except BAD_REGEX as e:
                return f"That regex doesn't work: {e}"
        rules = cfg[kind]
        last = rules[-1] if rules else None
        if last is not None and not (last["find"] or last["replace"] or last["name"] or last["onlyIfIncludes"]):
            rule = last
        else:
            rule = empty_rule()
            rules.append(rule)
        rule["find"], rule["replace"] = a, b
        save_config(NAME, cfg)
        return "Added{}: `{}` → `{}`".format(" regex" if kind == "regexRules" else "", a, b)
    pick = rest.split(maxsplit=1)
    if cmd in ("remove", "name", "onlyif") and pick and pick[0].isdigit():
        n = int(pick[0])
        hit = next((x for x in numbered if x[0] == n), None)
        if hit is None:
            return f"There's no rule {n}."
        _n, kind, i, rule = hit
        if cmd == "remove":
            cfg[kind].pop(i)
            if not cfg[kind]:
                cfg[kind].append(empty_rule())
            save_config(NAME, cfg)
            return "Removed `{}` → `{}`".format(rule["find"], rule["replace"])
        rule["name" if cmd == "name" else "onlyIfIncludes"] = _part(pick[1]) if len(pick) > 1 else ""
        save_config(NAME, cfg)
        return _show(n, kind, rule)
    return USAGE
