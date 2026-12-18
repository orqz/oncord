import re

from oncord_api import config, outgoing_message, save_config, set_json_body

NAME = "TextReplace"
DESCRIPTION = "Your own replace rules for messages you send (`textreplace add a => b`)"
ENABLED_BY_DEFAULT = False


def rules():
    return [r for r in config(NAME, {"rules": []}).get("rules", []) if isinstance(r, list) and len(r) == 2]


def apply(text, rule_list=None):
    for find, repl in rule_list if rule_list is not None else rules():
        if find:
            text = re.sub(r"(?<!\w){}(?!\w)".format(re.escape(find)), lambda m: repl, text, flags=re.I)
    return text


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str):
        new = apply(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower()
    current = rules()
    if cmd == "list":
        if not current:
            return "No TextReplace rules yet. Add one: `textreplace add brb => be right back`"
        return "\n".join("{}. `{}` → `{}`".format(i + 1, a, b) for i, (a, b) in enumerate(current))
    if cmd == "add" and len(words) == 2 and "=>" in words[1]:
        a, b = (x.strip() for x in words[1].split("=>", 1))
        if not a:
            return "The part before `=>` can't be empty."
        save_config(NAME, {"rules": current + [[a, b]]})
        return "Added: `{}` → `{}`".format(a, b)
    if cmd == "remove" and len(words) == 2 and words[1].strip().isdigit():
        i = int(words[1]) - 1
        if not 0 <= i < len(current):
            return "There's no rule {}.".format(i + 1)
        gone = current.pop(i)
        save_config(NAME, {"rules": current})
        return "Removed `{}` → `{}`".format(*gone)
    if cmd in ("add", "remove"):
        return "Use `textreplace add brb => be right back` or `textreplace remove 1`."
    return None
