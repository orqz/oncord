# SPDX-License-Identifier: GPL-3.0-or-later
"""Translate, with no network (google(), api() and urlopen are faked)."""

import io
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, dispatch, menu, send, set_setting, shows, turn_on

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


def test_own_messages():
    tr = P["Translate"]
    turn_on("Translate")
    said, tr.notice = [], lambda title, body="": said.append((title, body))
    asked = []
    answer = {}

    def fake(text, target, timeout):
        asked.append((text, target))
        assert timeout <= 5
        if isinstance(answer["out"], Exception):
            raise answer["out"]
        return answer["out"], answer.get("src", "de")

    tr.google = fake

    def sent(text, out, method="POST", path="/api/v9/channels/9/messages"):
        answer["out"] = out
        return send(method, path, {"content": text, "nonce": "1"})[1]["content"]

    assert sent("hallo", "hello") == "hallo" and not asked, "off by default"
    tr.on_command("on")
    assert tr.SETTINGS.store.autoTranslate is True and "English" in said.pop()[0]
    set_setting("Translate", "sentOutput", "french")
    assert sent("hallo", "salut") == "salut" and asked[-1] == ("hallo", "fr")
    n = len(asked)
    assert sent("hallo", "salut", "PATCH", "/api/v9/channels/9/messages/5") == "hallo", "edits stay"
    for text in ("", "123 :)", "<@5> <:cloud:7>", "https://example.com/haus"):
        assert sent(text, "x") == text
    assert len(asked) == n and not said, "nothing to translate, nothing sent to Google"

    # mentions, emojis and links arrive whole or the message stays as it was
    text = "<@123> schau <:Cloud:55> https://a.example/Haus <t:17:R> <@123> @here"
    good = "<@123> regarde <:Cloud:55> https://a.example/Haus <t:17:R> <@123> @here"
    assert sent(text, good) == good
    assert sent(text, good.replace("<@123>", "<@ 123>").replace("<:Cloud", "< :cloud")) == good
    assert not said
    for bad in (good.replace("Haus", "Maison"), good.replace("<@123>", "", 1), good + " @everyone", good + " <@9>"):
        assert sent(text, bad) == text and "broke" in said.pop()[1], bad

    # already in that language, no answer, refused, too long
    answer["src"] = "fr"
    assert sent("salut", "salut !") == "salut" and not said
    answer["src"] = "de"
    too_many = tr.urllib.error.HTTPError("u", 429, "", {}, None)
    for out in (OSError("down"), ValueError(), too_many, "", "x" * 2001):
        assert sent("hallo", out) == "hallo" and said.pop()[0] == "Sent without a translation"
    tr.on_command("off")
    assert sent("hallo", "salut") == "hallo"


if __name__ == "__main__":
    test_parity_translate()
    test_own_messages()
