# SPDX-License-Identifier: GPL-3.0-or-later
"""ReplaceGoogleSearch: engines and encoding. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, menu, set_setting, turn_on  # noqa: E402

import oncord_api  # noqa: E402


def test_parity_replace_google_search():
    N = "ReplaceGoogleSearch"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    message, opened = {"id": "2"}, []
    oncord_api.api = FakeApi({("GET", "/channels/1/messages?limit=1&around=2"): (200, [message])})
    pl.open_link = lambda url: opened.append(url) or True

    def search(text):
        """The address the menu entry opens for a message with this text."""
        message["content"] = text
        assert menu("message", N, "search", "1", "2") is None
        return opened[-1]

    # Google until you choose another
    assert search("  cats & dogs?  ") == "https://www.google.com/search?q=cats%20%26%20dogs%3F"
    set_setting(N, "replacementEngine", "custom")
    assert search("x") == "https://www.google.com/search?q=x"  # no engine of your own yet
    set_setting(N, "customEngineName", "Mine")
    set_setting(N, "customEngineURL", "https://mine.example/?q=")
    assert search("it's (fine)") == "https://mine.example/?q=it's%20(fine)"
    # names that saved settings may hold
    for name in "Bing Brave DuckDuckGo GitHub Google Kagi Reddit Startpage Wikipedia Yahoo Yandex".split():
        set_setting(N, "replacementEngine", name)
        assert search("x") == pl.DEFAULT_ENGINES[name] + "x", name
    set_setting(N, "replacementEngine", "Bing")
    assert search("héllo") == "https://www.bing.com/search?q=h%C3%A9llo"

    n = len(opened)
    message["content"] = " "
    assert menu("message", N, "search", "1", "2").startswith("Nothing to look up") and len(opened) == n
    pl.open_link = lambda url: False
    message["content"] = "x"
    assert menu("message", N, "search", "1", "2") == "Couldn't open your browser."

    # marked text; Google is Discord's own entry
    pl.open_link = lambda url: opened.append(url) or True

    def label():
        return next((e[2] for e in oncord_api.menu_entries() if e[0] == N and e[4] == "text"), None)

    set_setting(N, "replacementEngine", "Bing")
    assert label() == "Search with Bing"
    assert menu("text", N, "marked", "1", "2", target=" two\nwords ") is None
    assert opened[-1] == "https://www.bing.com/search?q=two%0Awords"
    set_setting(N, "replacementEngine", "custom")
    assert label() == "Search with Mine"
    set_setting(N, "replacementEngine", "Google")
    assert label() is None
    print("ReplaceGoogleSearch ok")


if __name__ == "__main__":
    test_parity_replace_google_search()
