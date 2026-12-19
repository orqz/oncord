import sys, pathlib, json, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401
import oncord, oncord_api
from types import SimpleNamespace

EU = "EditUsers"
eu = P[EU]
turn_on(EU)
cmd = lambda a: oncord.plugin_command(EU, a)

assert eu.DESCRIPTION == "Customize how users appear in your Discord client."
assert getattr(eu, "SETTINGS", None) is None, "Vencord's EditUsers has no settings"
assert eu.FLAGS["UseDefaultAvatar"] == 128 and eu.FLAGS["PreferServerNicks"] == 1


def msg(uid="9", nick=None, **author):
    return {"id": "1", "channel_id": "5", "guild_id": "3", "content": "x",
            "author": {"id": uid, "username": "bob", "global_name": "Bob", **author},
            "member": {"roles": [], "nick": nick, "avatar": "gav"}}


assert "Big Bob" in cmd("set <@9> Big Bob")
assert "<@9>" in cmd("list") and "Big Bob" in cmd("list")
m = dispatch("MESSAGE_CREATE", msg(nick="Bobby"))
assert m["author"]["global_name"] == "Big Bob"
assert m["member"]["nick"] == "Big Bob", "override beats the server nick (Vencord getName)"
assert "Removed" in cmd("remove 9") and "isn't" in cmd("remove 9")

# names saved by the old version still apply (and are migrated on the next save)
oncord_api.save_config(EU, {"names": {"9": "Legacy"}})
assert dispatch("MESSAGE_CREATE", msg())["author"]["global_name"] == "Legacy"
cmd("set 9 pronouns he/him")
cfg = oncord_api.config(EU)
assert "names" not in cfg and cfg["users"]["9"] == {"username": "Legacy", "pronouns": "he/him"}, cfg
cmd("remove 9")

# PreferServerNicks / DisableNicks
cmd("set 9 username Big Bob")
assert "on" in cmd("set 9 PreferServerNicks on")
assert dispatch("MESSAGE_CREATE", msg(nick="Bobby"))["member"]["nick"] == "Bobby"
assert dispatch("MESSAGE_CREATE", msg(nick=None))["member"]["nick"] == "Big Bob"
cmd("set 9 PreferServerNicks off")
cmd("set 9 DisableNicks on")
assert dispatch("MESSAGE_CREATE", msg(nick="Bobby"))["member"]["nick"] == "Big Bob"
cmd("clear 9 username")
m = dispatch("MESSAGE_CREATE", msg(nick="Bobby"))
assert m["member"]["nick"] is None and m["author"]["global_name"] == "Bob", "DisableNicks without a name: no nick"
# a member from member lists / READY merged_members
mem = {"user": {"id": "9", "username": "bob"}, "roles": [], "nick": "Bobby"}
dispatch("GUILD_MEMBER_UPDATE", mem)
assert mem["nick"] is None
merged = {"user_id": "9", "roles": [], "nick": "Bobby"}
dispatch("READY", {"merged_members": [[merged]]})
assert merged["nick"] is None
cmd("remove 9")

png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
f = pathlib.Path(tempfile.mkdtemp()) / "a.png"
f.write_bytes(png)
assert "must be" in cmd("set 9 avatarUrl notaurl")
cmd(f"set 9 avatarUrl {f}")
m = dispatch("MESSAGE_CREATE", msg())
h = m["author"]["avatar"]
assert len(h) == 32 and m["member"]["avatar"] is None, "server avatar hidden when ours replaces it"
r = eu.on_cdn(SimpleNamespace(path=f"/avatars/9/{h}.webp?size=80"))
assert r.status_code == 200 and r.content == png and r.headers["content-type"] == "image/png"
assert eu.on_cdn(SimpleNamespace(path=f"/avatars/8/{h}.webp")) is None
assert eu.on_cdn(SimpleNamespace(path="/avatars/9/" + "0" * 32 + ".png")) is None
cmd("set 9 KeepServerAvatar on")
assert dispatch("MESSAGE_CREATE", msg())["member"]["avatar"] == "gav"
cmd("set 9 DisableServerAvatars on")
assert dispatch("MESSAGE_CREATE", msg())["member"]["avatar"] is None
cmd("clear 9 DisableServerAvatars")
cmd("set 9 UseDefaultAvatar on")
m = dispatch("MESSAGE_CREATE", msg(avatar="real"))
assert m["author"]["avatar"] is None and m["member"]["avatar"] is None
# gif -> animated hash
assert eu.image_hash("https://x/y.gif").startswith("a_")
cmd("remove 9")
# web image fetch is mocked
eu.read_image = lambda url: b"GIF89a" + b"1" * 10
cmd("set 9 avatarUrl https://example.invalid/cat.gif")
h = dispatch("MESSAGE_CREATE", msg())["author"]["avatar"]
assert h.startswith("a_")
r = eu.on_cdn(SimpleNamespace(path=f"/avatars/9/{h}.gif"))
assert r.headers["content-type"] == "image/gif"
cmd("remove 9")

# profile: pronouns, banner colour, banner URL, server banners, effect
def prof():
    return {"user": {"id": "9", "username": "bob", "global_name": "Bob", "banner": None, "accent_color": 1},
            "user_profile": {"pronouns": "they", "accent_color": 1, "theme_colors": [1, 2], "banner": None},
            "guild_member_profile": {"pronouns": "", "banner": "gban"},
            "guild_member": {"user": {"id": "9", "username": "bob"}, "roles": [], "nick": None, "banner": "gban"}}
cmd("set 9 pronouns she/her")
assert "must be" in cmd("set 9 bannerColor red")
cmd("set 9 bannerColor #FF8800")
cmd(f"set 9 bannerUrl {f}")
cmd("set 9 profileEffect 1139323098643333101")
p = answer("/api/v9/users/9/profile?guild_id=3", prof())
up, gp = p["user_profile"], p["guild_member_profile"]
assert up["pronouns"] == gp["pronouns"] == "she/her"
assert up["accent_color"] == 0xff8800 and up["theme_colors"] == [0xff8800, 2] and p["user"]["accent_color"] == 0xff8800
assert gp["banner"] is None and p["guild_member"]["banner"] is None, "our banner replaces the server banner"
assert up["banner"] == p["user"]["banner"] == eu.image_hash(str(f))
assert up["profile_effect"]["sku_id"] == "1139323098643333101"
r = eu.on_cdn(SimpleNamespace(path=f"/banners/9/{up['banner']}.png?size=600"))
assert r.content == png
cmd("set 9 KeepServerBanner on")
p = answer("/api/v9/users/9/profile?guild_id=3", prof())
assert p["guild_member_profile"]["banner"] == "gban" and p["user_profile"]["banner"] is None
cmd("clear 9 bannerUrl")
cmd("clear 9 KeepServerBanner")
cmd("set 9 DisableServerBanners on")
p = answer("/api/v9/users/9/profile?guild_id=3", prof())
assert p["guild_member_profile"]["banner"] is None
cmd("remove 9")

cmd("set 9 tag App")
assert dispatch("MESSAGE_CREATE", msg())["author"]["bot"] is True
cmd("set 9 tag Hide tag")
assert dispatch("MESSAGE_CREATE", msg(bot=True))["author"]["bot"] is False
assert "must be" in cmd("set 9 tag nope")
cmd("remove 9")

cmd("set 9 decoration a_abc123")
assert dispatch("MESSAGE_CREATE", msg())["author"]["avatar_decoration_data"]["asset"] == "a_abc123"
cmd('set 9 nameplate {"skuId": "77", "asset": "nameplates/x/", "label": "X", "palette": "crimson"}')
n = dispatch("MESSAGE_CREATE", msg())["author"]["collectibles"]["nameplate"]
assert n["asset"] == "nameplates/x/" and n["sku_id"] == "77" and n["palette"] == "crimson"
assert "must be" in cmd("set 9 nameplate {bad")
cmd("set 9 usernameColor ff0000")
s = cmd("show 9")
assert "usernameColor" in s and "decoration" in s and "nameplate" in s

cmd(f"set {ME} username Fake Me")
me = answer("/api/v9/users/@me", {"id": ME, "username": "orqz", "global_name": "Orqz"})
assert me["global_name"] == "Orqz"
cmd(f"clear {ME} username")
assert ME not in oncord_api.config(EU)["users"]
assert "Use `editusers" in cmd("set")
assert cmd("hello") is None
print("EditUsers parity ok")
