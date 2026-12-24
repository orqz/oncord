# SPDX-License-Identifier: GPL-3.0-or-later
"""mitmproxy's HTTP hooks: runs requests and answers through oncord's own parts, then the plugins."""

import json
import re
import threading
import time
from pathlib import Path

from mitmproxy import http

import clock
import connections_page
import discord_users
import gateway
import hidden_channels
import host
import local_only
import menus
import nested_people
import oncord_api
import open_channel
import phoenix_access
import plugin_loader
import volumes
from injector import running_loop
from logs import log, where
from pictures import image_type
from settings_store import debug

API_RE = re.compile(r"^/api/v\d+")

# The hosts Phoenix is sent here for (preload/core/hosts.h). Other programs can reach the proxy, but nothing
# else through it.
API_HOSTS = {"discord.com", "ptb.discord.com", "canary.discord.com"}
CDN_HOST = "cdn.discordapp.com"
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# A bug of Phoenix's (2.0.101989, 2.0.102170): its sticker window puts a server icon's whole address where only the
# icon's name belongs, and the picture server answers 404.
DOUBLED_ICON = re.compile(
    r"/icons/(\d+)/https://cdn\.discordapp\.com(/icons/\1/(?:a_)?[0-9a-f]+\.(?:webp|png|gif|jpg))"
    r"\?(size=\d+)\.(?:webp|png|gif|jpg)(?:\?(size=\d+(?:&(?:animated|quality)=\w+)*))?",
    re.ASCII,
)


def request(flow):
    """mitmproxy hook: a request from Phoenix, before it is sent."""
    _send_to_asked_host(flow)
    if gateway.is_gateway(flow):
        gateway.connect(flow)
        return
    req = flow.request
    if req.host not in API_HOSTS:
        if req.host == CDN_HOST:
            _repair_icon(req)
        ours = req.host == CDN_HOST and req.path.startswith("/oncord/")
        if ours and req.path.startswith("/oncord/user/"):
            _menu_picture(flow, req)
            return
        res = _own_picture(req) or local_only.file_answer(req.path) or _keep_home(req)
        if res is not None:
            flow.response = res
            return
        # without an answer from a plugin, an image is streamed (see responseheaders)
        refusal = None if req.host == CDN_HOST else http.Response.make(403, b"")
        if ours:  # an address of a plugin's: Discord is never asked for it
            refusal = http.Response.make(404, b"")
        flow.response = refusal
        waits = request_plugins(flow, req, plugin_loader.active().with_hook("on_cdn"), "on_cdn")
        if refusal is not None and flow.response is refusal and not waits and not ours:
            log.warning("refused a request to a host that isn't Discord's")
        return
    req.oncord_path = API_RE.sub("", req.path.split("?")[0])  # "/channels/123/typing"
    oncord_api.remember_headers(req)
    if debug():
        log.info("REQ %s %s %s", req.method, req.host, where(req.path))
    try:
        res = connections_page.on_connection_request(req)
    except Exception:
        log.exception("the switches on Connections crashed on %s %s", req.method, where(req.path))
        res = None
    if res is None:
        res = _keep_home(req)
    if res is not None:
        flow.response = res
        return
    open_channel.on_request(req)
    volumes.on_request(req)
    request_plugins(flow, req, plugin_loader.active().with_hook("on_request"))


def _keep_home(req):
    """An answer to requests about our own messages or hidden channels. If a check fails, the request isn't
    sent either."""
    try:
        res = local_only.keep_home(req)
    except Exception:
        log.exception("could not check %s %s for oncord's own ids, so it was not sent", req.method, where(req.path))
        return local_only.answer(req.method, getattr(req, "oncord_path", ""))
    if res is not None:
        return res
    try:
        return hidden_channels.keep_home(req)
    except Exception:
        return hidden_channels.refuse(req)


def _send_to_asked_host(flow):
    """mitmproxy, as a reverse proxy, would send everything to discord.com."""
    asked = flow.request.host_header
    if asked:
        flow.request.host = asked.split(":")[0].lower()
        flow.request.port = 443
        flow.request.scheme = "https"


def _repair_icon(req):
    """Asks for the address inside a doubled one, in the size that Phoenix wants."""
    doubled = DOUBLED_ICON.fullmatch(req.path)
    if doubled:
        _, icon, size, wanted = doubled.groups()
        req.path = f"{icon}?{wanted or size}"


def _own_picture(req):
    """The pictures that Discord doesn't have: oncord's avatar, and those on its page
    (preload/ui/widgets.c)."""
    folder, _, file = req.path.split("?")[0].rpartition("/")
    if folder != f"/avatars/{host.ONCORD_USER_ID}":
        return None
    number = re.match(r"a_\d0{29}(\d\d)\.", file)
    if number and int(number[1]) < len(host.ONCORD_PICTURES):
        picture = ASSETS / f"page/{host.ONCORD_PICTURES[int(number[1])]}.webp"
        return http.Response.make(200, picture.read_bytes(), {"content-type": "image/webp"})
    return http.Response.make(200, (ASSETS / "icon-256.png").read_bytes(), {"content-type": "image/png"})


def _menu_picture(flow, req):
    """The picture a menu entry opened in Discord's viewer. Discord is never asked for it here."""
    flow.response = http.Response.make(404, b"")
    asked = menus.menu_picture(req.path)
    if not asked or not plugin_loader.is_on(asked[0]):
        return

    def work():
        data = asked[1]()
        kind = image_type(data) if data else None
        return http.Response.make(200, data, {"content-type": kind}) if kind else None

    _later(flow, req, None, work, [], "on_cdn")


def request_plugins(flow, req, plugins, hook="on_request"):
    """Run the plugins' on_request (or on_cdn) in turn. True if one returned later(work): this flow then
    waits while work() runs in a thread, and the remaining plugins run afterwards."""
    for i, p in enumerate(plugins):
        res = plugin_loader.call(p, hook, req)
        if isinstance(res, oncord_api.Later):
            return _later(flow, req, p, res.work, plugins[i + 1 :], hook)
        if res is not None:
            if hook == "on_request":
                log.info(
                    "%s answered %s %s -> %s", getattr(p, "NAME", "?"), req.method, where(req.path), res.status_code
                )
            flow.response = res
            return False
    return False


def _later(flow, req, plugin, work, rest, hook):
    def run():
        try:
            return work()
        except Exception:
            log.exception(
                "plugin %s crashed finishing %s %s", getattr(plugin, "NAME", plugin), req.method, where(req.path)
            )
            plugin_loader.failed(plugin)
            return None

    def done(res):  # on the proxy's loop
        if res is not None:
            flow.response = res
        elif request_plugins(flow, req, rest, hook):
            return  # another plugin waits too; it resumes the flow
        flow.resume()

    loop = running_loop()
    if loop is None:  # no event loop (tests calling request() directly): just wait
        res = run()
        if res is not None:
            flow.response = res
            return False
        return request_plugins(flow, req, rest, hook)
    flow.intercept()  # only this flow waits, until resume()
    threading.Thread(target=lambda: loop.call_soon_threadsafe(done, run()), daemon=True, name="oncord-later").start()
    return True


def responseheaders(flow):
    """mitmproxy hook: the headers are in, the body isn't yet."""
    # with alt-svc Phoenix could switch to HTTP/3 (UDP), which would skip the proxy
    if flow.response:
        flow.response.headers.pop("alt-svc", None)
        if not flow.request.host.endswith("discord.com"):
            flow.response.stream = True  # images: don't buffer them


def response(flow):
    """mitmproxy hook: a complete answer, before Phoenix gets it."""
    _add_connection_switches(flow)
    _open_phoenix(flow)
    _learn_people(flow)
    _own_volumes(flow)
    _response_plugins(flow)


def _learn_people(flow):
    req, res = flow.request, flow.response
    path = getattr(req, "oncord_path", None)
    if (
        res is None
        or path is None
        or res.status_code >= 300
        or "json" not in res.headers.get("content-type", "")
        or not (discord_users.ANSWERS.match(path) or open_channel.MESSAGE_LISTS.match(path))
    ):
        return
    try:
        data = res.json()
        if discord_users.ANSWERS.match(path):
            discord_users.on_answer(path, data)
        if open_channel.MESSAGE_LISTS.match(path):
            open_channel.on_answer(data)
    except Exception:
        log.exception("could not note the people in %s", where(path))


def _add_connection_switches(flow):
    """Plugin cards in Settings -> Connections, without the native page."""
    req = flow.request
    if (
        req.method == "GET"
        and getattr(req, "oncord_path", None) == "/users/@me/connections"
        and flow.response.status_code == 200
    ):
        try:
            conns = flow.response.json()
            if connections_page.on_connections_response(conns):
                flow.response.text = json.dumps(conns)
        except Exception:
            log.exception("could not add oncord switches to Connections")


def _own_volumes(flow):
    """The synced settings: the time format, and volumes above 200% (core/clock.py, core/volumes.py)."""
    path = getattr(flow.request, "oncord_path", None)
    if path and volumes.PATH.fullmatch(path) and flow.response and flow.response.status_code < 300:
        try:
            data = flow.response.json()
            clock.on_answer(path, data)
            if volumes.on_answer(path, data):
                _write_answer(flow.response, data)
        except Exception:
            log.exception("could not read your settings")


def _open_phoenix(flow):
    """The account's experiments, which READY has too."""
    if getattr(flow.request, "oncord_path", None) == "/apex/experiments" and flow.response.status_code == 200:
        try:
            data = flow.response.json()
            if phoenix_access.open_phoenix(data):
                _write_answer(flow.response, data)
        except Exception:
            log.exception("could not read the account's experiments")


def _response_plugins(flow):
    req, res = flow.request, flow.response
    if (
        res is None
        or getattr(req, "oncord_path", None) is None
        or res.status_code >= 300
        or "json" not in res.headers.get("content-type", "")
    ):
        return
    plugins = plugin_loader.active().with_hook("on_response")
    if not plugins:
        return
    try:
        data = res.json()
    except (TypeError, ValueError):
        return
    changed, works, people = False, [], nested_people.find(data, where(req.path))
    with menus.updates_together():
        for p in plugins:
            out = plugin_loader.call(p, "on_response", req, data)
            if isinstance(out, oncord_api.Later):
                works.append((p, out.work))
            elif out:
                changed = True
    if works:
        _hold_answer(flow, data, changed, works, people)
    else:
        if changed:
            _write_answer(res, data)
        nested_people.refresh(people)


def _write_answer(res, data):
    res.text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)


HOLD_LIMIT = 5.0  # seconds at most


def _hold_answer(flow, data, changed, works, people=()):
    """For on_response returning later(work): only this answer waits while the works run, each in its own
    thread."""

    def finish(p, work, out):
        try:
            out.append(bool(work()))
        except Exception:
            log.exception(
                "plugin %s crashed finishing the answer to %s", getattr(p, "NAME", p), where(flow.request.path)
            )
            plugin_loader.failed(p)

    def run():
        out = []
        threads = [
            threading.Thread(target=finish, args=(p, w, out), daemon=True, name="oncord-answer") for p, w in works
        ]
        for t in threads:
            t.start()
        end = time.monotonic() + HOLD_LIMIT
        for t in threads:
            t.join(max(0.0, end - time.monotonic()))
        return any(out)

    def done(more):  # on the proxy's loop
        if changed or more:
            try:
                _write_answer(flow.response, data)
            except Exception:
                log.exception("could not write the held answer to %s", where(flow.request.path))
        nested_people.refresh(people)
        flow.resume()

    loop = running_loop()
    if loop is None:  # no event loop (tests calling response() directly): just wait
        done(run())
        return
    flow.intercept()  # only this answer waits, until resume()
    threading.Thread(
        target=lambda: loop.call_soon_threadsafe(done, run()), daemon=True, name="oncord-answer-later"
    ).start()
