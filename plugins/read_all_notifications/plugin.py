# SPDX-License-Identifier: GPL-3.0-or-later
"""Marks every server channel and joined thread as read.

core/oncord_guilds.py knows each channel's newest message, this file how far you've read and which threads you're in.
After a yes it sends /read-states/ack-bulk in batches of 100. A channel Discord gave no read mark for is left alone.
native.c draws the button under Home; the servers' menus have the same question.
"""

import re
import threading
import time

import chat_rows
import oncord_guilds
from account import me
from oncord_api import Ask, api, ask_menu, define_settings, id_number, json_body, notify, send_event, user_action

NAME = "ReadAllNotifications"
DESCRIPTION = "Marks what is unread in all your servers as read, after asking you"
CATEGORY = "Servers & Members"
NATIVE = True
PARTLY_NATIVE = True
HOW = None
RESTART_NEEDED = False

FILE = chat_rows.ChatFile("read-all")  # @text: what the button says
READ_ALL, SURE = "Read All", "Sure?"
ASK_FOR = 20.0  # seconds the button says "Sure?"
NOT_BEFORE = 1.0  # a double click on "Read All" is no yes

SETTINGS = define_settings(
    NAME,
    {
        "includeDMs": {
            "type": "bool",
            "label": "Include DMs",
            "description": "Marks DMs and groups as read too",
            "default": False,
        },
    },
)

THREAD_TYPES = (10, 11, 12)
CATEGORY_CHANNEL = 4

ACK = re.compile(r"^/channels/(\d+)/messages/(\d+)/ack$")

read = {}  # channel id -> last read message id; "0": never read, but it has a ping for you
kind = {}  # channel id -> "thread" (one you're in) | "dm"


def note_thread(t):
    """A thread you're in (archived ones are left alone)."""
    if not isinstance(t, dict) or not t.get("id"):
        return
    if (t.get("thread_metadata") or {}).get("archived"):
        forget(t["id"])
    else:
        kind[t["id"]] = "thread"


def forget(cid):
    for d in (read, kind):
        d.pop(cid, None)


def joined(thread):
    """Is this a thread you're in? (READY's guild threads are only yours.)"""
    mine = me.get("id")
    return bool(thread.get("member")) or (mine is not None and thread.get("owner_id") == mine)


def note_read_states(rs):
    entries = rs.get("entries") if isinstance(rs, dict) else rs
    for e in entries or []:
        if isinstance(e, dict) and e.get("id") and e.get("read_state_type", 0) == 0:
            if id_number(e.get("last_message_id") or "0") or e.get("mention_count"):
                read[e["id"]] = e.get("last_message_id") or "0"


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        for guild in data.get("guilds") or []:
            for t in (guild.get("threads") or []) if isinstance(guild, dict) else []:
                note_thread(t)
        for c in data.get("private_channels") or []:
            if isinstance(c, dict) and c.get("id"):
                kind[c["id"]] = "dm"
        note_read_states(data.get("read_state"))
    elif event == "READY_SUPPLEMENTAL":
        note_read_states(data.get("read_state"))
    elif event == "GUILD_CREATE":
        for t in data.get("threads") or []:
            if isinstance(t, dict) and joined(t):
                note_thread(t)
    elif event in ("CHANNEL_DELETE", "THREAD_DELETE") and data.get("id"):
        forget(data["id"])
    elif event in ("THREAD_CREATE", "THREAD_UPDATE"):
        if data.get("id") in kind or joined(data):
            note_thread(data)
    elif event == "THREAD_LIST_SYNC":
        mine = {m.get("id") for m in data.get("members") or [] if isinstance(m, dict)}
        for t in data.get("threads") or []:
            if isinstance(t, dict) and (t.get("id") in mine or joined(t)):
                note_thread(t)
    elif event == "THREAD_MEMBER_UPDATE" and data.get("id"):
        kind.setdefault(data["id"], "thread")
    elif event == "THREAD_MEMBERS_UPDATE" and data.get("id"):
        if me.get("id") in (data.get("removed_member_ids") or []):
            forget(data["id"])
    elif event == "MESSAGE_CREATE" and data.get("channel_id") and data.get("id"):
        c = data["channel_id"]
        if c not in kind and not data.get("guild_id"):
            kind[c] = "dm"
        if (data.get("author") or {}).get("id") == me.get("id"):
            read[c] = data["id"]
    elif event == "MESSAGE_ACK" and data.get("channel_id") and data.get("message_id"):
        read[data["channel_id"]] = data["message_id"]
    return False


def on_request(req):
    """What Phoenix itself marks as read (or, by hand, as unread)."""
    if req.method != "POST":
        return
    m = ACK.match(req.oncord_path)
    if m:
        read[m.group(1)] = m.group(2)
    elif req.oncord_path == "/read-states/ack-bulk":
        body = json_body(req)
        for r in (body.get("read_states") if isinstance(body, dict) else None) or []:
            if isinstance(r, dict) and r.get("read_state_type", 0) == 0 and r.get("channel_id") and r.get("message_id"):
                read[str(r["channel_id"])] = str(r["message_id"])


def kind_of(c):
    if c["type"] == CATEGORY_CHANNEL:
        return None
    if c["type"] in THREAD_TYPES or kind.get(c["id"]) == "thread":
        return "thread" if kind.get(c["id"]) == "thread" and not c["archived"] else None
    if c["guild_id"]:
        return "guild"
    if c["type"] in (1, 3) or kind.get(c["id"]) == "dm":
        return "dm"
    return None


def unread():
    kinds = ("guild", "thread", "dm") if SETTINGS.store.includeDMs else ("guild", "thread")
    return [
        (c["id"], c["last_message_id"])
        for c in oncord_guilds.all_channels()
        if c["last_message_id"]
        and kind_of(c) in kinds
        and c["id"] in read
        and id_number(c["last_message_id"]) > id_number(read[c["id"]])
    ]


def mark(todo):
    """Tell Discord and Phoenix; returns (channels done, error text or None)."""
    done = 0
    for i in range(0, len(todo), 100):
        batch = todo[i : i + 100]
        status, _ = api(
            "POST",
            "/read-states/ack-bulk",
            {"read_states": [{"channel_id": c, "message_id": m, "read_state_type": 0} for c, m in batch]},
        )
        if not 200 <= status < 300:
            return done, "Discord said no ({}) after {} channels.".format(status or "no answer", done)
        for c, m in batch:
            read[c] = m
            send_event("MESSAGE_ACK", {"channel_id": c, "message_id": m, "version": 0, "mention_count": 0, "flags": 0})
        done += len(batch)
    return done, None


def plural(n, word):
    return "{} {}{}".format(n, word, "" if n == 1 else "s")


def read_all(todo):
    todo = [(c, m) for c, m in todo if id_number(m) > id_number(read.get(c, "0"))]  # or read since the question
    done, error = mark(todo)
    return error or "Done: {} now read.".format(plural(done, "channel"))


def ask_all(_gid):
    todo = unread()  # the yes marks these, up to the messages they have now
    if not todo:
        return "Nothing unread."
    count = plural(len(todo), "Channel")
    dms = " and DMs" if SETTINGS.store.includeDMs else ""
    return Ask(
        f"Mark {count.lower()} as read, in all your servers{dms}? You can't undo it.",
        f"Yes, Mark {count} as Read",
        lambda: read_all(todo),
    )


# The button

button_lock = threading.Lock()
question = {"ask": None, "since": 0.0}


def label(text):
    if FILE.option("text", text):
        FILE.write()


def close_question(ask):
    """Back to "Read All", unless another question is open by now."""
    with button_lock:
        if question["ask"] is ask:
            question["ask"] = None
            label(READ_ALL)


def on_button(text):
    """A click on the button while it said `text`. The first one asks, a second one within ASK_FOR is the yes."""
    with button_lock:
        open_ask, age = question["ask"], time.monotonic() - question["since"]
        if text == SURE:
            if open_ask is None or age < NOT_BEFORE:
                return None
            question["ask"] = None
            label(READ_ALL)
        elif open_ask is not None:
            return None
        else:
            ask = ask_all(None)
            if not isinstance(ask, Ask):
                return ask
            question.update(ask=ask, since=time.monotonic())
            label(SURE)
    if text == SURE:
        return open_ask.do()
    end = threading.Timer(ASK_FOR, close_question, (ask,))
    end.daemon = True
    end.start()
    return f'{ask.text} If so, click "{SURE}" within {ASK_FOR:.0f} seconds.'


def on_command(args):
    """ "click <what the button said>", from native.c"""
    text = args.removeprefix("click ")
    if text not in (READ_ALL, SURE):
        return

    def run():
        answer = on_button(text)
        if answer:
            notify(answer)

    threading.Thread(target=user_action(run), daemon=True, name="oncord-read-all").start()


label(READ_ALL)
ask_menu("server", NAME, "all", "Mark All Servers as Read", ask_all)
