# SPDX-License-Identifier: GPL-3.0-or-later

import base64
import struct
import threading
from pathlib import Path

import uploads
from oncord_api import IS_VOICE_MESSAGE, define_settings, new_id, notify, user_action

NAME = "VoiceMessages"
DESCRIPTION = "Turns an audio file into a voice message and sends it"
CATEGORY = "Voice"
ENABLED_BY_DEFAULT = False
WAITING = True
RESTART_NEEDED = False

BARS = 128

SETTINGS = define_settings(
    NAME,
    {
        "noiseSuppression": {
            "type": "bool",
            "label": "Noise suppression",
            "description": "Noise Suppression",
            "default": True,
            "hidden": True,
        },
        "echoCancellation": {
            "type": "bool",
            "label": "Echo cancellation",
            "description": "Echo Cancellation",
            "default": True,
            "hidden": True,
        },
    },
)


def _run(fn):
    threading.Thread(target=user_action(fn), daemon=True, name="oncord-voicemsg").start()


def ogg_pages(data):
    pages, i = [], 0
    while i + 27 <= len(data):
        if data[i : i + 4] != b"OggS":
            raise ValueError("this isn't Ogg audio")
        granule = struct.unpack_from("<q", data, i + 6)[0]
        nseg = data[i + 26]
        lacing = data[i + 27 : i + 27 + nseg]
        size = sum(lacing)
        start = i + 27 + nseg
        pages.append((granule, lacing, data[start : start + size]))
        i = start + size
    if not pages:
        raise ValueError("this isn't Ogg audio")
    return pages


def packet_sizes(pages):
    sizes, size = [], 0
    for _granule, lacing, _payload in pages:
        for segment in lacing:
            size += segment
            if segment < 255:
                sizes.append(size)
                size = 0
    return sizes


def waveform(sizes):
    count = len(sizes)
    bars = []
    for i in range(BARS):
        start = i * count // BARS
        stretch = sizes[start : max(start + 1, (i + 1) * count // BARS)]
        bars.append(sum(stretch) / len(stretch))
    tallest = max(bars) or 1
    return bytes(round(255 * bar / tallest) for bar in bars)


def opus_meta(data):
    pages = ogg_pages(data)
    head = pages[0][2]
    if not head.startswith(b"OpusHead") or len(head) < 12:
        raise ValueError("not Ogg Opus")
    pre_skip = struct.unpack_from("<H", head, 10)[0]
    samples = max(granule for granule, _, _ in pages) - pre_skip
    audio = packet_sizes(pages)[2:]
    if samples <= 0 or not audio:
        raise ValueError("no audio")
    return {"duration": round(samples / 48000, 3), "waveform": base64.b64encode(waveform(audio)).decode()}


def voice_message(upload, meta, reply_to):
    recording = {**upload, "duration_secs": meta["duration"], "waveform": meta["waveform"]}
    body = {"flags": IS_VOICE_MESSAGE, "nonce": new_id(), "attachments": [recording]}
    if reply_to:
        body["message_reference"] = {"message_id": reply_to}
    return body


def send(channel_id, reply_to, path):
    try:
        _name, data = uploads.read_file(path)
        meta = opus_meta(data)
        [upload] = uploads.upload(channel_id, [("voice-message.ogg", data)])
    except uploads.UploadError as e:
        return str(e)
    except (ValueError, struct.error):
        return "That file isn't Ogg Opus. Convert it first (for example `ffmpeg -i in.mp3 -c:a libopus out.ogg`)."
    status, answer = uploads.api("POST", f"/channels/{channel_id}/messages", voice_message(upload, meta, reply_to))
    if status == 200:
        return f"Voice message sent ({meta['duration']:.1f} s) in <#{channel_id}>."
    reason = answer.get("message") if isinstance(answer, dict) else None
    return f"Discord didn't send the voice message ({': '.join(str(x) for x in (status or 'no answer', reason) if x)})."


def on_command(args):
    words = uploads.split_args(args)
    if len(words) < 2:
        return "Use: voicemsg <channel link or id | message link> <path to an .ogg file>"
    target, path = words[0], " ".join(words[1:])
    m = uploads.LINK.match(target)
    if m:
        cid, reply_to = m.group(2), m.group(3)
    elif target.isdigit():
        cid, reply_to = target, None
    else:
        return "The first word must be a channel link, a message link or a channel id."
    if not Path(path).expanduser().is_file():
        return f"No file at {path}."
    _run(lambda: notify("**VoiceMessages**: " + send(cid, reply_to, path)))
    return "Sending the voice message, give it a moment…"
