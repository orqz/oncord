import time

from oncord_api import (COMPETING, LISTENING, PLAYING, STREAMING, WATCHING, config,
                        presence_of, resend_presence, save_config)

NAME = "CustomRPC"
DESCRIPTION = "Show a custom activity on your profile (`customrpc set name <game>`)"
ENABLED_BY_DEFAULT = False

TYPES = {"playing": PLAYING, "streaming": STREAMING, "listening": LISTENING,
         "watching": WATCHING, "competing": COMPETING}
FIELDS = ("name", "type", "details", "state", "url")


def activity(cfg=None):
    cfg = cfg if cfg is not None else config(NAME)
    if not str(cfg.get("name", "")).strip():
        return None
    a = {"name": cfg["name"], "type": TYPES.get(cfg.get("type", "playing"), PLAYING)}
    for k in ("details", "state"):
        if cfg.get(k):
            a[k] = cfg[k]
    if a["type"] == STREAMING and cfg.get("url"):
        a["url"] = cfg["url"]
    if cfg.get("timer") and cfg.get("since"):
        a["timestamps"] = {"start": int(cfg["since"])}
    return a


def on_send(op, d):
    p = presence_of(op, d)
    a = activity()
    if p is None or a is None:
        return False
    acts = p.get("activities")
    if not isinstance(acts, list):
        acts = p["activities"] = []
    acts[:] = [x for x in acts if not (isinstance(x, dict) and x.get("name") == a["name"]
                                       and x.get("type") == a["type"])]
    acts.insert(0, a)
    return True


def describe(cfg):
    a = activity(cfg)
    if a is None:
        return "No custom activity yet. Start with `customrpc set name <game>`."
    kind = next(k for k, v in TYPES.items() if v == a["type"])
    lines = ["{} **{}**".format(kind.capitalize(), a["name"])]
    lines += [a[k] for k in ("details", "state") if k in a]
    if "url" in a:
        lines.append(a["url"])
    if "timestamps" in a:
        lines.append("with a timer")
    return "\n".join(lines)


def on_command(args):
    words = args.split(maxsplit=2)
    cmd = words[0].lower() if words else ""
    cfg = config(NAME)
    if cmd == "show":
        return describe(cfg)
    if cmd == "clear":
        save_config(NAME, {})
        resend_presence()
        return "Custom activity removed."
    if cmd == "set" and len(words) == 3 and words[1].lower() in FIELDS:
        field, value = words[1].lower(), words[2].strip()
        if field == "type" and value.lower() not in TYPES:
            return "Type is one of: " + ", ".join(TYPES)
        cfg[field] = value.lower() if field == "type" else value
        cfg.setdefault("since", int(time.time() * 1000))
        save_config(NAME, cfg)
        resend_presence()
        return describe(cfg)
    if cmd == "unset" and len(words) >= 2 and words[1].lower() in FIELDS:
        cfg.pop(words[1].lower(), None)
        save_config(NAME, cfg)
        resend_presence()
        return describe(cfg)
    if cmd == "timer" and len(words) >= 2 and words[1].lower() in ("on", "off"):
        cfg["timer"] = words[1].lower() == "on"
        cfg["since"] = int(time.time() * 1000)
        save_config(NAME, cfg)
        resend_presence()
        return describe(cfg)
    if cmd in ("set", "unset", "timer"):
        return "Use `customrpc set <name|type|details|state|url> <text>`, `customrpc timer on`."
    return None
