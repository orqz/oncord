# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import threading
import time

import connections_page
import discord_users
import gateway
import local_only
import oncord_api
import plugin_loader
from injector import running_loop
from logs import log
from settings_store import debug

API_RE = re.compile(r"^/api/v\d+")


def request(flow):
    """mitmproxy hook: a request from Phoenix, before it is sent."""
    _send_to_asked_host(flow)
    if gateway.is_gateway(flow):
        gateway.connect(flow)
        return
    req = flow.request
    if req.host != "discord.com" and not req.host.endswith(".discord.com"):
        res = _image_answer(req) or _keep_home(req)
        if res is not None:
            flow.response = res
        return
    req.oncord_path = API_RE.sub("", req.path.split("?")[0])  # "/channels/123/typing"
    oncord_api.remember_headers(req)
    if debug():
        log.info("REQ %s %s %s", req.method, req.host, req.path.split("?")[0])
    try:
        res = connections_page.on_connection_request(req)
    except Exception:
        log.exception("the switches on Connections crashed on %s %s", req.method, req.path)
        res = None
    if res is None:
        res = _keep_home(req)
    if res is not None:
        flow.response = res
        return
    request_plugins(flow, req, plugin_loader.active().with_hook("on_request"))


def _keep_home(req):
    try:
        return local_only.keep_home(req)
    except Exception:
        log.exception("could not check %s %s for oncord's own ids, so it was not sent", req.method, req.path)
        return local_only.answer(req.method, getattr(req, "oncord_path", ""))


def _send_to_asked_host(flow):
    host = flow.request.host_header
    if host:
        flow.request.host = host.split(":")[0]
        flow.request.port = 443
        flow.request.scheme = "https"


def _image_answer(req):
    for p in plugin_loader.active().with_hook("on_cdn"):
        res = plugin_loader.call(p, "on_cdn", req)
        if res is not None:
            return res
    return None


def request_plugins(flow, req, plugins):
    for i, p in enumerate(plugins):
        res = plugin_loader.call(p, "on_request", req)
        if isinstance(res, oncord_api.Later):
            return _later(flow, req, p, res.work, plugins[i + 1 :])
        if res is not None:
            log.info("%s answered %s %s -> %s", getattr(p, "NAME", "?"), req.method, req.path, res.status_code)
            flow.response = res
            return False
    return False


def _later(flow, req, plugin, work, rest):
    def run():
        try:
            return work()
        except Exception:
            log.exception("plugin %s crashed finishing %s %s", getattr(plugin, "NAME", plugin), req.method, req.path)
            return None

    def done(res):  # on the proxy's loop
        if res is not None:
            flow.response = res
        elif request_plugins(flow, req, rest):
            return  # another plugin waits too; it resumes the flow
        flow.resume()

    loop = running_loop()
    if loop is None:  # no event loop (tests calling request() directly): just wait
        res = run()
        if res is not None:
            flow.response = res
            return False
        return request_plugins(flow, req, rest)
    flow.intercept()  # only this flow waits, until resume()
    threading.Thread(target=lambda: loop.call_soon_threadsafe(done, run()), daemon=True, name="oncord-later").start()
    return True


def responseheaders(flow):
    if flow.response:
        flow.response.headers.pop("alt-svc", None)
        if not flow.request.host.endswith("discord.com"):
            flow.response.stream = True  # images: don't buffer them


def response(flow):
    """mitmproxy hook: a complete answer, before Phoenix gets it."""
    _add_connection_switches(flow)
    _learn_people(flow)
    _response_plugins(flow)


def _learn_people(flow):
    req, res = flow.request, flow.response
    path = getattr(req, "oncord_path", None)
    if (
        res is None
        or path is None
        or res.status_code >= 300
        or "json" not in res.headers.get("content-type", "")
        or not discord_users.ANSWERS.match(path)
    ):
        return
    try:
        discord_users.on_answer(path, res.json())
    except Exception:
        log.exception("could not note the people in %s", path)


def _add_connection_switches(flow):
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
    except Exception:
        return
    changed, works = False, []
    for p in plugins:
        out = plugin_loader.call(p, "on_response", req, data)
        if isinstance(out, oncord_api.Later):
            works.append((p, out.work))
        elif out:
            changed = True
    if works:
        _hold_answer(flow, data, changed, works)
    elif changed:
        _write_answer(res, data)


def _write_answer(res, data):
    res.text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)


HOLD_LIMIT = 5.0


def _hold_answer(flow, data, changed, works):

    def finish(p, work, out):
        try:
            out.append(bool(work()))
        except Exception:
            log.exception("plugin %s crashed finishing the answer to %s", getattr(p, "NAME", p), flow.request.path)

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
                log.exception("could not write the held answer to %s", flow.request.path)
        flow.resume()

    loop = running_loop()
    if loop is None:  # no event loop (tests calling response() directly): just wait
        done(run())
        return
    flow.intercept()  # only this answer waits, until resume()
    threading.Thread(
        target=lambda: loop.call_soon_threadsafe(done, run()), daemon=True, name="oncord-answer-later"
    ).start()
