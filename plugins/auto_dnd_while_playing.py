from oncord_api import PLAYING, presence_of

NAME = "AutoDndWhilePlaying"
DESCRIPTION = "Go Do Not Disturb automatically while you play a game"
ENABLED_BY_DEFAULT = False


def on_send(op, d):
    p = presence_of(op, d)
    if not p or p.get("status") != "online":
        return False
    acts = p.get("activities") or []
    if not any(isinstance(a, dict) and a.get("type") == PLAYING for a in acts):
        return False
    p["status"] = "dnd"
    return True
