# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from types import SimpleNamespace

from parity_common import ME, P, answer, dispatch, menu, notes, send, sent, set_setting, shows, turn_on  # noqa: F401

import chat_rows
import discord_users
import oncord
import oncord_api
import oncord_native


def test_parity_edit_users():
    EU = "EditUsers"
    eu = P[EU]
    turn_on(EU)

    def cdn(path):
        r = eu.on_cdn(SimpleNamespace(path=path))
        return r.work() if isinstance(r, oncord_api.Later) else r

    def edit(**override):
        """Only this override, as it is saved."""
        oncord_api.save_config(EU, {"users": {"9": override}})

    def flags(*names):
        return sum(eu.FLAGS[name] for name in names)

    assert eu.DESCRIPTION
    assert eu.FLAGS["UseDefaultAvatar"] == 128 and eu.FLAGS["PreferServerNicks"] == 1

    def msg(uid="9", nick=None, **author):
        return {
            "id": "1",
            "channel_id": "5",
            "guild_id": "3",
            "content": "x",
            "author": {"id": uid, "username": "bob", "global_name": "Bob", **author},
            "member": {"roles": [], "nick": nick, "avatar": "gav"},
        }

    edit(username="Big Bob")
    m = dispatch("MESSAGE_CREATE", msg(nick="Bobby"))
    assert m["author"]["global_name"] == "Big Bob"
    assert m["member"]["nick"] == "Big Bob", "your name beats the server nick"

    # names saved by the old version still apply (and are migrated on the next save)
    oncord_api.save_config(EU, {"names": {"9": "Legacy"}})
    assert dispatch("MESSAGE_CREATE", msg())["author"]["global_name"] == "Legacy"
    set_setting(EU, "nameList", "9 = Legacy; 8 = Amy")
    cfg = oncord_api.config(EU)
    assert "names" not in cfg and cfg["users"] == {"9": {"username": "Legacy"}, "8": {"username": "Amy"}}, cfg

    # PreferServerNicks / DisableNicks
    edit(username="Big Bob", flags=flags("PreferServerNicks"))
    assert dispatch("MESSAGE_CREATE", msg(nick="Bobby"))["member"]["nick"] == "Bobby"
    assert dispatch("MESSAGE_CREATE", msg(nick=None))["member"]["nick"] == "Big Bob"
    edit(username="Big Bob", flags=flags("DisableNicks"))
    assert dispatch("MESSAGE_CREATE", msg(nick="Bobby"))["member"]["nick"] == "Big Bob"
    edit(flags=flags("DisableNicks"))
    m = dispatch("MESSAGE_CREATE", msg(nick="Bobby"))
    assert m["member"]["nick"] is None and m["author"]["global_name"] == "Bob", "DisableNicks without a name: no nick"
    # a member from member lists / READY merged_members
    mem = {"user": {"id": "9", "username": "bob"}, "roles": [], "nick": "Bobby"}
    dispatch("GUILD_MEMBER_UPDATE", mem)
    assert mem["nick"] is None
    merged = {"user_id": "9", "roles": [], "nick": "Bobby"}
    dispatch("READY", {"merged_members": [[merged]]})
    assert merged["nick"] is None

    # avatar URL: a made-up hash, and our image from the CDN (a local file)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    f = pathlib.Path(tempfile.mkdtemp()) / "a.png"
    f.write_bytes(png)
    edit(avatarUrl=str(f))
    m = dispatch("MESSAGE_CREATE", msg())
    h = m["author"]["avatar"]
    assert len(h) == 32 and m["member"]["avatar"] is None, "server avatar hidden when ours replaces it"
    r = cdn(f"/avatars/9/{h}.webp?size=80")
    assert r.status_code == 200 and r.content == png and r.headers["content-type"] == "image/png"
    assert cdn(f"/avatars/8/{h}.webp") is None
    assert cdn("/avatars/9/" + "0" * 32 + ".png") is None
    edit(avatarUrl=str(f), flags=flags("KeepServerAvatar"))
    assert dispatch("MESSAGE_CREATE", msg())["member"]["avatar"] == "gav"
    edit(avatarUrl=str(f), flags=flags("KeepServerAvatar", "DisableServerAvatars"))
    assert dispatch("MESSAGE_CREATE", msg())["member"]["avatar"] is None
    edit(avatarUrl=str(f), flags=flags("KeepServerAvatar", "UseDefaultAvatar"))
    m = dispatch("MESSAGE_CREATE", msg(avatar="real"))
    assert m["author"]["avatar"] is None and m["member"]["avatar"] is None
    # nothing of yours to show: the server's own stays, unless it's hidden
    assert all(eu.server_look_stays({}, k) for k in ("nick", "avatar", "banner"))
    assert not eu.server_look_stays({"flags": eu.FLAGS["DisableNicks"] | eu.FLAGS["PreferServerNicks"]}, "nick")
    # gif -> animated hash
    assert eu.image_hash("https://x/y.gif").startswith("a_")
    # web image fetch is mocked
    eu.read_image = lambda url: b"GIF89a" + b"1" * 10
    edit(avatarUrl="https://example.invalid/cat.gif")
    h = dispatch("MESSAGE_CREATE", msg())["author"]["avatar"]
    assert h.startswith("a_")
    r = cdn(f"/avatars/9/{h}.gif")
    assert r.headers["content-type"] == "image/gif"

    # profile: pronouns, banner colour, banner URL, server banners, effect
    def prof():
        return {
            "user": {"id": "9", "username": "bob", "global_name": "Bob", "banner": None, "accent_color": 1},
            "user_profile": {"pronouns": "they", "accent_color": 1, "theme_colors": [1, 2], "banner": None},
            "guild_member_profile": {"pronouns": "", "banner": "gban"},
            "guild_member": {"user": {"id": "9", "username": "bob"}, "roles": [], "nick": None, "banner": "gban"},
        }

    profile = {"pronouns": "she/her", "bannerColor": "ff8800"}
    edit(**profile, bannerUrl=str(f), profileEffect="1139323098643333101")
    p = answer("/api/v9/users/9/profile?guild_id=3", prof())
    up, gp = p["user_profile"], p["guild_member_profile"]
    assert up["pronouns"] == gp["pronouns"] == "she/her"
    assert (
        up["accent_color"] == 0xFF8800 and up["theme_colors"] == [0xFF8800, 2] and p["user"]["accent_color"] == 0xFF8800
    )
    assert gp["banner"] is None and p["guild_member"]["banner"] is None, "our banner replaces the server banner"
    assert up["banner"] == p["user"]["banner"] == eu.image_hash(str(f))
    assert up["profile_effect"]["sku_id"] == "1139323098643333101"
    edit(**profile, bannerUrl=str(f), profileEffect={"skuId": "55"})
    p2 = answer("/api/v9/users/9/profile?guild_id=3", prof())
    assert p2["user_profile"]["profile_effect"]["id"] == "55"
    r = cdn(f"/banners/9/{up['banner']}.png?size=600")
    assert r.content == png
    edit(**profile, bannerUrl=str(f), flags=flags("KeepServerBanner"))
    p = answer("/api/v9/users/9/profile?guild_id=3", prof())
    assert p["guild_member_profile"]["banner"] == "gban" and p["user_profile"]["banner"] is None
    edit(**profile, flags=flags("DisableServerBanners"))
    p = answer("/api/v9/users/9/profile?guild_id=3", prof())
    assert p["guild_member_profile"]["banner"] is None

    edit(tag="BOT")
    assert dispatch("MESSAGE_CREATE", msg())["author"]["bot"] is True
    edit(tag="NONE")
    assert dispatch("MESSAGE_CREATE", msg(bot=True))["author"]["bot"] is False

    edit(decoration="a_abc123")
    assert dispatch("MESSAGE_CREATE", msg())["author"]["avatar_decoration_data"]["asset"] == "a_abc123"
    edit(nameplate={"skuId": "77", "asset": "nameplates/x/", "label": "X", "palette": "crimson"})
    n = dispatch("MESSAGE_CREATE", msg())["author"]["collectibles"]["nameplate"]
    assert n["asset"] == "nameplates/x/" and n["sku_id"] == "77" and n["palette"] == "crimson"

    # your account settings answer is never rewritten, and an override of yourself from an older oncord does
    # nothing
    eu.save(
        {
            ME: {"username": "Fake Me", "pronouns": "x", "avatarUrl": "https://example.invalid/a.png"},
            "9": {"username": "Big Bob"},
        }
    )

    def own():
        return {
            "user": {"id": ME, "username": "orqz", "global_name": "Orqz", "avatar": "real"},
            "user_profile": {"pronouns": "they"},
            "guild_member": {"user": {"id": ME}, "roles": [], "nick": "Orq"},
        }

    assert answer("/api/v9/users/@me", own()["user"]) == own()["user"]
    assert answer(f"/api/v9/users/{ME}/profile", own()) == own()
    assert dispatch("GUILD_MEMBER_UPDATE", own()["guild_member"]) == own()["guild_member"]
    # someone's Change Nickname box, saved with the override in it: their nick stays
    _f, body = send("PATCH", "/api/v9/guilds/3/members/9", {"nick": "Big Bob", "mute": True})
    assert body == {"mute": True}, body
    _f, body = send("PATCH", "/api/v9/guilds/3/members/9", {"nick": "Bobby"})
    assert body == {"nick": "Bobby"}, body

    # the Names setting: the saved names as text; only names change, nothing else is lost
    N = "nameList"
    oncord_api.save_config(
        EU,
        {
            "names": {"6": "Legacy"},
            "users": {
                "9": {"username": "Big Bob", "pronouns": "he/him", "flags": 1},
                "8": {"avatarUrl": "https://example.invalid/a.png"},
                "7": {"username": "Semi; colon"},
                ME: {"username": "Old me"},
            },
        },
    )

    def saved():
        return oncord_api.config(EU)["users"]

    text = eu.SETTINGS.get(N)
    assert text == "9 = Big Bob; 7 = Semi; colon; 6 = Legacy", text
    assert [r[3] for r in oncord.plugin_setting_rows() if r[0] == EU] == [text]
    set_setting(EU, N, text)  # saved as it was: nothing changes
    assert saved() == {
        "9": {"username": "Big Bob", "pronouns": "he/him", "flags": 1},
        "7": {"username": "Semi; colon"},
        "8": {"avatarUrl": "https://example.invalid/a.png"},
        "6": {"username": "Legacy"},
        ME: {"username": "Old me"},
    }, saved()
    set_setting(EU, N, "8=Amy = A;; <@5> = Eve ;6 = ")  # 9 and 7 taken out, 6 emptied
    assert saved() == {
        "9": {"pronouns": "he/him", "flags": 1},
        "8": {"avatarUrl": "https://example.invalid/a.png", "username": "Amy = A"},
        "5": {"username": "Eve"},
        ME: {"username": "Old me"},
    }, saved()
    assert dispatch("MESSAGE_CREATE", msg("5"))["author"]["global_name"] == "Eve"
    kept = saved()
    for bad in ("5 Eve", "Bob = Bill", ME + " = Me"):
        n = len(notes)
        try:
            set_setting(EU, N, bad)
            raise SystemExit("taken: " + bad)
        except ValueError:
            assert saved() == kept and notes[n].startswith("Your names weren't changed: "), bad

    # the menu entry gives the start of a new one, to paste at the end
    got = []
    eu.copy_text = lambda t: got.append(t) or True
    assert "Paste it" in menu("user", EU, "copy", "4", "3") and got == ["; 4 = "]
    set_setting(EU, N, eu.SETTINGS.get(N) + got[0] + "Dan")
    assert saved()["4"] == {"username": "Dan"} and saved()["5"] == {"username": "Eve"}
    set_setting(EU, N, "")
    assert "Paste it" in menu("user", EU, "copy", "4") and got[-1] == "4 = "
    assert "Only other people" in menu("user", EU, "copy", ME) and len(got) == 2
    print("EditUsers parity ok")


def test_edit_users_window():
    EU = "EditUsers"
    eu = P[EU]
    turn_on(EU)
    oncord_api.save_config(EU, {})
    eu.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-edit-users.txt"
    pushed = []
    eu.send_event = lambda event, d: pushed.append((event, d))
    bob = {"id": "9", "username": "bob", "global_name": "Bob", "avatar": "real"}

    def message():
        return {
            "id": "31",
            "channel_id": "5",
            "guild_id": "3",
            "content": "x",
            "author": dict(bob),
            "member": {"roles": ["4"], "nick": "Bobby", "avatar": None},
        }

    def lines():
        return dict(line.split("\t") for line in eu.FILE.path.read_text(encoding="utf-8").splitlines())

    chat_rows.MODEL.opened.add("5")
    discord_users.learn(bob)
    dispatch("MESSAGE_CREATE", message())

    active = oncord_native.plugin_active
    oncord_native.plugin_active = lambda name: False
    try:
        assert "settings" in menu("user", EU, "edit", "9", "3") and not eu.FILE.path.exists()
        oncord_native.plugin_active = lambda name: name == "dialog"
        assert "Only other people" in menu("user", EU, "edit", ME, "3")
        for entry in ("edit", "copy"):
            assert shows("user", EU, entry, "9") and not shows("user", EU, entry, ME), "not in your own menu"
        menu("user", EU, "edit", "9", "3")
        got = lines()
        assert (got["@id"], got["@who"], got["@name"], got["@picture"], got["@colour"]) == ("9", "Bob", "", "", ""), got
        assert "/avatars/9/real" in got["@face"]
        first = got["@open"]

        eu.on_command("save 9\x1f Big  Bob \x1fhttps://example.invalid/a.png\x1f#F80")
        saved = oncord_api.config(EU)["users"]["9"]
        assert saved == {"username": "Big Bob", "avatarUrl": "https://example.invalid/a.png", "usernameColor": "ff8800"}
        assert lines()["31"] == lines()["9"] == "ff8800", "for their messages, and for them"
        events = dict(pushed)
        assert events["GUILD_MEMBER_UPDATE"]["nick"] == "Big Bob" and events["GUILD_MEMBER_UPDATE"]["guild_id"] == "3"
        assert events["GUILD_MEMBER_UPDATE"]["roles"] == ["4"] and events["MESSAGE_UPDATE"]["id"] == "31"
        menu("user", EU, "edit", "9", "3")
        got = lines()
        assert got["@name"] == "Big Bob" and got["@colour"] == "#ff8800" and got["@open"] != first

        # what can't be used is told, and the rest is saved
        n = len(notes)
        eu.on_command("save 9\x1fBobo\x1f/no/such/file.png\x1fpink")
        assert len(notes) == n + 2, notes[n:]
        assert oncord_api.config(EU)["users"]["9"] == {**saved, "username": "Bobo"}
        for bad in ("save 9\x1fonly a name", "save " + ME + "\x1fMe\x1f\x1f", "nothing 9"):
            eu.on_command(bad)
        assert list(oncord_api.config(EU)["users"]) == ["9"]

        # emptied fields go; the other things saved for them stay
        table = eu.users()
        table["9"]["pronouns"] = "they/them"
        eu.save(table)
        eu.on_command("save 9\x1f\x1f\x1f")
        assert oncord_api.config(EU)["users"]["9"] == {"pronouns": "they/them"} and "31" not in lines()

        # undone: everything goes, and Phoenix gets their own nickname back
        pushed.clear()
        eu.on_command("reset 9")
        assert not oncord_api.config(EU)["users"]
        assert dict(pushed)["GUILD_MEMBER_UPDATE"]["nick"] == "Bobby"
        assert dict(pushed)["GUILD_MEMBER_UPDATE"]["user"]["global_name"] == "Bob"
    finally:
        oncord_native.plugin_active = active


def test_edit_users_server_pictures():
    """A server picture gives way to the chosen one at once, and comes back: wherever Phoenix learned of it."""
    EU = "EditUsers"
    eu = P[EU]
    turn_on(EU)
    oncord_api.save_config(EU, {})
    eu.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-edit-users.txt"
    pushed = []
    eu.send_event = lambda event, d: pushed.append((event, d))
    bob = {"id": "9", "username": "bob", "global_name": "Bob", "avatar": "real"}
    member = {"roles": ["4"], "nick": None, "avatar": "theirs"}
    known = {**member, "user": bob}
    ways = {
        "READY": {"guilds": [{"id": "1"}, {"id": "3"}], "merged_members": [[], [{**member, "user_id": "9"}]]},
        "READY_SUPPLEMENTAL": {"guilds": [{"id": "3"}], "merged_members": [[{**member, "user_id": "9"}]]},
        "GUILD_CREATE": {"id": "3", "members": [known]},
        "GUILD_MEMBERS_CHUNK": {"guild_id": "3", "members": [known]},
        "GUILD_MEMBER_LIST_UPDATE": {"guild_id": "3", "ops": [{"items": [{"group": {}}, {"member": known}]}]},
        "THREAD_MEMBERS_UPDATE": {"guild_id": "3", "added_members": [{"member": known}]},
        "VOICE_STATE_UPDATE": {"guild_id": "3", "member": known},
        "MESSAGE_CREATE": {"id": "1", "guild_id": "3", "author": {"id": "8"}, "mentions": [{**bob, "member": member}]},
        "GUILD_MEMBER_UPDATE": {**known, "guild_id": "3"},
    }
    for event, d in ways.items():
        eu.members.clear()
        pushed.clear()
        discord_users.learn(bob)
        dispatch(event, d)
        eu.on_command("save 9\x1f\x1fhttps://example.invalid/a.png\x1f")
        eu.on_command("reset 9")
        hidden, back = (d for e, d in pushed if e == "GUILD_MEMBER_UPDATE")
        assert hidden["avatar"] is None and hidden["user"]["avatar"] == eu.image_hash("https://example.invalid/a.png")
        assert back["avatar"] == "theirs" and back["user"]["avatar"] == "real" and back["guild_id"] == "3", event

    # a bot's messages keep the picture they were loaded with, so the chosen one is sent as its server picture
    bot = {**bob, "id": "6", "bot": True}
    discord_users.learn(bot)
    for theirs in ("theirs", None):
        eu.members.clear()
        pushed.clear()
        dispatch("GUILD_MEMBERS_CHUNK", {"guild_id": "3", "members": [{**member, "avatar": theirs, "user": bot}]})
        eu.on_command("save 6\x1f\x1fhttps://example.invalid/a.png\x1f")
        h = eu.image_hash("https://example.invalid/a.png")
        eu.read_image = lambda url: b"\x89PNG\r\n\x1a\n" + b"0" * 20
        assert eu.on_cdn(SimpleNamespace(path=f"/guilds/3/users/6/avatars/{h}.webp?size=80"))
        assert eu.on_cdn(SimpleNamespace(path=f"/guilds/3/users/9/avatars/{h}.webp?size=80")) is None
        eu.on_command("reset 6")
        shown, back = (d for e, d in pushed if e == "GUILD_MEMBER_UPDATE")
        assert shown["avatar"] == h and back["avatar"] == (theirs or "real")

    # changed in an earlier start: messages are loaded with the chosen picture, and undoing gives the bot its own
    # as its server picture, which Discord has under another address
    def undone(own):
        eu.changed_bots.clear()
        eu.members.clear()
        discord_users.learn({**bot, "avatar": own})
        eu.save({"6": {"avatarUrl": "https://example.invalid/a.png"}})
        loaded = [{"id": "41", "channel_id": "5", "author": {**bot, "avatar": own}}]
        loaded = answer("/api/v9/channels/5/messages", loaded)
        assert loaded[0]["author"]["avatar"] == h
        eu.note_member("3", bot, {**member, "avatar": None})  # what opening the window learns
        pushed.clear()
        eu.on_command("reset 6")
        back = dict(pushed)["GUILD_MEMBER_UPDATE"]
        assert back["user"]["avatar"] == own
        # and what Discord sends about it later doesn't bring the chosen one back
        later = {"guild_id": "3", "members": [{**member, "avatar": None, "user": {**bot, "avatar": own}}]}
        assert dispatch("GUILD_MEMBERS_CHUNK", later)["members"][0]["avatar"] == back["avatar"]
        req = SimpleNamespace(path=f"/guilds/3/users/6/avatars/{back['avatar']}.webp?size=80")
        assert eu.on_cdn(req) is None
        return req.path

    real = "a_" + "0" * 32
    assert undone(real) == f"/avatars/6/{real}.webp?size=80"
    assert undone(None) == "/embed/avatars/0.png"
    known["avatar"], other = None, {"guild_id": "3", "members": [{**known, "avatar": None}]}
    assert dispatch("GUILD_MEMBERS_CHUNK", other)["members"][0]["avatar"] is None, "only that bot"

    # not seen yet: opening the window asks once, as opening their profile does
    eu.members.clear()
    asked = []
    active, fetch, oncord_native.plugin_active = oncord_native.plugin_active, eu.fetch_profile, lambda name: True
    eu.fetch_profile = lambda uid, guild: asked.append((uid, guild)) or (200, {"user": bob, "guild_member": member})
    try:
        for _ in range(2):
            menu("user", EU, "edit", "9", "3")
        assert asked == [("9", "3")] and eu.members[("3", "9")]["avatar"] == "theirs"
    finally:
        oncord_native.plugin_active, eu.fetch_profile = active, fetch


if __name__ == "__main__":
    test_parity_edit_users()
    test_edit_users_window()
    test_edit_users_server_pictures()
