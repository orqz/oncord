from oncord_api import outgoing_message, set_json_body

NAME = "NoReplyMention"
DESCRIPTION = "Replies never ping the person you reply to"
ENABLED_BY_DEFAULT = False


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and body.get("message_reference"):
        am = body.get("allowed_mentions")
        if not isinstance(am, dict):
            am = body["allowed_mentions"] = {"parse": ["users", "roles", "everyone"]}
        if am.get("replied_user") is not False:
            am["replied_user"] = False
            set_json_body(req, body)
