# SPDX-License-Identifier: GPL-3.0-or-later
"""The user's own plugins (core/own_plugins.py, own_guard.py): nothing runs before it's allowed and switched on, a
broken one harms nothing else and says what's wrong, and a changed file loads again."""

import json
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

import helpers

import parity_common as pc
from parity_common import ROOT, P, oncord

import backup
import connections_page
import menus
import oncord_api
import oncord_native
import own_guard
import own_plugins
import paths
import plugin_loader
import plugin_switch
import settings_page
import settings_store

FOLDER = own_plugins.folder()
RAN = Path(tempfile.mkdtemp()) / "ran.txt"  # plugins write here when they run
GOOD = f"""
NAME = "{{name}}"
DESCRIPTION = "Hides messages that say hello"
open({str(RAN)!r}, "a").write("{{name}}\\n")
from oncord_api import DROP

def on_dispatch(event, data):
    if event == "MESSAGE_CREATE" and data.get("content") == "hello {{name}}":
        return DROP
"""


def write(folder, source, file="plugin.py"):
    path = FOLDER / folder / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    write.time += 10**9  # each write counts as a new one, however coarse the file system's clock is
    os.utime(path, ns=(write.time, write.time))


write.time = time.time_ns()


def fresh(allowed=True):
    """No plugins of one's own."""
    if FOLDER.exists():
        helpers.remove_tree(FOLDER)
    own_plugins.sync()
    plugin_loader.resume()
    RAN.unlink(missing_ok=True)
    pc.sent.clear()
    own_plugins._switched_off.clear()
    own_plugins._older.clear()
    own_plugins.settled()
    settings_store.edit_settings(lambda data: (data.clear(), data.update(plugins={})))
    if allowed:
        own_plugins.allow()


def ran():
    return RAN.read_text(encoding="utf-8").split() if RAN.exists() else []


def on(name):
    plugin_switch.set_plugin(name, True)


def shown():
    """{NAME or ~own/folder: (on, kind, note)} as the Plugins tab gets it."""
    oncord_native.write_state()
    rows, out = {}, {}
    for line in oncord_native.STATE.read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if line[0] == "%" and fields[1] == "*":
            out[fields[0][1:]] = rows[fields[0][1:]], fields[2], fields[7] if len(fields) > 7 else "", fields[4]
        elif line[0] not in "%@#":
            rows[fields[0]] = fields[1] == "1"
    return {name: row[:3] for name, row in out.items() if row[3] == own_plugins.TYPE}


def message(text):
    return pc.dispatch("MESSAGE_CREATE", helpers.message(content=text))


def test_nothing_runs_by_itself():
    fresh(allowed=False)
    write("mine", GOOD.format(name="Mine"))
    # what a backup or an older oncord could leave behind
    settings_store.edit_settings(lambda data: data.update(plugins={"Mine": True}, own_plugins={"on": ["mine"]}))
    own_plugins.sync(starting=True)
    assert shown() == {"Mine": (False, "locked", "")} and not ran()
    on("Mine")  # an older native side can still show a switch
    assert not shown()["Mine"][0] and not ran(), "not before the user has read what a plugin can do"
    settings_page.page_action("allow_plugins")
    own_plugins.sync()
    assert shown() == {"Mine": (False, "own", "")} and not ran(), "agreeing starts nothing"
    on("Mine")
    assert shown() == {"Mine": (True, "own", "")} and ran() == ["Mine"]
    assert message("hello Mine") is oncord_api.DROP and message("hi")["content"] == "hi"
    plugin_switch.set_plugin("Mine", False)
    assert message("hello Mine") is not oncord_api.DROP and plugin_loader.find("Mine") is None


def test_after_a_restart():
    fresh()
    write("mine", GOOD.format(name="Mine"))
    own_plugins.sync()
    on("Mine")
    own_plugins._unload("mine")
    own_plugins.sync(starting=True)
    assert plugin_loader.is_on("Mine") and ran() == ["Mine"] * 2


def test_removed_and_put_back():
    """Another plugin in a folder of the same name isn't switched on already."""
    fresh()
    write("mine", GOOD.format(name="Mine"))
    own_plugins.sync()
    on("Mine")
    helpers.remove_tree(FOLDER / "mine")
    own_plugins.sync()
    assert shown() == {} and plugin_loader.find("Mine") is None
    write("mine", GOOD.format(name="Stranger"))
    own_plugins.sync()
    assert shown() == {"Stranger": (False, "own", "")} and "Stranger" not in ran()


def test_backup():
    """A backup neither has the switches of one's own plugins nor changes them."""
    fresh()
    write("mine", GOOD.format(name="Mine"))
    own_plugins.sync()
    on("Mine")
    text = backup._snapshot(settings_store.read_settings())
    assert own_plugins.KEY not in text and '"mine"' not in text
    data = settings_store.read_settings()
    backup._merge(data, {"plugins": {"Mine": False}})
    assert own_plugins._state(data) == (True, ("mine",))


def test_what_is_wrong():
    fresh()
    write("a_syntax", 'NAME = "Syntax"\n\ndef on_dispatch(event, data)\n    pass\n')
    write("b_import", 'NAME = "Import"\nimport requests_of_mine\n')
    write("c_crash", 'NAME = "Crash"\n\nx = {}["gone"]\n')
    write("d_exit", 'NAME = "Exit"\nimport sys\nsys.exit("bye")\n')
    write("e_taken", 'NAME = "notrack"\n')
    write("f_name", 'NAME = "My Plugin!"\n')
    write("g_number", "NAME = 5\n")
    write("h_twice", 'NAME = "Syntax"\n')
    write("i_native", "", "native.c")
    write("j_both", 'NAME = "Both"\n')
    write("j_both", "", "native.c")
    write("k_bare", "x = 1\n")
    write("l_hook", 'NAME = "Hook"\non_dispatch = 5\n')
    write("m_async", 'NAME = "Async"\nasync def on_dispatch(event, data): pass\n')
    write("n_text", 'NAME = "Text"\nDESCRIPTION = 7\n')
    write("o_events", 'NAME = "Events"\nEVENTS = 3\n')
    write("p_empty/inside", 'NAME = "Inside"\n')
    write("q_system", 'NAME = "System"\nSYSTEMS = ("amiga",)\n')
    write("r_utf", "")
    (FOLDER / "r_utf" / "plugin.py").write_bytes('NAME = "Ä"\n'.encode("utf-16"))
    (FOLDER / "single.py").write_text('NAME = "Single"\n', encoding="utf-8")
    write("_not_shown", "x = 1\n")
    write("z_good", GOOD.format(name="Good"))
    own_plugins.sync()
    first = shown()
    assert not any(is_on for is_on, _kind, _note in first.values()) and not ran()
    for name in ("Syntax", "Import", "Crash", "Exit", "Both", "k_bare", "Hook", "Async", "Text", "Events", "Good"):
        assert first[name][1] == "own", name
        on(name)
    got = {name: (kind, note) for name, (_on, kind, note) in shown().items()}
    assert got == {
        "Syntax": ("own", "Line 3: expected ':'"),
        "Import": ("own", "Line 2: oncord has no module called requests_of_mine"),
        "Crash": ("own", "Line 3: KeyError: 'gone'"),
        "Exit": ("own", "Line 3: SystemExit: bye"),
        "~own/e_taken": ("locked", "oncord already has a plugin called notrack. Give yours another NAME"),
        "~own/f_name": ("locked", "Its NAME can only have letters, digits, - and _, at most 40"),
        "~own/g_number": ("locked", 'NAME has to be a plain text, such as NAME = "MyPlugin"'),
        "~own/h_twice": (
            "locked",
            "Your folder a_syntax has a plugin with this NAME too. Give this one another NAME",
        ),
        "~own/i_native": ("locked", "native.c can't run from this folder"),
        "Both": ("own", "native.c can't run from this folder, only plugin.py does"),
        "k_bare": ("own", ""),
        "Hook": ("own", "on_dispatch has to be a function"),
        "Async": ("own", "on_dispatch can't be async"),
        "Text": ("own", "DESCRIPTION has to be a text"),
        "Events": ("own", 'EVENTS has to be a list, such as ("MESSAGE_CREATE",)'),
        "~own/p_empty": ("locked", "There is no plugin.py in this folder"),
        "System": ("locked", "Its SYSTEMS leaves this system out"),
        "~own/r_utf": ("locked", "plugin.py isn't saved as UTF-8"),
        "~own/single.py": ("locked", "Put this file in a folder of its own and call it plugin.py"),
        "Good": ("own", ""),
    }, got
    assert message("hello Good") is oncord_api.DROP, "the good one works beside them"
    log = (Path(os.environ["ONCORD_DATA_DIR"]) / "oncord.log").read_text(encoding="utf-8")
    assert "def on_dispatch(event, data)\n" in log and "KeyError: 'gone'" in log, "the log has the whole error"
    assert P["NoTrack"] in plugin_loader.PLUGINS and plugin_loader.find("notrack") is None


def test_every_name_of_ours_is_taken():
    """Also a plugin that isn't for this system, whatever the case."""
    for path in (ROOT / "plugins").glob("*/plugin.py"):
        name = re.search(r'^NAME = "(\w+)"', path.read_text(encoding="utf-8"), re.M)
        assert name and plugin_loader.is_ours(name[1].upper()), path


HOOKS = """
import json, sys, time, threading
import oncord_api
from oncord_api import later, block
NAME = "{name}"
{body}
"""


def own(name, body, **more):
    write(name.lower(), HOOKS.format(name=name, body=body))
    own_plugins.sync()
    on(name)
    assert plugin_loader.find(name), shown()[name]


def note(name):
    return shown()[name][2]


def test_errors_in_hooks():
    fresh()
    own("Half", 'def on_dispatch(event, data):\n    data["content"] = "half done"\n    data["no"]["thing"]\n')
    assert message("hi")["content"] == "hi", "what a crashed hook changed is left out"
    assert re.fullmatch(r"on_dispatch, line \d+: KeyError: 'no'", note("Half")), note("Half")
    own("Leaves", "def on_dispatch(event, data):\n    sys.exit()\n")
    own("Junk", 'def on_dispatch(event, data):\n    data["x"] = {1, 2}\n    return True\n')
    own("Fine", 'def on_dispatch(event, data):\n    data["content"] += "!"\n    return True\n')
    assert message("hi")["content"] == "hi!" and "x" not in message("hi")
    assert "isn't JSON" in note("Junk") and "SystemExit" in note("Leaves")
    plugin_switch.set_plugin("Junk", False)
    assert note("Junk") == ""


def test_wrong_answers():
    fresh()
    own("Yes", "def on_request(req):\n    return True\n")
    own("No", "def on_request(req):\n    return False\n")
    own("Late", "def on_request(req):\n    return later(lambda: 'text')\n")
    own("Gone", "def on_request(req):\n    return later(sys.exit)\n")
    flow, body = pc.send("POST", "/api/v9/channels/5/messages", {"content": "hi"})
    assert flow.response is None and body == {"content": "hi"}
    assert note("Yes") == "on_request: it has to return None, block() or later(), not a bool"
    assert note("No") == "" and "not a str" in note("Late") and "SystemExit" in note("Gone")
    own("Blocks", "def on_request(req):\n    return block()\n")
    assert pc.send("POST", "/api/v9/channels/5/messages", {"content": "hi"})[0].response.status_code == 204


def test_answers_and_later():
    fresh()
    own("Now", "def on_response(req, data):\n    data['now'] = 1\n    return True\n")
    own(
        "Slowly",
        "def on_response(req, data):\n    def work():\n        data['later'] = 1\n        return True\n    return later(work)\n",
    )
    own(
        "Broken",
        "def on_response(req, data):\n    def work():\n        data['bad'] = 1\n        1 / 0\n    return later(work)\n",
    )
    assert pc.answer("/api/v9/users/7/profile", {"id": "7"}) == {"id": "7", "now": 1, "later": 1}
    assert "ZeroDivisionError" in note("Broken")


def test_endless():
    """Discord waits for a hook, so one that doesn't end is stopped, once and for all."""
    fresh()
    kept, own_guard.HOOK_SECONDS = own_guard.HOOK_SECONDS, 0.5
    try:
        for name, loop in {
            "Loop": "    while True: pass\n",
            "Stubborn": "    while True:\n        try: 1 / 0\n        except Exception: pass\n",
            "Sleeps": "    time.sleep(0.8)\n",
        }.items():
            own(name, f"def on_dispatch(event, data):\n{loop}")
            began = time.monotonic()
            assert message("hi")["content"] == "hi"
            assert time.monotonic() - began < 3, name
            is_on, _kind, text = shown()[name]
            assert not is_on and "took longer than 0.5 seconds" in text, text
            began = time.monotonic()
            message("hi")
            assert time.monotonic() - began < 0.4, "it isn't asked again"
        on("Sleeps")  # another try, as the user asked
        assert shown()["Sleeps"] == (True, "own", "")
    finally:
        own_guard.HOOK_SECONDS = kept


def test_hangs_while_loading():
    fresh()
    kept, own_plugins.LOAD_SECONDS = own_plugins.LOAD_SECONDS, 0.5
    try:
        write("loop", 'NAME = "Loop"\nwhile True:\n    pass\n')
        write("wait", 'NAME = "Wait"\nimport threading\nthreading.Event().wait(2.5)\n')
        own_plugins.sync()
        for name in ("Loop", "Wait"):
            began = time.monotonic()
            on(name)
            assert time.monotonic() - began < 2.4, name
            assert "took longer than 0.5 seconds" in note(name).lower() and plugin_loader.find(name) is None
    finally:
        own_plugins.LOAD_SECONDS = kept


def test_too_many_errors():
    fresh()
    stopped = []
    kept, plugin_loader.hooks["stopped"] = plugin_loader.hooks["stopped"], stopped.append
    try:
        own("Fails", "def on_dispatch(event, data):\n    1 / 0\n")
        for _ in range(plugin_loader.MOST_ERRORS + 5):
            message("hi")
    finally:
        plugin_loader.hooks["stopped"] = kept
    is_on, _kind, text = shown()["Fails"]
    assert stopped == ["Fails"] and not is_on
    assert re.fullmatch(r"oncord switched it off\. on_dispatch, line \d+: ZeroDivisionError: .*", text), text
    write("fails", HOOKS.format(name="Fails", body="def on_dispatch(event, data):\n    pass\n"))
    own_plugins.sync()
    assert shown()["Fails"] == (True, "own", ""), "a new version gets a new chance"


def test_stop_notice():
    said = []
    fresh()
    own("Fails", "def on_command(args):\n    1 / 0\n")
    plugin_loader._stopped |= {"Fails"}
    plugin_switch._stop_notice["names"].add("Fails")
    kept, plugin_switch.notices.show_notice = plugin_switch.notices.show_notice, lambda *a, **k: said.append(a)
    try:
        plugin_switch.send_stop_notice()
    finally:
        plugin_switch.notices.show_notice = kept
    text = "Fails is off after an error. Settings > oncord > Plugins says what went wrong."
    assert said == [("Your plugins", text)]


def test_menus_and_settings():
    fresh()
    own(
        "Menus",
        """
from oncord_api import message_menu, define_settings, palette_layers
SETTINGS = define_settings(NAME, {"word": {"type": "string", "default": "x", "on_change": lambda value: 1 / 0}},
                           more=lambda: {"k": {}} if BAD else {})
BAD = []
message_menu(NAME, "good", "Good", lambda c, m: "clicked")
message_menu(NAME, "bad", "Bad", lambda c, m: 1 / 0)
message_menu(NAME, "label", lambda: 1 / 0, lambda c, m: None)
message_menu(NAME, "when", "When", lambda c, m: None, when=lambda i: 1 / 0)
palette_layers[NAME] = lambda: {}
""",
    )
    assert {e[1] for e in menus.menu_entries() if e[0] == "Menus"} == {"good", "bad", "when"}
    assert pc.menu("message", "Menus", "good", "5", "6") == "clicked"
    assert pc.menu("message", "Menus", "bad", "5", "6") is None and "a menu entry" in note("Menus")
    menus.menu_update("message", "6")
    assert "when()" in note("Menus")
    state = oncord_native.STATE.read_text(encoding="utf-8")
    assert "%Menus\tword\tstring\tx\tword\t\t\n" in state
    oncord_native.hooks["set_plugin_setting"]("Menus", "word", "y")
    assert "ZeroDivisionError" in note("Menus")
    plugin_loader.find("Menus").BAD.append(1)
    assert not [row for row in oncord_native.hooks["plugin_settings"]() if row[0] == "Menus"]
    assert plugin_loader.own_errors["Menus"].startswith("SETTINGS: KeyError"), "the page is written all the same"
    plugin_switch.set_plugin("Menus", False)
    assert not [e for e in menus.menu_entries() if e[0] == "Menus"] and "Menus" not in oncord_api.palette_layers


def test_loads_again():
    fresh()
    body = "def on_dispatch(event, data):\n    data['content'] += {0!r}\n    return True\n"
    switched = "def on_switch(on):\n    open(" + repr(str(RAN)) + ", 'a').write(f'{on}\\n')\n"
    own("Edit", body.format("1") + switched)
    calls, told = [], []
    kept, own_plugins.notices.show_notice = own_plugins.notices.show_notice, lambda *a, **k: told.append(a)
    look = lambda: own_plugins.check(lambda: calls.append(1))  # noqa: E731
    try:
        look(), look()
        assert message("a")["content"] == "a1" and not told
        write("edit", HOOKS.format(name="Edit", body=body.format("2") + switched))
        look()
        assert message("a")["content"] == "a1", "it may still be being saved"
        look()
        assert message("a")["content"] == "a2" and ran() == ["True", "False", "True"]
        write("edit", "NAME = 'Edit'\ndef broken(:\n")
        look(), look()
        assert message("a")["content"] == "a" and shown()["Edit"] == (True, "own", "Line 2: invalid syntax")
        write("edit", HOOKS.format(name="Edit", body=body.format("3")))
        look(), look()
        assert message("a")["content"] == "a3" and shown()["Edit"] == (True, "own", "")
        n = len(calls)
        look(), look()
        assert len(calls) == n, "nothing to write without a change"
    finally:
        own_plugins.notices.show_notice = kept
    again = "Loaded again. Messages and lists that are already open stay as they are until you restart Discord"
    assert told == [("Edit", again), ("Edit", "Line 2: invalid syntax"), ("Edit", again)], told


def test_an_older_copy_runs_on():
    fresh()
    stop = threading.Event()
    sys.modules["stop_of_the_test"] = stop
    body = "import stop_of_the_test\ndef work():\n    stop_of_the_test.wait(20)\nthreading.Thread(target=work, daemon=True).start()\n"
    own("Threads", body)
    write("threads", HOOKS.format(name="Threads", body=""))
    own_plugins.sync()
    assert note("Threads") == "An older copy of this still runs. Restart Discord to stop it"
    stop.set()
    helpers.wait_until(lambda: note("Threads") == "")


def test_crashes_of_the_whole_proxy():
    """os._exit() in a plugin would end oncord at each start: after two short ones they are off."""
    fresh()
    write("mine", GOOD.format(name="Mine"))
    own_plugins.sync()
    on("Mine")
    file = own_plugins._starts_file()
    assert not own_plugins._too_many_crashes() and file.read_text(encoding="utf-8").split() == ["1", str(os.getpid())]
    assert not own_plugins._too_many_crashes() and file.read_text(encoding="utf-8")[0] == "1", "an update isn't a start"
    file.write_text("1 0\n", encoding="utf-8")
    assert not own_plugins._too_many_crashes() and file.read_text(encoding="utf-8")[0] == "2"
    file.write_text("2 0\n", encoding="utf-8")
    assert own_plugins._too_many_crashes() and not file.exists()
    own_plugins.sync(starting=True)
    assert shown()["Mine"] == (False, "own", "oncord stopped twice while this was on, so it's off now")
    on("Mine")
    assert shown()["Mine"] == (True, "own", "")


def test_connections():
    """Where oncord's page doesn't fit: only what can be switched."""
    fresh(allowed=False)
    write("mine", GOOD.format(name="Mine"))
    write("bad", "NAME = 5\n")
    own_plugins.sync()
    names = lambda: [c["id"] for c in connections_page.fake_connections()]  # noqa: E731
    assert "mine.oncord" not in names()
    own_plugins.allow()
    assert "mine.oncord" in names() and not [n for n in names() if "~" in n]


def test_restart_prompt():
    fresh()
    write("mine", GOOD.format(name="Mine"))
    write("menu", 'NAME = "OnlyMenu"\nfrom oncord_api import message_menu\n')
    own_plugins.sync()
    assert plugin_switch.restart_needed("Mine") and not plugin_switch.restart_needed("OnlyMenu")
    on("Mine")
    plugin_switch._restart_prompt["before"]["Mine"] = False
    kept = plugin_switch.notices.show_notice
    plugin_switch.notices.show_notice = lambda *a, **k: True
    try:
        assert plugin_switch.send_restart_prompt() == "Restart Discord to apply Mine."
    finally:
        plugin_switch.notices.show_notice = kept


def test_the_page():
    fresh(allowed=False)
    opened = []
    kept, settings_page.open_path = settings_page.open_path, lambda path: opened.append(str(path))
    try:
        assert not FOLDER.exists()
        settings_page.page_action("open_plugins")
        settings_page.page_action("open_guide")
    finally:
        settings_page.open_path = kept
    assert FOLDER.is_dir() and opened[0] == str(FOLDER) == str(paths.config_dir() / "plugins")
    assert opened[1].endswith("/docs/writing-plugins.md") and (ROOT / "docs" / "writing-plugins.md").is_file()
    oncord_native.write_state()
    assert "%~own\tagreed\ttext\t0\t" in oncord_native.STATE.read_text(encoding="utf-8")
    page = (ROOT / "preload" / "ui" / "page.c").read_text(encoding="utf-8")
    buttons = page[page.index("*const ACTIONS[]") :]
    for name in re.findall(r'"(\w+)"', buttons[: buttons.index("};")]):
        assert name in settings_page.PAGE_ACTIONS, name


def test_the_guide():
    """The example in docs/writing-plugins.md works as it stands."""
    fresh()
    text = (ROOT / "docs" / "writing-plugins.md").read_text(encoding="utf-8")
    write("my_first", re.search(r"```python\n(.+?)```", text, re.S)[1])
    own_plugins.sync()
    ((name, row),) = shown().items()
    assert row == (False, "own", "") and name == "MyFirst"
    on(name)
    assert shown()[name] == (True, "own", "")
    _flow, body = pc.send("POST", "/api/v9/channels/5/messages", {"content": "well (shrug)"})
    assert body["content"] == "well ¯\\_(ツ)_/¯"
    assert pc.menu("message", name, "id", "5", "6") == "This message has the ID 6"
    lines = re.search(r"`(from logs [^`]+)`, then `([^`]+)`", text)
    own("Logs", f"{lines[1]}\n{lines[2]}\n")
    assert "got here" in (Path(os.environ["ONCORD_DATA_DIR"]) / "oncord.log").read_text(encoding="utf-8")


def test_start():
    """start() comes back in time, and its thread notices a new folder."""
    fresh()
    write("mine", GOOD.format(name="Mine"))
    own_plugins.sync()
    on("Mine")
    own_plugins._unload("mine")
    changed = []
    own_plugins.start(changed=lambda: changed.append(1), interval=0.05)
    assert plugin_loader.is_on("Mine"), "loaded before the state is written"
    write("other", GOOD.format(name="Other"))
    helpers.wait_until(lambda: own_plugins.entry("Other") is not None)
    helpers.wait_until(lambda: len(changed) > 1)
    assert json.loads(settings_store.CONFIG.read_text(encoding="utf-8"))[own_plugins.KEY] == {
        "agreed": True,
        "on": ["mine"],
    }


if __name__ == "__main__":
    assert oncord
    for test_name, test in list(globals().items()):
        if test_name.startswith("test_"):
            test()
    print("own plugins ok")
