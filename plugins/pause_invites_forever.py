from oncord_api import api

NAME = "PauseInvitesForever"
DESCRIPTION = "Brings back the option to pause invites indefinitely that stupit Discord removed."
ENABLED_BY_DEFAULT = False

FEATURE = "INVITES_DISABLED"
names = {}   # guild id -> name


def guild_name(g):
    return (g.get("properties") or {}).get("name") or g.get("name")


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        for g in data.get("guilds") or []:
            if isinstance(g, dict) and g.get("id"):
                names[g["id"]] = guild_name(g) or g["id"]
    elif event in ("GUILD_CREATE", "GUILD_UPDATE") and isinstance(data, dict) and data.get("id"):
        names[data["id"]] = guild_name(data) or names.get(data["id"]) or data["id"]
    elif event == "GUILD_DELETE" and isinstance(data, dict):
        names.pop(data.get("id"), None)
    return False


def find(text):
    text = text.strip()
    if text.isdigit():
        return [text]
    low = text.lower()
    exact = [g for g, n in names.items() if (n or "").lower() == low]
    return exact or [g for g, n in names.items() if low and low in (n or "").lower()]


def on_command(args):
    words = args.split()
    if not words:
        return None
    action = "pause"
    if words[-1].lower() in ("resume", "status", "pause"):
        action = words.pop().lower()
    found = find(" ".join(words))
    if len(found) != 1:
        return "No server called that." if not found else "Which one? " + ", ".join(names[g] for g in found[:10])
    gid = found[0]
    status, guild = api("GET", "/guilds/{}".format(gid))
    if status != 200 or not isinstance(guild, dict):
        return "Couldn't read the server ({}).".format(status)
    name = guild.get("name") or names.get(gid, gid)
    features = [f for f in guild.get("features") or [] if isinstance(f, str)]
    paused = FEATURE in features
    if action == "status":
        return "Invites to {} are {}.".format(name, "paused" if paused else "open")
    if (action == "pause") == paused:
        return "Invites to {} are already {}.".format(name, "paused" if paused else "open")
    features = features + [FEATURE] if action == "pause" else [f for f in features if f != FEATURE]
    status, _ = api("PATCH", "/guilds/{}".format(gid), {"features": features})
    if status == 403:
        return "You need Manage Server in {} for that.".format(name)
    if not 200 <= status < 300:
        return "Discord said no ({}).".format(status)
    return "Invites to {} are {}.".format(name, "paused until you turn them back on" if action == "pause" else "open again")
