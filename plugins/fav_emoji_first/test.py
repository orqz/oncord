# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi, wait_until  # noqa: E402

from parity_common import ME, P, answer, dispatch, send, sent, turn_on  # noqa: E402

import account  # noqa: E402
import plugin_switch  # noqa: E402

fe = P["FavoriteEmojiFirst"]
enc, fields = fe.encode, fe.fields
PATH = "/api/v9/users/@me/settings-proto/2"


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


def fresh(fe):
    for known in (fe.raised, fe.favs_of, fe.scores_of):
        known.clear()
    fe.FILE.unlink(missing_ok=True)


def restart():
    fresh_file = fe.FILE.read_text(encoding="utf-8")
    fresh(fe)
    fe.FILE.write_text(fresh_file, encoding="utf-8")
    fe.raised.update(fe.load())


ORIG = settings(["111", "fire"], {"thumbsup": item(50, 900, 40), "111": item(2, 10, 3), "smile": item(9, -5, 1)})


def saved(proto):
    """What Discord gets when Phoenix saves this; None if it isn't sent."""
    f, body = send("PATCH", PATH, {"settings": proto})
    return None if f.response else body["settings"]


def test_after_a_restart():
    turn_on(fe.NAME)
    fresh(fe)
    ours = answer(PATH, {"settings": ORIG})["settings"]
    assert ranks(ours) != ranks(ORIG)
    restart()
    assert ranks(saved(ours)) == ranks(ORIG)
    account.me["id"] = "0"  # no READY yet
    try:
        assert ranks(saved(ours)) == ranks(ORIG)  # only one account in the file
        fe.raised["other"] = {}
        assert saved(ours) is None  # whose is it?
        assert answer(PATH, {"settings": ORIG})["settings"] == ORIG
    finally:
        account.me["id"] = ME
    del fe.raised["other"]
    account.me["id"] = "77"
    try:
        assert saved(ORIG) == ORIG
    finally:
        account.me["id"] = ME


def test_what_cant_be_checked_stays_here():
    turn_on(fe.NAME)
    fresh(fe)
    assert saved("!!") == "!!"
    ours = answer(PATH, {"settings": ORIG})["settings"]
    assert saved("!!") is None and saved(base64.b64encode(b"\x0f\xff").decode()) is None
    assert saved(ours) is not None
    fresh(fe)
    kept, fe.write_atomic = fe.write_atomic, lambda *_: 1 / 0
    try:
        assert answer(PATH, {"settings": ORIG})["settings"] == ORIG and not fe.raised
    finally:
        fe.write_atomic = kept


def part(proto, *nums):
    some = enc([f for f in fields(base64.b64decode(proto)) if f[0] in nums])
    data = {"settings": {"type": 2, "proto": base64.b64encode(some).decode()}, "partial": True}
    dispatch("USER_SETTINGS_PROTO_UPDATE", data)
    return data["settings"]["proto"]


def test_partial_updates():
    turn_on(fe.NAME)
    fresh(fe)
    only_favs = base64.b64encode(enc([f for f in fields(base64.b64decode(ORIG)) if f[0] == 5])).decode()
    assert part(ORIG, 5) == only_favs, "the scores aren't known: a part with only ours would replace them all"
    ours = answer(PATH, {"settings": ORIG})["settings"]
    assert part(ORIG, 1) == base64.b64encode(enc(fields(base64.b64decode(ORIG))[:1])).decode()
    assert ranks(part(ORIG, 6)) == ranks(ours)
    fewer = settings(["fire"], {})
    r = ranks(part(fewer, 5))
    assert r["111"] == (10, 3, 2) and r["fire"][:2] == (901, 41) and r["thumbsup"] == (900, 40, 50), r
    entries = {"111": item(3, 12, 4), "fire": item(None, 901, 41)}
    assert ranks(saved(settings(["fire"], entries))) == {"111": (12, 4, 3)}


def test_switched_off_without_the_scores():
    turn_on(fe.NAME)
    fresh(fe)
    answer(PATH, {"settings": ORIG})
    restart()
    fe.api = FakeApi({("GET", "/users/@me/settings-proto/2"): (200, {"settings": ORIG})})
    sent.clear()
    plugin_switch.set_plugin(fe.NAME, False)
    wait_until(lambda: sent and fe.load() == {})
    assert ranks(sent[0][1]["settings"]["proto"]) == ranks(ORIG)


def test_parity_fav_emoji_first():
    N = "FavoriteEmojiFirst"
    assert fe.DESCRIPTION
    assert fe.ENABLED_BY_DEFAULT is False
    orig = settings(["111", "fire"], {"thumbsup": item(50, 900, 40), "111": item(2, 10, 3), "smile": item(9, -5, 1)})

    turn_on()
    assert answer(PATH, {"settings": orig})["settings"] == orig

    turn_on(N)
    fresh(fe)
    got = answer(PATH, {"settings": orig})["settings"]
    r = ranks(got)
    assert r["111"][:2] == (902, 42) and r["fire"][:2] == (901, 41), r
    assert r["thumbsup"] == (900, 40, 50) and r["smile"] == (-5, 1, 9)
    assert r["111"][2] == 2 and r["fire"][2] is None
    top = fields(base64.b64decode(got))
    assert top[0] == (1, 2, enc([(1, 2, b"keep me")]))
    assert fe.favorites(top) == ["111", "fire"]

    upd = {"settings": {"type": 2, "proto": orig}, "partial": False}
    dispatch("USER_SETTINGS_PROTO_UPDATE", upd)
    assert ranks(upd["settings"]["proto"])["111"][:2] == (902, 42)
    assert fe.raised[ME] == {"111": [10, 3, 902, 42], "fire": [None, None, 901, 41]}
    other = {"settings": {"type": 1, "proto": orig}}
    dispatch("USER_SETTINGS_PROTO_UPDATE", other)
    assert other["settings"]["proto"] == orig

    _, body = send("PATCH", PATH, {"settings": got})
    assert ranks(body["settings"]) == ranks(orig), ranks(body["settings"])

    top = fields(base64.b64decode(got))
    entries = fe.emoji_entries(top)
    entries["fire"] = item(1, 977, 97)
    entries["111"] = item(3, 950, 50)
    entries["smile"] = item(10, 6, 2)
    saved = base64.b64encode(enc(fe.with_entries(top, entries))).decode()
    _, body = send("PATCH", PATH, {"settings": saved})
    r = ranks(body["settings"])
    assert r == {"thumbsup": (900, 40, 50), "111": (10, 3, 3), "smile": (6, 2, 10), "fire": (None, None, 1)}, r

    fresh(fe)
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

    fresh(fe)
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
    test_after_a_restart()
    test_what_cant_be_checked_stays_here()
    test_partial_updates()
    test_switched_off_without_the_scores()
