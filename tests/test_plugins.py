# SPDX-License-Identifier: GPL-3.0-or-later
"""The plugins ported from Vencord ideas, through the whole proxy. No network."""

import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import os

os.environ["ONCORD_NO_NATIVE_BRIDGE"] = "1"  # no bridge thread, no live files
import oncord

for plugin in oncord.PLUGINS:  # on from the start here
    if plugin.NAME in ("PlatformIndicators", "QuickCSS", "SilentTyping"):
        plugin.ENABLED_BY_DEFAULT = True
oncord.CONFIG = Path(tempfile.mkdtemp()) / "settings.json"  # never touch your real settings
from helpers import presence, wait_for
from mitmproxy.test import tflow, tutils

import account
import oncord_api
from plugin_commands import set_plugin_setting


def test_plugins():
    P = {p.NAME: p for p in oncord.PLUGINS}
    print(len(P), "plugins:", ", ".join(sorted(P)))
    assert len(P) >= 25

    # everything new is off until you switch it on
    for name in ("ClearURLs", "MessageLogger", "ShowMeYourName", "HideActivities", "KeywordNotify"):
        assert not oncord.is_enabled(P[name], {}), name
    assert oncord.is_enabled(P["SilentTyping"], {})

    ME = "42"
    account.me["id"] = ME
    sent = []  # events pushed to Phoenix
    notes = []  # what notify() was told to show
    oncord_api.hooks["send_event"] = lambda e, d: sent.append((e, d))
    oncord_api.hooks["notify"] = notes.append

    def turn_on(*names):
        oncord.CONFIG.write_text(json.dumps({"plugins": dict.fromkeys(names, True)}))
        import os
        import time

        os.utime(oncord.CONFIG, ns=(time.time_ns(), time.time_ns() + 10**9))

    def send(method, path, body=None):
        """Run a request through the whole proxy; returns (flow, body Discord would get)."""
        f = tflow.tflow()
        f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
        f.request.headers["host"] = "discord.com"
        f.request.content = b""
        if body is not None:
            f.request.headers["content-type"] = "application/json"
            f.request.content = json.dumps(body).encode()
        oncord.request(f)
        out = json.loads(f.request.content) if f.request.content else None
        return f, out

    def answer(path, data, method="GET"):
        """Run a Discord answer through the proxy's response hook; returns the data Phoenix gets."""
        f = tflow.tflow(resp=True)
        f.request = tutils.treq(method=method.encode(), path=path.encode(), host="discord.com", port=443)
        f.request.headers["host"] = "discord.com"
        oncord.request(f)
        f.response = tutils.tresp(status_code=200, content=json.dumps(data).encode())
        f.response.headers["content-type"] = "application/json"
        oncord.response(f)
        return json.loads(f.response.content)

    MSG = "/api/v9/channels/9/messages"

    # outgoing messages
    turn_on(
        "ClearURLs",
        "NoReplyMention",
        "SilentMessages",
        "Unindent",
        "SendTimestamps",
        "TextReplace",
        "AnonymiseFileNames",
        "NoSuperReactions",
    )
    set_plugin_setting("SilentMessages", "silent", True)
    _, b = send(
        "POST",
        MSG,
        {
            "content": "look https://youtu.be/abc?si=TRACK&t=10 and https://x.com/a/status/1?s=20&t=xx "
            "https://shop.com/p?id=5&utm_source=nl&fbclid=1"
        },
    )
    assert b["content"] == "look https://youtu.be/abc?t=10 and https://x.com/a/status/1 https://shop.com/p?id=5", b[
        "content"
    ]
    assert b["flags"] & 4096
    _, b = send("POST", MSG, {"content": "hi", "message_reference": {"message_id": "1"}})
    assert b["allowed_mentions"]["replied_user"] is False
    _, b = send("PATCH", MSG + "/77", {"content": "```py\n    def f():\n        return 1\n```"})
    assert b["content"] == "```py\ndef f():\n    return 1\n```", b["content"]
    P["SendTimestamps"].SETTINGS.set("oncordShortTimestamps", True)
    _, b = send("POST", MSG, {"content": "meet <t:18:30> or <t:9:05:R>"})
    want = int(datetime.now().astimezone().replace(hour=18, minute=30, second=0, microsecond=0).timestamp())
    assert f"<t:{want}:t>" in b["content"] and ":R>" in b["content"] and "<t:9:05" not in b["content"], b["content"]
    # TextReplace rules
    set_plugin_setting("TextReplace", "replacements", "brb => be right back")
    _, b = send("POST", MSG, {"content": "brb, BRB! abrbc"})
    assert b["content"] == "be right back, BRB! abe right backc", b["content"]
    set_plugin_setting("TextReplace", "replacements", "nothing")
    _, b = send("POST", MSG, {"content": "brb"})
    assert b["content"] == "brb", "a rule without => is skipped"
    assert oncord.is_enabled(P["TextReplace"], oncord.settings())
    # file names: same random name in the upload slot and in the message
    _, b1 = send(
        "POST",
        "/api/v9/channels/9/attachments",
        {"files": [{"filename": "IMG_my_house.JPG", "file_size": 5, "id": "0"}]},
    )
    _, b2 = send(
        "POST",
        MSG,
        {"content": "", "attachments": [{"id": "0", "filename": "IMG_my_house.JPG", "uploaded_filename": "x"}]},
    )
    n = b1["files"][0]["filename"]
    assert n.endswith(".JPG") and "house" not in n and b2["attachments"][0]["filename"] == n, (b1, b2)
    f, _ = send("PUT", "/api/v9/channels/9/messages/5/reactions/%F0%9F%91%8D/@me?location=Message&type=1")
    assert "type=0" in f.request.path, f.request.path
    print("outgoing plugins ok")

    # what you see
    turn_on(
        "RevealSpoilers",
        "NoAvatarDecorations",
        "NoNameplates",
        "NoDisplayNameStyles",
        "NoServerTags",
        "NoProfileThemes",
        "HideActivities",
        "NoHangStatus",
        "NoTypingIndicators",
        "ShowMeYourName",
    )
    other = {
        "id": "7",
        "username": "bob1987",
        "global_name": "Bob",
        "avatar_decoration_data": {"asset": "a"},
        "collectibles": {"nameplate": {}},
        "display_name_styles": {"font_id": 3},
        "primary_guild": {"tag": "BEAR"},
    }
    me = {"id": ME, "username": "orqz", "global_name": "Orqz!", "avatar_decoration_data": {"asset": "mine"}}
    msgs = answer(
        MSG,
        [
            {
                "id": "1",
                "channel_id": "9",
                "content": "it was ||the butler||",
                "author": dict(other),
                "attachments": [{"filename": "SPOILER_x.png", "flags": 8}],
            },
            {"id": "2", "channel_id": "9", "content": "mine", "author": dict(me), "attachments": []},
        ],
    )
    a = msgs[0]["author"]
    assert msgs[0]["content"] == "it was the butler" and msgs[0]["attachments"][0] == {"filename": "x.png", "flags": 0}
    assert a["avatar_decoration_data"] is None and a["collectibles"] is None
    assert a["display_name_styles"] == {"font_id": 11, "effect_id": 1, "colors": []}, "PlatformIndicators' plain style"
    assert a["primary_guild"] is None and a["global_name"] == "bob1987 (Bob)", a
    assert msgs[1]["author"] == me, "no plugin touches your own user"
    prof = answer(
        "/api/v9/users/7/profile",
        {"user": dict(other), "user_profile": {"theme_colors": [1, 2], "profile_effect": {"id": "1"}, "bio": "hi"}},
    )
    assert prof["user_profile"]["theme_colors"] is None and prof["user_profile"]["profile_effect"] is None
    mine_prof = answer(f"/api/v9/users/{ME}/profile", {"user": dict(me), "user_profile": {"theme_colors": [1, 2]}})
    assert mine_prof["user_profile"]["theme_colors"] == [1, 2]
    pres = {
        "user": {"id": "7"},
        "status": "online",
        "activities": [
            {"type": 4, "state": "hi"},
            {"type": 0, "name": "Minecraft"},
            {"type": 2, "name": "Spotify"},
            {"type": 6, "name": "Chilling"},
        ],
    }
    for p in oncord.active_plugins():
        oncord._call(p, "on_dispatch", "PRESENCE_UPDATE", pres)
    assert [x["type"] for x in pres["activities"]] == [4], pres
    assert P["NoTypingIndicators"].on_dispatch("TYPING_START", {}) is oncord_api.DROP
    member = {"nick": "Bobby", "user": dict(other)}
    P["ShowMeYourName"].on_dispatch("GUILD_MEMBER_UPDATE", member)
    assert member["nick"] == "Bobby", "ShowMeYourName only changes message names"
    P["ShowMeYourName"].on_dispatch("GUILD_MEMBER_UPDATE", member)
    assert member["nick"] == "Bobby"
    ready = {"user": dict(me), "users": [dict(other)]}
    P["ShowMeYourName"].on_dispatch("READY", ready)
    assert ready["user"]["global_name"] == "Orqz!" and ready["users"][0]["global_name"] == "Bob"
    print("display plugins ok")

    # blocked users
    nb = P["NoBlockedMessages"]
    nb.on_dispatch("READY", {"relationships": [{"id": "66", "type": 2}, {"id": "7", "type": 1}]})
    assert nb.on_dispatch("MESSAGE_CREATE", {"author": {"id": "66"}}) is oncord_api.DROP
    assert nb.on_dispatch("MESSAGE_CREATE", {"author": {"id": "7"}}) is not oncord_api.DROP
    lst = [{"author": {"id": "66"}}, {"author": {"id": "7"}}]
    assert nb.on_response(type("R", (), {"oncord_path": "/channels/9/messages"})(), lst) and len(lst) == 1
    nb.on_dispatch("RELATIONSHIP_REMOVE", {"id": "66", "type": 2})
    assert nb.on_dispatch("MESSAGE_CREATE", {"author": {"id": "66"}}) is not oncord_api.DROP
    print("blocked ok")

    # message logger (Vencord's messageLogger)
    ml = P["MessageLogger"]
    turn_on("MessageLogger")
    import oncord_guilds  # where a channel is (core feeds it every event)

    oncord_guilds.on_dispatch(
        "READY", {"guilds": [{"id": "500", "channels": [{"id": "9"}, {"id": "300", "parent_id": "310"}]}]}
    )
    ml.on_dispatch(
        "MESSAGE_CREATE",
        {
            "id": "100",
            "channel_id": "9",
            "content": "secret",
            "author": {"id": "7"},
            "attachments": [{"id": "a1", "filename": "x.png"}, {"id": "a2", "filename": "y.png"}],
        },
    )
    ml.on_dispatch("MESSAGE_CREATE", {"id": "101", "channel_id": "9", "content": "my own", "author": {"id": ME}})
    ml.on_dispatch(
        "MESSAGE_CREATE", {"id": "102", "channel_id": "9", "content": "beep", "author": {"id": "8", "bot": True}}
    )
    # edits: old versions above, greyed (subtext), each "(edited)", oldest first
    upd = {
        "id": "100",
        "channel_id": "9",
        "content": "edited",
        "edited_timestamp": "T1",
        "attachments": [{"id": "a2", "filename": "y.png"}],
    }
    assert ml.on_dispatch("MESSAGE_UPDATE", upd) and upd["content"] == "-# secret (edited)\nedited", upd
    assert [x["id"] for x in upd["attachments"]] == ["a2", "a1"], "a removed attachment stays (logDeletedAttachments)"
    upd2 = {"id": "100", "channel_id": "9", "content": "again\nline 2", "edited_timestamp": "T2"}
    ml.on_dispatch("MESSAGE_UPDATE", upd2)
    assert upd2["content"] == "-# secret (edited)\n-# edited (edited)\nagain\nline 2", upd2
    embed = {"id": "100", "channel_id": "9", "content": "again\nline 2", "embeds": []}  # unfurl: same text
    assert ml.on_dispatch("MESSAGE_UPDATE", embed) and embed["content"] == upd2["content"], "history must survive"
    assert "secret" in "".join(ml.history_pages("100")) and "3 versions" in "".join(ml.history_pages("100"))
    # deletes: kept, marked, with their edit history; ignoreBots is on by default
    sent.clear()
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "100", "channel_id": "9"}) is oncord_api.DROP
    assert sent[0][0] == "MESSAGE_UPDATE" and sent[0][1]["content"] == upd2["content"] + "\n-# 🗑️ deleted", sent
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "102", "channel_id": "9"}) is not oncord_api.DROP, "bots are ignored"
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "999", "channel_id": "9"}) is not oncord_api.DROP, "unknown: pass on"
    # an edit of your own: logged, but not written in the message, whose edit box would post it
    mine = {"id": "101", "channel_id": "9", "content": "my own, again"}
    ml.on_dispatch("MESSAGE_UPDATE", mine)
    assert mine["content"] == "my own, again" and "my own" in "".join(ml.history_pages("101")), mine
    # your own messages are logged too (ignoreSelf is off by default, like Vencord)
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "101", "channel_id": "9"}) is oncord_api.DROP
    # ephemeral messages are never kept
    ml.on_dispatch(
        "MESSAGE_CREATE", {"id": "103", "channel_id": "9", "content": "only you", "flags": 64, "author": {"id": "7"}}
    )
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "103", "channel_id": "9"}) is not oncord_api.DROP
    ml.on_dispatch("MESSAGE_CREATE", {"id": "104", "channel_id": "9", "content": "x", "author": {"id": "7"}})
    bulk = {"ids": ["104", "555"]}
    assert ml.on_dispatch("MESSAGE_DELETE_BULK", bulk) and bulk["ids"] == ["555"]

    # loading the channel again: history back, deleted messages back in place
    class Req:
        oncord_path = "/channels/9/messages"
        query = {}

    page = [
        {"id": "105", "channel_id": "9", "content": "new", "author": {"id": "7"}},
        {"id": "99", "channel_id": "9", "content": "old", "author": {"id": "7"}},
    ]
    assert ml.on_response(Req(), page)
    assert [m["id"] for m in page] == ["105", "104", "101", "100", "99"], [m["id"] for m in page]
    assert page[3]["content"].endswith("🗑️ deleted") and "secret" in page[3]["content"]
    older = type("R", (), {"oncord_path": "/channels/9/messages", "query": {"before": "50"}})()
    old_page = [{"id": "40", "channel_id": "9", "content": "ancient", "author": {"id": "7"}}]
    assert not ml.on_response(older, old_page) and len(old_page) == 1, "deleted messages only go in their own page"
    # normalizeNonce: someone else's message can't replace an old one through its nonce
    fake = {"id": "106", "channel_id": "9", "content": "", "nonce": "99", "author": {"id": "7"}}
    assert ml.on_dispatch("MESSAGE_CREATE", fake) and "nonce" not in fake
    mine = {"id": "107", "channel_id": "9", "content": "hi", "nonce": "99", "author": {"id": ME}}
    assert not ml.on_dispatch("MESSAGE_CREATE", mine) and mine["nonce"] == "99"
    # Clear Message History / Clear Message Log
    sent.clear()
    assert ml.clear(["100"]) == 1
    assert sent == [("MESSAGE_DELETE", {"id": "100", "channel_id": "9", "guild_id": "500"})], sent
    assert ml.clear(ml.logged(lambda m: m["channel_id"] == "9")) == 2
    assert ml.clear(ml.logged(lambda m: True)) == 0

    # settings, Vencord's names and defaults, changed the way the settings page does
    def ml_set(key, value):
        return set_plugin_setting("MessageLogger", key, value)

    listed = [r[1] for r in oncord.plugin_setting_rows() if r[0] == "MessageLogger"]
    assert "ignoreBots" in listed and ml.SETTINGS.store.ignoreBots is True
    assert "deleteStyle" in listed, "the native side draws it"
    ml_set("ignoreBots", "off")
    ml_set("logEdits", "maybe")
    assert ml.SETTINGS.store.logEdits is True, "not on or off: refused"
    ml_set("deleteStyle", "overlay")
    assert ml.SETTINGS.store.deleteStyle == "overlay" and ml.SETTINGS.store.ignoreBots is False
    assert oncord.is_enabled(P["MessageLogger"], oncord.settings()), "a setting must not toggle the plugin"
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "102", "channel_id": "9"}) is oncord_api.DROP, "bots logged now"
    ml_set("ignoreSelf", "on")
    ml.on_dispatch("MESSAGE_CREATE", {"id": "110", "channel_id": "9", "content": "me", "author": {"id": ME}})
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "110", "channel_id": "9"}) is not oncord_api.DROP
    ml_set("ignoreChannels", "310, 77")  # a category: its channels too
    ml.on_dispatch("MESSAGE_CREATE", {"id": "111", "channel_id": "300", "content": "t", "author": {"id": "7"}})
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "111", "channel_id": "300"}) is not oncord_api.DROP
    ml_set("ignoreGuilds", "500")
    ml.on_dispatch("MESSAGE_CREATE", {"id": "112", "channel_id": "9", "content": "t", "author": {"id": "7"}})
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "112", "channel_id": "9"}) is not oncord_api.DROP
    ml_set("ignoreGuilds", "")
    ml_set("ignoreUsers", "7")
    ml.on_dispatch("MESSAGE_CREATE", {"id": "113", "channel_id": "9", "content": "t", "author": {"id": "7"}})
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "113", "channel_id": "9"}) is not oncord_api.DROP
    ml_set("ignoreUsers", "")
    ml_set("inlineEdits", "off")
    ml.on_dispatch("MESSAGE_CREATE", {"id": "114", "channel_id": "9", "content": "one", "author": {"id": "7"}})
    u = {"id": "114", "channel_id": "9", "content": "two"}
    ml.on_dispatch("MESSAGE_UPDATE", u)
    assert u["content"] == "two" and "one" in "".join(ml.history_pages("114")), "logged, shown only in the history"
    ml_set("logEdits", "off")
    u = {"id": "114", "channel_id": "9", "content": "three"}
    ml.on_dispatch("MESSAGE_UPDATE", u)
    assert u["content"] == "three" and "2 versions" in "".join(ml.history_pages("114")), (
        "logEdits off: no new version logged"
    )
    ml_set("logDeletes", "off")
    ml.on_dispatch("MESSAGE_CREATE", {"id": "115", "channel_id": "9", "content": "t", "author": {"id": "7"}})
    assert ml.on_dispatch("MESSAGE_DELETE", {"id": "115", "channel_id": "9"}) is not oncord_api.DROP
    # the same settings in the native page's state file, and changed from it
    import oncord_native

    rows = oncord.plugin_setting_rows()
    assert (
        "CallTimer",
        "format",
        "select",
        "stopwatch",
        "Format",
        "How the time is written",
        P["CallTimer"].SETTINGS.defs["format"]["options"],
    ) in rows
    assert [r for r in rows if r[1] == "deleteStyle"], "the native side draws it"
    oncord_native.DIR = Path(tempfile.mkdtemp())
    oncord_native.STATE = oncord_native.DIR / "native-state.txt"
    oncord_native.REQUESTS = oncord_native.DIR / "native-requests.txt"
    oncord_native.write_state()
    state = oncord_native.STATE.read_text(encoding="utf-8").splitlines()
    assert (
        "%CallTimer\tformat\tselect\tstopwatch\tFormat\tHow the time is written\t"
        "stopwatch=Stopwatch: 1d 02:03:04|human=Words: 1d 2h 3m 4s"
    ) in state
    assert (
        "%MessageLogger\tlogDeletes\tbool\t0\tKeep deleted messages\tLeaves deleted messages where they were\t" in state
    )
    oncord_native.REQUESTS.write_text(
        "%MessageLogger\tlogDeletes\t1\n%MessageLogger\tdeleteStyle\tnonsense\n!MessageLogger\tclear\n"
    )
    assert oncord_native.apply_requests()
    assert ml.SETTINGS.store.logDeletes is True and ml.SETTINGS.store.deleteStyle == "overlay"
    for k in ("ignoreSelf", "ignoreChannels", "inlineEdits", "logEdits", "deleteStyle", "ignoreBots"):
        ml_set(
            k,
            {
                "ignoreSelf": "off",
                "ignoreChannels": "",
                "inlineEdits": "on",
                "logEdits": "on",
                "deleteStyle": "text",
                "ignoreBots": "on",
            }[k],
        )
    print("message logger ok")

    # notices
    rn = P["RelationshipNotifier"]
    turn_on("RelationshipNotifier")
    rn.on_dispatch(
        "READY",
        {
            "users": [{"id": "7", "username": "bob1987", "global_name": "Bob"}],
            "relationships": [{"id": "7", "type": 1}, {"id": "8", "type": 1, "user": {"id": "8", "username": "amy"}}],
            "guilds": [{"id": "500", "properties": {"name": "Gaymer Bears"}}, {"id": "501", "name": "Old"}],
            "private_channels": [{"id": "900", "type": 3, "name": "squad"}],
        },
    )
    notes.clear()
    rn.on_dispatch("RELATIONSHIP_REMOVE", {"id": "7", "type": 1})
    assert notes == ["bob1987 unfriended you."], notes
    send("DELETE", "/api/v9/users/@me/relationships/8")  # you unfriend amy yourself
    rn.on_dispatch("RELATIONSHIP_REMOVE", {"id": "8", "type": 1})
    rn.on_dispatch("GUILD_DELETE", {"id": "500", "unavailable": True})  # outage, not a kick
    send("DELETE", "/api/v9/users/@me/guilds/501")
    rn.on_dispatch("GUILD_DELETE", {"id": "501"})
    assert len(notes) == 1, notes
    rn.on_dispatch("GUILD_DELETE", {"id": "500"})
    rn.on_dispatch("CHANNEL_DELETE", {"id": "900", "type": 3})
    assert (
        notes[1] == "You're out of the server Gaymer Bears (kicked, banned or it was deleted)." and "squad" in notes[2]
    ), notes

    kn = P["KeywordNotify"]
    turn_on("KeywordNotify")
    set_plugin_setting("KeywordNotify", "words", "phoenix")
    assert kn.keywords() == ["phoenix"]
    notes.clear()
    kn.on_dispatch(
        "MESSAGE_CREATE",
        {
            "id": "5",
            "channel_id": "9",
            "guild_id": "500",
            "content": "Phoenix is fast",
            "author": {"id": "7", "username": "bob1987"},
        },
    )
    kn.on_dispatch("MESSAGE_CREATE", {"id": "6", "channel_id": "9", "content": "phoenixes", "author": {"id": "7"}})
    kn.on_dispatch("MESSAGE_CREATE", {"id": "7", "channel_id": "9", "content": "phoenix", "author": {"id": ME}})
    assert notes == ["bob1987 wrote phoenix: Phoenix is fast"], notes  # the channel's name isn't known here
    assert oncord.is_enabled(P["KeywordNotify"], oncord.settings()), "a setting must not toggle the plugin"
    print("notifiers ok")

    def cdn(path):
        f = tflow.tflow()
        f.request = tutils.treq(method=b"GET", path=path.encode(), host="cdn.discordapp.com", port=443)
        f.request.headers["host"] = "cdn.discordapp.com"
        oncord.request(f)
        return f

    assert cdn("/avatars/7/abc.png").response is None, "avatars come from Discord"
    assert cdn("/attachments/9/1/cat.png").response is None

    # presence plugins: they change what Phoenix sends on the gateway
    class Msg:
        def __init__(self, payload):
            self.content = json.dumps(payload).encode()

    def phoenix_sends(op, d):
        m = Msg({"op": op, "d": d})
        oncord.on_client_message(m)
        return json.loads(m.content)["d"]

    GAME = {"name": "Minecraft", "type": 0}
    SONG = {"name": "Spotify", "type": 2}
    CUSTOM = {"name": "Custom Status", "type": 4, "state": "hi"}

    def pres(status="online", acts=(GAME, SONG, CUSTOM), **kw):
        return presence(status, acts, **kw)

    turn_on()
    assert phoenix_sends(3, pres()) == pres(), "nothing on: unchanged"
    assert oncord.LAST_PRESENCE == pres()
    turn_on("GameActivityToggle")
    set_plugin_setting("GameActivityToggle", "showCurrentGame", False)
    assert phoenix_sends(3, pres())["activities"] == [SONG, CUSTOM]
    ident = phoenix_sends(2, {"token": "x", "presence": pres()})
    assert ident["presence"]["activities"] == [SONG, CUSTOM] and ident["token"] == "x"
    assert phoenix_sends(1, {"x": 1}) == {"x": 1}  # heartbeats etc. untouched

    turn_on("IgnoreActivities")
    set_plugin_setting("IgnoreActivities", "namesList", "minecraft")
    assert phoenix_sends(3, pres())["activities"] == [SONG, CUSTOM]
    assert phoenix_sends(3, pres(acts=[{"name": "Celeste", "type": 0}]))["activities"] == [
        {"name": "Celeste", "type": 0}
    ]
    set_plugin_setting("IgnoreActivities", "namesList", "")
    assert phoenix_sends(3, pres()) == pres()

    turn_on("CustomRPC")
    assert phoenix_sends(3, pres()) == pres(), "no activity set yet"
    set_plugin_setting("CustomRPC", "appName", "Hollow Knight")
    set_plugin_setting("CustomRPC", "details", "Path of Pain")
    set_plugin_setting("CustomRPC", "type", "listening")
    a = phoenix_sends(3, pres())["activities"]
    assert a[0] == {
        "application_id": "0",
        "name": "Hollow Knight",
        "type": 2,
        "details": "Path of Pain",
        "flags": 1,
    } and a[1:] == [GAME, SONG, CUSTOM], a
    set_plugin_setting("CustomRPC", "timestampMode", 3)
    set_plugin_setting("CustomRPC", "startTime", 1_700_000_000_000)
    assert "start" in phoenix_sends(3, pres(acts=[]))["activities"][0]["timestamps"]
    set_plugin_setting("CustomRPC", "type", "eating")
    assert phoenix_sends(3, pres(acts=[]))["activities"][0]["type"] == 2, "refused"
    set_plugin_setting("CustomRPC", "enablePresence", False)
    assert phoenix_sends(3, pres(acts=[])) == pres(acts=[])

    turn_on("AutoDndWhilePlaying")
    assert phoenix_sends(3, pres())["status"] == "dnd"
    assert phoenix_sends(3, pres(acts=[SONG]))["status"] == "online"
    assert phoenix_sends(3, pres("idle"))["status"] == "dnd"  # Vencord: any status but invisible

    turn_on("CustomIdle")
    set_plugin_setting("CustomIdle", "idleTimeout", 0)
    phoenix_sends(3, pres("dnd"))
    away = phoenix_sends(3, pres("idle", afk=True, since=123))
    assert away["status"] == "dnd" and away["afk"] is True and away["since"] == 0, away
    assert phoenix_sends(3, pres("idle"))["status"] == "idle", "picking Idle yourself still works"
    set_plugin_setting("CustomIdle", "idleTimeout", 30)
    P["CustomIdle"]._allow_idle = True
    assert phoenix_sends(3, pres("idle", afk=True, since=1))["status"] == "idle", "delay over"
    assert phoenix_sends(3, pres("online"))["status"] == "online" and not P["CustomIdle"]._allow_idle
    if P["CustomIdle"]._timer:
        P["CustomIdle"]._timer.cancel()
    set_plugin_setting("CustomIdle", "idleTimeout", 0)
    turn_on()
    oncord.resend_presence()  # no gateway open: does nothing, doesn't crash
    print("presence plugins ok")

    # second batch
    def gw(event, data):
        """Run a gateway event through the shared server view and every active plugin's on_dispatch."""
        oncord_guilds.on_dispatch(event, data)
        for pl in oncord.active_plugins():
            oncord._call(pl, "on_dispatch", event, data)
        return data

    turn_on("ILoveSpam")
    m = gw(
        "MESSAGE_CREATE",
        {
            "id": "1",
            "channel_id": "2",
            "content": "x",
            "author": {"id": "9", "username": "spam", "public_flags": (1 << 20) | 64},
        },
    )
    assert m["author"]["public_flags"] == 64

    turn_on("EditUsers")
    set_plugin_setting("EditUsers", "nameList", "9 = Big Bob")
    m = gw(
        "MESSAGE_CREATE",
        {
            "author": {"id": "9", "username": "bob", "global_name": "Bob"},
            "member": {"user": {"id": "9", "username": "bob"}, "roles": [], "nick": None},
        },
    )
    assert m["author"]["global_name"] == "Big Bob" and m["member"]["nick"] == "Big Bob", m
    set_plugin_setting("EditUsers", "nameList", "")
    assert not P["EditUsers"].users()

    turn_on("FakeProfileThemes")
    hidden = " " + "".join(chr(0xE0000 + ord(c)) for c in "[#ff0000,#00ff00]")
    prof = answer(
        "/api/v9/users/9/profile",
        {
            "user": {"id": "9", "username": "x", "bio": "hi" + hidden},
            "user_profile": {"bio": "hi" + hidden, "theme_colors": None, "accent_color": None},
        },
    )
    assert prof["user_profile"]["theme_colors"] == [0xFF0000, 0x00FF00], prof

    turn_on("VcNarrator")
    vn = P["VcNarrator"]
    spoken = []
    vn.say = spoken.append
    oncord_api.api = lambda m, path, body=None, timeout=10: (404, None)  # asked for the channel's name
    gw(
        "READY",
        {
            "session_id": "s",
            "user": {"id": ME},
            "guilds": [
                {
                    "id": "g",
                    "voice_states": [{"user_id": ME, "channel_id": "vc", "session_id": "s"}],
                    "members": [{"user": {"id": "7", "username": "luke", "global_name": "Luke"}}],
                }
            ],
        },
    )
    gw("VOICE_STATE_UPDATE", {"user_id": "7", "channel_id": "vc", "session_id": "t"})
    gw("VOICE_STATE_UPDATE", {"user_id": "7", "channel_id": "other", "session_id": "t"})
    gw("VOICE_STATE_UPDATE", {"user_id": "8", "channel_id": "other", "session_id": "u"})
    assert wait_for(lambda: len(spoken) == 2), spoken  # the second waits for the channel's name
    assert spoken == ["luke came in", "luke switched to another channel"], spoken

    calls = []
    oncord_api.api = lambda m, path, body=None, timeout=10: (calls.append((m, path, body)), (200, {}))[1]
    turn_on("NewGuildSettings")
    ng = P["NewGuildSettings"]
    ng.api = oncord_api.api
    import threading as _t

    answer("/api/v9/invites/abc", {"guild_id": "555", "guild": {"id": "555"}}, method="POST")
    for th in _t.enumerate():
        if th is not _t.current_thread() and th.daemon and th.name.startswith("Thread"):
            th.join(2)
    assert ("PATCH", "/users/@me/guilds/555/settings", ng.settings_body()) in calls, calls

    turn_on("ReadAllNotifications")
    ra = P["ReadAllNotifications"]
    ra.api = oncord_api.api
    calls.clear()
    sent.clear()
    oncord_api.hooks["send_event"] = lambda e, d: sent.append((e, d))
    gw(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [
                {
                    "id": "g",
                    "channels": [
                        {"id": "c1", "type": 0, "last_message_id": "20"},
                        {"id": "c2", "type": 0, "last_message_id": "5"},
                    ],
                }
            ],
            "private_channels": [{"id": "d1", "type": 1, "last_message_id": "30"}],
            "read_state": {
                "entries": [{"id": i, "last_message_id": m} for i, m in (("c1", "10"), ("c2", "5"), ("d1", "1"))]
            },
        },
    )
    ra.SETTINGS.set("includeDMs", True)
    assert sorted(c for c, _ in ra.unread()) == ["c1", "d1"]
    assert "2 channels" in ra.read_all(ra.unread())
    assert calls[0][1] == "/read-states/ack-bulk" and len(calls[0][2]["read_states"]) == 2
    assert sum(1 for e, _ in sent if e == "MESSAGE_ACK") == 2
    assert ra.unread() == [] and ra.ask_all("g") == "Nothing unread."

    turn_on("FriendInvites")
    fi = P["FriendInvites"]
    fi.api = lambda m, p, b=None: (200, {"code": "abc", "uses": 0, "max_uses": 5, "expires_at": "2026-12-25T00"})
    fi.copy_text = lambda text: False
    assert "discord.gg/abc" in fi.menu_make(ME, "0")

    turn_on("Decor")
    dc = P["Decor"]
    dc.known["9"] = ["a_deadbeef", 9e18]
    m = gw("MESSAGE_CREATE", {"author": {"id": "9", "username": "x", "avatar_decoration_data": None}})
    assert m["author"]["avatar_decoration_data"]["asset"] == "a_deadbeef"
    real = {"asset": "a_real", "sku_id": "123"}
    m = gw("MESSAGE_CREATE", {"author": {"id": "9", "username": "x", "avatar_decoration_data": dict(real)}})
    assert m["author"]["avatar_decoration_data"]["asset"] == "a_deadbeef", (
        "Decor's decoration wins over a real one (Vencord)"
    )
    dc.pictures.kept[dc.CDN_URL + "a_deadbeef.png"] = b"\x89PNG\r\n\x1a\nfake"
    sku = m["author"]["avatar_decoration_data"]["sku_id"]
    r = cdn(f"/media/v1/collectibles-shop/{sku}/animated").response
    assert r is not None and r.content == b"\x89PNG\r\n\x1a\nfake"
    assert cdn("/avatar-decoration-presets/a_other.png").response is None
    turn_on()
    print("second batch ok")
    print("ALL PLUGIN TESTS PASSED")


if __name__ == "__main__":
    test_plugins()
