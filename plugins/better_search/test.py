# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterSearch: extra filters become query parameters."""

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from urllib.parse import parse_qsl, urlparse

from parity_common import P, send, turn_on  # noqa: E402


def test_parity_better_search():
    N = "BetterSearch"
    b = P[N]
    ID = "123456789012345678"

    def q(path):
        f, _ = send("GET", path)
        assert f.response is None
        return parse_qsl(urlparse(f.request.path).query)

    turn_on()
    assert ("content", "hi slop:5") in q("/api/v9/guilds/1/messages/search?content=hi%20slop%3A5")

    turn_on(N)
    got = q(
        f"/api/v9/guilds/1/messages/search?content=cats%20includeNsfw:true%20repliedToUserId:%20{ID}%20embedType:gif%20slop:7&offset=25"
    )
    assert ("offset", "25") in got
    assert ("content", "cats") in got
    assert ("include_nsfw", "true") in got and ("replied_to_user_id", ID) in got
    assert ("embed_type", "gif") in got and ("slop", "7") in got
    got = q("/api/v9/channels/2/messages/search?content=MENTIONEVERYONE:TRUE%20mentionsRoleId:12%20slop:101")
    assert ("mention_everyone", "true") in got
    assert ("content", "mentionsRoleId:12 slop:101") in got
    for name, value in {
        "include_nsfw": "false",
        "mention_everyone": "true",
        "replied_to_message_id": ID,
        "replied_to_user_id": ID,
        "mentions_role_id": ID,
        "command_id": ID,
        "command_name": "ban",
        "embed_type": "image",
        "embed_provider": "YouTube",
        "slop": "100",
    }.items():
        for typed in (name, name.replace("_", "").upper()):
            assert b.extract(f"a {typed}:{value}  b") == ("a b", [(name, value)]), typed
    for text in ("includeNsfw:truely", "slop:007", "slop:-1", "embedType:", f"commandId:{ID}999"):
        assert b.extract(text) == (text, []), text
    shown = [key for key in b.SETTINGS.defs if key != "filters"]
    names = [name for names in b.PARAMETERS.values() for name in names]
    assert sorted(shown) == sorted(re.sub(r"_(.)", lambda m: m[1].upper(), name) for name in names)
    got = q(f"/api/v9/guilds/1/messages/search?content=commandName:ban%20commandId:{ID}")
    assert not [v for k, v in got if k == "content"] and ("command_name", "ban") in got and ("command_id", ID) in got
    assert ("content", "xslop:5") in q("/api/v9/guilds/1/messages/search?content=xslop:5")
    f, _ = send("GET", "/api/v9/channels/2/messages?content=slop:5")
    assert "slop%3A5" in f.request.path or "slop:5" in f.request.path
    print("BetterSearch ok")


if __name__ == "__main__":
    test_parity_better_search()
