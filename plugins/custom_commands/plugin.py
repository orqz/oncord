# SPDX-License-Identifier: GPL-3.0-or-later
"""Sends a saved message for /name or `.name`. Saved as tagsList, {name: {name, message}}. Older versions had one
text, `messages` ("name = message; ..."), which still works and wins until the first change on the page."""

import re

from oncord_api import (
    SEND_MESSAGE,
    Send,
    SlashCommand,
    block,
    config,
    define_settings,
    json_body,
    local_message,
    notify,
    save_config,
    send_event,
    set_json_body,
    slash_option,
    typed_command,
)

NAME = "CustomCommands"
DESCRIPTION = "Adds your own / commands, which send a saved message"
SETUP = "add your messages in its settings"
CATEGORY = "Chat"
RESTART_NEEDED = False

BLANK = re.compile(r"\{\{([^{}=]+)(?:=(.*?))?\}\}")  # {{name}} or {{name=default}}
NAME_RE = re.compile(r"^[\w-]{1,32}$")


def all_tags():
    return {**tags(), **written_tags()}


def save(table):
    cfg = config(NAME)
    cfg.pop("messages", None)  # all of them are in the table
    cfg["tagsList"] = table
    save_config(NAME, cfg)


def add(text):
    name, _, message = (p.strip() for p in text.partition("="))
    name = name.lstrip("./")
    if not NAME_RE.match(name) or not message:
        notify("Write a new command as name = message, such as hi = Hello all. The name is one word.")
        raise ValueError("name = message")
    save({**all_tags(), name: {"name": name, "message": message}})


def change(name, message):
    """Without a message the command goes."""
    table = all_tags()
    if message.strip():
        table[name] = {"name": name, "message": message.strip()}
    else:
        table.pop(name, None)
    save(table)


def saved():
    return {
        f"command:{name}": {
            "type": "string",
            "label": f"/{name}",
            "description": "",
            "options": [("", "Delete")],
            "get": lambda tag=tag: str(tag.get("message") or "").replace("\n", "\\n"),
            "set": lambda message, name=name: change(name, message),
        }
        for name, tag in sorted(all_tags().items(), key=lambda item: item[0].lower())
        if isinstance(tag, dict)
    }


SETTINGS = define_settings(
    NAME,
    {
        "add": {
            "type": "add",
            "label": "New command",
            "description": "Its name, an equals sign and the message, such as hi = Hello all",
            "set": add,
        },
        "blanks": {
            "type": "info",
            "label": "Blanks",
            "description": "With the message Hello {{who}}, Discord asks you who when you use the command",
        },
    },
    more=saved,
)


def written_tags():
    """{name: tag}. Parts that aren't "name = message" are skipped."""
    out = {}
    for part in str(config(NAME).get("messages") or "").split(";"):
        name, _, message = (p.strip() for p in part.partition("="))
        if message and NAME_RE.match(name):
            out[name] = {"name": name, "message": message}
    return out


def tags():
    t = config(NAME).get("tagsList")
    return dict(t) if isinstance(t, dict) else {}


def blank_parts(m):
    """(name, default or None) of a BLANK match."""
    return m[1].strip().lower(), None if m[2] is None else m[2].strip()


def blanks(message):
    """{name: default or None}. A name used more than once has the first default."""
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
    t = all_tags()
    if name in t:
        return t[name]
    low = name.lower()
    return next((v for k, v in t.items() if k.lower() == low), None)


def run(tag):
    def send(_channel_id, values):
        only_me = values.pop("ephemeral", False)
        text = fill(tag["message"], {name: str(value) for name, value in values.items()})
        return text if only_me else Send(text)

    return send


def slash_commands():
    out = []
    for name, tag in all_tags().items():
        if not isinstance(tag, dict) or not tag.get("message"):
            continue
        options = [
            slash_option(blank, f"Without it: {default}" if default else blank, required=default is None)
            for blank, default in blanks(tag["message"]).items()
            if blank != "ephemeral"
        ]
        options.append(slash_option("ephemeral", "Only you see it", "switch"))
        out.append(SlashCommand(name.lower(), tag["message"].replace("\\n", " "), run(tag), options))
    return out


def on_request(req):
    m = SEND_MESSAGE.match(req.oncord_path)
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
