# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import hashlib
import json
import pathlib
import queue
import socket
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import PATH, FakeApi, wait_until  # noqa: E402

from parity_common import ME, P, dispatch, set_setting, turn_on

import oncord
import oncord_api
from plugin_commands import plugin_command  # noqa: E402


def test_parity_xs_overlay():
    NAME = "XSOverlay"
    xo = P[NAME]
    assert xo.DESCRIPTION
    assert xo.ENABLED_BY_DEFAULT is False
    turn_on(NAME)

    # the fake XSOverlay
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp.settimeout(3)
    xo.UDP_PORT = udp.getsockname()[1]
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(5)
    WS_PORT = server.getsockname()[1]
    ws_got, ws_paths = [], []

    def serve():
        while True:
            conn, _ = server.accept()
            threading.Thread(target=client, args=(conn,), daemon=True).start()

    def read(conn, n):
        data = b""
        while len(data) < n:
            chunk = conn.recv(n - len(data))
            if not chunk:
                raise EOFError
            data += chunk
        return data

    def client(conn):
        head = b""
        while b"\r\n\r\n" not in head:
            head += conn.recv(4096)
        lines = head.decode().split("\r\n")
        ws_paths.append(lines[0])
        key = next(line.split(":", 1)[1].strip() for line in lines if line.lower().startswith("sec-websocket-key"))
        accept = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
        ).decode()
        conn.sendall(
            (
                "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode()
        )
        try:
            while True:
                b0, b1 = read(conn, 2)
                assert b0 == 0x81 and b1 & 0x80, (b0, b1)  # a whole text frame, masked
                n = b1 & 0x7F
                if n == 126:
                    n = int.from_bytes(read(conn, 2), "big")
                elif n == 127:
                    n = int.from_bytes(read(conn, 8), "big")
                mask = read(conn, 4)
                body = bytes(b ^ mask[i % 4] for i, b in enumerate(read(conn, n)))
                ws_got.append(json.loads(body))
        except EOFError:
            conn.close()

    threading.Thread(target=serve, daemon=True).start()

    asked = []
    oncord_api.api = FakeApi(
        {  # the shared server view asks through oncord_api
            "/channels/300": (200, {"id": "300", "type": 0, "name": "general", "guild_id": "9"}),
            "/channels/301": (200, {"id": "301", "type": 0, "name": "memes", "guild_id": "9"}),
            "/guilds/9": (
                200,
                {"id": "9", "name": "Basement", "roles": [{"id": "77", "name": "mods", "color": 0xFF0000}]},
            ),
            "/guilds/7": (200, {"id": "7", "name": "Chatty", "default_message_notifications": 0, "roles": []}),
            "/users/@me/guilds": (
                200,
                [{"id": "9", "name": "Basement"}, {"id": "8", "name": "Loud"}, {"id": "7", "name": "Chatty"}],
            ),
        },
        asked,
        record=PATH,
        fresh=True,
    )
    xo.avatar_b64 = lambda user: "AVATAR-" + str(user.get("id"))

    def ws_next(n, wait=3):
        end = time.time() + wait
        while len(ws_got) < n and time.time() < end:
            time.sleep(0.02)
        assert len(ws_got) >= n, ws_got
        out = ws_got[n - 1]
        assert out["sender"] == "oncord" and out["target"] == "xsoverlay" and out["command"] == "SendNotification"
        assert out["rawData"] is None
        return json.loads(out["jsonData"])

    def udp_next():
        data, _ = udp.recvfrom(65536)
        return json.loads(data)

    def none_sent(before, wait=0.4):
        time.sleep(wait)
        assert len(ws_got) == before, ws_got[before:]

    set_setting(NAME, "webSocketPort", WS_PORT)
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "users": [{"id": "50", "username": "bea"}, {"id": "51", "username": "cal"}],
            "private_channels": [
                {"id": "100", "type": 1, "recipient_ids": ["50"]},
                {"id": "101", "type": 3, "name": "", "recipient_ids": ["50", "51"]},
                {"id": "102", "type": 1, "recipient_ids": ["51"]},
            ],
            "guilds": [
                {"id": "9", "data_mode": "partial", "partial_updates": {}, "channel_updates": []},
                {
                    "id": "7",
                    "data_mode": "partial",
                    "partial_updates": {},
                    "channel_updates": [{"id": "700", "last_message_id": "5"}],
                },
                {
                    "id": "8",
                    "properties": {"name": "Loud", "default_message_notifications": 0},
                    "channels": [{"id": "400", "type": 0, "name": "chat"}],
                },
            ],
            "merged_members": [[{"user_id": ME, "roles": ["77"]}], [], [{"user_id": ME, "roles": []}]],
            "user_guild_settings": {
                "entries": [
                    {
                        "guild_id": None,
                        "channel_overrides": [{"channel_id": "102", "muted": True, "mute_config": None}],
                    },
                    {
                        "guild_id": "9",
                        "message_notifications": 1,
                        "suppress_everyone": True,
                        "channel_overrides": [{"channel_id": "301", "muted": False, "message_notifications": 0}],
                    },
                ]
            },
        },
    )

    def msg(i, cid, content="hi", author="50", **kw):
        return dict(
            {
                "id": str(i),
                "channel_id": cid,
                "content": content,
                "flags": 0,
                "embeds": [],
                "attachments": [],
                "mentions": [],
                "mention_roles": [],
                "author": {"id": author, "username": {"50": "bea", "51": "cal"}.get(author, "dan")},
            },
            **kw,
        )

    # a DM: title is the author, icon the avatar; size and time grow with the text
    dispatch(
        "MESSAGE_CREATE",
        msg(
            1,
            "100",
            "hey <:pog:123456789012345678> look",
            attachments=[
                {"filename": "a.png", "content_type": "image/png"},
                {"filename": "b.zip", "content_type": "application/zip"},
            ],
        ),
    )
    n = ws_next(1)
    assert ws_paths[0].startswith("GET /?client=oncord ")
    assert n["title"] == "bea" and n["content"] == "hey :pog: look [picture a.png] [file b.zip]", n["content"]
    assert n["type"] == 1 and n["timeout"] == 3.5 and n["height"] == 100 and n["opacity"] == 1 and n["volume"] == 0.2
    assert (
        n["audioPath"] == "default"
        and n["useBase64Icon"] is True
        and n["icon"] == "AVATAR-50"
        and n["sourceApp"] == "oncord"
    )

    # a group DM with no name: the recipients; a reply
    dispatch("MESSAGE_CREATE", msg(2, "101", "", author="51", embeds=[{}], referenced_message={"id": "1"}))
    n = ws_next(2)
    assert n["title"] == "cal replied in a group with bea" and n["content"] == "(embed)", n

    assert xo.title_of(msg(2, "101"), {"type": 3, "name": "Raid"}) == "bea in Raid"

    # not notified: yourself, a muted DM, @silent, a bot, a server message that doesn't mention you
    before = len(ws_got)
    dispatch("MESSAGE_CREATE", msg(3, "100", author=ME))
    dispatch("MESSAGE_CREATE", msg(4, "102", author="51"))
    dispatch("MESSAGE_CREATE", msg(5, "100", flags=1 << 12))
    BOT = {"id": "60", "username": "bot", "bot": True}
    dispatch("MESSAGE_CREATE", dict(msg(6, "100"), author=BOT))
    dispatch("MESSAGE_CREATE", msg(7, "300", guild_id="9"))
    dispatch("MESSAGE_CREATE", msg(8, "300", "@everyone hi", guild_id="9", mention_everyone=True))  # suppressed
    none_sent(before)

    # a mention of you in a server: names asked from Discord once, in colour
    dispatch(
        "MESSAGE_CREATE",
        msg(
            9,
            "300",
            f"<@{ME}> and <@!51> ask <@&77> in <#301>",
            guild_id="9",
            mentions=[{"id": ME, "username": "me"}],
            mention_roles=["77"],
        ),
    )
    n = ws_next(before + 1)
    assert n["title"] == "bea in #general (Basement)", n["title"]
    assert n["content"] == (
        "<b><color=#7289da>@me</color></b> and <b><color=#7289da>@someone</color></b> ask "
        "<b><color=#ff0000>@mods</color></b> in <b><color=#8a2be2>#memes</color></b>"
    ), n["content"]
    # your role mentioned; the "all messages" channel override; a server whose default is all messages
    dispatch("MESSAGE_CREATE", msg(10, "300", "<@&77>", guild_id="9", mention_roles=["77"]))
    assert ws_next(before + 2)["content"].startswith("<b><color=#ff0000>@mods")
    dispatch("MESSAGE_CREATE", msg(11, "301", "anything", guild_id="9"))
    assert ws_next(before + 3)["title"] == "bea in #memes (Basement)"
    dispatch("MESSAGE_CREATE", msg(12, "400", "x" * 150, guild_id="8"))
    n = ws_next(before + 4)
    assert n["title"] == "bea in #chat (Loud)" and n["timeout"] == 4.7 and n["height"] == 120
    assert asked.count("/guilds/9") == 1 and asked.count("/users/@me/guilds") == 1, asked
    # a partial server with no setting of yours: its default decides, asked once (it's "all messages")
    dispatch("MESSAGE_CREATE", msg(19, "700", "plain", guild_id="7"))
    n = ws_next(before + 5)
    assert n["title"] == "bea in Chatty", n["title"]
    dispatch("MESSAGE_CREATE", msg(20, "700", "again", guild_id="7"))
    ws_next(before + 6)
    assert asked.count("/guilds/7") == 1 and asked.count("/channels/700") == 1, (
        asked
    )  # not found: not asked again at once

    # settings: per kind of channel, fixed timeout, bots
    set_setting(NAME, "serverNotifications", False)
    set_setting(NAME, "dmNotifications", False)
    before = len(ws_got)
    dispatch("MESSAGE_CREATE", msg(13, "400", "x", guild_id="8"))
    dispatch("MESSAGE_CREATE", msg(14, "100"))
    none_sent(before)
    set_setting(NAME, "dmNotifications", True)
    set_setting(NAME, "lengthBasedTimeout", False)
    set_setting(NAME, "timeout", 9)
    set_setting(NAME, "botNotifications", True)
    dispatch("MESSAGE_CREATE", dict(msg(15, "100", "x" * 400), author=BOT))
    n = ws_next(before + 1)
    assert n["timeout"] == 9 and n["height"] == 220 and n["title"] == "bot"
    set_setting(NAME, "serverNotifications", True)

    # calls ringing you, once per call
    dispatch("CALL_CREATE", {"channel_id": "100", "message_id": "900", "ringing": [ME]})
    dispatch("CALL_UPDATE", {"channel_id": "100", "message_id": "900", "ringing": [ME]})
    n = ws_next(before + 2)
    assert n["title"] == "Call from bea" and n["content"] == "Ringing" and n["useBase64Icon"] is False
    none_sent(before + 2)
    dispatch("CALL_UPDATE", {"channel_id": "100", "message_id": "900", "ringing": []})

    # preferUDP: the old UDP packet, with messageType
    set_setting(NAME, "preferUDP", True)
    dispatch("MESSAGE_CREATE", msg(16, "100", "over udp"))
    u = udp_next()
    assert u["content"] == "over udp" and u["messageType"] == 1 and u["type"] == 1 and u["title"] == "bea"
    set_setting(NAME, "preferUDP", False)

    assert plugin_command("XSOverlay", "test").startswith("Test notification sent to XSOverlay (WebSocket")
    assert ws_next(before + 3)["content"] == "oncord test: if you can read this in VR, it works."
    set_setting(NAME, "preferUDP", True)
    assert "UDP, port" in plugin_command("XSOverlay", "test")
    assert udp_next()["title"] == "Hello from oncord!"
    set_setting(NAME, "preferUDP", False)

    # XSOverlay not running: nothing sent, no avatar downloaded
    set_setting(NAME, "webSocketPort", 1)  # nothing listens there
    assert "Couldn't reach XSOverlay's WebSocket on port 1" in plugin_command("XSOverlay", "test")
    fetched = []
    xo.avatar_b64 = lambda user: fetched.append(user) or "x"
    before = len(ws_got)
    dispatch("MESSAGE_CREATE", msg(17, "100", "nobody home"))
    dispatch("MESSAGE_CREATE", msg(18, "100", "still nobody"))
    none_sent(before, 1)
    assert fetched == [] and xo.jobs.empty()
    assert "`test`" in oncord.plugin_command(NAME, "what")

    # a queue that isn't emptied keeps the newest, and a broken notification is logged without its text
    kept, xo.jobs = xo.jobs, queue.Queue(maxsize=3)
    for n in range(5):
        xo.add(n)
    assert [xo.jobs.get_nowait() for _ in range(3)] == [2, 3, 4]
    xo.jobs = kept
    assert kept.maxsize == 100
    lines = []
    xo.log_line = lines.append
    xo.add(lambda: {}["secret text"])
    wait_until(lambda: lines)
    assert "KeyError" in lines[0] and "secret" not in lines[0], lines
    print("XSOverlay ok")


if __name__ == "__main__":
    test_parity_xs_overlay()
