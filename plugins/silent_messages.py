from oncord_api import SEND_MESSAGE, json_body, set_json_body

NAME = "SilentMessages"
DESCRIPTION = "Send every message as @silent (no notification sound for others)"
ENABLED_BY_DEFAULT = False
SUPPRESS_NOTIFICATIONS = 1 << 12


def on_request(req):
    if req.method != "POST" or not SEND_MESSAGE.match(req.oncord_path):
        return
    body = json_body(req)
    if isinstance(body, dict) and not (body.get("flags") or 0) & SUPPRESS_NOTIFICATIONS:
        body["flags"] = (body.get("flags") or 0) | SUPPRESS_NOTIFICATIONS
        set_json_body(req, body)
