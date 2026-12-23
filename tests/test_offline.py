# SPDX-License-Identifier: GPL-3.0-or-later
"""Plugins and the gateway codec, no network."""

import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import os

os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
import oncord  # loads plugins

for plugin in oncord.PLUGINS:  # on from the start here
    if plugin.NAME in ("PlatformIndicators", "QuickCSS", "SilentTyping"):
        plugin.ENABLED_BY_DEFAULT = True
import connections_page

connections_page.hooks["native_page"] = lambda: False  # tests use the fallback page
import tempfile

oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"  # never read your real settings
from compression import zstd
from mitmproxy.test import tflow, tutils


def test_offline():
    names = [p.NAME for p in oncord.PLUGINS]
    assert {"SilentTyping", "NoTrack", "PlatformIndicators"} <= set(names) and len(names) >= 25, names

    def req(method, path):
        f = tflow.tflow()
        f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
        f.request.headers["host"] = "discord.com"
        oncord.request(f)
        return f

    assert req("POST", "/api/v9/channels/123/typing").response.status_code == 204, "typing not blocked"
    assert req("POST", "/api/v9/channels/123/messages").response is None, "messages must pass"
    assert req("POST", "/api/v9/science").response.status_code == 204, "science not blocked"
    assert req("POST", "/api/v9/metrics/v2").response.status_code == 204
    assert req("GET", "/api/v9/users/@me").response is None
    print("http plugins ok")

    pi = next(p for p in oncord.PLUGINS if p.NAME == "PlatformIndicators")
    ready = {
        "merged_presences": {
            "friends": [
                {
                    "user_id": "1",
                    "status": "online",
                    "client_status": {"desktop": "online", "mobile": "online"},
                    "activities": [],
                },
                {
                    "user_id": "2",
                    "status": "idle",
                    "client_status": {"web": "idle"},
                    "activities": [
                        {"type": 4, "name": "Custom Status", "state": "eating"},
                        {"type": 0, "name": "Minecraft"},
                    ],
                },
            ],
            "guilds": [[{"user_id": "3", "status": "dnd", "client_status": {"mobile": "dnd"}}]],
        }
    }
    pi.on_dispatch("READY", dict(ready, private_channels=[{"id": "50", "type": 1, "recipient_ids": ["2"]}]))
    assert pi.devices["1"] == {"desktop": "online", "mobile": "online"} and pi.devices["3"] == {"mobile": "dnd"}
    assert ready["merged_presences"]["friends"][1]["activities"][0]["state"] == "eating"  # events unchanged
    lst = {
        "ops": [
            {
                "op": "SYNC",
                "items": [
                    {
                        "member": {
                            "user": {"id": "4"},
                            "presence": {"status": "online", "client_status": {"desktop": "online"}, "activities": []},
                        }
                    }
                ],
            }
        ]
    }
    pi.on_dispatch("GUILD_MEMBER_LIST_UPDATE", lst)
    assert pi.devices["4"] == {"desktop": "online"}, pi.devices
    pi.on_dispatch("PRESENCE_UPDATE", {"user": {"id": "1"}, "status": "offline", "client_status": {}})
    assert pi.devices["1"] == {}
    assert (
        "50\tweb:idle" in pi.lines()
        and "4\tdesktop:online" in pi.lines()
        and not any(line.startswith("1\t") for line in pi.lines())
    )
    # plain users get the plain style, so Phoenix draws them with DisplayName; styled ones keep theirs
    users = {
        "users": [
            {"id": "5", "username": "a", "display_name_styles": None},
            {"id": "6", "username": "b", "display_name_styles": {"font_id": 6, "effect_id": 5, "colors": [1]}},
        ]
    }
    assert pi.on_dispatch("READY", users) is True
    assert users["users"][0]["display_name_styles"] == {"font_id": 11, "effect_id": 1, "colors": []}
    assert users["users"][1]["display_name_styles"]["font_id"] == 6
    assert not pi.on_dispatch("PRESENCE_UPDATE", {"user": {"id": "1"}, "status": "online", "client_status": {}})
    print("platform indicators ok")

    # codec: what Discord sends -> our proxy -> what Phoenix decodes
    msgs = [
        json.dumps({"op": 10, "d": {"heartbeat_interval": 41250}}).encode(),
        json.dumps(
            {
                "op": 0,
                "t": "PRESENCE_UPDATE",
                "s": 2,
                "d": {"user": {"id": "9"}, "status": "online", "client_status": {"mobile": "online"}, "activities": []},
            }
        ).encode(),
        json.dumps({"op": 11}).encode(),
    ]
    for kind in ("zstd-stream", "zlib-stream", None):
        # fake Discord compressor
        if kind == "zlib-stream":
            c = zlib.compressobj()
            wire = [c.compress(m) + c.flush(zlib.Z_SYNC_FLUSH) for m in msgs]
            d = zlib.decompressobj()

            def client(b):
                return d.decompress(b)
        elif kind == "zstd-stream":
            c = zstd.ZstdCompressor()
            wire = [c.compress(m, mode=c.FLUSH_BLOCK) for m in msgs]
            d = zstd.ZstdDecompressor()

            def client(b):
                return d.decompress(b)
        else:
            wire = list(msgs)

            def client(b):
                return b

        gw = oncord.GatewayStream(kind)
        got = []
        for w in wire:
            text = gw.decode(w)
            p = json.loads(text)
            if p.get("op") == 0:
                for pl in oncord.PLUGINS:
                    pl_fn = getattr(pl, "on_dispatch", None)
                    if pl_fn:
                        pl_fn(p["t"], p["d"])
                p["d"]["oncord"] = "📱"  # a change made by the proxy
                text = json.dumps(p).encode()
            got.append(json.loads(client(gw.encode(text))))
        assert got[0]["op"] == 10 and got[2]["op"] == 11
        assert got[1]["d"]["oncord"] == "📱" and got[1]["d"]["client_status"] == {"mobile": "online"}, got[1]
        print("codec ok:", kind)
    # live toggles: switching a plugin off in settings.json works without a restart
    import time

    tmp = Path(tempfile.mkdtemp()) / "settings.json"
    oncord.CONFIG = tmp
    tmp.write_text(json.dumps({"plugins": {"SilentTyping": False}}))
    assert req("POST", "/api/v9/channels/123/typing").response is None, "disabled plugin still ran"
    assert req("POST", "/api/v9/science").response.status_code == 204, "other plugins must stay on"
    time.sleep(0.01)
    tmp.write_text(json.dumps({"plugins": {"SilentTyping": True}}))
    os.utime(tmp, ns=(time.time_ns(), time.time_ns() + 10**9))
    assert req("POST", "/api/v9/channels/123/typing").response.status_code == 204, "re-enable not picked up"
    print("live toggles ok")

    print("ALL OFFLINE TESTS PASSED")


if __name__ == "__main__":
    test_offline()
