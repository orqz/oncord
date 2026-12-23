# SPDX-License-Identifier: GPL-3.0-or-later
"""VoiceDownload: the voice message's file link. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, menu, shows, turn_on  # noqa: E402

import oncord_api  # noqa: E402


def test_parity_voice_download():
    N = "VoiceDownload"
    vd = P[N]
    assert vd.DESCRIPTION
    turn_on(N)
    OGG = "https://cdn.discordapp.com/attachments/11/99/voice-message.ogg?ex=1&is=2&hm=3"
    msgs = {
        "22": {
            "id": "22",
            "flags": 8192,
            "attachments": [
                {
                    "id": "99",
                    "filename": "voice-message.ogg",
                    "url": OGG,
                    "content_type": "audio/ogg",
                    "duration_secs": 75.4,
                    "waveform": "AAA=",
                }
            ],
        },
        "23": {
            "id": "23",
            "flags": 0,
            "content": "hi",
            "attachments": [{"url": "https://cdn/x.png", "content_type": "image/png"}],
        },
    }
    asked = []

    def fake(m, path, body=None, timeout=10):
        asked.append(path)
        mid = path.rsplit("=", 1)[1]
        return (200, [msgs[mid]]) if mid in msgs else (200, [])

    oncord_api.api = fake

    opened = []
    vd.open_link = lambda url: opened.append(url) or True

    def get(mid):
        return menu("message", N, "download", "11", mid)

    assert get("22") is None and opened == [OGG] and asked[-1] == "/channels/11/messages?limit=1&around=22"
    assert get("23") == "That message has no voice message."
    assert get("24") == "Couldn't find that message."
    oncord_api.api = lambda *a, **k: (403, None)
    assert "403" in get("22") and len(opened) == 1
    oncord_api.api = fake
    vd.open_link = lambda url: False
    assert get("22") == "Couldn't open your browser."
    for m in msgs.values():
        dispatch("MESSAGE_CREATE", {"channel_id": "11", "author": {"id": "7"}, "content": "", **m})
    assert shows("message", N, "download", "22") and not shows("message", N, "download", "23")
    print("VoiceDownload ok")


if __name__ == "__main__":
    test_parity_voice_download()
