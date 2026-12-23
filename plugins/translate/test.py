# SPDX-License-Identifier: GPL-3.0-or-later
"""Translate, with no network (google(), api() and urlopen are faked)."""

import io
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, dispatch, menu, set_setting, shows, turn_on

import oncord_api


def test_parity_translate():
    tr = P["Translate"]
    turn_on("Translate")
    assert tr.NAME == "Translate"
    real_google = tr.google

    # the real request + parser, on a canned Google answer
    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    seen = []

    def fake_open(req, timeout=None):
        seen.append((req.full_url, timeout))
        return R(
            json.dumps(
                [[["Hello ", "Hola ", None, None, 10], ["friend", "amigo", None, None, 10]], None, "es"]
            ).encode()
        )

    real_open = tr.urllib.request.urlopen
    tr.urllib.request.urlopen = fake_open
    try:
        assert real_google("Hola amigo", "en") == ("Hello friend", "es")
    finally:
        tr.urllib.request.urlopen = real_open
    url, timeout = seen[0]
    assert (
        url.startswith("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q=Hola+amigo")
        and timeout <= 10
    ), seen

    calls, asked = [], []

    def fake_google(text, target):
        calls.append((text, target))
        return f"[{target}] {text}", "es"

    tr.google = fake_google
    oncord_api.api = FakeApi(
        {"*": (200, [{"id": "21", "content": "otro"}, {"id": "22", "content": "hola amigo"}])},
        asked,
        record=METHOD_PATH,
        fresh=True,
    )

    def translate(mid="22"):
        return menu("message", "Translate", "translate", "11", mid)

    assert translate() == "[en] hola amigo (Spanish to English)" and calls[-1] == ("hola amigo", "en")
    assert asked[-1] == ("GET", "/channels/11/messages?limit=1&around=22")
    assert "Couldn't find" in translate("99")
    oncord_api.api = lambda *a, **k: (403, None)
    assert "403" in translate()
    oncord_api.api = lambda *a, **k: (200, [{"id": "22", "content": "hello"}])
    for typed, code, name in (("pt", "pt", "Portuguese"), ("german", "de", "German"), ("chinese", "zh-CN", "Chinese")):
        set_setting("Translate", "receivedOutput", typed)
        out = translate()
        assert calls[-1] == ("hello", code) and f"to {name}" in out, out
    set_setting("Translate", "receivedOutput", "german")

    def boom(*a, **k):
        raise OSError("down")

    # in a notice, or on the clipboard when it's long
    got = []
    tr.copy_text = lambda t: got.append(t) or True
    tr.google = fake_google
    oncord_api.api = lambda *a, **k: (
        200,
        [{"id": "22", "content": "hola"}, {"id": "23", "content": "x" * 400}, {"id": "24", "content": ""}],
    )
    assert translate() == "[de] hola (Spanish to German)" and not got
    out = translate("23")
    assert out.startswith("Copied the whole translation") and len(out) < 300 and got == ["[de] " + "x" * 400], out
    assert translate("24") == "That message has no text."
    tr.google = boom
    assert "Couldn't translate" in translate()

    # under the message, where Phoenix can show it: the button then takes it away
    tr.google = fake_google
    notes = {}
    tr.message_note = lambda _p, mid, text, foot="": notes.update({mid: (text, foot)}) or True
    msg = {"id": "22", "channel_id": "11", "content": "hola", "author": {"id": "7"}}
    dispatch("MESSAGE_CREATE", msg)
    assert shows("button", "Translate", "translate", "22") and not shows("button", "Translate", "hide", "22")
    assert menu("button", "Translate", "translate", "0", "22") is None
    assert notes["22"] == ("[de] hola", "Translated from Spanish")
    assert shows("button", "Translate", "hide", "22") and not shows("button", "Translate", "translate", "22")
    menu("button", "Translate", "hide", "0", "22")
    assert notes["22"][0] is None and shows("button", "Translate", "translate", "22")
    translate()
    dispatch("MESSAGE_UPDATE", dict(msg, content="edited"))
    assert notes["22"][0] is None, "an edit takes the old translation away"
    dispatch("MESSAGE_CREATE", dict(msg, id="25", content=""))
    assert not shows("button", "Translate", "translate", "25")
    print("Translate ok")


if __name__ == "__main__":
    test_parity_translate()
