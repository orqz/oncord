import re
import uuid

from oncord_api import SEND_MESSAGE, config, json_body, log_line, save_config, set_json_body

NAME = "TextReplace"
DESCRIPTION = ("Replace text in your messages. You can find pre-made rules in the #textreplace-rules "
               "channel in Vencord's Server")
ENABLED_BY_DEFAULT = False
RULES_CHANNEL_ID = "1102784112584040479"
KINDS = ("stringRules", "regexRules")
BAD_REGEX = (re.error, ValueError, OverflowError)


def empty_rule():
    return {"name": "", "find": "", "replace": "", "onlyIfIncludes": "", "id": str(uuid.uuid4())}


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
_B = "(?:(?<![{0}])(?=[{0}])|(?<=[{0}])(?![{0}]))".format(_W)
_NB = "(?:(?<=[{0}])(?=[{0}])|(?<![{0}])(?![{0}]))".format(_W)


def js_pattern(src, multiline=False):
    """A JS RegExp source as a Python `re` pattern: named groups, \\k<name>,
    \\u{...}, [^] and [], ASCII-only \\d \\w \\b, and $ = end of input without m."""
    out, i, in_class, n = [], 0, False, len(src)
    while i < n:
        c = src[i]
        if c == "\\" and i + 1 < n:
            e = src[i + 1]
            simple = {"d": ("[0-9]", "0-9"), "w": ("[" + _W + "]", _W), "D": ("[^0-9]", None),
                      "W": ("[^" + _W + "]", None), "b": (_B, "\\x08"), "B": (_NB, None), "/": ("/", "/")}
            if e in simple and simple[e][in_class] is not None:
                out.append(simple[e][in_class])
            elif e == "k" and src.startswith("<", i + 2) and ">" in src[i + 3:]:
                end = src.index(">", i + 3)
                out.append("(?P={})".format(src[i + 3:end]))
                i = end + 1
                continue
            elif e == "u" and src.startswith("{", i + 2) and "}" in src[i + 3:]:
                end = src.index("}", i + 3)
                out.append("\\U{:08x}".format(int(src[i + 3:end], 16)))
                i = end + 1
                continue
            else:
                out.append(src[i:i + 2])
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
    m = None if "\n" in text else re.match(r"^(/)?(.+?)(?:/([gimsuyv]*))?\Z", text)
    if m:
        source = m.group(2)
        flags = "g" if m.group(3) is None else "".join(dict.fromkeys(m.group(3)))
    else:
        source, flags = text, ""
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
            out.append(s[:m.start()])
        elif e == "'":
            out.append(s[m.end():])
        elif e.isdigit():
            two = repl[i + 1:i + 3]
            if len(two) == 2 and two.isdigit() and 1 <= int(two) <= groups:
                out.append(m.group(int(two)) or "")
                i += 3
                continue
            out.append((m.group(int(e)) or "") if 1 <= int(e) <= groups else "$" + e)
        elif e == "<" and m.re.groupindex and ">" in repl[i + 2:]:
            end = repl.index(">", i + 2)
            key = repl[i + 2:end]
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
    out, pos = [], 0                      # sticky (y): each match must start where the last ended
    while pos <= len(text):
        m = regex.match(text, pos)
        if not m:
            break
        out.append(expand(repl, m))
        if m.end() == m.start():
            out.append(text[pos:pos + 1])
            pos += 1
        else:
            pos = m.end()
        if not is_global:
            break
    return "".join(out) + text[pos:]


def apply_rules(content, cfg=None):
    if not content:
        return content
    cfg = cfg or load()
    for rule in cfg["stringRules"]:
        if not rule["find"]:
            continue
        if rule["onlyIfIncludes"] and rule["onlyIfIncludes"] not in content:
            continue
        padded = js_replace(" " + content + " ", re.compile(re.escape(rule["find"])),
                            rule["replace"].replace("\\n", "\n"))
        content = re.sub(r"^\s|\s\Z", "", padded)
    for rule in cfg["regexRules"]:
        if not rule["find"]:
            continue
        if rule["onlyIfIncludes"] and rule["onlyIfIncludes"] not in content:
            continue
        try:
            regex, is_global, sticky = string_to_regex(rule["find"])
        except BAD_REGEX:
            log_line("TextReplace: Invalid regex: " + rule["find"])
            continue
        content = js_replace(content, regex, rule["replace"].replace("\\n", "\n"), is_global, sticky)
    return content.strip()


def on_request(req):
    m = SEND_MESSAGE.match(getattr(req, "oncord_path", "") or "")
    if req.method != "POST" or not m or m.group(1) == RULES_CHANNEL_ID:
        return
    body = json_body(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str):
        new = apply_rules(body["content"])
        if new != body["content"]:
            body["content"] = new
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
    line = "{}. {}{}`{}` → `{}`".format(n, "regex " if kind == "regexRules" else "",
                                        "**{}** ".format(r["name"]) if r["name"] else "", r["find"], r["replace"])
    if r["onlyIfIncludes"]:
        line += " (only if it includes `{}`)".format(r["onlyIfIncludes"])
    return line


USAGE = ("Use `textreplace add brb => be right back`, `textreplace addregex /pattern/flags => text`, "
         "`textreplace remove 1`, `textreplace name 1 <name>`, `textreplace onlyif 1 <text>` "
         "or `textreplace test <message>`.")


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
        return "`{}`".format(apply_rules(rest, cfg))
    if cmd in ("add", "addregex") and "=>" in rest:
        a, b = (_part(x) for x in rest.split("=>", 1))
        if not a:
            return "The part before `=>` can't be empty."
        kind = "regexRules" if cmd == "addregex" else "stringRules"
        if kind == "regexRules":
            try:
                string_to_regex(a)
            except BAD_REGEX as e:
                return "That regex doesn't work: {}".format(e)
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
            return "There's no rule {}.".format(n)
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
