import re

from oncord_api import outgoing_message, set_json_body

NAME = "Unindent"
DESCRIPTION = "Trims leading indentation from codeblocks"
ENABLED_BY_DEFAULT = False

SEND_BLOCK = re.compile(r"```[^\r  ]*?```")
SHOWN_BLOCK = re.compile(r"```(?:([a-z0-9_+\-.#]+?)\n)?(\n*)([^\n][\s\S]*?)(\n*)```", re.I)
MESSAGES = re.compile(r"^/channels/\d+/messages(?:/\d+)?$")


def unindent(text):
    text = text.replace("\t", "    ")
    indents = [len(m) for m in re.findall(r"^ *(?=\S)", text, re.M)]
    least = min(indents) if indents else 0
    if not least:
        return text
    return re.sub(r"^ {%d}" % least, "", text, flags=re.M)


def fix(content):
    def one(m):
        lines = m.group(0).split("\n")
        if len(lines) < 2:
            return m.group(0)
        suffix = lines.pop() if lines[-1] == "```" else ""
        return "{}\n{}\n{}".format(lines[0], unindent("\n".join(lines[1:])), suffix)
    return SEND_BLOCK.sub(one, content)


def fix_shown(content):
    return SHOWN_BLOCK.sub(lambda m: "```{}{}{}{}```".format(
        m.group(1) + "\n" if m.group(1) is not None else "", m.group(2), unindent(m.group(3)), m.group(4)), content)


def fix_message(msg):
    changed = False
    if isinstance(msg, dict):
        if isinstance(msg.get("content"), str) and "```" in msg["content"]:
            new = fix_shown(msg["content"])
            if new != msg["content"]:
                msg["content"] = new
                changed = True
        changed |= fix_message(msg.get("referenced_message"))
        for snap in msg.get("message_snapshots") or []:
            if isinstance(snap, dict):
                changed |= fix_message(snap.get("message"))
    return changed


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str) and "```" in body["content"]:
        new = fix(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)


def on_response(req, data):
    if req.method != "GET" or not MESSAGES.match(getattr(req, "oncord_path", "") or ""):
        return False
    if isinstance(data, list):
        return any([fix_message(m) for m in data])
    return fix_message(data)


def on_dispatch(event, data):
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE"):
        return fix_message(data)
    return False
