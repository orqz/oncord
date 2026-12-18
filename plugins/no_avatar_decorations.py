from oncord_api import clear_keys

NAME = "NoAvatarDecorations"
DESCRIPTION = "Hide avatar decorations (the frames around avatars)"
ENABLED_BY_DEFAULT = False
KEYS = ("avatar_decoration_data",)


def on_dispatch(event, data):
    return clear_keys(data, KEYS)


def on_response(req, data):
    return clear_keys(data, KEYS)
