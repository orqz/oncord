# SPDX-License-Identifier: GPL-3.0-or-later
"""core/discord_users.py: people by id from what the proxy saw, else GET /users/{id}/profile. Never GET
/users/{id}, which Discord refuses to user accounts."""

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import answer, dispatch  # noqa: F401

import discord_users as U
import gateway
import oncord_api

ROOT = pathlib.Path(__file__).resolve().parent.parent
asked = []


def fake(method, path, body=None, timeout=10):
    asked.append((method, path))
    if path.startswith("/users/9/profile"):
        return 200, {"user": {"id": "9", "username": "nine", "avatar": "h9"}, "user_profile": {}}
    return 403, {"message": "Missing Access", "code": 50001}


oncord_api.api = fake
U.reset()

# your own user, from READY: never asked for
gateway._dispatch(
    "READY",
    {
        "user": {"id": "42", "username": "me", "avatar": "mine"},
        "users": [{"id": "5", "username": "five"}],
        "guilds": [],
        "private_channels": [],
        "relationships": [],
    },
)
assert U.find_user("42") == ({"id": "42", "username": "me", "avatar": "mine"}, 200, None)
assert U.find_user("5")[0]["username"] == "five"
# people in events and in the answers that list them
gateway._dispatch(
    "MESSAGE_CREATE", {"id": "1", "channel_id": "2", "content": "", "author": {"id": "6", "username": "six"}}
)
answer("/api/v9/guilds/3/members?limit=1", [{"user": {"id": "7", "username": "seven"}}])
answer("/api/v9/guilds/3", {"id": "3", "owner": {"id": "8", "username": "not read: not a list of people"}})
assert U.known_user("6")["username"] == "six" and U.known_user("7")["username"] == "seven"
assert U.known_user("8") is None
assert not asked, asked

# someone never seen: their profile, as Phoenix asks (with the server when given)
user, status, data = U.find_user("9", guild_id="3")
assert user["username"] == "nine" and status == 200 and asked == [("GET", "/users/9/profile?guild_id=3")], asked
assert U.find_user("9")[2] is None, "now known"
user, status, _ = U.find_user("10")
assert user is None and status == 403 and asked[-1] == ("GET", "/users/10/profile")
assert all(p.split("?")[0].endswith("/profile") for _m, p in asked)

# the bound
for i in range(U.KEEP + 10):
    U._keep({"id": str(10**17 + i), "username": "x"})
assert len(U._people) == U.KEEP

# nobody asks for GET /users/{id} any more
plain = re.compile(r"""["']/users/(\{[^}]*\}|%s|\d+)["']""")
for f in list((ROOT / "plugins").glob("*/plugin.py")) + list((ROOT / "core").glob("*.py")):
    for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        assert "path ==" in line or not plain.search(line), (
            f"{f.name}:{n} asks for GET /users/{{id}}, refused to user accounts: use find_user"
        )
print("discord users ok")
