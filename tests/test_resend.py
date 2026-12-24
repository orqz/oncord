# SPDX-License-Identifier: GPL-3.0-or-later
"""Messages that plugins send Phoenix again also pass the plugins that change how people look. Otherwise a
fetched one would bring back the server tags that NoServerTags hides."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from parity_common import ME, P, answer, dispatch, turn_on

import gateway
import injector
import logs
import nested_people
import oncord
import oncord_api
import oncord_guilds

TAG = {"tag": "SCUG", "identity_guild_id": "3", "identity_enabled": True, "badge": "b"}
LOOKS = {
    "primary_guild": TAG,
    "clan": TAG,
    "collectibles": {"nameplate": {}},
    "avatar_decoration_data": {"asset": "a"},
    "display_name_styles": {"font_id": 3},
}
# not None: Phoenix would keep the tag or style it cached
NO_TAG, PLAIN = P["NoServerTags"].NO_TAG, P["NoDisplayNameStyles"].PLAIN
EMPTY = dict(dict.fromkeys(LOOKS), primary_guild=NO_TAG, clan=NO_TAG, display_name_styles=PLAIN)
GONE = ("NoServerTags", "NoNameplates", "NoAvatarDecorations", "NoDisplayNameStyles")


def message(uid="7", mid="1", **more):
    return {
        "id": mid,
        "channel_id": "5",
        "content": "x",
        "attachments": [{"id": "9"}],
        "author": dict(copy.deepcopy(LOOKS), id=uid, username="bob", global_name="Bob"),
        "mentions": [dict(copy.deepcopy(LOOKS), id="8", username="al")],
        **more,
    }


def reaches_phoenix(event, data):
    """What Phoenix gets when a plugin calls send_event."""
    got = []
    kept, injector._send_event = injector._send_event, lambda e, d: got.append(d)
    try:
        gateway.send_plugin_event(event, data)
    finally:
        injector._send_event = kept
    (out,) = got
    return out


def test_a_resend_brings_nothing_back():
    turn_on(*GONE)
    out = reaches_phoenix("MESSAGE_UPDATE", message(guild_id="3"))
    assert out["id"] == "1" and out["guild_id"] == "3"
    for user in (out["author"], out["mentions"][0]):
        assert {k: user[k] for k in LOOKS} == EMPTY, user


def test_a_profile_goes_past_them_too():
    """Phoenix keeps the user of a profile it opens, also after a restart."""

    def opened():
        person = message()["author"]
        return answer(
            "/api/v9/users/7/profile",
            {
                "user": person,
                "user_profile": {"bio": ""},
                "mutual_friends": [dict(person, id="8", display_name_styles=None)],
                "guild_member": {
                    "user": dict(person),
                    "nick": "B",
                    "avatar_decoration_data": {"asset": "a"},
                    "roles": [],
                },
            },
        )

    def people(p):
        return p["user"], p["guild_member"]["user"], p["mutual_friends"][0]

    turn_on(*GONE)
    p = opened()
    assert all({k: user[k] or None for k in LOOKS} == EMPTY for user in people(p)[:2]), p
    assert people(p)[2]["primary_guild"] == NO_TAG
    assert p["guild_member"]["avatar_decoration_data"] is None
    turn_on("PlatformIndicators", "NoDisplayNameStyles")
    for user in people(opened()):
        assert user["display_name_styles"] == P["PlatformIndicators"].PLAIN_STYLE, "no style: no device icons"
    turn_on("PlatformIndicators")
    styles = [user["display_name_styles"] for user in people(opened())]
    assert styles == [LOOKS["display_name_styles"]] * 2 + [P["PlatformIndicators"].PLAIN_STYLE]
    turn_on("PlatformIndicators", "NoDisplayNameStyles")
    (m,) = answer("/api/v9/channels/5/messages", [message()])
    assert m["author"]["display_name_styles"] == P["PlatformIndicators"].PLAIN_STYLE


def test_server_of_a_channel_ready_left_out():
    """Phoenix names the server when it opens a channel (op 37); READY and message lists don't."""
    turn_on()
    oncord_guilds.on_dispatch("READY", {"user": {"id": ME}, "guilds": [{"id": "30", "data_mode": "partial"}]})
    assert "guild_id" not in reaches_phoenix("MESSAGE_UPDATE", message())
    ask = {"op": 37, "d": {"subscriptions": {"30": {"typing": True, "channels": {"5": [[0, 99]]}}, "31": None}}}
    frame = SimpleNamespace(content=json.dumps(ask).encode())
    gateway.on_client_message(frame)
    assert json.loads(frame.content) == ask
    kept = message()
    assert reaches_phoenix("MESSAGE_UPDATE", kept)["guild_id"] == "30" and "guild_id" not in kept
    assert reaches_phoenix("MESSAGE_CREATE", message(guild_id="9"))["guild_id"] == "9"
    oncord_guilds.reset()


def test_plugins_use_it():
    """parity_common puts its own send_event in the hooks, so look at how oncord fills them."""
    source = (Path(oncord.__file__)).read_text(encoding="utf-8")
    assert "oncord_api.hooks.update(\n        send_event=gateway.send_plugin_event," in source


def test_only_what_is_on():
    turn_on()
    original = message()
    assert reaches_phoenix("MESSAGE_UPDATE", original) == original
    turn_on("NoServerTags")
    out = reaches_phoenix("MESSAGE_UPDATE", original)
    assert out["author"]["primary_guild"] == NO_TAG and out["author"]["collectibles"], "only the plugins that are on"
    assert original == message(), "the plugin's own copy stays as it was"
    assert reaches_phoenix("MESSAGE_UPDATE", message(uid=ME))["author"]["primary_guild"] == TAG, "yours is left alone"


def test_looks_discord_leaves_out():
    """For a missing field Phoenix keeps what it cached."""
    turn_on("NoServerTags", "NoDisplayNameStyles")
    member = {"user": {"id": "7", "username": "bob"}, "roles": []}
    ops = [{"op": "SYNC", "items": [{"member": member}, {"group": {"id": "online", "count": 1}}]}]
    out = dispatch("GUILD_MEMBER_LIST_UPDATE", {"guild_id": "3", "ops": ops})
    user = out["ops"][0]["items"][0]["member"]["user"]
    assert user["primary_guild"] == NO_TAG and user["display_name_styles"] == PLAIN and "clan" not in user
    assert P["NoServerTags"].on_dispatch("X", out) is False, "nothing left to change"
    me = {"user": {"id": ME, "username": "me"}, "roles": []}
    assert dispatch("GUILD_MEMBER_UPDATE", dict(me, guild_id="3")) == dict(me, guild_id="3"), "yours is left alone"
    gone = {"user": {"id": "7"}, "status": "online"}
    assert "primary_guild" not in dispatch("PRESENCE_UPDATE", dict(gone))["user"], "only an id: nothing to add"


def test_people_a_plugin_introduces():
    """They pass the plugins like people from Discord, and nothing of their made-up server stays."""
    turn_on("NoServerTags")
    got = []
    kept, injector._send_event = injector._send_event, lambda e, d: got.append((e, d))
    hook, oncord_api.hooks["send_event"] = oncord_api.hooks["send_event"], gateway.send_plugin_event
    person = message()["author"]
    try:
        oncord_api.introduce([])
        assert not got
        oncord_api.introduce([person])
    finally:
        injector._send_event = kept
        oncord_api.hooks["send_event"] = hook
    (chunk, d), (gone, server) = got
    assert (chunk, gone) == ("GUILD_MEMBERS_CHUNK", "GUILD_DELETE") and d["guild_id"] == server["id"]
    assert d["members"][0]["user"] == dict(person, primary_guild=NO_TAG, clan=NO_TAG)
    assert person == message()["author"], "the plugin's own copy stays as it was"


def test_people_inside_other_messages():
    """Phoenix ignores the looks of someone it knows when they are in a message inside another one."""
    got = []
    kept, injector._send_event = injector._send_event, lambda e, d: got.append((e, d))

    def told():
        """{user id: user} Phoenix was sent."""
        events, got[:] = got[:], []
        chunks = [d for e, d in events if e == "GUILD_MEMBERS_CHUNK"]
        gone = [d["id"] for e, d in events if e == "GUILD_DELETE"]
        assert gone == [d["guild_id"] for d in chunks] and len(events) == 2 * len(chunks), events
        return {m["user"]["id"]: m["user"] for d in chunks for m in d["members"]}

    def person(uid):
        return message(uid)["author"]

    def reply(a, b, **more):
        return message("6", referenced_message=message(a, mentions=[person(b)]), **more)

    def plain(users):
        return all(u["primary_guild"] == NO_TAG and u["display_name_styles"] == PLAIN for u in users.values())

    search = "/api/v9/guilds/3/messages/search"
    results = {"total_results": 1, "messages": [[reply("20", "21")]]}
    before = len(logs.LOG_FILE.read_bytes()) if logs.LOG_FILE.exists() else 0
    try:
        gateway._dispatch("READY", {"user": {"id": ME}})
        turn_on("NoServerTags", "NoDisplayNameStyles")
        answer(search, results)
        people = told()
        assert set(people) == {"20", "21"} and plain(people), people
        answer(search, results)
        assert not told(), "once is enough"
        answer("/api/v9/channels/5/messages", [message("22"), reply(ME, "20")])
        assert not told(), "authors aren't sent, nor your own user"

        forward = {"message_snapshots": [{"message": {"content": "x", "mentions": [person("23")]}}]}
        answer("/api/v9/users/@me/mentions", [message("6", **forward)])
        answer("/api/v9/channels/5/messages/pins", {"items": [{"message": reply("24", "20")}]})
        posts = {"9": {"first_message": message("6"), "most_recent_message": message("25", mentions=[])}}
        answer("/api/v9/channels/5/post-data", {"threads": posts}, method="POST")
        gateway._dispatch("MESSAGE_CREATE", reply("26", "20"))
        gateway._dispatch("THREAD_LIST_SYNC", {"most_recent_messages": [message("27", mentions=[])]})
        gateway.send_plugin_event("MESSAGE_UPDATE", reply("28", "20"))
        got[:] = [g for g in got if g[0] != "MESSAGE_UPDATE"]
        people = told()
        assert set(people) == {"23", "24", "25", "26", "27", "28"} and plain(people), people

        # off: the tag may come back. On again: hidden again
        turn_on("NoDisplayNameStyles")
        answer(search, results)
        assert told()["20"]["primary_guild"] == TAG
        turn_on("NoServerTags", "NoDisplayNameStyles")
        answer(search, results)
        assert plain(told())
        # null: Phoenix may still have a tag from its cache on disk
        bare = reply("29", "20")
        bare["referenced_message"]["author"].update(primary_guild=None, clan=None, display_name_styles=None)
        out = answer(search, {"messages": [[bare]]})
        assert plain(told()) and plain({"29": out["messages"][0][0]["referenced_message"]["author"]})
        assert b"person(s)" not in logs.LOG_FILE.read_bytes()[before:], "only with Debug logging"
        with mock.patch.object(nested_people, "debug", lambda: True):
            answer(search, {"messages": [[bare]]})
            answer("/api/v9/channels/500000000000000001/messages", [reply(ME, "30")])
        written = logs.LOG_FILE.read_bytes()[before:].decode("utf-8")
        assert "referenced_message in /api/v9/guilds/3/messages/search: sent before. primary_guild null ->" in written
        assert "/channels/#/messages: sent again. primary_guild with a tag -> without a tag, clan" in written, written
        assert "yourself, left alone" in written and "SCUG" not in written and "bob" not in written, written
        told()
        gateway._dispatch("READY", {"user": {"id": ME}})
        answer(search, results)
        assert set(told()) == {"20", "21"}, "a new Phoenix"
        turn_on("ClearURLs")
        gateway._dispatch("READY", {"user": {"id": ME}})
        answer(search, results)
        assert not told(), "no plugin changes them"
    finally:
        injector._send_event = kept


def test_names_once():
    turn_on("ShowMeYourName")
    seen = dispatch("MESSAGE_CREATE", message(member={"nick": "Bobby", "roles": []}, guild_id="3"))
    assert seen["member"]["nick"] == "bob (Bobby)" == reaches_phoenix("MESSAGE_UPDATE", seen)["member"]["nick"]
    seen = dispatch("MESSAGE_CREATE", message(uid="11"))
    assert seen["author"]["global_name"] == "Bob"  # "bob" and "Bob" are one name
    other = message(uid="12")
    other["author"]["global_name"] = "Robert"
    assert reaches_phoenix("MESSAGE_UPDATE", other)["author"]["global_name"] == "bob (Robert)", "a raw copy gets it too"


def test_hidden_media_stays_hidden():
    turn_on("HideMedia")
    hide = P["HideMedia"]
    kept, hide.hidden = hide.hidden, lambda: ["1"]
    try:
        assert reaches_phoenix("MESSAGE_UPDATE", message())["attachments"] == []
        assert reaches_phoenix("MESSAGE_UPDATE", message(mid="2"))["attachments"]
    finally:
        hide.hidden = kept


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("resend ok")
