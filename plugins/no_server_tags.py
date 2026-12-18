from oncord_api import clear_keys

NAME = "NoServerTags"
DESCRIPTION = "Hide server tags (the little guild badge next to names)"
ENABLED_BY_DEFAULT = False
KEYS = ("primary_guild", "clan")


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


def on_response(req, data):
    return clear_keys(data, KEYS)
