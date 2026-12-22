# SPDX-License-Identifier: GPL-3.0-or-later
"""Translate, with no network (google(), api() and urlopen are faked)."""

import io
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import METHOD_PATH, FakeApi  # noqa: E402

from parity_common import P, menu, set_setting, turn_on

import oncord
import oncord_api


def test_parity_translate():
    tr = P["Translate"]
    turn_on("Translate")
    assert tr.NAME == "Translate" and tr.ENABLED_BY_DEFAULT is False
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

    def fake_google(text, target, source="auto"):
        calls.append((text, target, source))
        return f"[{target}] {text}", "es"

    tr.google = fake_google
    oncord_api.api = FakeApi(
        {"*": (200, [{"id": "21", "content": "otro"}, {"id": "22", "content": "hola amigo"}])},
        asked,
        record=METHOD_PATH,
        fresh=True,
    )

    out = oncord.plugin_command("Translate", "hola amigo")
    assert (
        calls[-1] == ("hola amigo", "en", "auto") and "[en] hola amigo" in out and "Spanish" in out and "English" in out
    ), out
    out = oncord.plugin_command("Translate", "hola amigo to french")
    assert calls[-1][:2] == ("hola amigo", "fr") and "French" in out, out
    oncord.plugin_command("Translate", "hola to de")
    assert calls[-1][:2] == ("hola", "de")
    oncord.plugin_command("Translate", "I want to go home")
    assert calls[-1][:2] == ("I want to go home", "en")
    oncord.plugin_command("Translate", "I want to go")
    assert calls[-1][:2] == ("I want to go", "en")
    out = oncord.plugin_command("Translate", "https://discord.com/channels/5/11/22 to ja")
    assert (
        asked[-1] == ("GET", "/channels/11/messages?limit=1&around=22")
        and calls[-1][:2] == ("hola amigo", "ja")
        and "Japanese" in out
    ), out
    assert "Couldn't find" in oncord.plugin_command("Translate", "https://discord.com/channels/@me/11/99")
    oncord_api.api = lambda *a, **k: (403, None)
    assert "403" in oncord.plugin_command("Translate", "https://discord.com/channels/@me/11/22")
    set_setting("Translate", "receivedOutput", "pt")
    oncord.plugin_command("Translate", "hello")
    assert calls[-1][:2] == ("hello", "pt")
    set_setting("Translate", "receivedOutput", "german")
    oncord.plugin_command("Translate", "hello")
    assert calls[-1][:2] == ("hello", "de")

    def boom(*a, **k):
        raise OSError("down")

    tr.google = boom
    assert "Couldn't translate" in oncord.plugin_command("Translate", "hello")
    assert oncord.plugin_command("Translate", "") is None

    got = []
    tr.copy_text = lambda t: got.append(t) or True
    tr.google = fake_google
    oncord_api.api = lambda *a, **k: (
        200,
        [{"id": "22", "content": "hola"}, {"id": "23", "content": "x" * 400}, {"id": "24", "content": ""}],
    )
    assert menu("message", "Translate", "translate", "11", "22") == "[de] hola (Spanish to German)" and not got
    out = menu("message", "Translate", "translate", "11", "23")
    assert out.startswith("Copied the whole translation") and len(out) < 300 and got == ["[de] " + "x" * 400], out
    assert menu("message", "Translate", "translate", "11", "24") == "That message has no text."
    tr.google = boom
    assert "Couldn't translate" in menu("message", "Translate", "translate", "11", "22")
    print("Translate ok")


if __name__ == "__main__":
    test_parity_translate()
