# SPDX-License-Identifier: GPL-3.0-or-later

import copy
import json
from pathlib import Path
from types import SimpleNamespace

from parity_common import ME, P, answer, dispatch, turn_on

import gateway
import injector
import oncord
import oncord_guilds

TAG = {"tag": "SCUG", "identity_guild_id": "3", "identity_enabled": True, "badge": "b"}
LOOKS = {
    "primary_guild": TAG,
    "clan": TAG,
    "collectibles": {"nameplate": {}},
    "avatar_decoration_data": {"asset": "a"},
    "display_name_styles": {"font_id": 3},
}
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


def test_who_reacted_brings_nothing_back():
    turn_on("WhoReacted", *GONE)
    who, sent = P["WhoReacted"], []
    who.api = lambda _method, path: (200, [message()] if "around=" in path else {"id": "5", "guild_id": "3"})
    who.send_event = lambda event, data: sent.append(reaches_phoenix(event, data))
    who.channel_of["1"] = "5"
    who.context("1")
    who.redraw("1", again=False)
    (out,) = sent
    assert out["id"] == "1" and out["guild_id"] == "3"
    for user in (out["author"], out["mentions"][0]):
        assert not any(user[k] for k in LOOKS), user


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
    assert not any(user[k] for user in people(p) for k in LOOKS), p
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
    assert out["author"]["primary_guild"] is None and out["author"]["collectibles"], "only the plugins that are on"
    assert original == message(), "the plugin's own copy stays as it was"
    assert reaches_phoenix("MESSAGE_UPDATE", message(uid=ME))["author"]["primary_guild"] == TAG, "yours is left alone"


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
