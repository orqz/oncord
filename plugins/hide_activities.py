from oncord_api import my_id, walk

NAME = "HideActivities"
DESCRIPTION = "Hide what people are playing/listening to (custom status stays)"
ENABLED_BY_DEFAULT = False
HIDDEN_TYPES = {0, 2, 3, 5}  # playing, listening, watching, competing


def trim(d):
    acts = d.get("activities")
    if not isinstance(acts, list) or not acts:
        return False
    uid = d.get("user_id") or (d.get("user") or {}).get("id")
    if uid is not None and uid == my_id():
        return False
    kept = [a for a in acts if not (isinstance(a, dict) and a.get("type") in HIDDEN_TYPES)]
    if len(kept) == len(acts):
        return False
    d["activities"] = kept
    if "game" in d:
        d["game"] = None
    return True


def on_dispatch(event, data):
    if "PRESENCE" in event or event in ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE",
                                        "GUILD_MEMBERS_CHUNK", "GUILD_MEMBER_LIST_UPDATE",
                                        "PASSIVE_UPDATE_V2", "SESSIONS_REPLACE"):
        return walk(data, trim)
