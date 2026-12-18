from oncord_api import clear_keys

NAME = "NoDisplayNameStyles"
DESCRIPTION = "Show every name in plain text (no fonts, colours or effects)"
ENABLED_BY_DEFAULT = False
KEYS = ("display_name_styles",)


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


def on_response(req, data):
    return clear_keys(data, KEYS)
