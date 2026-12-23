# SPDX-License-Identifier: GPL-3.0-or-later
"""FavoriteEmojiFirst: the favourites reach native.c, and scores it once raised never reach the account. No network."""

import base64
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import FakeApi, remove, wait_until  # noqa: E402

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


def fresh():
    fe.raised.clear()
    fe.favs_of.clear()
    for file in (fe.FILE, fe.FAVS_FILE, fe.NATIVE_FILE):
        remove(file, missing_ok=True)


def told():
    """What native.c reads."""
    return fe.NATIVE_FILE.read_text(encoding="utf-8").split() if fe.NATIVE_FILE.exists() else None


ORIG = settings(["111", "fire"], {"thumbsup": item(50, 900, 40), "111": item(2, 10, 3), "smile": item(9, -5, 1)})


def update(proto, partial, kind=2):
    data = {"settings": {"type": kind, "proto": proto}, "partial": partial}
    dispatch("USER_SETTINGS_PROTO_UPDATE", data)
    assert data["settings"]["proto"] == proto  # Phoenix gets everything as it is


def only(proto, *nums):
    return base64.b64encode(enc([f for f in fields(base64.b64decode(proto)) if f[0] in nums])).decode()


def test_favourites_reach_the_native_half():
    turn_on()
    fresh()
    assert answer(PATH, {"settings": ORIG})["settings"] == ORIG and told() is None  # off
    turn_on(fe.NAME)
    assert answer(PATH, {"settings": ORIG})["settings"] == ORIG and told() == ["111", "fire"]
    assert fe.load_favs() == {ME: ["111", "fire"]}  # there after a restart
    update(settings(["fire", "thumbsup::skin-tone-2"], {}), partial=True)
    assert told() == ["fire", "thumbsup"]
    update(only(ORIG, 1, 6), partial=True)  # nothing about favourites in it
    update(ORIG, partial=False, kind=1)
    assert told() == ["fire", "thumbsup"]
    _, body = send("PATCH", PATH, {"settings": only(ORIG, 5)})  # one added in Phoenix
    assert body["settings"] == only(ORIG, 5) and told() == ["111", "fire"]
    update(settings([], {}), partial=False)
    assert told() == []
    for broken in ("!!notbase64", base64.b64encode(b"\x0f\xff").decode(), 5):
        assert answer(PATH, {"settings": broken})["settings"] == broken
        assert told() == []


def test_another_account():
    turn_on(fe.NAME)
    fresh()
    answer(PATH, {"settings": ORIG})
    fe.on_dispatch("READY", {"user": {"id": "77"}})
    assert told() == []
    fe.on_dispatch("READY", {"user": {"id": ME}})
    assert told() == ["111", "fire"]


def test_switched_on_under_a_running_phoenix():
    """Phoenix asked before, so Discord is asked, once."""
    turn_on()
    fresh()
    asked = fe.api = FakeApi({("GET", "/users/@me/settings-proto/2"): (200, {"settings": ORIG})})
    plugin_switch.set_plugin(fe.NAME, True)
    wait_until(lambda: told() == ["111", "fire"])
    before = len(asked.calls)
    plugin_switch.set_plugin(fe.NAME, False)
    plugin_switch.set_plugin(fe.NAME, True)
    assert len(asked.calls) == before == 1


# what an oncord that raised the scores left behind
OLD = {"111": [10, 3, 902, 42], "fire": [None, None, 901, 41]}
OURS = settings(
    ["111", "fire"],
    {"thumbsup": item(50, 900, 40), "111": item(2, 902, 42), "smile": item(9, -5, 1), "fire": item(None, 901, 41)},
)


def old_scores():
    fresh()
    fe.raised[ME] = dict(OLD)
    fe.save()


def saved(proto):
    """What Discord gets when Phoenix saves this; None if it isn't sent."""
    f, body = send("PATCH", PATH, {"settings": proto})
    return None if f.response else body["settings"]


def test_old_scores_stay_out_of_the_account():
    turn_on(fe.NAME)
    old_scores()
    assert ranks(saved(OURS)) == ranks(ORIG) and told() == ["111", "fire"]
    # used in between: the use is saved, but no score counted on from ours
    entries = {"thumbsup": item(50, 900, 40), "111": item(3, 950, 50), "fire": item(1, 977, 97)}
    assert ranks(saved(settings(["111", "fire"], entries))) == {
        "thumbsup": (900, 40, 50),
        "111": (10, 3, 3),
        "fire": (None, None, 1),
    }
    assert saved("!!") is None and saved(base64.b64encode(b"\x0f\xff").decode()) is None  # can't be checked
    account.me["id"] = "0"  # no READY yet
    try:
        assert ranks(saved(OURS)) == ranks(ORIG)  # only one account in the file
        fe.raised["other"] = {}
        assert saved(OURS) is None  # whose is it?
    finally:
        account.me["id"] = ME
    # Phoenix has the real ones: nothing to put back any more
    answer(PATH, {"settings": ORIG})
    assert ME not in fe.raised and ME not in fe.load() and saved(ORIG) == ORIG


def test_switched_off_with_old_scores():
    turn_on(fe.NAME)
    old_scores()
    fe.api = FakeApi({("GET", "/users/@me/settings-proto/2"): (200, {"settings": ORIG})})
    sent.clear()
    plugin_switch.set_plugin(fe.NAME, False)
    wait_until(lambda: sent and fe.load() == {})
    ((event, back),) = sent
    assert event == "USER_SETTINGS_PROTO_UPDATE" and back["partial"] is True and back["settings"]["type"] == 2
    assert ranks(back["settings"]["proto"]) == ranks(ORIG)
    assert [n for n, _w, _v in fields(base64.b64decode(back["settings"]["proto"]))] == [6]


def test_protobuf():
    assert fe.signed(fields(enc([(3, 0, -5)]))[0][2]) == -5


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("FavoriteEmojiFirst ok")
