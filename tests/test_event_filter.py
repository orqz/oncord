# SPDX-License-Identifier: GPL-3.0-or-later
"""core/event_filter.py only skips a plugin when its on_dispatch would have done nothing with the event."""

import copy
import types

from parity_common import P, dispatch, turn_on

import event_filter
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


def make(source, **extra):
    plugin = types.ModuleType("oncord_plugin_made_up")
    vars(plugin).update(NAME="MadeUp", **extra)
    exec(compile(source, "made_up.py", "exec"), vars(plugin))
    return event_filter.EventFilter(plugin, source)


def test_every_plugin():
    """A skipped on_dispatch returns nothing and never reads the data."""
    skipped = 0
    for plugin in P.values():
        if not hasattr(plugin, "on_dispatch"):
            continue
        for event in EVENTS:
            if not plugin_loader._filters[plugin].wants(event):
                skipped += 1
                for data in (Untouchable(), UntouchableList(), None):
                    assert not plugin.on_dispatch(event, data), (plugin.NAME, event)
    assert skipped > 1000, skipped


def test_what_it_follows():
    f = make('''
def on_dispatch(event, data):
    """Text."""
    if not isinstance(data, (dict, list)):
        return False
    if event == "A" and data.get("x"):
        note(data)
    elif event in ("B", "C") or event.startswith("never followed"):
        return True
    return None
''')
    assert f.wants("A") and f.wants("B") and f.wants("C") and f.wants("D"), "a call in a condition: be careful"
    f = make("""
def on_dispatch(event, data):
    if event != "A" or not isinstance(data, dict):
        return
    note(data)
""")
    assert f.wants("A") and not f.wants("B")
    f = make("""
def on_dispatch(event, data):
    if "PRESENCE" in event or event not in ("A", "B"):
        return walk(data)
""")
    assert f.wants("MY_PRESENCE") and f.wants("C") and not f.wants("A")
    body = "def on_dispatch(event, data):\n    for m in messages_in(event, data):\n        note(m)\n    return False\n"
    f = make(body, messages_in=oncord_api.messages_in)
    assert f.wants("MESSAGE_CREATE") and not f.wants("READY")
    assert make(body, messages_in=lambda e, d: [d]).wants("READY"), "somebody else's messages_in"


def test_when_in_doubt():
    for source in (
        "def on_dispatch(event, data):\n    seen()\n    return False\n",
        "def on_dispatch(event, data):\n    event = data\n    return False\n",
        "def on_dispatch(event, data):\n    return True\n",
        "def on_dispatch(event, data):\n    return False\n    yield\n",
        "def on_dispatch(event, data, extra=1):\n    return False\n",
        "def on_dispatch(event, data):\n    if data:\n        return False\n",
        "def on_dispatch(event, data):\n    while event: pass\n",
        "on_dispatch = lambda event, data: False\n",
        "def twice(f): return f\n@twice\ndef on_dispatch(event, data):\n    return False\n",
    ):
        assert make(source).wants("X"), source
    good = "def on_dispatch(event, data):\n    return False\n"
    assert not make(good).wants("X")
    assert make(good.replace("on_dispatch", "other") + "from os.path import join as on_dispatch\n").wants("X")
    # isinstance or dict replaced by the plugin's own
    checked = "def on_dispatch(event, data):\n    if isinstance(data, dict):\n        return False\n"
    assert not make(checked).wants("X") and make(checked + "def isinstance(a, b): seen()\n").wants("X")


def test_events_attribute():
    f = make("def on_dispatch(event, data):\n    seen()\n", EVENTS=("A",))
    assert f.wants("A") and not f.wants("B")


def test_dispatch_order_and_switching():
    """The index gives the same plugins in the same order, and follows the settings."""
    calls = []
    kept = plugin_loader.call
    plugin_loader.call = (
        lambda p, fn, *args: calls.append(p.NAME) if p.NAME != "OncordBadges" else None
    )  # on by default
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
    test_what_it_follows()
    test_when_in_doubt()
    test_events_attribute()
    test_dispatch_order_and_switching()
    test_malformed_data()
    print("event filter ok")
