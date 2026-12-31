# SPDX-License-Identifier: GPL-3.0-or-later
"""KeywordNotify: its Keywords setting, whole words only, and what the notice says."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, notes, oncord_api, set_setting, turn_on


def test_keyword_notify():
    N = "KeywordNotify"
    kn = P[N]
    turn_on(N)

    def said(text, **more):
        return dispatch(
            "MESSAGE_CREATE",
            {"id": "1", "channel_id": "9", "content": text, "author": {"id": "7", "username": "bob"}, **more},
        )

    said("phoenix")
    assert notes == [], "no keywords yet"
    set_setting(N, "words", "Phoenix, two words,, c++")
    said("the phoenix\nflies")
    assert notes == ["bob wrote Phoenix: the phoenix flies"], notes
    said("phoenixes")
    said("two  words")
    assert len(notes) == 1, "whole words only"
    said("I like C++ and two words")
    assert notes[-1].startswith("bob wrote two words, c++: "), notes
    said("phoenix", author={"id": ME})
    said("phoenix", author={"id": "8", "bot": True})
    said("phoenix", author={"id": oncord_api.ONCORD_USER_ID})
    assert len(notes) == 2, "not you, no bots, not oncord"
    dispatch("GUILD_CREATE", {"id": "5", "name": "Home", "channels": [{"id": "50", "name": "general", "type": 0}]})
    said("phoenix", channel_id="50", guild_id="5")
    assert notes[-1] == "bob wrote Phoenix in #general, Home: phoenix", notes

    set_setting(N, "people", "41, @Alice")
    notes.clear()
    said("hello", author={"id": "41", "username": "carol"})
    said("hi", author={"id": "43", "username": "alice"})
    said("the phoenix", author={"id": "43", "username": "alice"})
    said("hello", author={"id": "44", "username": "dan", "global_name": "Alice"})
    said("hello", author={"id": "41", "bot": True})
    assert notes == ["carol wrote: hello", "alice wrote: hi", "alice wrote Phoenix: the phoenix"], notes

    oncord_api.save_config(N, {"keywords": ["old", "c++"], "words": "new"})
    assert kn.keywords() == ["old", "c++", "new"]
    assert oncord_api.config(N) == {"words": "old, c++, new"}
    print("KeywordNotify ok")


if __name__ == "__main__":
    test_keyword_notify()
