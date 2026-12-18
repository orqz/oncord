from oncord_api import clear_keys

NAME = "NoNameplates"
DESCRIPTION = "Hide nameplates and other collectibles behind names"
ENABLED_BY_DEFAULT = False
KEYS = ("collectibles",)


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


def on_response(req, data):
    return clear_keys(data, KEYS)
