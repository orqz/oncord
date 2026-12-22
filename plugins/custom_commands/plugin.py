# SPDX-License-Identifier: GPL-3.0-or-later

import re

from oncord_api import (
    SEND_MESSAGE,
    block,
    config,
    define_settings,
    json_body,
    local_message,
    save_config,
    send_event,
    set_json_body,
    typed_command,
)

NAME = "CustomCommands"
DESCRIPTION = "Sends a saved message when you type a dot and its name"
SETUP = "write your messages in its settings"
CATEGORY = "Chat"
ENABLED_BY_DEFAULT = False
RESTART_NEEDED = False

BLANK = re.compile(r"\{\{([^{}=]+)(?:=(.*?))?\}\}")  # {{name}} or {{name=default}}
NAME_RE = re.compile(r"^[\w-]{1,32}$")


SETTINGS = define_settings(
    NAME,
    {
        "messages": {
            "type": "string",
            "label": "Messages",
            "description": "Written as name = message, separated by semicolons, such as hi = Hello all",
            "default": "",
        },
    },
)


def written_tags():
    out = {}
    for part in SETTINGS.store.messages.split(";"):
        name, _, message = (p.strip() for p in part.partition("="))
        if message and NAME_RE.match(name):
            out[name] = {"name": name, "message": message}
    return out


def tags():
    t = config(NAME).get("tagsList")
    return dict(t) if isinstance(t, dict) else {}


def save_tags(t):
    cfg = config(NAME)
    cfg["tagsList"] = t
    save_config(NAME, cfg)


def blank_parts(m):
    """(name, default or None) of a BLANK match."""
    return m[1].strip().lower(), None if m[2] is None else m[2].strip()


def blanks(message):
    """{name: default or None}. A name used more than once has the first default given for it."""
    found = {}
    for name, default in map(blank_parts, BLANK.finditer(message)):
        if name and found.get(name) is None:
            found[name] = default
    return found


def fill(message, values):
    defaults = blanks(message)

    def text_for(m):
        name, default = blank_parts(m)
        for text in (values.get(name), default, defaults.get(name)):
            if text is not None:
                return text
        return m[0]

    return BLANK.sub(text_for, message).replace("\\n", "\n")


def parse_values(tag, rest):
    """The arguments typed after .tag: {name: value}."""
    rest = rest.strip()
    if not rest:
        return {}
    if "=" not in rest:
        defaults = blanks(tag["message"])
        names = [n for n, default in defaults.items() if default is None] or list(defaults)
        return {names[0]: rest} if len(names) == 1 else {}
    out = {}
    for part in rest.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def find_tag(name):
    t = {**tags(), **written_tags()}
    if name in t:
        return t[name]
    low = name.lower()
    return next((v for k, v in t.items() if k.lower() == low), None)


def on_request(req):
    m = SEND_MESSAGE.match(getattr(req, "oncord_path", "") or "")
    if req.method != "POST" or not m:
        return None
    body = json_body(req)
    if not isinstance(body, dict) or not isinstance(body.get("content"), str):
        return None
    cm = typed_command(body["content"], find_tag)
    if not cm:
        return None
    tag = find_tag(cm[0])
    values = parse_values(tag, cm[1])
    ephemeral = str(values.pop("ephemeral", "")).lower() in ("true", "yes", "1", "on")
    text = fill(tag["message"], values)
    if ephemeral:
        msg = local_message(m.group(1), text, body.get("nonce"))
        send_event("MESSAGE_CREATE", msg)
        return block(200, msg)
    body["content"] = text
    set_json_body(req, body)
    return None


def preview(message, width=60):
    line = message.replace("\\n", " ")
    return line if len(line) <= width else line[: width - 1].rstrip() + "…"


def on_command(args):
    a = args.strip()
    word, _, rest = a.partition(" ")
    word = word.lower()
    if word in ("", "list"):
        lines = [f"`.{t['name']}` sends: {preview(t['message'])}" for t in tags().values()]
        return "\n".join(lines) or "No tags saved so far. Make the first with `tags create <name> <message>`."
    if word == "create":
        name, _, message = rest.strip().partition(" ")
        if not name or not message.strip():
            return (
                "Use: tags create <name> <message>. In the message, {{who}} is filled in from "
                '`.<name> who=...`, {{who=you}} falls back to "you" when left out, and \\n is a line break.'
            )
        if not NAME_RE.match(name):
            return "A tag name is up to 32 letters, digits, - or _."
        if "ephemeral" in blanks(message):
            return "**ephemeral** can't be an argument name, oncord uses that word itself."
        t = tags()
        t[name] = {"name": name, "message": message.strip()}
        save_tags(t)
        return f"Saved. `.{name}` now sends that message."
    if word == "delete":
        name = rest.strip()
        t = tags()
        key = name if name in t else next((k for k in t if k.lower() == name.lower()), None)
        if not key:
            return f"There's no tag called **{name}**."
        del t[key]
        save_tags(t)
        return f"Tag **{key}** is gone."
    return "Use: tags create <name> <message> · tags list · tags delete <name>"
