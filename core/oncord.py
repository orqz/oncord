# SPDX-License-Identifier: GPL-3.0-or-later
"""The mitmproxy addon between Discord Phoenix and Discord. mitmdump loads this file (core/proxy_args.py).

HTTP requests go through http_traffic.py to plugin.on_request(req), gateway events through gateway.py to
plugin.on_dispatch(event, data). docs/how-it-works.md lists what each module does.
"""

import sys
from pathlib import Path

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent


# The updater swaps files while the proxy runs, and mitmproxy then loads this file again. The other modules
# are imported anew here, and what they learned from Phoenix is carried over: Discord won't send it again.
LEARNED = {
    "oncord_api": ("API_HEADERS", "API_BASE"),
    "account": ("me",),
    "local_only": ("_messages", "_files"),
    "oncord_guilds": ("guilds", "channels", "my_roles", "voice", "me", "gone"),
}


def _forget_older_modules():
    """Remove oncord's modules from sys.modules and return them: {name: module}."""
    ours = {path.stem for path in CORE.glob("*.py")}
    old = {name: m for name, m in list(sys.modules.items()) if name in ours or name.startswith("oncord_")}
    # makes their threads exit on their next round
    for name, step in (
        ("oncord_native", "apply_requests"),
        ("updater", "check_once"),
        ("themes", "check"),
        ("own_plugins", "check"),
    ):
        if name in old:
            setattr(old[name], step, sys.exit)
    for name in old:
        del sys.modules[name]
    return old


def _take_over(old):
    if "account" not in old and "oncord_dm" in old:  # held `me` before v0.2
        old["account"] = old["oncord_dm"]
    for name, things in LEARNED.items():
        for thing in things if name in old else ():
            # an older version may not have it yet
            getattr(sys.modules[name], thing).update(getattr(old[name], thing, ()))


_older = _forget_older_modules() if __name__.startswith("__mitmproxy_script__") else {}
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

import account  # noqa: E402
import connections_page  # noqa: E402
import facade  # noqa: E402
import gateway  # noqa: E402
import gateway_codec  # noqa: E402
import http_traffic  # noqa: E402
import injector  # noqa: E402
import logs  # noqa: E402
import message_notes  # noqa: E402
import notices  # noqa: E402
import oncord_api  # noqa: E402
import oncord_guilds  # noqa: E402,F401
import oncord_native  # noqa: E402
import own_guard  # noqa: E402
import own_plugins  # noqa: E402
import paths  # noqa: E402
import phoenix_fit  # noqa: E402
import plugin_commands  # noqa: E402
import plugin_info  # noqa: E402
import plugin_loader  # noqa: E402
import plugin_switch  # noqa: E402
import presence  # noqa: E402
import settings_page  # noqa: E402
import settings_store  # noqa: E402
import themes  # noqa: E402
import updater  # noqa: E402

# mitmproxy finds its hooks by name
from gateway import websocket_end, websocket_message  # noqa: E402,F401
from http_traffic import request, response, responseheaders  # noqa: E402,F401

facade.join(
    __name__,
    settings_store,
    plugin_loader,
    gateway,
    http_traffic,
    injector,
    presence,
    gateway_codec,
    plugin_commands,
    plugin_switch,
    settings_page,
    notices,
    logs,
)
_call = plugin_loader.call


def wire():
    """Give each module the functions of others that it can't import itself."""
    log = logs.log
    settings = settings_store.settings

    def ours():
        return [p for p in plugin_loader.PLUGINS if not own_guard.is_own(p)]

    def plugin_rows():
        return [(p.NAME, getattr(p, "DESCRIPTION", ""), plugin_loader.is_enabled(p, settings())) for p in ours()]

    def plugin_shown():
        return [
            (
                p.NAME,
                plugin_info.label(p),
                plugin_info.category(p),
                plugin_switch.restart_needed(p.NAME),
                getattr(p, "PARTLY_NATIVE", False),
            )
            for p in ours()
        ] + own_plugins.shown()

    def page_rows():
        rows = [(p.NAME, plugin_info.page_description(p), plugin_loader.is_enabled(p, settings())) for p in ours()]
        return rows + own_plugins.rows()

    def set_setting(name, key, value):
        if not settings_page.set_page_value(name, key, value):
            plugin_commands.set_plugin_setting(name, key, value)

    plugin_loader.hooks.update(stopped=plugin_switch.plugin_stopped)
    # Settings -> Connections, without the native page
    connections_page.hooks.update(
        plugins=lambda: plugin_rows() + own_plugins.switchable(),
        label=own_plugins.label,
        off=phoenix_fit.is_off,
        native_page=oncord_native.active,
        set_plugin=plugin_switch.set_plugin,
        flipped=plugin_switch.page_flipped,
        send_event=injector.send_event,
    )
    oncord_native.hooks.update(
        plugins=page_rows,
        plugin_info=plugin_shown,
        set_plugin=plugin_switch.set_plugin_from_page,
        options=settings_page.options,
        set_option=settings_page.set_option,
        about=updater.about_lines,
        plugin_settings=lambda: plugin_commands.plugin_setting_rows() + settings_page.page_rows(),
        set_plugin_setting=set_setting,
        plugin_action=plugin_commands.plugin_command,
        action=settings_page.page_action,
        menu_entries=oncord_api.menu_entries,
        menu_when_lines=oncord_api.menu_when_lines,
        menu_click=plugin_commands.menu_click,
    )
    oncord_api.hooks.update(
        send_event=gateway.send_plugin_event,
        connected=lambda: bool(injector.GATEWAYS),
        notify=notices.notify,
        notice=lambda title, body="": notices.show_notice(title, body),
        settings=settings,
        save_config=settings_store.save_config,
        my_id=account.my_id,
        resend_presence=presence.resend_presence,
        log=lambda text: log.info("%s", text),
        guarded=plugin_loader.guarded,
        plugin_enabled=lambda name: name == themes.LAYER or plugin_loader.is_on(name),
        open_link=settings_page.open_link,
    )
    updater.hooks.update(
        enabled=lambda: bool(settings().get("auto_update", True)),
        test_versions=lambda: bool(settings().get("test_versions")),
        notify=notices.notify,
        restart=settings_page.restart_discord,
        changed=oncord_native.write_state,
        log=log,
    )


def start():
    """Start the background threads: the native page's files, themes and the updater."""
    paths.keep_private()
    oncord_api.hooks.update(menu_changed=oncord_native.write_menu, menu_when_changed=oncord_native.write_when)
    message_notes.start()
    own_plugins.start()
    oncord_native.start(settings_store.settings_mtime)
    themes.start()
    updater.start()
    logs.log.info("oncord v%s (%s install)", updater.current_version(), updater.install_kind())


_take_over(_older)
wire()
if paths.background_work():
    start()
