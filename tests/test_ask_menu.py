# SPDX-License-Identifier: GPL-3.0-or-later
"""menus.ask_menu(): an entry that asks first. Nothing runs without the second entry's click. No network."""

import threading

from parity_common import menu, menus, notes

import oncord_native


def lines():
    return menus.menu_when_lines()


def test_ask_menu():
    oncord_native.hooks["menu_entries"] = menus.menu_entries
    done, label = [], ["Yes, Do It to One"]

    def question(gid):
        if gid == "9":
            return "Nothing to do."
        return menus.Ask(f"Do it to {gid}?", label[0], lambda: done.append(gid) or f"Did {gid}.")

    menus.ask_menu("server", "Asker", "do", "Do It", question)
    menus.server_menu("Asker", "later", "Added Later", lambda gid: None)
    order = [(p, a) for p, a, *_ in menus.menu_entries()]
    assert order.index(("Asker", "do-yes")) > order.index(("Asker", "later")), "a yes never pushes another entry down"

    # a yes nobody was asked for
    assert "over" in menu("server", "Asker", "do-yes", "1") and not done
    # nothing to ask
    assert menu("server", "Asker", "do", "9") == "Nothing to do." and not lines()

    # the question does nothing by itself, however often it's clicked
    for _ in range(3):
        said = menu("server", "Asker", "do", "1")
    assert said.startswith("Do it to 1?") and "Yes, Do It to One" in said and "30 seconds" in said, said
    assert not done and lines() == [("Asker", "do-yes", "server", "1")]
    assert "Asker\tdo-yes\tYes, Do It to One\t\tserver\thide" in _entries_file()
    # another server's yes isn't this one's
    assert "over" in menu("server", "Asker", "do-yes", "2") and not done
    assert menu("server", "Asker", "do-yes", "1") == "Did 1." and done == ["1"] and not lines()
    assert "over" in menu("server", "Asker", "do-yes", "1") and done == ["1"], "one yes, once"

    # a new question replaces the old one
    menu("server", "Asker", "do", "1")
    menu("server", "Asker", "do", "2")
    assert lines() == [("Asker", "do-yes", "server", "2")]
    assert "over" in menu("server", "Asker", "do-yes", "1") and done == ["1"]
    # two clicks at once count once
    clicks = [menus.menu_click("server", "Asker", "do-yes", "2", "0") for _ in range(2)]
    [t.join(10) for t in clicks]
    assert done == ["1", "2"], done

    # it runs out: the entry goes and a late click does nothing
    menus.ASK_FOR = 0.2
    menu("server", "Asker", "do", "3")
    assert lines()
    for t in [t for t in threading.enumerate() if isinstance(t, threading.Timer)]:
        t.join(1)
    assert not lines() and "over" in menu("server", "Asker", "do-yes", "3") and done == ["1", "2"]
    menus.ASK_FOR = 30.0

    # a message's question is about the message, a role's about the role
    menus.ask_menu(
        "message", "Asker", "m", "M", lambda cid, mid: menus.Ask("?", "Yes", lambda: done.append((cid, mid)))
    )
    menu("message", "Asker", "m", "10", "20")
    assert ("Asker", "m-yes", "message", "20") in lines()
    menu("message", "Asker", "m-yes", "10", "20")
    assert done[-1] == ("10", "20")
    assert notes
    print("ask_menu ok")


def _entries_file():
    oncord_native.write_menu()
    return oncord_native.menu_path().read_text(encoding="utf-8")


if __name__ == "__main__":
    test_ask_menu()
