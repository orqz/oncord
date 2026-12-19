import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord

fi = P["FriendInvites"]
assert fi.DESCRIPTION == ("Create and manage friend invite links via slash commands "
                          "(/create friend invite, /view friend invites, /revoke friend invites).")
calls = []
replies = {}


def fake_api(method, path, body=None, timeout=10):
    calls.append((method, path, body))
    return replies[method]


fi.api = fake_api
turn_on("FriendInvites")
cmd = lambda a: oncord.plugin_command("FriendInvites", a)

INV = {"code": "abc", "uses": 2, "max_uses": 5, "expires_at": "2026-12-25T00:00:00+00:00"}
T = 1798156800  # 2026-12-25T00:00:00Z
replies["POST"] = (200, INV)
assert cmd("create") == "discord.gg/abc · Expires: <t:{}:R> · Max uses: `5`".format(T)
assert calls[-1] == ("POST", "/users/@me/invites", {})
assert cmd("create friend invite").startswith("discord.gg/abc")
replies["POST"] = (200, dict(INV, expires_at="2026-12-25T00:00:00.000Z"))
assert "<t:{}:R>".format(T) in cmd("create")

replies["GET"] = (200, [INV, dict(INV, code="xyz", uses=0, max_uses=0)])
assert cmd("list") == ("_discord.gg/abc_ · Expires: <t:{0}:R> · Times used: `2/5`\n"
                       "_discord.gg/xyz_ · Expires: <t:{0}:R> · Times used: `0/0`").format(T)
assert calls[-1] == ("GET", "/users/@me/invites", None)
assert cmd("view friend invites") == cmd("view") == cmd("list")
replies["GET"] = (200, [])
assert cmd("list") == "You have no active friend invites!"

replies["DELETE"] = (204, None)
assert cmd("revoke") == "All friend invites have been revoked."
assert calls[-1] == ("DELETE", "/users/@me/invites", None)
assert cmd("revoke friend invites") == "All friend invites have been revoked."
replies["DELETE"] = (0, None)
assert "Couldn't" in cmd("revoke")
assert cmd("something else") is None
turn_on()
print("FriendInvites parity ok")
