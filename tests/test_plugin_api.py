# SPDX-License-Identifier: GPL-3.0-or-later
"""The helpers plugins share (core/discord_data.py, core/plugin_tools.py)."""

import re
import threading
import time
import types

from helpers import FakeApi

import parity_common  # noqa: F401  (temp folders, core/ on the path)

import oncord_api as api
import plugin_tools
from paths import ROOT


def request(path):
    return types.SimpleNamespace(oncord_path=path)


def test_ids():
    assert api.created_ms("175928847299117063") == 1462015105796
    before = int(time.time() * 1000)
    assert before <= api.created_ms(api.new_id(7)) <= time.time() * 1000 and int(api.new_id(7)) & 4095 == 7
    assert api.id_number("12") == 12 and api.id_number(None) == api.id_number("x") == api.id_number([]) == 0
    assert [api.user_id_in(t) for t in ("12", "<@12>", "<@!12>", "12 13", "<@&12>", "")] == ["12"] * 3 + [None] * 3
    assert api.default_avatar("77", "0") == api.default_avatar("77") == api.CDN + "/embed/avatars/0.png"
    assert api.default_avatar(str(5 << 22)).endswith("/5.png") and api.default_avatar("77", "0007").endswith("/2.png")


def test_messages():
    assert api.MESSAGE_LINK.search("see https://ptb.discord.com/channels/@me/1/2 !").groups() == ("1", "2")
    for path in (
        "/channels/1/messages",
        "/channels/1/messages/pins",
        "/channels/1/messages/search",
        "/guilds/1/messages/search",
    ):
        assert api.MESSAGE_LISTS.match(path), path
    assert not api.MESSAGE_LISTS.match("/channels/1/messages/2")
    kept = api.api
    try:
        api.api = FakeApi(
            {
                ("GET", "/channels/1/messages?limit=1&around=2"): (
                    200,
                    [None, {"id": "3"}, {"id": "2", "content": "x"}],
                ),
                ("GET", "/channels/1/messages?limit=1&around=5"): (200, None),
            },
            [],
        )
        assert api.fetch_message("1", "2") == ({"id": "2", "content": "x"}, None)
        assert api.fetch_message("1", "5") == (None, "Couldn't find that message.")
        api.api = lambda *a, **k: (403, None)
        assert api.fetch_message("1", "2") == (None, "Discord said 403.")
        api.api = lambda *a, **k: (0, None)
        assert api.fetch_message("1", "2") == (None, "Discord said nothing.")
    finally:
        api.api = kept
    one, two = {"id": "1", "content": "", "referenced_message": {"id": "9", "content": ""}}, {"id": "2", "content": ""}
    for node in ([one, two], {"messages": [[one], [two]]}):
        assert api.top_messages(node, lambda d: "content" in d) == [one, two]
    assert api.top_messages({"id": "3"}, lambda d: "content" in d) == api.top_messages(None, bool) == []


def test_opened_channel():
    history, typing = api.OpenedChannel(), api.OpenedChannel(typing=True)
    assert history.id is None and history.note(request("/channels/5/messages")) and history.id == "5"
    assert not history.note(request("/channels/5/messages")), "still the same one"
    assert not history.note(request("/channels/6/typing")) and typing.note(request("/channels/6/typing"))
    assert not typing.note(types.SimpleNamespace()), "a request without a path"


def test_server_names():
    names = api.ServerNames()
    names.on_dispatch("READY", {"guilds": [{"id": "1", "properties": {"name": "Cave"}}, {"id": "2"}, None]})
    names.on_dispatch("GUILD_CREATE", {"id": "3", "name": "Cave club"})
    names.on_dispatch("GUILD_UPDATE", {"id": "3"})
    assert names == {"1": "Cave", "2": "2", "3": "Cave club"}
    kept = api.guild_names
    try:
        api.guild_names = lambda *a, **k: {"2": "Lake"}
        assert names.find(" cave ") == ["1"] and names.find("cav") == ["1", "3"] and names.find("77") == ["77"]
        assert names.find("lake") == ["2"] and names.find("") == []
    finally:
        api.guild_names = kept
    assert names.not_one([]) == "No server called that." and names.not_one(["1", "3"]) == "Which one? Cave, Cave club"
    names.on_dispatch("GUILD_DELETE", {"id": "3"})
    assert "3" not in names


def test_recent():
    r = api.Recent(2)
    r["a"], r["b"] = 1, 2
    r["a"] = 3
    r["c"] = 4
    assert dict(r) == {"a": 3, "c": 4} and r.get("b") is None


def test_download():
    asked = []

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n=None):
            return b"abcdef"[:n]

    kept = plugin_tools.urllib.request.urlopen
    plugin_tools.urllib.request.urlopen = (
        lambda req, timeout: asked.append((req.full_url, req.headers, timeout)) or Answer()
    )
    try:
        assert (
            api.download("https://example.com/a") == b"abcdef"
            and api.download("https://example.com/a", limit=2) == b"ab"
        )
    finally:
        plugin_tools.urllib.request.urlopen = kept
    assert asked[0] == ("https://example.com/a", {"User-agent": "oncord"}, 10)


def test_lookups():
    lock = threading.Lock()
    todo, done = api.Lookups(lock), []

    def work():
        while len(done) < 4:
            done.append(todo.next())

    t = threading.Thread(target=work, daemon=True)
    t.start()
    time.sleep(0.05)
    assert done == [], "waits while there is nothing"
    with lock:  # the thread can't take one before we're through
        todo.add("b")
        todo.add("c")
        todo.add("a", first=True)
    end = time.time() + 5
    while len(done) < 3 and time.time() < end:
        time.sleep(0.01)
    assert done == ["a", "b", "c"]
    with lock:
        todo.add("d")
    t.join(5)
    assert done[3] == "d"

    # per_minute: the third within a minute waits until the first is a minute old
    now, slept = [1000.0], []
    kept = plugin_tools.time
    plugin_tools.time = types.SimpleNamespace(
        monotonic=lambda: now[0], sleep=lambda s: (slept.append(s), now.__setitem__(0, now[0] + s))
    )
    try:
        todo = api.Lookups(lock, per_minute=2)
        for key in "xyz":
            todo.add(key)
        assert todo.next() == "x"
        now[0] += 10
        assert todo.next() == "y" and not slept
        assert todo.next() == "z" and slept == [50.0], slept
    finally:
        plugin_tools.time = kept


def test_plugins_import_plainly():
    """No plugin loads another file by path, or keeps its own copy of these."""
    for path in sorted((ROOT / "plugins").glob("*/plugin.py")):
        src = path.read_text(encoding="utf-8")
        assert "spec_from_file_location" not in src, f"{path.parent.name}: import it (docs/writing-plugins.md)"
        assert "1420070400" not in src, f"{path.parent.name}: use created_ms() or new_id()"
        assert not re.search(r"while len\((\w+)\) > KEEP\w*:\n\s+\1\.pop\(next", src), f"{path.parent.name}: use Recent"


if __name__ == "__main__":
    test_ids()
    test_messages()
    test_opened_channel()
    test_server_names()
    test_recent()
    test_download()
    test_lookups()
    test_plugins_import_plainly()
    print("plugin api ok")
