# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import pathlib
import struct
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import load_waiting, notes, turn_on  # noqa: E402

import oncord  # noqa: E402
from plugin_commands import plugin_command  # noqa: E402


def test_parity_voice_messages():
    N = "VoiceMessages"
    v = load_waiting(N)
    assert v.DESCRIPTION
    assert v.ENABLED_BY_DEFAULT is False

    def page(granule, payload):
        segs = []
        n = len(payload)
        while n >= 255:
            segs.append(255)
            n -= 255
        segs.append(n)
        return (
            b"OggS"
            + bytes([0, 0])
            + struct.pack("<q", granule)
            + b"\0" * 12
            + bytes([len(segs)])
            + bytes(segs)
            + payload
        )

    head = b"OpusHead" + bytes([1, 1]) + struct.pack("<H", 312) + struct.pack("<I", 48000) + b"\0\0\0"
    pages = [page(0, head), page(0, b"OpusTags" + b"\0" * 8)]
    for k in range(1, 6):
        pages.append(page(48000 * k + 312, b"x" * (900 if k == 3 else 300)))
    OGG = b"".join(pages)
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "hi.ogg").write_bytes(OGG)
    (tmp / "song.mp3").write_bytes(b"ID3....")

    meta = v.opus_meta(OGG)
    assert meta["duration"] == 5.0, meta
    wave = base64.b64decode(meta["waveform"])
    assert 0 < len(wave) <= 256, len(wave)
    fifth = len(wave) // 5
    assert wave[len(wave) // 2] == 255 and max(wave[:fifth] + wave[-fifth:]) == 85, list(wave)
    assert v.packet_sizes([(0, bytes([255]), b""), (0, bytes([10, 7]), b"")]) == [265, 7]
    assert len(v.waveform([1, 2, 3] * 5000)) == len(wave) and set(v.waveform([0, 0])) == {0}

    calls, puts = [], []

    def fake_api(method, path, body=None):
        calls.append((method, path, body))
        if path.endswith("/attachments"):
            return 200, {
                "attachments": [
                    {
                        "id": 0,
                        "upload_url": "https://storage.example/up?sig",
                        "upload_filename": "abc/voice-message.ogg",
                    }
                ]
            }
        if path.endswith("/messages"):
            return 200, {"id": "999"}
        return 404, None

    v.uploads.api = fake_api
    v.uploads.put = lambda url, data: puts.append((url, data)) or 200
    v._run = lambda fn: fn()

    turn_on(N)
    assert "Use: voicemsg" in plugin_command("VoiceMessages", "")
    assert "No file" in oncord.plugin_command(N, "123 C:/nope/none.ogg")
    out = oncord.plugin_command(N, '123 "{}"'.format(tmp / "hi.ogg"))
    assert out == "Sending the voice message, give it a moment…"
    assert calls[0] == (
        "POST",
        "/channels/123/attachments",
        {"files": [{"filename": "voice-message.ogg", "file_size": len(OGG), "id": "0", "is_clip": False}]},
    )
    assert puts == [("https://storage.example/up?sig", OGG)]
    m, path, body = calls[1]
    assert (m, path) == ("POST", "/channels/123/messages")
    assert body["flags"] == 8192 and body["nonce"] and not body.get("content")
    assert body["attachments"] == [
        {
            "id": "0",
            "filename": "voice-message.ogg",
            "uploaded_filename": "abc/voice-message.ogg",
            "waveform": meta["waveform"],
            "duration_secs": 5.0,
        }
    ]
    assert "message_reference" not in body
    assert "Voice message sent (5.0 s)" in notes[-1]

    calls.clear()
    oncord.plugin_command(N, "https://discord.com/channels/1/456/789 {}".format(tmp / "hi.ogg"))
    assert calls[1][1] == "/channels/456/messages" and calls[1][2]["message_reference"] == {"message_id": "789"}

    calls.clear()
    oncord.plugin_command(N, "123 {}".format(tmp / "song.mp3"))
    assert not calls and "isn't Ogg Opus" in notes[-1]

    v.uploads.api = lambda m, p, b=None: (403, {"message": "Missing Permissions"})
    oncord.plugin_command(N, "123 {}".format(tmp / "hi.ogg"))
    assert "refused the upload (403: Missing Permissions)" in notes[-1], notes[-1]
    print("VoiceMessages ok")


if __name__ == "__main__":
    test_parity_voice_messages()
