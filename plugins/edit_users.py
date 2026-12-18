import re

from oncord_api import config, save_config, walk

NAME = "EditUsers"
DESCRIPTION = "Rename people locally, only you see it (`editusers set <@id> <name>`)"
ENABLED_BY_DEFAULT = False
ID = re.compile(r"^<@!?(\d+)>$|^(\d+)$")


def names():
    n = config(NAME, {"names": {}}).get("names", {})
    return n if isinstance(n, dict) else {}


def rename(d, table):
    hit = False
    if "username" in d and d.get("id") in table:
        if d.get("global_name") != table[d["id"]]:
            d["global_name"] = table[d["id"]]
            hit = True
    user = d.get("user")
    if isinstance(user, dict) and user.get("id") in table and "roles" in d:   # a server member
        if d.get("nick") != table[user["id"]]:
            d["nick"] = table[user["id"]]
            hit = True
    return hit


def apply(data):
    table = names()
    return bool(table) and walk(data, lambda d: rename(d, table))


def on_dispatch(event, data):
    return apply(data)


def on_response(req, data):
    return apply(data)


def user_id(word):
    m = ID.match(word.strip())
    return (m.group(1) or m.group(2)) if m else None


def on_command(args):
    words = args.split(maxsplit=2)
    cmd = words[0].lower() if words else ""
    table = names()
    if cmd == "list":
        if not table:
            return "Nobody renamed yet: `editusers set <@id> <name>`"
        return "\n".join("<@{}> → {}".format(i, n) for i, n in table.items())
    if cmd == "set" and len(words) == 3 and user_id(words[1]):
        table[user_id(words[1])] = words[2].strip()
        save_config(NAME, {"names": table})
        return "<@{}> is now **{}** (for you).".format(user_id(words[1]), words[2].strip())
    if cmd == "remove" and len(words) >= 2 and user_id(words[1]):
        if table.pop(user_id(words[1]), None) is None:
            return "That person isn't renamed."
        save_config(NAME, {"names": table})
        return "Removed. Their real name comes back as Discord sends them again."
    if cmd in ("set", "remove"):
        return "Use `editusers set <@id> <name>` or `editusers remove <@id>`."
    return None
