# SPDX-License-Identifier: GPL-3.0-or-later

ONCORD_USER_ID = "1000000000000000001"  # the author of oncord's messages
ONCORD_AVATAR = "0" * 31 + "2"
ONCORD_PICTURES = ("logo", "clouds-0", "clouds-1", "clouds-2", "clouds-3", "bunny-0", "bunny-1")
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
    "open_link": lambda url: False,  # in the browser
}


def log_line(text):
    api_hooks["log"](text)


def notify(text):
    api_hooks["notify"](text)


def config(name, default=None):
    """A plugin's own settings: "config" -> name in settings.json."""
    cfg = api_hooks["settings"]().get("config", {}).get(name)
    return cfg if isinstance(cfg, dict) else dict(default or {})


def save_config(name, cfg):
    api_hooks["save_config"](name, cfg)
