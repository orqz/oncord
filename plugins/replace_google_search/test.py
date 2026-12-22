# SPDX-License-Identifier: GPL-3.0-or-later
"""ReplaceGoogleSearch: engines and encoding. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi  # noqa: E402

from parity_common import P, menu, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_api


def test_parity_replace_google_search():
    calls = []

    N = "ReplaceGoogleSearch"
    pl = P[N]
    assert pl.DESCRIPTION
    turn_on(N)
    out = oncord.plugin_command(N, "  cats & dogs?  ")
    assert out == "Google: <https://www.google.com/search?q=cats%20%26%20dogs%3F>", out
    set_setting(N, "replacementEngine", "custom")
    assert oncord.plugin_command(N, "x").startswith("Google: ")  # no engine of your own yet
    assert oncord.plugin_command(N, "kagi it's (fine)") == "Kagi: <https://kagi.com/search?q=it's%20(fine)>"
    set_setting(N, "customEngineName", "Mine")
    set_setting(N, "customEngineURL", "https://mine.example/?q=")
    assert set(pl.engines()) == {*pl.DEFAULT_ENGINES, "Mine"}
    # names that saved settings may hold
    for name in "Bing Brave DuckDuckGo GitHub Google Kagi Reddit Startpage Wikipedia Yahoo Yandex".split():
        set_setting(N, "replacementEngine", name)
        assert oncord.plugin_command(N, "x").startswith(f"{name}: <https://"), name
    set_setting(N, "replacementEngine", "custom")
    assert oncord.plugin_command(N, "x") == "Mine: <https://mine.example/?q=x>"
    set_setting(N, "replacementEngine", "Bing")
    assert oncord.plugin_command(N, "x") == "Bing: <https://www.bing.com/search?q=x>"
    oncord_api.api = FakeApi(
        {("GET", "/channels/1/messages?limit=1&around=2"): (200, [{"id": "2", "content": "héllo"}])}, calls
    )
    assert (
        oncord.plugin_command(N, "https://discord.com/channels/@me/1/2")
        == "Bing: <https://www.bing.com/search?q=h%C3%A9llo>"
    )
    assert "Engines" in oncord.plugin_command(N, "")

    opened = []
    pl.open_link = lambda url: opened.append(url) or True
    assert menu("message", N, "search", "1", "2") is None and opened == ["https://www.bing.com/search?q=h%C3%A9llo"]
    print("ReplaceGoogleSearch ok")


if __name__ == "__main__":
    test_parity_replace_google_search()
