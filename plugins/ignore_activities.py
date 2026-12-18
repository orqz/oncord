from oncord_api import config, presence_of, resend_presence, save_config

NAME = "IgnoreActivities"
DESCRIPTION = "Hide chosen games from your status (`ignoreactivities add <name>`)"
ENABLED_BY_DEFAULT = False


def names():
    return [n for n in config(NAME, {"names": []}).get("names", []) if isinstance(n, str)]


def on_send(op, d):
    p = presence_of(op, d)
    acts = p.get("activities") if p else None
    ignored = {n.casefold() for n in names()}
    if not isinstance(acts, list) or not ignored:
        return False
    kept = [a for a in acts
            if not (isinstance(a, dict) and a.get("type") != 4
                    and str(a.get("name", "")).casefold() in ignored)]
    if len(kept) == len(acts):
        return False
    p["activities"] = kept
    return True


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower() if words else ""
    current = names()
    if cmd == "list":
        if not current:
            return "Nothing ignored yet. Add a game: `ignoreactivities add Minecraft`"
        return "\n".join("{}. {}".format(i + 1, n) for i, n in enumerate(current))
    if cmd == "add" and len(words) == 2:
        name = words[1].strip()
        if name.casefold() in {n.casefold() for n in current}:
            return "`{}` is already ignored.".format(name)
        save_config(NAME, {"names": current + [name]})
        resend_presence()
        return "Ignoring `{}`.".format(name)
    if cmd == "remove" and len(words) == 2 and words[1].strip().isdigit():
        i = int(words[1]) - 1
        if not 0 <= i < len(current):
            return "There's no entry {}.".format(i + 1)
        gone = current.pop(i)
        save_config(NAME, {"names": current})
        resend_presence()
        return "No longer ignoring `{}`.".format(gone)
    if cmd in ("add", "remove"):
        return "Use `ignoreactivities add Minecraft` or `ignoreactivities remove 1`."
    return None
