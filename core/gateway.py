# SPDX-License-Identifier: GPL-3.0-or-later
"""The gateway websocket: passes events from Discord and messages from Phoenix through the plugins.

Each connection is one continuous compressed stream, so every server message is recompressed with a stream of our
own, changed or not.
"""

import json
import re
from urllib.parse import parse_qs, urlparse

import account
import clock
import connections_page
import discord_users
import hidden_channels
import injector
import local_only
import menus
import nested_people
import notices
import oncord_api
import oncord_guilds
import open_channel
import phoenix_access
import phoenix_fit
import plugin_loader
import presence
import volumes
from gateway_codec import GatewayStream, supported
from logs import log
from settings_store import debug


def is_gateway(flow):
    return flow.request.host.startswith("gateway") and flow.request.host.endswith(".discord.gg")


def connect(flow):
    """Called with the request that opens a gateway connection."""
    q = parse_qs(urlparse(flow.request.path).query)
    compress = (q.get("compress") or [None])[0]
    if supported(compress):
        flow.metadata["oncord_gw"] = GatewayStream(compress)
    else:
        # plugins won't see this connection's events
        log.error("unsupported gateway compression %s; gateway plugins off", compress)
    log.info("gateway connect %s (compress=%s)", flow.request.pretty_host, compress)


def websocket_message(flow):
    """mitmproxy hook, for both directions."""
    injector.remember_loop()
    del flow.websocket.messages[:-1]  # mitmproxy would keep every one until the connection ends
    stream = flow.metadata.get("oncord_gw")
    if stream is None:
        return
    msg = flow.websocket.messages[-1]
    if msg.from_client:
        if debug():
            _log_client_message(msg)
        if not msg.injected and (_needs_ready(flow, msg) or on_client_message(msg) is oncord_api.DROP):
            msg.drop()
    elif msg.injected:
        if msg.content.startswith(injector.INJECT_MARK):
            msg.content = stream.encode(msg.content[len(injector.INJECT_MARK) :])
        elif msg.content.startswith(injector.HELD_MARK):
            msg.content = stream.encode(injector.take_held(flow, msg.content))
    else:
        _on_server_message(flow, stream, msg)


def send_plugin_event(event, data):
    """oncord_api.send_event. A message sent this way never went past the plugins that change how people
    look: on_resend does that. Phoenix ignores a server message without guild_id, so it is added when
    known. People from introduce() are new to every plugin: those get them as if Discord had sent them."""
    if event == "GUILD_MEMBERS_CHUNK":
        injector.on_loop(_send_people, event, data)
        return
    if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") and not data.get("guild_id"):
        home = (oncord_guilds.channel(data.get("channel_id")) or {}).get("guild_id")
        if home:
            data = dict(data, guild_id=home)
    plugins = plugin_loader.active().with_hook("on_resend") if event in ("MESSAGE_CREATE", "MESSAGE_UPDATE") else ()
    if plugins:
        data = json.loads(json.dumps(data))  # don't change the caller's copy
        people = nested_people.find(data, event)
        for p in plugins:
            plugin_loader.call(p, "on_resend", event, data)
        injector.on_loop(nested_people.refresh, people)
    injector.send_event(event, data)


def _send_people(event, data):
    data = json.loads(json.dumps(data))
    for p in plugin_loader.active().for_event(event):
        plugin_loader.call(p, "on_dispatch", event, data)
    injector.send_event(event, data)


def websocket_end(flow):
    injector.GATEWAYS.discard(flow)


# Discord -> Phoenix


def _on_server_message(flow, stream, msg):
    injector.GATEWAYS.add(flow)
    try:
        text = stream.decode(msg.content)
    except Exception:
        log.exception("gateway decode failed; connection will likely break")
        return
    if text is None:
        msg.content = b""  # partial zlib message, sent with the rest of it
        msg.drop()
        return
    try:
        payload = json.loads(text)
    except ValueError:
        payload = None
    if isinstance(payload, dict) and payload.get("op") == 0:
        if payload.get("s") is not None:
            flow.metadata["oncord_seq"] = payload["s"]
        works = []
        with menus.updates_together():
            result = _dispatch(payload.get("t"), payload.get("d"), works)
        if result is oncord_api.DROP:
            msg.drop()  # not encoded, so our stream stays in sync
            return
        if (works and injector.hold_event(flow, payload, works)) or injector.wait_behind(flow, payload):
            msg.drop()  # goes in later, see injector.py
            return
        if result or works:
            text = injector.compact(payload)
    msg.content = stream.encode(text)


def _dispatch(event, d, works=None):
    """Pass one event to oncord's own modules, then the plugins. True if d was changed, oncord_api.DROP to
    hide it from Phoenix. What plugins return as later(work) is added to works."""
    changed = False
    try:
        oncord_guilds.on_dispatch(event, d)  # before plugins can change it
    except Exception:
        log.exception("the shared server view could not read %s", event)
    try:
        discord_users.on_dispatch(event, d)
    except Exception:
        log.exception("could not note the people in %s", event)
    try:
        hidden_channels.on_dispatch(event, d)
    except Exception:
        log.exception("could not read %s for hidden channels", event)
    try:
        open_channel.on_dispatch(event, d)
    except Exception:
        log.exception("could not bring the waiting messages up to date with %s", event)
    if event == "READY":
        changed = _on_ready(d)
    try:
        clock.on_dispatch(event, d)
    except Exception:
        log.exception("could not read the time format in %s", event)
    try:
        changed |= volumes.on_dispatch(event, d)
    except Exception:
        log.exception("could not read the volumes in %s", event)
    people = nested_people.find(d, event) if event in nested_people.EVENTS else []
    for p in plugin_loader.active().for_event(event):
        result = plugin_loader.call(p, "on_dispatch", event, d)
        if result is oncord_api.DROP:
            log.info("%s dropped %s", getattr(p, "NAME", "?"), event)
            return result
        if isinstance(result, oncord_api.Later):
            if works is not None:
                works.append(result.work)
        elif result:
            changed = True
    nested_people.refresh(people)
    if debug():
        log.info("GW event %s%s", event, " (changed by plugin)" if changed else "")
    return changed


def _on_ready(d):
    changed = False
    nested_people.reset()
    try:
        before = account.my_id()
        account.on_ready(d)
        oncord_api.menu_update("user", before, account.my_id())  # entries that are only in your own menu
        # Phoenix takes its Connections list from here and from GET /users/@me/connections
        changed = isinstance(d, dict) and connections_page.on_connections_response(d.get("connected_accounts"))
    except Exception:
        log.exception("could not read READY")
    try:
        changed |= isinstance(d, dict) and phoenix_access.open_phoenix(d.get("apex_experiments"))
    except Exception:
        log.exception("could not read READY's experiments")
    try:
        phoenix_fit.on_ready()
    except Exception:
        log.exception("could not check what fits this Phoenix")
    try:
        notices.loaded_notification()
    except Exception:
        log.exception("could not show the oncord loaded notification")
    return changed


# Phoenix -> Discord


def _needs_ready(flow, msg):
    """After a crash this proxy has seen no READY, and a resumed session gets none: tell Phoenix that its session
    is over, so it logs in anew on this connection."""
    if account.my_id() or not re.search(rb'"op"\s*:\s*6\b', msg.content):
        return False
    try:
        if json.loads(msg.content).get("op") != 6:
            return False
        injector.inject(flow, True, injector.INJECT_MARK + injector.compact({"op": 9, "d": False}), False)
    except Exception:
        log.exception("could not ask Phoenix for a new session")
        return False
    log.info("a new proxy: asked Phoenix to log in again instead of resuming")
    return True


def on_client_message(msg):
    """A message from Phoenix (plain JSON). Returns DROP to keep it from Discord."""
    try:
        payload = json.loads(msg.content)
    except Exception:
        return oncord_api.DROP if local_only.names_ours(msg.content) else None
    if not isinstance(payload, dict):
        return None
    allowed, changed = local_only.may_send(payload)
    if not allowed:
        return oncord_api.DROP  # about something oncord made up
    allowed, cut = hidden_channels.may_send(payload)
    if not allowed:
        log.info("a hidden channel, not sent: op %s", payload.get("op"))
        return oncord_api.DROP
    if changed or cut:
        msg.content = injector.compact(payload)
    if not isinstance(payload.get("d"), dict):
        return None
    op, d = payload.get("op"), payload["d"]
    oncord_guilds.on_send(op, d)
    open_channel.on_send(op, d)
    wanted = oncord_api.presence_of(op, d)
    if wanted is not None:
        presence.from_phoenix(wanted)
    edited = presence.apply_send(op, d)
    if edited is oncord_api.DROP:
        return edited
    if edited | volumes.on_send(op, d):
        msg.content = injector.compact(payload)
    sent = oncord_api.presence_of(op, d)
    if sent is not None:
        presence.sent(sent)
    return None


def _log_client_message(msg):
    try:
        log.info("GW client->discord op=%s", json.loads(msg.content).get("op"))
    except (AttributeError, ValueError):
        log.info("GW client->discord (%d bytes, not json)", len(msg.content))
