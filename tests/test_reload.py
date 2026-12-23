# SPDX-License-Identifier: GPL-3.0-or-later
"""mitmproxy loads core/oncord.py again after the updater swapped the files: every module is new then, and
what Phoenix told the old ones is kept."""

import sys
import types
from pathlib import Path

from mitmproxy.addons.script import load_script

import parity_common  # noqa: F401  (temp folders; its own copy of oncord goes first)

ADDON = str(Path(__file__).resolve().parent.parent / "core" / "oncord.py")


def test_reload():
    first = load_script(ADDON)
    api, account, guilds, local = (sys.modules[n] for n in ("oncord_api", "account", "oncord_guilds", "local_only"))
    api.API_HEADERS["authorization"] = "TOKEN"
    account.me["id"] = "42"
    local.ours("1300000000000000007")
    guilds.on_dispatch("GUILD_CREATE", {"id": "1", "name": "One"})
    native = sys.modules["oncord_native"]

    second = load_script(ADDON)
    for hook in ("request", "response", "responseheaders", "websocket_message", "websocket_end"):
        assert callable(getattr(second, hook)) and getattr(second, hook) is not getattr(first, hook)
    new = sys.modules["oncord_api"]
    assert new is not api and new.API_HEADERS == {"authorization": "TOKEN"} and new.my_id() == "42"
    assert sys.modules["oncord_guilds"].guild_name("1") == "One"
    assert sys.modules["local_only"].is_ours("1300000000000000007"), "still kept away from Discord"
    assert native.apply_requests is sys.exit, "the old thread that reads the page's clicks ends"
    assert sys.modules["oncord_native"].apply_requests() is False


def test_from_a_version_with_the_chat():
    """v0.1 kept who you are in oncord_dm, and Discord shows its chat until it restarts."""
    load_script(ADDON)
    older = types.ModuleType("oncord_dm")
    older.me, older.history, older.ENABLED = {"id": "77", "username": "bea"}, [], True
    del sys.modules["account"]
    sys.modules["oncord_dm"] = older
    load_script(ADDON)
    assert sys.modules["oncord_api"].my_id() == "77" and "oncord_dm" not in sys.modules
    assert sys.modules["local_only"].is_ours("1000000000000000003"), "what you write there stays on this PC"


def test_from_a_version_without_something():
    """An older version doesn't have everything this one carries over: v0.2.3 had no local_only._files."""
    load_script(ADDON)
    sys.modules["account"].me["id"] = "42"
    del sys.modules["local_only"]._files
    load_script(ADDON)
    assert sys.modules["oncord_api"].my_id() == "42" and hasattr(sys.modules["local_only"], "_files")


if __name__ == "__main__":
    test_reload()
    test_from_a_version_without_something()
    test_from_a_version_with_the_chat()
    print("reload ok")
