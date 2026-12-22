# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import json
import os
import queue
import re
import socket
import threading
import time

import oncord_guilds
from logs import what
from oncord_api import CDN, SUPPRESS_NOTIFICATIONS, default_avatar, define_settings, download, log_line, my_id

NAME = "XSOverlay"
DESCRIPTION = "Shows Discord's notifications inside VR through XSOverlay"
LABEL = "XSOverlay"
CATEGORY = "Utility"
ENABLED_BY_DEFAULT = False

HOST = "127.0.0.1"
RETRY = 10  # seconds between tries to reach XSOverlay's WebSocket
UDP_PORT = 42069
DM, GROUP_DM = 1, 3
ALL, MENTIONS, NOTHING = 0, 1, 2


def _reconnect(_value):
    ws.close()


SETTINGS = define_settings(
    NAME,
    {
        "webSocketPort": {
            "type": "number",
            "label": "WebSocket port",
            "description": "The port where XSOverlay listens",
            "default": 42070,
            "on_change": _reconnect,
        },
        "preferUDP": {
            "type": "bool",
            "label": "Use UDP",
            "description": "Talks to old XSOverlay versions, which know only UDP",
            "default": False,
        },
        "botNotifications": {
            "type": "bool",
            "label": "Bots",
            "description": "Shows messages from bots",
            "default": False,
        },
        "serverNotifications": {
            "type": "bool",
            "label": "Servers",
            "description": "Shows messages from servers",
            "default": True,
        },
        "dmNotifications": {"type": "bool", "label": "DMs", "description": "Shows messages from DMs", "default": True},
        "groupDmNotifications": {
            "type": "bool",
            "label": "Group DMs",
            "description": "Shows messages from group DMs",
            "default": True,
        },
        "callNotifications": {"type": "bool", "label": "Calls", "description": "Shows incoming calls", "default": True},
        "pingColor": {
            "type": "string",
            "label": "Mention colour",
            "description": "The colour of mentions of people",
            "default": "#7289da",
        },
        "channelPingColor": {
            "type": "string",
            "label": "Channel colour",
            "description": "The colour of channel mentions",
            "default": "#8a2be2",
        },
        "soundPath": {
            "type": "string",
            "label": "Sound",
            "description": "Which sound plays: default, warning or error",
            "default": "default",
        },
        "timeout": {
            "type": "number",
            "label": "Time on screen",
            "description": "How many seconds a notification stays",
            "default": 3,
        },
        "lengthBasedTimeout": {
            "type": "bool",
            "label": "Longer for long messages",
            "description": "Keeps longer messages on screen for longer",
            "default": True,
        },
        "opacity": {
            "type": "number",
            "label": "Opacity",
            "description": "How solid notifications are, from 0 to 1",
            "default": 1,
        },
        "volume": {
            "type": "number",
            "label": "Volume",
            "description": "How loud the sound is, from 0 to 1",
            "default": 0.2,
        },
    },
)


lock = threading.Lock()
notif = {}  # guild id ("@me" for DMs) -> your user_guild_settings entry
rang = set()  # (channel id, call message id) already shown


def _settings_entry(e):
    if isinstance(e, dict):
        with lock:
            notif[str(e.get("guild_id") or "@me")] = e


def on_ready(d):
    ugs = d.get("user_guild_settings")
    for e in (ugs.get("entries") if isinstance(ugs, dict) else ugs) or []:
        _settings_entry(e)


def _muted(entry):
    if not isinstance(entry, dict) or not entry.get("muted"):
        return False
    end = (entry.get("mute_config") or {}).get("end_time")
    if not end:
        return True
    try:
        from datetime import datetime

        return datetime.fromisoformat(end.replace("Z", "+00:00")).timestamp() > time.time()
    except ValueError:
        return True


def channel_of(msg):
    c = oncord_guilds.channel(msg.get("channel_id")) or {}
    c["recipients"] = [u.get("username") or "?" for u in c.get("recipients") or []]
    if msg.get("guild_id"):
        c["guild_id"] = str(msg["guild_id"])
    if c.get("type") is None:
        c["type"] = msg.get("channel_type", 0 if c.get("guild_id") else DM)
    return c


def should_notify(msg):
    """Would Discord notify you of this message? None: only if the server's
    default setting is "all messages", and that isn't known yet."""
    me = str(my_id() or "")
    author = msg.get("author") or {}
    if str(author.get("id")) == me:
        return False
    if author.get("bot") and not SETTINGS.store.botNotifications:
        return False
    if (msg.get("flags") or 0) & SUPPRESS_NOTIFICATIONS:
        return False
    cid = str(msg.get("channel_id"))
    gid = channel_of(msg).get("guild_id")
    with lock:
        entry = dict(notif.get(gid or "@me") or {})
    guild = (oncord_guilds.guild(gid) or {}) if gid else {}
    roles = oncord_guilds.member_roles(gid) if gid else set()
    unknown = False
    override = {}
    for o in entry.get("channel_overrides") or []:
        if isinstance(o, dict) and str(o.get("channel_id")) == cid:
            override = o
    if _muted(override) or _muted(entry):
        return False
    if not gid:
        return True  # DMs and group DMs notify for every message
    level = override.get("message_notifications")
    if level not in (ALL, MENTIONS, NOTHING):
        level = entry.get("message_notifications")
    if level not in (ALL, MENTIONS, NOTHING):
        default = guild.get("default_notifications")
        unknown = default is None
        level = default if default in (ALL, MENTIONS) else MENTIONS
    if level == ALL:
        return True
    if level == NOTHING:
        return False
    if any(isinstance(u, dict) and str(u.get("id")) == me for u in msg.get("mentions") or []):
        return True
    if msg.get("mention_everyone") and not entry.get("suppress_everyone"):
        return True
    if roles & {str(r) for r in msg.get("mention_roles") or []} and not entry.get("suppress_roles"):
        return True
    return None if unknown else False


def ignored_for_type(kind):
    if kind == DM:
        return not SETTINGS.store.dmNotifications
    if kind == GROUP_DM:
        return not SETTINGS.store.groupDmNotifications
    return not SETTINGS.store.serverNotifications


def channel_name(cid):
    return oncord_guilds.channel_name(cid, ask=True) or ""


def guild_name(gid):
    return oncord_guilds.guild_name(gid, ask=True)


def colour(text):
    return (text or "").replace("#", "").strip()


def place_of(msg, c, author):
    """Where a message was written, as in "bea in ...". "" for a DM: the author says it all."""
    if c.get("guild_id"):
        name, server = channel_name(msg.get("channel_id")), guild_name(c["guild_id"])
        if name and server:
            return f"#{name} ({server})"
        return f"#{name}" if name else server or "a server"
    if c.get("type") != GROUP_DM:
        return ""
    others = [name for name in c.get("recipients") or [] if name != author]
    return (c.get("name") or "").strip() or ("a group with " + ", ".join(others) if others else "a group")


def title_of(msg, c):
    """Who wrote and where, read as a sentence: "bea replied in #general (Basement)"."""
    author = (msg.get("author") or {}).get("username") or "?"
    place = place_of(msg, c, author)
    return author + (" replied" if msg.get("referenced_message") else "") + (f" in {place}" if place else "")


TOKEN = re.compile(r"<(@!?|@&|#|a?:\w+:)(\d+)>")  # <@id> <@!id> <@&role> <#channel> <:emoji:id>


def bold_colour(text, hex_colour):
    """Bold and coloured, in the TextMeshPro rich text XSOverlay draws."""
    return f"<b><color={hex_colour}>{text}</color></b>"


def content_of(msg, c):
    """The notification text: the message with mentions spelled out and
    coloured, emoji as :name:, then what else it carries in brackets."""
    ping = "#" + colour(SETTINGS.store.pingColor)
    chan_ping = "#" + colour(SETTINGS.store.channelPingColor)
    users = {str(u.get("id")): u.get("username") for u in msg.get("mentions") or [] if isinstance(u, dict)}
    roles = oncord_guilds.roles(c["guild_id"], ask=True) if msg.get("mention_roles") and c.get("guild_id") else {}

    def spell(m):
        kind, ref = m.group(1), m.group(2)
        if kind.startswith("@&"):
            role = roles.get(ref)
            if not role:
                return m.group(0)
            return bold_colour(
                "@" + (role.get("name") or "role"), "#{:06x}".format(role["color"]) if role.get("color") else ping
            )
        if kind.startswith("@"):
            return bold_colour("@" + (users.get(ref) or "someone"), ping) if users else m.group(0)
        if kind == "#":
            return bold_colour("#" + (channel_name(ref) or "a channel"), chan_ping)
        return ":" + kind.strip(":").split(":")[-1] + ":"  # emoji

    text = TOKEN.sub(spell, msg.get("content") or "")
    extras = []
    if msg.get("embeds"):
        extras.append("(embed)")
    if msg.get("sticker_items"):
        extras.append("(sticker)")
    files = [a for a in msg.get("attachments") or [] if isinstance(a, dict)]
    pictures = [a for a in files if str(a.get("content_type") or "").startswith("image")]
    extras += ["[picture {}]".format(a.get("filename")) for a in pictures]
    extras += ["[file {}]".format(a.get("filename")) for a in files if a not in pictures]
    return " ".join(x for x in [text.strip()] + extras if x)


def height_of(content):
    """Pixels: taller for longer text, from 100 to 250."""
    return int(min(250, max(100, 60 + len(content) * 0.4)))


def timeout_of(content):
    """Seconds on screen with lengthBasedTimeout: 3, plus 1 per 90 characters, at most 8."""
    return round(min(8.0, 3 + len(content) / 90), 1)


def avatar_b64(user):
    uid = str(user.get("id") or 0)
    if user.get("avatar"):
        url = f"{CDN}/avatars/{uid}/{user['avatar']}.png?size=128"
    else:
        url = default_avatar(uid, user.get("discriminator"))
    return base64.b64encode(download(url, timeout=5, limit=2 * 1024 * 1024)).decode()


def notification(title, content, icon=None):
    s = SETTINGS.store
    return {
        "type": 1,
        "timeout": timeout_of(content) if s.lengthBasedTimeout else max(0, s.timeout),
        "height": height_of(content),
        "opacity": min(1, max(0, s.opacity)),
        "volume": min(1, max(0, s.volume)),
        "audioPath": s.soundPath,
        "title": title,
        "content": content,
        "useBase64Icon": icon is not None,
        "icon": icon if icon is not None else "default",
        "sourceApp": "oncord",
    }


class WebSocket:
    """Just enough of a WebSocket client to send XSOverlay text messages."""

    def __init__(self):
        self.sock = None
        self.port = None
        self.down_until = 0.0  # after a failed connect, wait before trying again

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def alive(self):
        if self.sock is None:
            return False
        try:
            self.sock.setblocking(False)
            try:
                if self.sock.recv(65536) == b"":  # closed by XSOverlay
                    self.close()
                    return False
            except (BlockingIOError, InterruptedError):
                pass
            finally:
                if self.sock is not None:
                    self.sock.settimeout(3)
            return True
        except OSError:
            self.close()
            return False

    def connect(self, port):
        self.close()
        s = socket.create_connection((HOST, port), timeout=3)
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall(
            (
                f"GET /?client=oncord HTTP/1.1\r\nHost: {HOST}:{port}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = s.recv(4096)
            if not chunk:
                s.close()
                raise ConnectionError("XSOverlay closed the connection")
            head += chunk
            if len(head) > 65536:
                s.close()
                raise ConnectionError("not a WebSocket answer")
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            s.close()
            raise ConnectionError("XSOverlay refused the WebSocket")
        self.sock, self.port = s, port

    def ensure(self, port):
        """Connected to XSOverlay on this port, or ConnectionError/OSError."""
        if self.port == port and self.alive():
            return
        if time.time() < self.down_until:
            raise ConnectionError(f"XSOverlay isn't answering on port {port}")
        try:
            self.connect(port)
        except OSError:
            self.down_until = time.time() + RETRY
            raise

    def send(self, text, port):
        self.ensure(port)
        data = text.encode()
        n = len(data)
        head = bytes([0x81])  # one whole text frame
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 1 << 16:
            head += bytes([0x80 | 126]) + n.to_bytes(2, "big")
        else:
            head += bytes([0x80 | 127]) + n.to_bytes(8, "big")
        mask = os.urandom(4)  # clients must mask what they send
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        try:
            self.sock.sendall(head + mask + body)
        except OSError:
            self.close()
            raise


ws = WebSocket()


def send_udp(notif_obj):
    data = dict(notif_obj, messageType=notif_obj["type"])
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.sendto(json.dumps(data).encode(), (HOST, UDP_PORT))
    finally:
        s.close()


def ws_port():
    try:
        return int(SETTINGS.store.webSocketPort or 42070)
    except (TypeError, ValueError):
        return 42070


def reachable():
    if SETTINGS.store.preferUDP:
        return True
    try:
        ws.ensure(ws_port())
        return True
    except OSError:
        return False


def send_to_overlay(notif_obj):
    if SETTINGS.store.preferUDP:
        send_udp(notif_obj)
        return "udp"
    api_object = {
        "sender": "oncord",
        "target": "xsoverlay",
        "command": "SendNotification",
        "jsonData": json.dumps(notif_obj),
        "rawData": None,
    }
    ws.send(json.dumps(api_object), ws_port())
    return "ws"


jobs = queue.Queue(maxsize=100)


def add(job):
    """Queue a notification; when XSOverlay can't keep up, the oldest one goes."""
    while True:
        try:
            return jobs.put_nowait(job)
        except queue.Full:
            try:
                jobs.get_nowait()
            except queue.Empty:
                pass


def worker():
    while True:
        job = jobs.get()
        try:
            job()
        except OSError:
            pass  # XSOverlay went away; reachable() looks for it again
        except Exception as e:
            log_line(f"XSOverlay: a notification failed ({what(e)})")


threading.Thread(target=worker, daemon=True, name="oncord-xsoverlay").start()


def message_job(msg, unsure=False):
    c = channel_of(msg)
    if ignored_for_type(c.get("type")) or not reachable():
        return
    if unsure:  # the server's default setting decides, so ask for it (once per server)
        oncord_guilds.guild(c.get("guild_id"), ask=True)
        if not should_notify(msg):
            return
    title, content = title_of(msg, c), content_of(msg, c)
    try:
        icon = avatar_b64(msg.get("author") or {})
    except Exception:
        icon = None
    send_to_overlay(notification(title, content, icon))


def send_other(content, title):
    if reachable():
        send_to_overlay(notification(title, content))


def call_job(data):
    cid = str(data.get("channel_id"))
    c = oncord_guilds.channel(cid) or {}
    people = [u.get("username") or "?" for u in c.get("recipients") or []]
    name = (c.get("name") or "").strip() or ", ".join(people) or channel_name(cid) or "Someone"
    send_other("Ringing", f"Call from {name}")


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        on_ready(data)
    elif event == "USER_GUILD_SETTINGS_UPDATE":
        _settings_entry(data)
    elif event == "MESSAGE_CREATE":
        notify = should_notify(data)
        if notify is not False:
            add(lambda: message_job(data, unsure=notify is None))
    elif event in ("CALL_CREATE", "CALL_UPDATE"):
        key = (str(data.get("channel_id")), str(data.get("message_id")))
        ringing = str(my_id()) in {str(u) for u in data.get("ringing") or []}
        with lock:
            new = ringing and key not in rang
            if ringing:
                rang.add(key)
            else:
                rang.discard(key)
        if new and SETTINGS.store.callNotifications:
            add(lambda: call_job(data))
    elif event == "CALL_DELETE":
        with lock:
            for k in [k for k in rang if k[0] == str(data.get("channel_id"))]:
                rang.discard(k)
    return False


def on_command(args):
    if (args or "").strip().lower() != "test":
        return "Use: `test` sends a test notification."
    done, out = threading.Event(), []

    def job():
        ws.down_until = 0.0
        try:
            out.append(
                send_to_overlay(
                    notification("Hello from oncord!", "oncord test: if you can read this in VR, it works.")
                )
            )
        except OSError as e:
            out.append(e)
        done.set()

    add(job)
    if not done.wait(5) or not out:
        return "XSOverlay didn't answer in time."
    if isinstance(out[0], Exception):
        return (
            f"Couldn't reach XSOverlay's WebSocket on port {ws_port()} ({out[0]}). Is XSOverlay running? "
            "Older builds need the UDP switch in its settings."
        )
    return "Test notification sent to XSOverlay ({}).".format(
        f"WebSocket, port {ws_port()}" if out[0] == "ws" else f"UDP, port {UDP_PORT}"
    )
