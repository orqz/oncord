import re

from oncord_api import block, define_settings, id_list

NAME = "SilentTyping"
DESCRIPTION = "Hide that you are typing"

SETTINGS = define_settings(NAME, {
    "showIcon": {"type": "bool", "label": "Show icon", "description": "Show an icon for toggling the plugin",
                 "default": False},
    "contextMenu": {"type": "bool", "label": "Context menu",
                    "description": "Add option to toggle the functionality in the chat input context menu",
                    "default": True},
    "isEnabled": {"type": "bool", "label": "Enabled", "description": "Toggle functionality", "default": True},
    "showTypingIn": {"type": "string", "label": "Show typing in",
                     "description": "Comma-separated list of channel IDs to always show typing in", "default": ""},
})

TYPING = re.compile(r"^/channels/(\d+)/typing$")
TRUE = ("true", "on", "yes", "enable", "1")
FALSE = ("false", "off", "no", "disable", "0")


def on_command(args):
    words = args.strip().lower().split()
    if words and words[0] in ("silenttype", "/silenttype"):
        words = words[1:]
    if len(words) > 1 or (words and words[0] not in TRUE + FALSE + ("toggle",)):
        return "Use `silenttyping silenttype [true|false]` (no value: toggle)."
    value = (not SETTINGS.store.isEnabled) if not words or words[0] == "toggle" else words[0] in TRUE
    SETTINGS.set("isEnabled", value)
    return "Silent typing enabled!" if value else "Silent typing disabled!"


def on_request(req):
    if req.method != "POST":
        return
    m = TYPING.match(req.oncord_path)
    if m and SETTINGS.store.isEnabled and m.group(1) not in id_list(SETTINGS.store.showTypingIn):
        return block(204)
