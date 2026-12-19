from oncord_api import PLAYING, define_settings, presence_of, resend_presence

NAME = "AutoDndWhilePlaying"
DESCRIPTION = "Automatically updates your online status (online, idle, dnd) when launching games"
ENABLED_BY_DEFAULT = False


def _changed(_value):
    resend_presence()


SETTINGS = define_settings(NAME, {
    "statusToSet": {"type": "select", "label": "Status to set",
                    "description": "Status to set while playing a game", "default": "dnd",
                    "options": [("online", "Online"), ("idle", "Idle"), ("dnd", "Do Not Disturb"),
                                ("invisible", "Invisible")],
                    "on_change": _changed},
})


def on_send(op, d):
    p = presence_of(op, d)
    if not p:
        return False
    acts = p.get("activities") or []
    if not any(isinstance(a, dict) and a.get("type") == PLAYING for a in acts):
        return False
    target = SETTINGS.store.statusToSet
    if p.get("status") in (target, "invisible"):
        return False
    p["status"] = target
    return True
