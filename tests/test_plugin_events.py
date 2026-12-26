# SPDX-License-Identifier: GPL-3.0-or-later
"""A plugin gets the events in its EVENTS, and those are all it does something with."""

import copy
import inspect
import re

from parity_common import P, dispatch, turn_on

import gateway
import oncord_api
import plugin_loader

EVENTS = """READY READY_SUPPLEMENTAL RESUMED SESSIONS_REPLACE MESSAGE_CREATE MESSAGE_UPDATE MESSAGE_DELETE
MESSAGE_DELETE_BULK MESSAGE_ACK MESSAGE_REACTION_ADD MESSAGE_REACTION_REMOVE PRESENCE_UPDATE TYPING_START
VOICE_STATE_UPDATE CALL_CREATE CALL_UPDATE CALL_DELETE STREAM_CREATE STREAM_DELETE GUILD_CREATE GUILD_UPDATE
GUILD_DELETE GUILD_MEMBER_UPDATE GUILD_MEMBERS_CHUNK GUILD_MEMBER_LIST_UPDATE GUILD_JOIN_REQUEST_UPDATE
CHANNEL_CREATE CHANNEL_UPDATE CHANNEL_DELETE CHANNEL_UNREAD_UPDATE THREAD_CREATE THREAD_LIST_SYNC
PASSIVE_UPDATE_V1 PASSIVE_UPDATE_V2 RELATIONSHIP_ADD RELATIONSHIP_REMOVE USER_UPDATE USER_PROFILE_UPDATE
USER_SETTINGS_PROTO_UPDATE USER_GUILD_SETTINGS_UPDATE SOMETHING_NEW""".split()


class Untouchable(dict):
    """Event data that notices being read."""

    def _touched(self, *_a, **_k):
        raise AssertionError("looked at the data")

    __getitem__ = __setitem__ = __contains__ = __iter__ = __len__ = __eq__ = _touched
    get = items = keys = values = pop = setdefault = update = _touched
    __hash__ = None


class UntouchableList(list):
    __getitem__ = __setitem__ = __contains__ = __iter__ = __len__ = __eq__ = Untouchable._touched
    __hash__ = None


def test_every_plugin():
    skipped = 0
    for plugin in P.values():
        if not hasattr(plugin, "on_dispatch") or not hasattr(plugin, "EVENTS"):
            continue
        for event in set(EVENTS) - set(plugin.EVENTS):
            skipped += 1
            for data in (Untouchable(), UntouchableList(), None):
                assert not plugin.on_dispatch(event, data), (plugin.NAME, event)
        # a new event in on_dispatch has to go on the list too, or it never comes
        named = set(re.findall(r'"([A-Z]+(?:_[A-Z0-9]+)*)"', inspect.getsource(plugin.on_dispatch)))
        assert named <= {*plugin.EVENTS, "PRESENCE"}, (plugin.NAME, named - set(plugin.EVENTS))
    assert skipped > 1000, skipped


def test_dispatch_order_and_switching():
    calls = []
    kept = plugin_loader.call
    plugin_loader.call = lambda p, fn, *args: calls.append(p.NAME) if p.NAME != "OncordBadges" else None
    try:
        turn_on("NoTypingIndicators", "KeywordNotify", "ILoveSpam")
        gateway._dispatch("TYPING_START", {})
        gateway._dispatch("MESSAGE_CREATE", {})
        assert calls == ["ILoveSpam", "NoTypingIndicators", "ILoveSpam", "KeywordNotify"], calls
        turn_on("KeywordNotify")
        calls.clear()
        gateway._dispatch("TYPING_START", {})
        gateway._dispatch("MESSAGE_CREATE", {})
        assert calls == ["KeywordNotify"], calls
        turn_on("HideActivities", "ILoveSpam")
        calls.clear()
        for nameless in (None, 7, ["PRESENCE_UPDATE"]):
            gateway._dispatch(nameless, {"activities": []})
        assert calls == [], "an event without a name goes to no plugin"
    finally:
        plugin_loader.call = kept
    turn_on("NoTypingIndicators")
    assert dispatch("TYPING_START", {}) is gateway._dispatch("TYPING_START", {}) is oncord_api.DROP


def test_malformed_data():
    odd = (
        None,
        5,
        "x",
        [],
        [3, None],
        {"user": "x", "activities": [1, {"type": []}]},
        {"members": 5, "channels": 7, "threads": "x"},
        {"members": [None, {"user": {}}], "channels": [1]},
        {"id": "1", "members": [{"user": {"username": "a"}}]},
        {"user_id": {}, "channel_id": [], "session_id": 1},
        {"guilds": [None, {"id": None, "voice_states": [3]}]},
    )
    for name in ("HideActivities", "VcNarrator"):
        for event in ("READY", "GUILD_CREATE", "PRESENCE_UPDATE", "VOICE_STATE_UPDATE", "GUILD_MEMBER_ADD"):
            for data in odd:
                P[name].on_dispatch(event, copy.deepcopy(data))
    mixed = {"user": {"id": "7"}, "activities": [1, {"type": 6}, {"type": 0}, {"type": 4}]}
    P["HideActivities"].on_dispatch("PRESENCE_UPDATE", mixed)
    assert mixed["activities"] == [1, {"type": 6}, {"type": 4}]
    mine = {"sessions": [{"session_id": "a", "activities": [{"type": 2}]}]}
    P["HideActivities"].on_dispatch("READY", mine)
    assert mine["sessions"][0]["activities"] == [{"type": 2}], "your own music stays"


if __name__ == "__main__":
    test_every_plugin()
    test_dispatch_order_and_switching()
    test_malformed_data()
    print("plugin events ok")
