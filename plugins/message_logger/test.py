# SPDX-License-Identifier: GPL-3.0-or-later
"""MessageLogger: the menus, the edit history, requests about deleted messages, and the file for the
drawing side. Keeping and showing messages is in tests/test_plugins.py."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import json  # noqa: E402
import os  # noqa: E402

from helpers import message, remove  # noqa: E402

from parity_common import ME, P, answer, dispatch, menu, notes, send, sent, set_setting, shows, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api  # noqa: E402
import oncord_guilds  # noqa: E402
import oncord_native  # noqa: E402

N = "MessageLogger"
ml = P[N]
ACTIVE = oncord_native.DIR / "native-message-logger-active"
LINE = "-# 🗑️ deleted"
T0, T1, T2 = (f"2026-12-22T10:0{n}:00+00:00" for n in range(3))


def setup():
    """Channels 9 and 10 in server 500, channel 20 a DM with 7, channel 30 a group DM."""
    turn_on(N)
    remove(ACTIVE, missing_ok=True)
    ml.clear(list(ml.history))
    ml.cache.clear()
    oncord_guilds.reset()
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "guilds": [{"id": "500", "channels": [{"id": "9", "type": 0}, {"id": "10", "type": 0}]}],
            "private_channels": [
                {"id": "20", "type": 1, "recipients": [{"id": "7", "username": "ann"}]},
                {"id": "30", "type": 3, "recipients": [{"id": "7", "username": "ann"}, {"id": "8"}]},
            ],
        },
    )
    sent.clear()
    notes.clear()


def create(mid, channel="9", text="hello", author="7", **fields):
    dispatch("MESSAGE_CREATE", message(mid, channel, text, author, timestamp=T0, **fields))


def edit(mid, text, when=T1, channel="9"):
    data = {"id": mid, "channel_id": channel, "content": text, "edited_timestamp": when}
    dispatch("MESSAGE_UPDATE", data)
    return data


def delete(mid, channel="9"):
    assert dispatch("MESSAGE_DELETE", {"id": mid, "channel_id": channel}) is oncord_api.DROP


def state():
    return ml.STATE.read_text(encoding="utf-8") if ml.STATE.exists() else ""


def test_state_file():
    setup()
    assert ml.STATE.parent == oncord_native.menu_path().parent and state() == ""
    create("101", text="secret words")
    create("102", "20")
    create("103")
    assert state() == "", "a plain message isn't in it"
    edit("101", "second")
    edit("101", "third", T2)
    assert state() == "101\t9\t-\t2\n"
    # Phoenix draws a row once, so the file has to be there before the message
    seen = []
    old = oncord_api.hooks["send_event"]
    oncord_api.hooks["send_event"] = lambda e, d: seen.append(state())
    delete("102", "20")
    oncord_api.hooks["send_event"] = old
    assert seen == ["101\t9\t-\t2\n102\t20\td\t0\n"], seen
    menu("message", N, "highlight", "20", "102")
    delete("101")
    assert state() == "101\t9\td\t2\n102\t20\tdh\t0\n"
    assert "secret" not in state() and "third" not in state()
    ml.on_switch(False)
    assert state() == ""
    ml.on_switch(True)
    assert state().count("\n") == 2
    menu("message", N, "clear", "9", "101")
    assert state() == "102\t20\tdh\t0\n"
    # what falls out of memory leaves the file and the menus too
    keep, ml.KEEP = ml.KEEP, 1
    create("104")
    ml.KEEP = keep
    assert state() == "" and not shows("message", N, "clear", "102")


def test_bulk_delete_writes_once():
    setup()
    for mid in ("111", "112", "113"):
        create(mid)
    writes = []
    old, ml.write_atomic = ml.write_atomic, lambda path, text: writes.append(text)
    data = {"ids": ["111", "112", "999"], "channel_id": "9"}
    dispatch("MESSAGE_DELETE_BULK", data)
    ml.write_atomic = old
    assert data["ids"] == ["999"] and writes == ["111\t9\td\t0\n112\t9\td\t0\n"], writes
    assert [d["id"] for _e, d in sent] == ["111", "112"]


def test_message_menu():
    setup()
    for mid in ("121", "122", "123"):
        create(mid, reactions=[{"count": 1}])
    edit("121", "new")
    delete("122")
    for action, mids in (("clear", "121 122"), ("history", "121"), ("highlight", "122")):
        assert [m for m in ("121", "122", "123") if shows("message", N, action, m)] == mids.split(), action
    lines = {line[1:] for line in oncord_api.menu_when_lines() if line[0] == N}
    assert {("clear", "message", "121"), ("clear", "message", "122"), ("highlight", "message", "122")} <= lines
    assert not any(line[2] == "123" for line in lines)
    labels = {e[1]: e[2] for e in oncord_api.message_menu_entries() if e[0] == N}
    assert labels["clear"] == "Clear Message History" and labels["highlight"] == "Toggle Deleted Highlight"

    assert sent[-1][1]["content"].endswith(LINE) and "reactions" not in sent[-1][1]
    menu("message", N, "highlight", "9", "122")
    assert sent[-1][0] == "MESSAGE_UPDATE" and sent[-1][1]["content"] == "hello"
    menu("message", N, "highlight", "9", "122")
    assert sent[-1][1]["content"].endswith(LINE)

    sent.clear()
    menu("message", N, "clear", "9", "121")
    menu("message", N, "clear", "9", "122")
    assert sent[0][0] == "MESSAGE_UPDATE" and sent[0][1]["content"] == "new"
    assert sent[1] == ("MESSAGE_DELETE", {"id": "122", "channel_id": "9", "guild_id": "500"}), sent[1]
    assert not any(line[0] == N for line in oncord_api.menu_when_lines())


def test_native_part_draws():
    """While the native part draws, the line under a deleted message isn't needed."""
    setup()
    create("131")
    ACTIVE.write_text(f"{os.getpid()}\n")
    delete("131")
    assert sent[-1][1]["content"] == "hello"
    ACTIVE.write_text("0\n")
    page = answer("/api/v9/channels/9/messages", [message("130", "9")])
    assert [m["id"] for m in page] == ["131", "130"] and page[0]["content"].endswith(LINE)
    remove(ACTIVE)


def test_deleted_is_different():
    """Phoenix keeps what it made of a message that is still the same, so the update for a deleted one has
    to differ."""
    setup()
    ACTIVE.write_text(f"{os.getpid()}\n")
    create("181", flags=4)
    create("182")
    delete("181")
    text = sent[-1][1]
    assert text["content"] == "hello" and text["flags"] & 4 and text["flags"] != 4
    assert answer("/api/v9/channels/9/messages", [message("180", "9")])[0]["flags"] == text["flags"]
    menu("message", N, "highlight", "9", "181")
    assert sent[-1][1]["flags"] == 4
    menu("message", N, "highlight", "9", "181")
    sent.clear()
    set_setting(N, "deleteStyle", "overlay")
    assert [d["id"] for _e, d in sent] == ["181"] and sent[0][1]["flags"] not in (4, text["flags"])
    set_setting(N, "collapseDeleted", True)
    set_setting(N, "collapseDeleted", False)
    looks = [d["flags"] for _e, d in sent]
    assert len(looks) == 3 and looks[1] != looks[0] == looks[2], looks
    remove(ACTIVE)


def test_sent_again_by_others():
    """From the plugin's own copy: the history and the look stay, and so do other flags."""
    setup()
    ACTIVE.write_text(f"{os.getpid()}\n")
    create("191", attachments=[{"id": "5"}])
    edit("191", "new", when=T1)
    delete("191")
    look = sent[-1][1]
    mark = 1 << 26
    assert not look["flags"] & mark
    for flags in (mark, mark | ml.LOOKS["overlay"] | ml.FOLDED):  # a clean copy, and one with an older look
        data = {"id": "191", "channel_id": "9", "content": "new", "attachments": [], "flags": flags}
        ml.on_resend("MESSAGE_UPDATE", data)
        assert data["content"] == look["content"] != "new" and data["flags"] == look["flags"] | mark, data
    data = {"id": "192", "channel_id": "9", "content": "x", "flags": mark}
    assert not ml.on_resend("MESSAGE_UPDATE", data) and data["content"] == "x" and data["flags"] == mark
    remove(ACTIVE)


def test_edit_history():
    setup()
    create("141", text="one")
    edit("141", "two\nlines")
    edit("141", "x" * 4000, T2)
    sent.clear()
    assert "only you see them" in menu("message", N, "history", "9", "141").lower()
    pages = [d["content"] for _e, d in sent]
    assert all(e == "MESSAGE_CREATE" and d["flags"] == 64 and d["channel_id"] == "9" for e, d in sent)
    assert len(pages) > 1 and all(len(p) <= 2000 for p in pages), [len(p) for p in pages]
    text = "\n".join(pages)
    times = [int(ml.datetime.fromisoformat(t).timestamp()) for t in (T0, T1, T2)]
    assert f"**1.** <t:{times[0]}:f>\n> one\n**2.** <t:{times[1]}:f>\n> two\n> lines\n**3.** <t:{times[2]}:f>" in text
    assert text.count("x") == 4000 and "3 versions" in text
    assert "No edit history" in menu("message", N, "history", "9", "999")


def test_clear_log():
    setup()
    for mid, channel in (("151", "9"), ("152", "10"), ("153", "20"), ("154", "30")):
        create(mid, channel)
        delete(mid, channel)
    assert shows("server", N, "clear", "500") and shows("user", N, "clear", "7")
    assert not shows("server", N, "clear", "501") and not shows("user", N, "clear", "8"), "a group DM isn't a DM"
    assert "1 message." in menu("user", N, "clear", "7", "500")
    assert set(ml.history) == {"151", "152", "154"} and not shows("user", N, "clear", "7")
    assert "2 messages" in menu("server", N, "clear", "500")
    assert set(ml.history) == {"154"} and not shows("server", N, "clear", "500")
    assert ml.clear(["154"]) == 1 and not ml.history


def test_requests_about_deleted_messages():
    setup()
    create("161")
    create("162")
    delete("162")
    channel = "/api/v9/channels/9"
    react = "/reactions/%F0%9F%91%8D/@me?location=Message&type=0"
    reply = {"content": "hi", "message_reference": {"channel_id": "9", "message_id": "162"}}
    forward = {"content": "", "message_reference": {"type": 1, "channel_id": "9", "message_id": "162"}}
    stopped = (
        ("PATCH", f"{channel}/messages/162", {"content": "x"}),
        ("PUT", f"{channel}/messages/162{react}", None),
        ("DELETE", f"{channel}/messages/162{react}", None),
        ("PUT", f"{channel}/pins/162", None),
        ("PUT", f"{channel}/messages/pins/162", None),
        ("DELETE", f"{channel}/messages/pins/162", None),
        ("POST", f"{channel}/messages/162/threads", {"name": "t"}),
        ("POST", f"{channel}/messages", reply),
        ("POST", "/api/v9/channels/20/messages", forward),
    )
    for method, path, body in stopped:
        notes.clear()
        f, _ = send(method, path, body)
        assert f.response is not None and f.response.status_code == 404, (method, path)
        assert json.loads(f.response.content)["code"] == 10008 and len(notes) == 1, (method, path, notes)
        # the same on a message that is still there goes to Discord
        there = json.loads(json.dumps(body).replace("162", "161"))
        assert send(method, path.replace("162", "161"), there)[0].response is None, (method, path)
    assert "162" in ml.history, "only deleting it clears it"

    # looked at by itself, so no notice
    notes.clear()
    assert send("GET", f"{channel}/messages/162/reactions/x")[0].response.status_code == 404 and not notes
    # how far you have read works with any id
    for body in ({"token": None}, {"manual": True, "mention_count": 0}):
        assert send("POST", f"{channel}/messages/162/ack", body)[0].response is None

    sent.clear()
    f, _ = send("DELETE", f"{channel}/messages/162")
    assert f.response.status_code == 204 and sent[0][0] == "MESSAGE_DELETE" and not ml.history and not notes


def test_quick_reaction():
    """Phoenix's own "+:emoji:" on a kept message: stopped, and no other request is made for it."""
    setup()
    create("171")
    create("172")
    delete("172")
    calls = []
    real, oncord_api.discord_api._send = oncord_api.discord_api._send, lambda *a: calls.append(a)
    f, _ = send("PUT", "/api/v9/channels/9/messages/172/reactions/x/@me?location=Message&type=0")
    oncord_api.discord_api._send = real
    assert f.response.status_code == 404 and "clear this one's history" in notes[-1] and not calls
    # cleared, Phoenix no longer has it and picks the message before
    menu("message", N, "clear", "9", "172")
    assert send("PUT", "/api/v9/channels/9/messages/171/reactions/x/@me?location=Message&type=0")[0].response is None


def test_settings_reach_native():
    setup()
    set_setting(N, "deleteStyle", "overlay")
    rows = {r[1]: r[3] for r in oncord.plugin_setting_rows() if r[0] == N}
    assert rows["deleteStyle"] == "overlay"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("MessageLogger ok")
