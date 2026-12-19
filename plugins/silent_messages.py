from oncord_api import SEND_MESSAGE, define_settings, json_body, set_json_body

NAME = "SilentMessages"
DESCRIPTION = "Adds a button to the chat bar to toggle sending a silent message."
ENABLED_BY_DEFAULT = False
SUPPRESS_NOTIFICATIONS = 1 << 12

SETTINGS = define_settings(NAME, {
    "persistState": {"type": "bool", "label": "Persist state",
                     "description": "Whether to persist the state of the silent message toggle when changing channels",
                     "default": False},
    "autoDisable": {"type": "bool", "label": "Auto disable",
                    "description": "Automatically disable the silent message toggle again after sending one",
                    "default": True},
})

state = {"on": False, "channel": None}


def set_toggle(on):
    state["on"] = on
    state["channel"] = None


def status():
    if state["on"]:
        return "🔕 Silent message is **on**: your next message is sent as @silent."
    return "🔔 Silent message is **off**."


def on_command(args):
    word = args.strip().lower()
    if word in ("on", "enable", "true", "yes"):
        set_toggle(True)
    elif word in ("off", "disable", "false", "no"):
        set_toggle(False)
    elif word == "toggle":
        set_toggle(not state["on"])
    elif word not in ("status", "state"):
        return "Use `silentmessages on`, `silentmessages off`, `silentmessages toggle` or `silentmessages status`."
    return status()


def on_request(req):
    m = SEND_MESSAGE.match(req.oncord_path)
    if req.method != "POST" or not m or not state["on"]:
        return
    channel = m.group(1)
    if not SETTINGS.store.persistState:
        if state["channel"] is None:
            state["channel"] = channel
        elif state["channel"] != channel:
            set_toggle(False)
            return
    if SETTINGS.store.autoDisable:
        set_toggle(False)
    body = json_body(req)
    if isinstance(body, dict) and not (body.get("flags") or 0) & SUPPRESS_NOTIFICATIONS:
        body["flags"] = (body.get("flags") or 0) | SUPPRESS_NOTIFICATIONS
        set_json_body(req, body)
