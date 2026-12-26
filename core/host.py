# SPDX-License-Identifier: GPL-3.0-or-later
"""The proxy functions the plugin API needs. wire() in core/oncord.py fills them in; until then they do nothing."""

# valid snowflakes from 2022 that shouldn't match anything real; core/local_only.py keeps them on this PC
ONCORD_USER_ID = "1000000000000000001"
ONCORD_AVATAR = "0" * 31 + "2"  # Phoenix keeps pictures by it, so a new picture needs a new one
# assets/page/ (preload/ui/widgets.c)
ONCORD_PICTURES = (
    *("logo", *(f"clouds-general-{i}" for i in range(4)), "bunny-0", "bunny-1"),
    *("party", "think", "hype", "nom", "dance", "confused", "sleep", "cool", "love", "salute"),
    *(f"clouds-{page}-{i}" for page in ("plugins", "themes", "updater", "backup") for i in range(4)),
)
# the chat of older versions, which synced settings may still name
OLD_CHAT_ID = "1000000000000000003"

# core/slash_commands.py
ONCORD_COMMAND_IDS = tuple(str(int(ONCORD_USER_ID) + 1000 + i) for i in range(100))

api_hooks = {
    "send_event": lambda event, data: None,
    "notify": lambda text: None,
    "notice": lambda title, body="": False,  # "notify" with a title
    "settings": dict,
    "save_config": lambda name, cfg: None,
    "my_id": lambda: None,
    "resend_presence": lambda: None,
    "log": lambda text: None,
    "connected": lambda: True,  # can send_event reach Phoenix?
    "plugin_enabled": lambda name: True,  # api() refuses automatic requests if not
    "menu_changed": lambda: None,
    "menu_when_changed": lambda: None,  # rewrites native-menu-when.txt soon
    "guarded": lambda name, what, fn: fn,  # counts the errors of the user's own plugins
    "open_link": lambda url: False,
}


def log_line(text):
    api_hooks["log"](text)


def notify(text):
    api_hooks["notify"](text)


def config(name, default=None):
    cfg = api_hooks["settings"]().get("config", {}).get(name)
    return cfg if isinstance(cfg, dict) else dict(default or {})


def save_config(name, cfg):
    api_hooks["save_config"](name, cfg)
