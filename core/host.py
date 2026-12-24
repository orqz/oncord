# SPDX-License-Identifier: GPL-3.0-or-later
"""The proxy functions the plugin API needs, as a table of hooks. wire() in core/oncord.py fills it in;
until then (plugins loading, tests) the entries do nothing."""

# Made-up ids: valid snowflakes from 2022 that shouldn't match anything real. core/local_only.py keeps them on
# this PC.
ONCORD_USER_ID = "1000000000000000001"  # the author of oncord's messages
ONCORD_AVATAR = "0" * 31 + "2"  # made up; Phoenix keeps pictures by it, so a new picture needs a new one
# pictures on oncord's page, assets/page/ (preload/ui/widgets.c)
ONCORD_PICTURES = (
    *("logo", *(f"clouds-general-{i}" for i in range(4)), "bunny-0", "bunny-1"),
    *("party", "think", "hype", "nom", "dance", "confused", "sleep", "cool", "love", "salute"),
    *(f"clouds-{page}-{i}" for page in ("plugins", "themes", "updater", "backup") for i in range(4)),
)
# The chat of older versions, which synced settings may still name.
OLD_CHAT_ID = "1000000000000000003"

api_hooks = {
    "send_event": lambda event, data: None,  # push a gateway event to Phoenix
    "notify": lambda text: None,  # a banner in Discord, else a desktop notification
    "notice": lambda title, body="": False,  # the same, with a title
    "settings": dict,  # current settings.json
    "save_config": lambda name, cfg: None,  # store a plugin's config
    "my_id": lambda: None,  # your user id (from READY)
    "resend_presence": lambda: None,  # send Discord your presence again
    "log": lambda text: None,  # write to oncord.log
    "connected": lambda: True,  # is Phoenix on the gateway, so send_event reaches it?
    "plugin_enabled": lambda name: True,  # api() refuses automatic requests if not
    "menu_changed": lambda: None,  # rewrite native-message-menu.txt
    "menu_when_changed": lambda: None,  # rewrite native-menu-when.txt soon
    "guarded": lambda name, what, fn: fn,  # fn, with the errors of the user's own plugins counted
    "open_link": lambda url: False,  # in the browser
}


def log_line(text):
    api_hooks["log"](text)


def notify(text):
    """A banner in Discord, else a desktop notification."""
    api_hooks["notify"](text)


def config(name, default=None):
    """A plugin's own settings: "config" -> name in settings.json."""
    cfg = api_hooks["settings"]().get("config", {}).get(name)
    return cfg if isinstance(cfg, dict) else dict(default or {})


def save_config(name, cfg):
    api_hooks["save_config"](name, cfg)
