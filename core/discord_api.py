# SPDX-License-Identifier: GPL-3.0-or-later
"""Plugin requests to Discord's API. They all go through api(), which makes them look like Phoenix's own
and keeps them few. docs/discord-requests.md lists who asks for what.

"Automatic" requests, which no command or click started, are read-only, capped at AUTO_PER_MINUTE, cached for
AUTO_CACHE seconds, and refused while the plugin is off. The user's own run in user_context(); threads they
start need user_action(fn) to stay the user's.
"""

import collections
import contextlib
import http.client as _httpclient
import json
import re
import selectors
import ssl
import sys
import threading
import time

import local_only
from host import api_hooks, log_line

try:
    from mitmproxy.net import encoding as _encoding
except Exception:  # pragma: no cover
    _encoding = None

API_HEADERS = {}
API_BASE = {"host": "discord.com", "path": "/api/v9"}  # as Phoenix last called it

# headers that belong to a single request; the others Phoenix sends are copied
_PER_REQUEST = {
    "host",
    "content-length",
    "content-type",
    "transfer-encoding",
    "connection",
    "keep-alive",
    "proxy-connection",
    "te",
    "upgrade",
    "expect",
    "x-context-properties",
    "x-audit-log-reason",
    "x-captcha-key",
    "x-captcha-rqtoken",
    "x-captcha-session-id",
    "if-none-match",
    "if-modified-since",
    "range",
    "x-oncord",
}
_API_PATH = re.compile(r"^(/api/v\d+)(/|$)")

RATE = 1.0  # requests per second, on average
BURST = 3  # requests that may go out back to back
ROUTE_GAP = 1.0  # seconds between two requests to the same route
AUTO_PER_MINUTE = 20  # automatic requests (all plugins together)
AUTO_CACHE = 60.0  # seconds
MAX_WAIT = {True: 10.0, False: 30.0}  # seconds, by "automatic"; a longer wait is refused
ERROR_PAUSE = 60.0  # longest pause after errors, in seconds
# seconds the connection may have been quiet to be used again, by "only reads"
IDLE = {True: 60.0, False: 5.0}
# POSTs that only look something up (image ids for an activity), so presence plugins may send them
# automatically
READ_ONLY_POSTS = (re.compile(r"^/applications/\d+/external-assets$"),)

_state = threading.local()


def user_triggered():
    """Did a command, a click or a setting start the current request?"""
    return getattr(_state, "user", 0) > 0


@contextlib.contextmanager
def user_context():
    """Requests made inside count as the user's."""
    _state.user = getattr(_state, "user", 0) + 1
    try:
        yield
    finally:
        _state.user -= 1


def user_action(fn):
    """Wrap fn for a thread the user's command or click started, so its requests still count as theirs."""

    def run(*args, **kwargs):
        with user_context():
            return fn(*args, **kwargs)

    return run


def remember_headers(req):
    """Copy the headers, host and API version of a request Phoenix sends with its login."""
    if not req.headers.get("authorization"):
        return
    fresh = {}
    try:
        pairs = list(req.headers.items(multi=True))  # mitmproxy: keeps repeated headers
    except TypeError:
        pairs = list(req.headers.items())
    for k, v in pairs:
        name = k.lower()
        if name.startswith(":") or name in _PER_REQUEST:
            continue
        fresh[name] = v if name not in fresh else fresh[name] + ("; " if name == "cookie" else ", ") + v
    if fresh.get("authorization") != API_HEADERS.get("authorization"):
        _limiter.auth_bad = None  # a new login: try again
    stale = set(API_HEADERS) - set(fresh)
    API_HEADERS.update(fresh)  # not cleared first: another thread may be copying it
    for k in stale:
        API_HEADERS.pop(k, None)
    m = _API_PATH.match(getattr(req, "path", "") or "")
    host = getattr(req, "host", None)
    if m and host and (host == "discord.com" or host.endswith(".discord.com")):
        API_BASE.update(host=host, path=m.group(1))


def route_of(method, path):
    """Discord's rate-limit route: channel, server and webhook ids have limits of their own, other ids are
    replaced."""
    p = path.split("?")[0]
    p = re.sub(r"/reactions/[^/]+", "/reactions/:emoji", p)
    p = re.sub(r"(?<!/channels)(?<!/guilds)(?<!/webhooks)/\d{15,22}", "/:id", p)
    return method.upper() + " " + p


def _calling_plugin():
    """The NAME of the plugin whose code called api(), or None."""
    f = sys._getframe(2)
    while f is not None:
        g = f.f_globals
        if str(g.get("__name__", "")).startswith("oncord_plugin_") and g.get("NAME"):
            return g.get("NAME")
        f = f.f_back
    return None


class Limiter:
    """A token bucket (BURST, then RATE per second), ROUTE_GAP seconds between requests to one route,
    Discord's retry_after and X-RateLimit-* headers, and a growing pause after errors."""

    def __init__(self, clock=time.monotonic, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.tokens = float(BURST)
        self.filled = self.clock()
        self.route_next = {}  # route -> earliest next send
        self.blocked = 0.0  # no request at all until then (a global 429)
        self.fails = collections.Counter()
        self.auto_sent = collections.deque()
        self.cache = {}  # path -> (time, status, data)
        self.inflight = {}  # path -> threading.Event
        self.auth_bad = None

    def auto_room(self):
        """Seconds until an automatic request may go."""
        now = self.clock()
        while self.auto_sent and now - self.auto_sent[0] >= 60:
            self.auto_sent.popleft()
        if len(self.auto_sent) < AUTO_PER_MINUTE:
            return 0.0
        return 60 - (now - self.auto_sent[0])

    def reserve(self, route, auto):
        """Book a slot: (seconds to wait, None), or (None, seconds) if that is over MAX_WAIT."""
        with self.lock:
            now = self.clock()
            self.tokens = min(float(BURST), self.tokens + (now - self.filled) * RATE)
            self.filled = now
            wait = max(0.0, self.blocked - now, self.route_next.get(route, 0.0) - now)
            if self.tokens < 1:
                wait = max(wait, (1 - self.tokens) / RATE)
            if auto:
                wait = max(wait, self.auto_room())
            if wait > MAX_WAIT[auto]:
                return None, wait
            # take the token at the moment the request will go out
            self.tokens += wait * RATE
            self.tokens = min(float(BURST), self.tokens) - 1
            self.filled = now + wait
            self.route_next[route] = now + wait + ROUTE_GAP
            if auto:
                self.auto_sent.append(now + wait)
            return wait, None

    def answered(self, route, status, headers, data):
        """Update the limits from Discord's answer (header names in lower case)."""
        with self.lock:
            now = self.clock()
            if status == 429:
                retry = None
                if isinstance(data, dict):
                    retry = data.get("retry_after")
                if retry is None:
                    retry = headers.get("retry-after") or headers.get("x-ratelimit-reset-after") or 5
                try:
                    retry = min(float(retry), 3600.0)
                except (TypeError, ValueError):
                    retry = 5.0
                until = now + retry + 0.25
                is_global = (
                    (isinstance(data, dict) and data.get("global"))
                    or headers.get("x-ratelimit-global")
                    or headers.get("x-ratelimit-scope") == "global"
                )
                if is_global:
                    self.blocked = max(self.blocked, until)
                else:
                    self.route_next[route] = max(self.route_next.get(route, 0.0), until)
                self.fails[route] += 1
                return
            if status == 0 or status >= 500:
                self.fails[route] += 1
                pause = min(ERROR_PAUSE, 2.0 ** self.fails[route])
                self.route_next[route] = max(self.route_next.get(route, 0.0), now + pause)
                return
            if status == 401:
                self.auth_bad = API_HEADERS.get("authorization")  # until Phoenix logs in again
            self.fails.pop(route, None)
            if headers.get("x-ratelimit-remaining") == "0":
                try:
                    reset = float(headers.get("x-ratelimit-reset-after") or 1)
                except ValueError:
                    reset = 1.0
                self.route_next[route] = max(self.route_next.get(route, 0.0), now + min(reset, 3600.0))


_limiter = Limiter()
_log_once = set()
_conn = {"c": None, "host": None, "used": (0.0, 0.0)}
_conn_lock = threading.Lock()


def _refused(why, retry_after=None):
    """What api() returns for a request oncord didn't send."""
    if why not in _log_once:
        _log_once.add(why)
        log_line("api: not sent: " + why)
    if retry_after is None:
        return 0, None
    return 429, {"message": "oncord: " + why, "retry_after": round(retry_after, 2), "global": False, "oncord": True}


def _connection(host, timeout, idle):
    """The kept-alive connection, or a new one if it wasn't used for `idle` seconds: (connection, is it new).
    Discord closes a quiet one, and what is sent into it then is lost without a word."""
    c = _conn["c"]
    # both clocks: the steady one stands still while the computer sleeps
    quiet = max(abs(now - used) for now, used in zip(_clocks(), _conn["used"], strict=True))
    if c is not None and c.sock is not None and _conn["host"] == host and quiet < idle and not _closed(c.sock):
        c.timeout = timeout
        c.sock.settimeout(timeout)
        return c, False
    _hang_up()
    c = _httpclient.HTTPSConnection(host, timeout=timeout)
    _conn.update(c=c, host=host)
    return c, True


def _closed(sock):
    """Between two requests nothing comes in but the end of the connection."""
    try:
        with selectors.DefaultSelector() as s:
            s.register(sock, selectors.EVENT_READ)
            return bool(s.select(0))
    except (OSError, ValueError):
        return True


def _clocks():
    return time.monotonic(), time.time()


def _hang_up():
    c, _conn["c"] = _conn["c"], None
    if c is not None:
        with contextlib.suppress(OSError):
            c.close()


def _send(method, url_path, data, headers, timeout):
    """One request over the kept-alive connection: (status, lower-case headers, body).

    If the kept connection turns out to be closed, it's sent once more over a new one, but only a request that
    changes nothing, or one that didn't leave whole: Discord never gets a message twice.
    """
    host = API_BASE["host"]
    reads = method in ("GET", "HEAD")
    with _conn_lock:
        while True:
            c, new = _connection(host, timeout, IDLE[reads])
            whole = False
            try:
                c.putrequest(method, url_path, skip_host=True, skip_accept_encoding=True)
                c.putheader("host", host)
                for k, v in headers.items():
                    c.putheader(k, v)
                if data is not None:
                    c.putheader("content-length", str(len(data)))
                c.endheaders(data)
                whole = True
                res = c.getresponse()
                raw = res.read()
                hdrs = {k.lower(): v for k, v in res.getheaders()}
                _conn["used"] = _clocks()
                if res.will_close:
                    _hang_up()
                return res.status, hdrs, raw
            except Exception as error:
                _hang_up()
                closed = isinstance(error, (ConnectionError, ssl.SSLError, _httpclient.HTTPException))
                again = closed and not new and (reads or not whole)
                # no path or text of the error: they can hold ids
                log_line(
                    f"api: {method}: {type(error).__name__} {'after' if whole else 'before'} it was sent, on "
                    f"{'a new' if new else 'the kept'} connection{', sent again' if again else ''}"
                )
                if not again:
                    raise


def _decode(hdrs, raw):
    enc = (hdrs.get("content-encoding") or "").strip().lower()
    if enc and enc != "identity" and _encoding is not None:
        raw = _encoding.decode(raw, enc)
    return json.loads(raw) if raw else None


def api(method, path, body=None, timeout=10):
    """Call Discord's API as Phoenix; path is like "/users/@me/invites". Returns (status, parsed JSON or
    None).

    Status 0: the network failed, or it wasn't sent (no login seen yet, plugin off, automatic write). Status 429 with
    {"oncord": True, "retry_after": seconds}: held back by our own limit. It blocks, so use a thread when handling a
    gateway event, and never retry in a loop.
    """
    method = method.upper()
    if "authorization" not in API_HEADERS:
        return 0, None
    if not path.startswith("/") or path.startswith("//"):
        return _refused("bad path")
    if local_only.names_ours(path, json.dumps(body)):
        return _refused("it is about one of oncord's own messages")
    if _limiter.auth_bad is not None and _limiter.auth_bad == API_HEADERS.get("authorization"):
        return _refused("Discord said the login is no longer valid")
    auto = not user_triggered()
    plugin = _calling_plugin()
    reads = method in ("GET", "HEAD") or any(r.match(path.split("?")[0]) for r in READ_ONLY_POSTS)
    if auto and plugin is not None and not api_hooks["plugin_enabled"](plugin):
        return _refused(f"{plugin} is off")
    if auto and not reads:
        return _refused(f"{plugin or 'a plugin'} tried {method} {route_of(method, path)} without a command or click")
    if auto and method == "GET":
        return _ask_once(path, body, timeout)
    return _request(method, path, body, timeout, auto)


def _copy(data):
    return json.loads(json.dumps(data))


def _ask_once(path, body, timeout):
    """An automatic GET: from the cache, or one request shared by every thread that wants it."""
    with _limiter.lock:
        hit = _limiter.cache.get(path)
        if hit and _limiter.clock() - hit[0] < AUTO_CACHE:
            return hit[1], _copy(hit[2])
        asking = _limiter.inflight.get(path)
        if asking is None:
            _limiter.inflight[path] = threading.Event()
    if asking is not None:
        asking.wait(timeout + MAX_WAIT[True])  # another thread is asking: use its answer
        with _limiter.lock:
            hit = _limiter.cache.get(path)
        if hit is None:
            return 0, None  # it failed: don't ask again
        return hit[1], _copy(hit[2])
    try:
        status, data = _request("GET", path, body, timeout, auto=True)
        if 0 < status < 500 and status != 429:
            with _limiter.lock:
                _limiter.cache[path] = (_limiter.clock(), status, data)
                if len(_limiter.cache) > 500:
                    oldest = min(_limiter.cache, key=lambda k: _limiter.cache[k][0])
                    _limiter.cache.pop(oldest, None)
            data = _copy(data)
        return status, data
    finally:
        with _limiter.lock:
            asking = _limiter.inflight.pop(path, None)
        if asking is not None:
            asking.set()


def _request(method, path, body, timeout, auto):
    """Wait for a turn, send, and pass the answer to the limiter."""
    route = route_of(method, path)
    wait, too_long = _limiter.reserve(route, auto)
    if wait is None:
        return _refused(f"rate limit ({route})", too_long)
    if wait > 0:
        _limiter.sleep(wait)
    data = None if body is None else json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode()
    headers = dict(API_HEADERS)
    if data is not None:
        headers["content-type"] = "application/json"
    try:
        status, answer_headers, raw = _send(method, API_BASE["path"] + path, data, headers, timeout)
    except Exception:
        _limiter.answered(route, 0, {}, None)
        return 0, None
    try:
        parsed = _decode(answer_headers, raw)
    except Exception:
        parsed = None
    _limiter.answered(route, status, answer_headers, parsed)
    return status, parsed


_guild_names = {"at": -1e9, "names": {}}


def guild_names(max_age=600, ask=True):
    """{server id: name} for every server you're in, asked again after max_age seconds. READY usually lacks
    the names, because Phoenix has them cached.

    Blocks like api(); {} if Discord can't be asked. ask=False only returns what is known and never blocks.
    """
    age = time.monotonic() - _guild_names["at"]
    if ask and (age > max_age or (not _guild_names["names"] and age > 60)):
        _guild_names["at"] = time.monotonic()  # set first: a failed request isn't repeated for 60 s
        status, data = api("GET", "/users/@me/guilds")
        if status == 200 and isinstance(data, list):
            _guild_names["names"] = {
                str(g["id"]): g.get("name") or str(g["id"]) for g in data if isinstance(g, dict) and g.get("id")
            }
    return dict(_guild_names["names"])
