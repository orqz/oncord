import re

from oncord_api import config, message_link, my_id, notify, save_config, who

NAME = "KeywordNotify"
DESCRIPTION = "Get a message in the oncord DM when someone says your keywords"
ENABLED_BY_DEFAULT = False


def keywords():
    return [k for k in config(NAME, {"keywords": []}).get("keywords", []) if isinstance(k, str) and k]


def hits(text, words):
    return [w for w in words if re.search(r"(?<!\w){}(?!\w)".format(re.escape(w)), text, re.I)]


def on_dispatch(event, data):
    if event != "MESSAGE_CREATE" or not isinstance(data, dict):
        return False
    author = data.get("author") or {}
    if author.get("id") in (my_id(), "1000000000000000001") or author.get("bot"):
        return False
    found = hits(data.get("content") or "", keywords())
    if found:
        text = (data.get("content") or "").replace("\n", " ")
        if len(text) > 300:
            text = text[:300] + "…"
        notify("🔔 **{}** said `{}`:\n> {}\n{}".format(who(author), ", ".join(found), text, message_link(data)))
    return False


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower()
    current = keywords()
    if cmd == "list":
        return "Keywords: " + (", ".join(f"`{k}`" for k in current) if current else "none yet. Add one: `keywordnotify add phoenix`")
    if cmd in ("add", "remove") and len(words) == 2:
        k = words[1].strip()
        if cmd == "add" and k.lower() not in (c.lower() for c in current):
            current.append(k)
        if cmd == "remove":
            current = [c for c in current if c.lower() != k.lower()]
        save_config(NAME, {"keywords": current})
        return "Keywords: " + (", ".join(f"`{k}`" for k in current) or "none")
    if cmd in ("add", "remove"):
        return "Use `keywordnotify add <word>` or `keywordnotify remove <word>`."
    return None
