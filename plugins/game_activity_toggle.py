from oncord_api import PLAYING, presence_of

NAME = "GameActivityToggle"
DESCRIPTION = "Hide the game you're playing from everyone"
ENABLED_BY_DEFAULT = False


def on_send(op, d):
    p = presence_of(op, d)
    acts = p.get("activities") if p else None
    if not isinstance(acts, list):
        return False
    kept = [a for a in acts if not (isinstance(a, dict) and a.get("type") == PLAYING)]
    if len(kept) == len(acts):
        return False
    p["activities"] = kept
    return True
