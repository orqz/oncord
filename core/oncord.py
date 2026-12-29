# SPDX-License-Identifier: GPL-3.0-or-later
"""The mitmproxy addon between Discord Phoenix and Discord; mitmdump loads this file. docs/how-it-works.md has the big
picture."""

import sys
from pathlib import Path

CORE = Path(__file__).resolve().parent
ROOT = CORE.parent


# After an update mitmproxy loads this file again. The other modules are imported anew here, and what they learned
# from Phoenix is carried over: Discord won't send it again.
LEARNED = {
    "oncord_api": ("API_HEADERS", "API_BASE"),
    "account": ("me", "yours", "profiles"),
    "blocked_people": ("lists",),
    "logins": ("sessions", "seen", "opened"),
    "clock": ("_now", "_accounts"),
    "looks": ("emptied",),
    "local_only": ("_messages", "_files"),
    "discord_reached": ("_state", "_open", "_timers"),
    "oncord_guilds": ("guilds", "channels", "my_roles", "voice", "me", "gone"),
}


def _forget_older_modules():
    """Returns them: {name: module}."""
    ours = {path.stem for path in CORE.glob("*.py")} - {"upstream"}  # that one is the running proxy's
    old = {name: m for name, m in list(sys.modules.items()) if name in ours or name.startswith("oncord_")}
    # their threads exit on their next round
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
    logins.complete()
    learned = sys.modules["clock"]
    if "sharing" in learned._now:  # v0.2.7 kept that of one account
        learned._yours(account.me.get("id"))["sharing"] = learned._now.pop("sharing")
    mine = oncord_guilds.my_roles
    if any(isinstance(roles, set) for roles in mine.values()):  # v0.2.7 kept those of one account
        kept = {account.me.get("id"): dict(mine)}
        mine.clear()
        mine.update(kept)


_older = _forget_older_modules() if __name__.startswith("__mitmproxy_script__") else {}
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))

import colours
import theme_files
import theme_share

import account
import connections_page
import discord_reached
import facade
import gateway
import gateway_codec
import http_traffic
import injector
import logins
import logs
import message_notes
import notices
import oncord_api
import oncord_guilds
import oncord_native
import own_guard
import own_plugins
import paths
import phoenix_fit
import plugin_commands
import plugin_info
import plugin_loader
import plugin_switch
import presence
import settings_page
import settings_store
import themes
import updater

# mitmproxy finds its hooks by name
from discord_reached import (  # noqa: F401
    server_connect,
    server_connect_error,
    server_disconnected,
    tls_established_server,
    tls_failed_server,
)
from gateway import websocket_end, websocket_message  # noqa: F401
from http_traffic import (  # noqa: F401
    request,
    response,
    responseheaders,
)
from picture_lane import next_layer  # noqa: F401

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
    """Gives modules the functions of others that they can't import themselves."""
    log = logs.log
    settings = settings_store.settings

    def ours():
        return [p for p in plugin_loader.PLUGINS if not own_guard.is_own(p)]

    def plugin_rows():
        return [
            (
                p.NAME,
                plugin_info.marked(plugin_info.risk(p), getattr(p, "DESCRIPTION", "")),
                plugin_loader.is_enabled(p, settings()),
            )
            for p in ours()
        ]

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
    connections_page.hooks.update(
        plugins=lambda: plugin_rows() + own_plugins.switchable(),
        label=own_plugins.label,
        off=phoenix_fit.is_off,
        native_page=oncord_native.active,
        set_plugin=plugin_switch.set_plugin,
        ask_first=plugin_switch.ask_first,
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
        notice=notices.notice,
        settings=settings,
        save_config=settings_store.save_config,
        save_keys=settings_store.save_keys,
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
    """The background threads: the native page's files, themes and the updater."""
    paths.keep_private()
    themes_off = theme_files.at_start()
    oncord_api.hooks.update(menu_changed=oncord_native.write_menu, menu_when_changed=oncord_native.write_when)
    message_notes.start()
    theme_share.start()
    own_plugins.start()
    colours.start()
    plugin_switch.watch_file()
    oncord_native.start(settings_store.settings_mtime)
    themes.start()
    if themes_off:
        notices.later("Themes", themes_off)
    updater.start()
    discord_reached.start()
    logs.log.info("oncord v%s (%s install)", updater.shown_version(), updater.install_kind())


_take_over(_older)
wire()
if paths.background_work():
    start()
