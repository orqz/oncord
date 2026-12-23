# SPDX-License-Identifier: GPL-3.0-or-later
"""Records a voice message and sends it.

native.c has the entry in the menu of the chat bar's "+", the window, the microphone and the encoder. On a click on Send
it leaves the encoded sound in voice-message-<number>.tmp (its top describes it) and asks for `send <channel> <number>`.
Here that file is read, deleted, put into an Ogg container and sent the way Discord's apps do it: ask for a place to
upload to, upload, then a message with the voice message flag. The answer goes back through native-voice-message.txt.
"""

import base64
import re
import struct
import threading
import urllib.request

import chat_rows
from discord_data import new_id
from oncord_api import api, my_id, user_action

NAME = "VoiceMessages"
DESCRIPTION = "Records a voice message and sends it"
CATEGORY = "Voice"
HOW = 'Click the "+" in the chat bar, then Send Voice Message'
NATIVE = True
RESTART_NEEDED = False

VOICE_MESSAGE = 1 << 13  # the message flag
FILENAME = "voice-message.ogg"
ASKED = re.compile(r"send (\d{1,20}) (\d{1,20})")
RATE = 48000
FRAME = 960  # samples in one packet, 20 ms
PRE_SKIP = 312  # samples the encoder puts before the sound
PACKETS_A_PAGE = 50
NO_ANSWER = "No answer from Discord. Look in the channel before you send it again"

answer = chat_rows.ChatFile("voice-message")


class Failed(Exception):
    """Why it wasn't sent, as the window shows it."""


def on_command(args):
    """A click on Send."""
    m = ASKED.fullmatch(args or "")
    if m:
        threading.Thread(target=user_action(send), args=m.groups(), daemon=True, name="oncord-voice").start()


def send(channel_id, number):
    try:
        levels, packets = take(number)
        deliver(channel_id, ogg(packets, len(levels)), len(levels) * FRAME / RATE, waveform(levels))
    except Failed as why:
        say("failed", f"{number} {why}")
    else:
        say("sent", number)


def say(key, text):
    answer.options.clear()
    answer.option(key, " ".join(text.split())[:160])
    answer.write()


# The recording


def take(number):
    """The recording native.c left: (loudness of each frame, Opus packets). Its file is gone afterwards, and so is
    any other that was left behind."""
    data = None
    for path in chat_rows.DIR.glob("voice-message-*.tmp"):
        try:
            if path.name == f"voice-message-{number}.tmp":
                data = path.read_bytes()
        except OSError:
            pass
        finally:
            path.unlink(missing_ok=True)
    if data is None:
        raise Failed("The recording is gone")
    try:
        return parse(data)
    except (struct.error, ValueError) as error:
        raise Failed("The recording is damaged") from error


def parse(data):
    magic, frames, count = struct.unpack_from("<4sII", data)
    levels = struct.unpack_from(f"<{frames}H", data, 12)
    at = 12 + 2 * frames
    packets = []
    for _ in range(count):
        (size,) = struct.unpack_from("<H", data, at)
        packets.append(data[at + 2 : at + 2 + size])
        at += 2 + size
    if magic != b"OVM1" or not frames or count != frames + 1 or at != len(data):
        raise ValueError("not a recording")
    return levels, packets


def waveform(levels):
    """What the bars of a voice message are drawn from: 32 to 256 of them, about ten a second, a byte each."""
    count = min(256, max(32, len(levels) * FRAME * 10 // RATE))
    loudest = max(levels) or 1
    bars = bytearray()
    for i in range(count):
        start = i * len(levels) // count
        part = levels[start : max(start + 1, (i + 1) * len(levels) // count)]
        bars.append(round(255 * max(part) / loudest))
    return base64.b64encode(bars).decode()


# Ogg (RFC 3533) with Opus in it (RFC 7845)


def _crc_table():
    table = []
    for i in range(256):
        r = i << 24
        for _ in range(8):
            r = (r << 1 ^ 0x04C11DB7 if r & 0x80000000 else r << 1) & 0xFFFFFFFF
        table.append(r)
    return table


CRC = _crc_table()


def _page(kind, granule, sequence, packets):
    lacing = bytearray()
    for p in packets:
        lacing += b"\xff" * (len(p) // 255) + bytes([len(p) % 255])
    head = struct.pack("<4sBBqIII", b"OggS", 0, kind, granule, 1, sequence, 0)
    page = bytearray(head + bytes([len(lacing)]) + lacing + b"".join(packets))
    crc = 0
    for byte in page:
        crc = (crc << 8 & 0xFFFFFFFF) ^ CRC[crc >> 24 ^ byte]
    struct.pack_into("<I", page, 22, crc)
    return bytes(page)


def _pages(packets):
    """The packets in groups that fit a page: 255 lacing values at most."""
    group, room = [], 255
    for p in packets:
        need = len(p) // 255 + 1
        if group and (need > room or len(group) == PACKETS_A_PAGE):
            yield group
            group, room = [], 255
        group.append(p)
        room -= need
    yield group


def ogg(packets, frames):
    """An .ogg of the packets that plays `frames` frames: the encoder's delay is cut off at both ends."""
    head = struct.pack("<8sBBHIhB", b"OpusHead", 1, 1, PRE_SKIP, RATE, 0, 0)
    tags = struct.pack("<8sI6sI", b"OpusTags", 6, b"oncord", 0)
    out = [_page(2, 0, 0, [head]), _page(0, 0, 1, [tags])]
    done, end = 0, PRE_SKIP + frames * FRAME
    for sequence, group in enumerate(_pages(packets), 2):
        done += len(group)
        last = done == len(packets)
        out.append(_page(4 if last else 0, min(end, done * FRAME), sequence, group))
    return b"".join(out)


# Sending


def put(url, data):
    """Upload to the address Discord gave, at its storage service. Without the login. Returns the status."""
    r = urllib.request.Request(url, data=data, method="PUT", headers={"content-type": "audio/ogg"})
    with urllib.request.urlopen(r, timeout=60) as answered:
        return answered.status


def refused(status, data, what):
    if status == 0:
        return Failed(NO_ANSWER)
    if status == 429:
        return Failed("Discord asks to wait a little. Try again in a minute")
    said = data.get("message") if isinstance(data, dict) else None
    return Failed(f"Discord didn't take {what}: {said or status}")


def deliver(channel_id, sound, seconds, bars):
    if not my_id():
        raise Failed("oncord doesn't know your account yet. Try again in a moment")
    file = {"filename": FILENAME, "file_size": len(sound), "id": "0", "is_clip": False}
    status, data = api("POST", f"/channels/{channel_id}/attachments", {"files": [file]}, timeout=30)
    try:
        slot = data["attachments"][0]
        url, uploaded = slot["upload_url"], slot["upload_filename"]
    except (KeyError, IndexError, TypeError):
        raise refused(status, data, "the upload") from None
    try:
        put(url, sound)
    except OSError as error:
        raise Failed("The upload failed. Try again") from error
    attachment = {
        "id": "0",
        "filename": FILENAME,
        "uploaded_filename": uploaded,
        "duration_secs": round(seconds, 2),
        "waveform": bars,
    }
    message = {
        "content": "",
        "channel_id": channel_id,
        "type": 0,
        "flags": VOICE_MESSAGE,
        "nonce": new_id(),
        "sticker_ids": [],
        "attachments": [attachment],
    }
    status, data = api("POST", f"/channels/{channel_id}/messages", message, timeout=30)
    if not 200 <= status < 300:
        raise refused(status, data, "the message")
