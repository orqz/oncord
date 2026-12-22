# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, answer, dispatch, send, sent, turn_on  # noqa: E402

import plugin_switch  # noqa: E402


def test_parity_fav_emoji_first():
    N = "FavoriteEmojiFirst"
    fe = P[N]
    assert fe.DESCRIPTION
    assert fe.ENABLED_BY_DEFAULT is False
    enc, fields = fe.encode, fe.fields

    def item(uses=None, frecency=None, score=None):
        f = []
        if uses is not None:
            f.append((1, 0, uses))
        if frecency is not None:
            f.append((3, 0, frecency))
        if score is not None:
            f.append((4, 0, score))
        return f

    def settings(favs, emojis, extra=True):
        top = []
        if extra:
            top.append((1, 2, enc([(1, 2, b"keep me")])))  # another field, kept byte for byte
        top.append((5, 2, enc([(1, 2, f.encode()) for f in favs])))
        entries = b"".join(enc([(1, 2, enc([(1, 2, k.encode()), (2, 2, enc(v))]))]) for k, v in emojis.items())
        top.append((6, 2, entries))
        return base64.b64encode(enc(top)).decode()

    def ranks(b64):
        top = fields(base64.b64decode(b64))
        return {k: (fe.get_int(v, 3), fe.get_int(v, 4), fe.get_int(v, 1)) for k, v in fe.emoji_entries(top).items()}

    PATH = "/api/v9/users/@me/settings-proto/2"
    orig = settings(["111", "fire"], {"thumbsup": item(50, 900, 40), "111": item(2, 10, 3), "smile": item(9, -5, 1)})

    turn_on()
    assert answer(PATH, {"settings": orig})["settings"] == orig

    turn_on(N)
    fe.raised.clear()
    got = answer(PATH, {"settings": orig})["settings"]
    r = ranks(got)
    assert r["111"][:2] == (902, 42) and r["fire"][:2] == (901, 41), r
    assert r["thumbsup"] == (900, 40, 50) and r["smile"] == (-5, 1, 9)
    assert r["111"][2] == 2 and r["fire"][2] is None
    top = fields(base64.b64decode(got))
    assert top[0] == (1, 2, enc([(1, 2, b"keep me")]))
    assert fe.favorites(top) == ["111", "fire"]

    upd = {"settings": {"type": 2, "proto": got}, "partial": False}
    dispatch("USER_SETTINGS_PROTO_UPDATE", upd)
    assert ranks(upd["settings"]["proto"])["111"][:2] == (902, 42)
    assert fe.raised["111"]["frecency"][0] == 10 and fe.raised["fire"]["added"]
    other = {"settings": {"type": 1, "proto": orig}}
    dispatch("USER_SETTINGS_PROTO_UPDATE", other)
    assert other["settings"]["proto"] == orig

    _, body = send("PATCH", PATH, {"settings": got})
    assert ranks(body["settings"]) == ranks(orig), ranks(body["settings"])

    top = fields(base64.b64decode(got))
    entries = fe.emoji_entries(top)
    entries["fire"] = item(1, 77, 7)
    saved = base64.b64encode(enc(fe.with_entries(top, entries))).decode()
    _, body = send("PATCH", PATH, {"settings": saved})
    r = ranks(body["settings"])
    assert r["fire"] == (77, 7, 1) and r["111"] == (10, 3, 2), r

    fe.raised.clear()
    answer(PATH, {"settings": orig})
    sent.clear()
    plugin_switch.set_plugin(N, False)
    ((event, back),) = sent
    assert event == "USER_SETTINGS_PROTO_UPDATE" and back["partial"] is True and back["settings"]["type"] == 2
    assert ranks(back["settings"]["proto"]) == ranks(orig)
    assert [n for n, _w, _v in fields(base64.b64decode(back["settings"]["proto"]))] == [6]
    plugin_switch.set_plugin(N, False)
    assert len(sent) == 1
    turn_on(N)

    fe.raised.clear()
    none = settings([], {"a": item(1, 1, 1)})
    assert answer(PATH, {"settings": none})["settings"] == none
    assert answer(PATH, {"settings": "!!notbase64"})["settings"] == "!!notbase64"
    assert (
        answer(PATH, {"settings": base64.b64encode(b"\x0f\xff").decode()})["settings"]
        == base64.b64encode(b"\x0f\xff").decode()
    )
    assert fe.signed(fields(enc([(3, 0, -5)]))[0][2]) == -5
    print("FavoriteEmojiFirst ok")


if __name__ == "__main__":
    test_parity_fav_emoji_first()
