# SPDX-License-Identifier: GPL-3.0-or-later
"""OverrideForumDefaults. No network."""

import json
import pathlib
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, answer, dispatch, send, sent, set_setting, turn_on  # noqa: E402

import oncord_guilds  # noqa: E402
import plugin_switch  # noqa: E402


def test_parity_override_forum_defaults():
    N = "OverrideForumDefaults"
    f = P[N]
    assert f.DESCRIPTION
    assert f.RESTART_NEEDED is False
    assert f.SETTINGS.get("defaultLayout") == 1 and f.SETTINGS.get("defaultSortOrder") == 0

    def chans():
        return [
            {"id": "1", "type": 15, "default_forum_layout": 2, "default_sort_order": 1},
            {"id": "2", "type": 16, "default_sort_order": 1},
            {"id": "3", "type": 0, "name": "general"},
        ]

    turn_on()
    assert dispatch("GUILD_CREATE", {"id": "9", "channels": chans()})["channels"][0]["default_forum_layout"] == 2

    turn_on(N)
    c = dispatch("GUILD_CREATE", {"id": "9", "channels": chans()})["channels"]
    assert c[0]["default_forum_layout"] == 1 and c[0]["default_sort_order"] == 0
    assert c[1]["default_sort_order"] == 0 and "default_forum_layout" not in c[1]  # media: no layout
    assert c[2] == {"id": "3", "type": 0, "name": "general"}

    set_setting(N, "defaultLayout", "Gallery")
    set_setting(N, "defaultSortOrder", "1")
    u = dispatch("CHANNEL_UPDATE", {"id": "1", "type": 15, "guild_id": "9", "version": 5})
    assert u["default_forum_layout"] == 2 and u["default_sort_order"] == 1 and u["version"] == 5
    r = answer("/api/v9/guilds/9/channels", chans())
    assert r[0]["default_forum_layout"] == 2 and r[1]["default_sort_order"] == 1
    r = answer("/api/v9/channels/1", {"id": "1", "type": 15})
    assert r["default_forum_layout"] == 2
    ready = dispatch("READY", {"guilds": [{"id": "9", "channel_updates": {"writes": [{"id": "1", "type": 15}]}}]})
    assert ready["guilds"][0]["channel_updates"]["writes"][0]["default_sort_order"] == 1
    # Edit Channel sends back what it was filled with: the real defaults stay
    _f, body = send("PATCH", "/api/v9/channels/1", {"name": "help", "default_forum_layout": 2, "default_sort_order": 1})
    assert body == {"name": "help"}, body
    _f, body = send("PATCH", "/api/v9/channels/1", {"default_forum_layout": 1})
    assert body == {"default_forum_layout": 1}, "a choice of your own is saved"
    print("OverrideForumDefaults ok")


def until(true):
    end = time.monotonic() + 5
    while not true():
        assert time.monotonic() < end, "nothing came"
        time.sleep(0.01)


def test_forums_ready_leaves_out():
    """READY is partial: a forum that didn't change isn't in it."""
    N, calls = "OverrideForumDefaults", []
    f = P[N]
    real = {
        "id": "71",
        "type": 15,
        "guild_id": "70",
        "name": "bugs",
        "topic": "t",
        "default_forum_layout": 0,
        "default_sort_order": None,
        "available_tags": [{"id": "1"}],
    }
    f.api = FakeApi(
        {
            ("GET", "/channels/71"): (200, real),
            ("GET", "/channels/72"): (200, {"id": "72", "type": 0, "name": "x"}),
            ("GET", "/channels/74"): (404, {}),
        },
        calls,
        fresh=True,
    )
    for known in (f.forums, f.asked, f.ours):
        known.clear()
    turn_on(N)
    set_setting(N, "defaultLayout", 2)
    set_setting(N, "defaultSortOrder", 1)
    sent.clear()
    dispatch(
        "READY",
        {
            "user": {"id": "1"},
            "guilds": [
                {
                    "id": "70",
                    "data_mode": "partial",
                    "partial_updates": {},
                    "channel_updates": [{"id": "71", "last_message_id": "9"}],
                }
            ],
        },
    )
    assert not sent and not calls and not f.ours

    # opened: asked for once, and Phoenix gets the whole channel with our values
    def open_it(cid="71"):
        return send("GET", f"/api/v9/channels/{cid}/threads/search?sort_by=last_message_time")

    open_it()
    open_it()
    until(lambda: sent)
    event, c = sent.pop()
    assert event == "CHANNEL_UPDATE" and c["version"] > 1.6e12
    assert {k: v for k, v in c.items() if k != "version"} == dict(real, default_forum_layout=2, default_sort_order=1)
    open_it("72")
    until(lambda: len(calls) == 2)
    open_it()
    assert len(calls) == 2 and not sent, calls
    assert json.loads(f.FILE.read_text(encoding="utf-8")) == {
        "71": {"default_forum_layout": 2, "default_sort_order": 1}
    }

    # another choice: at once, nothing asked, and newer than the last one
    set_setting(N, "defaultLayout", 1)
    assert sent[-1][1]["default_forum_layout"] == 1 and sent[-1][1]["version"] > c["version"] and len(calls) == 2
    assert f.ours["71"]["default_forum_layout"] == 1

    # switched off: the real values, and nothing is left in the file
    sent.clear()
    plugin_switch.set_plugin(N, False)
    until(lambda: not f.forums)
    ((_event, c),) = sent
    assert {k: v for k, v in c.items() if k != "version"} == real and len(calls) == 2
    assert json.loads(f.FILE.read_text(encoding="utf-8")) == {}

    # changed in an earlier session: asked for; one that's gone is forgotten, one without an answer is kept
    sent.clear()
    plugin_switch.set_plugin(N, True)
    f.ours.update({"71": {"default_forum_layout": 1}, "74": {"default_sort_order": 1}, "75": {"default_sort_order": 1}})
    f.api.routes[("GET", "/channels/75")] = (500, None)
    plugin_switch.set_plugin(N, False)
    until(lambda: any(c[1] == "/channels/75" for c in calls) and set(f.ours) == {"75"})
    assert [c["default_forum_layout"] for _e, c in sent] == [0]
    # its thread must be done, or it takes part in the next test
    until(lambda: not any(t.name == "oncord-forumdefaults-off" for t in threading.enumerate()))
    f.ours.clear()
    print("OverrideForumDefaults partial READY ok")


def test_switched_on():
    """Nothing is asked for on the switch, only for a forum you open then."""
    N, calls = "OverrideForumDefaults", []
    f = P[N]
    turn_on()
    oncord_guilds.reset()
    oncord_guilds.on_dispatch(
        "GUILD_CREATE",
        {"id": "80", "channels": [{"id": "81", "type": 15, "name": "a"}, {"id": "82", "type": 0, "name": "b"}]},
    )
    f.api = FakeApi(
        {
            ("GET", "/channels/81"): (
                200,
                {"id": "81", "type": 15, "name": "a", "guild_id": "80", "default_forum_layout": 0},
            )
        },
        calls,
        fresh=True,
    )
    sent.clear()
    plugin_switch.set_plugin(N, True)
    time.sleep(0.3)
    assert not calls and not sent
    send("GET", "/api/v9/channels/81/threads/search")
    until(lambda: sent)
    assert sent[0][1]["default_forum_layout"] == f.SETTINGS.get("defaultLayout") and len(calls) == 1
    turn_on()


if __name__ == "__main__":
    test_parity_override_forum_defaults()
    test_forums_ready_leaves_out()
    test_switched_on()
