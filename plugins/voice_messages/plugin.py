# SPDX-License-Identifier: GPL-3.0-or-later
"""Records a voice message, or makes one from a sound file, and sends it.

native.c has the entry in the menu of the chat bar's "+", the window, the microphone and the encoder. On a click on Send
it leaves the encoded sound in voice-message-<number>.tmp (its top describes it) and asks for `send <channel> <number>`.
Here that file is read, deleted, put into an Ogg container and sent the way Discord's apps do it: ask for a place to
upload to, upload, then a message with the voice message flag. The answer goes back through native-voice-message.txt.

`pick <number>` comes from a click on Choose File. The system's window picks the file, and voice-file-<number>.tmp gets
its sound for native.c, which makes it a recording (native.file.h describes it). The decoders are the system's own:
    Ogg Opus   read here, and Phoenix's own Opus decoder does the rest. It's sent as it is
    Windows    Media Foundation, in native.file.h: only the path goes there
    macOS      afconvert, which comes with it
    Linux      ffmpeg if it's there, else decode.py with libsndfile or libmpg123, else GStreamer
"""

import base64
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave
import zlib
from pathlib import Path

import chat_rows
import file_picker
from discord_data import new_id
from logs import log, what
from oncord_api import api, my_id, user_action

NAME = "VoiceMessages"
DESCRIPTION = "Records a voice message, or sends a sound file like an mp3 as one"
CATEGORY = "Voice"
HOW = 'In the chat bar\'s "+": Send Voice Message or Send Sound File'
NATIVE = True
RESTART_NEEDED = False

VOICE_MESSAGE = 1 << 13  # the message flag
FILENAME = "voice-message.ogg"
ASKED = re.compile(r"send (\d{1,20}) (\d{1,20})|send-file (\d{1,20}) (\d{1,20}) (\d{1,20})")
FILE_ASKED = re.compile(r"(pick|drop) (\d{1,20})")
RATE = 48000
FRAME = 960  # samples in one packet, 20 ms
PRE_SKIP = 312  # samples the encoder puts before the sound
PACKETS_A_PAGE = 50
NO_ANSWER = "No answer from Discord. Look in the channel before you send it again"

ENDINGS = (".mp3", ".wav", ".ogg", ".opus", ".flac", ".m4a")
LONGEST = 20 * 60  # seconds of a file: at the encoder's rate that stays below 10 MB
UPLOAD = 10 * 1000 * 1000  # bytes everyone may send
OPUS_FILE = 64 * 1024 * 1024  # bytes of an Ogg file that is read here
DECODE_TIME = 60  # seconds a decoder may take
TOO_LONG = "That file is longer than 20 minutes, the most that fits in a voice message"
DAMAGED = "That file is damaged, or has no sound"
NO_WINDOW = "Couldn't open a window to choose a file. On Linux it needs a desktop portal, zenity or kdialog"

answer = chat_rows.ChatFile("voice-message")
_lock = threading.RLock()
wanted = None  # the number of the file native.c waits for or has
kept = None  # (its number, the .ogg to send as it is)
picking = False  # the system's window is open


class Failed(Exception):
    """Why it wasn't sent, as the window shows it."""


def on_command(args):
    """A click on Send."""
    if m := FILE_ASKED.fullmatch(args or ""):
        (want if m[1] == "pick" else drop)(m[2])
    elif m := ASKED.fullmatch(args or ""):
        words = tuple(word for word in m.groups() if word)
        threading.Thread(target=user_action(send), args=words, daemon=True, name="oncord-voice").start()


def send(channel_id, number, file=None):
    try:
        levels, packets = take(number)
        if file:
            with _lock:
                sound = kept[1] if kept and kept[0] == file else None
            if not sound or packets:
                raise Failed("The file is gone. Choose it again")
        else:
            sound = ogg(packets, PRE_SKIP + len(levels) * FRAME)
        deliver(channel_id, sound, len(levels) * FRAME / RATE, waveform(levels))
    except Failed as why:
        say("failed", f"{number} {why}")
    else:
        if file:
            forget(file)
        say("sent", number)


def say(key, text):
    with _lock:
        answer.options.clear()
        answer.option(key, " ".join(text.split())[:160])
        answer.write()


# A file


def want(number):
    """A click on Choose File. While the system's window is still open from an earlier one, that one gets the file."""
    global wanted, kept, picking
    with _lock:
        wanted, kept = number, None
        if picking:
            return
        picking = True
    threading.Thread(target=choose, daemon=True, name="oncord-voice-file").start()


def drop(number):
    """The window was closed, or something else was recorded: nothing of the file stays."""
    global wanted
    with _lock:
        if wanted == number:
            wanted = None
    forget(number)
    clean(number)


def forget(number):
    global kept
    with _lock:
        if kept and kept[0] == number:
            kept = None


def clean(number="*"):
    for path in chat_rows.DIR.glob(f"voice-file-{number}.*"):
        try:
            path.unlink(missing_ok=True)
        except OSError:  # Windows: native.c is reading it, and deletes it
            pass


def choose():
    global picking
    paths = None
    try:
        paths = file_picker.pick("Choose a sound file", ending=ENDINGS, about="Sound files")
    finally:
        with _lock:
            picking = False
            number = wanted
    if number is None:
        return
    if not paths:
        say_file(number, "cancelled" if paths == [] else "failed", "" if paths == [] else NO_WINDOW)
        return
    name = os.fsencode(paths[0].name).decode("utf-8", "replace")
    say_file(number, "picked", name)
    try:
        open_file(number, paths[0])
    except Stopped:
        clean(number)
    except Failed as why:
        clean(number)
        say_file(number, "failed", str(why))
    except Exception as e:  # native.c waits for an answer
        log.warning("VoiceMessages: a file didn't open: %s", what(e))
        clean(number)
        say_file(number, "failed", DAMAGED)
    else:
        say_file(number, "file", name)


def say_file(number, key, text):
    with _lock:
        if wanted == number:
            say(key, f"{number} {text}".strip())
        elif key == "file":
            clean(number)


class Stopped(Exception):
    """Nobody waits for the file any more."""


def open_file(number, path):
    """Leaves voice-file-<number>.tmp with the sound of `path`."""
    global kept
    clean()
    data = b""
    try:
        size = path.stat().st_size if path.is_file() else 0
        if size:
            with path.open("rb") as f:
                data = f.read(4)
                if data == b"OggS" and size <= OPUS_FILE:
                    data += f.read()
    except OSError:
        size = 0
    if not size:
        raise Failed("That file is empty or can't be read")
    target = chat_rows.DIR / f"voice-file-{number}.tmp"
    if opus := read_opus(data):
        packets, channels, skip, gain, total = opus
        if total > LONGEST * RATE:
            raise Failed(TOO_LONG)
        sound = ogg(packets, skip + total, channels, skip)
        same = gain == 0 and len(sound) <= UPLOAD
        body = b"".join(struct.pack("<H", len(p)) + p for p in packets)
        with private(target) as f:
            f.write(head(OPUS, RATE, channels, skip, same, 10 ** (gain / 5120), total) + body)
        with _lock:
            if same and wanted == number:
                kept = number, sound
    elif sys.platform == "win32":
        with private(target) as f:
            f.write(head(PATH, RATE, 1) + str(path).encode("utf-8", "surrogatepass"))
    elif sys.platform == "darwin":
        with_afconvert(number, path, target)
    else:
        on_linux(number, path, target)


def private(path):
    """A new file only you can read."""
    return os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "w+b")


HEAD = struct.Struct("<4s5IfI")  # struct vf_head
S16, F32, OPUS, PATH = 1, 2, 3, 4


def head(kind, rate, channels, skip=0, same=False, gain=1.0, total=0):
    return HEAD.pack(b"OVF1", kind, rate, channels, skip, same, gain, total)


def run(number, cmd, out, most, source=None):
    """Runs a decoder, which writes to `out`, `most` bytes. True if it worked. It ends when nobody waits for the file any more."""
    try:
        with source.open("rb") if source else open(os.devnull, "rb") as stdin:
            done = subprocess.Popen(cmd, stdin=stdin, stdout=out, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    end = time.monotonic() + DECODE_TIME
    try:
        while True:
            try:
                return done.wait(0.1) == 0
            except subprocess.TimeoutExpired:
                pass
            if wanted != number:
                raise Stopped
            if time.monotonic() > end:
                raise Failed("That file took too long to open")
            if os.fstat(out.fileno()).st_size > most:
                raise Failed(TOO_LONG)
    finally:
        if done.poll() is None:
            done.kill()
            done.wait()


def on_linux(number, path, target):
    limit = LONGEST + 1
    # no playlists among the formats: they could name other files
    ffmpeg = "ffmpeg -nostdin -v quiet -protocol_whitelist file -format_whitelist mp3,wav,flac,ogg,aac,mov -i".split()
    ffmpeg += [f"file:{path}", *f"-map 0:a:0 -t {limit} -ac 1 -ar {RATE} -f s16le pipe:1".split()]
    gst = "gst-launch-1.0 -q fdsrc fd=0 ! decodebin ! audioconvert ! audioresample".split()
    gst += f"! audio/x-raw,format=S16LE,layout=interleaved,rate={RATE},channels=1 ! fdsink fd=1".split()
    if not (
        with_program(number, ffmpeg, None, target)
        or with_library(number, path, limit, target)
        or with_program(number, gst, path, target)
    ):
        if shutil.which("ffmpeg"):
            raise Failed(DAMAGED)
        raise Failed("Your system can't open that file. It may work with the program ffmpeg installed")


def with_program(number, cmd, source, target):
    """A program that writes 48 kHz, one channel, 16 bits. GStreamer does that from the start of the file, so the head
    comes in later. True if there was sound."""
    if not shutil.which(cmd[0]):
        return False
    made = target.with_suffix(".raw")
    with private(made) as raw:
        made.unlink()
        if not run(number, cmd, raw, (LONGEST + 2) * RATE * 2, source):
            return False
        samples = raw.seek(0, 2) // 2
        if samples > LONGEST * RATE:
            raise Failed(TOO_LONG)
        raw.seek(0)
        with private(target) as out:
            out.write(head(S16, RATE, 1))
            shutil.copyfileobj(raw, out, 1 << 20)
    return samples > 0


def with_library(number, path, limit, target):
    cmd = [sys.executable, "-I", str(Path(__file__).with_name("decode.py")), str(path), str(limit)]
    with private(target) as out:
        if not run(number, cmd, out, 1 << 31):
            return False
        out.seek(0)
        _, kind, rate, channels, *_ = HEAD.unpack(out.read(HEAD.size))
        samples = (out.seek(0, 2) - HEAD.size) // (channels * (4 if kind == F32 else 2))
    if samples > LONGEST * rate:
        raise Failed(TOO_LONG)
    return samples > 0


def with_afconvert(number, path, target):
    with tempfile.TemporaryFile() as said:
        run(number, ["afinfo", str(path)], said, 1 << 20)
        said.seek(0)
        length = re.search(rb"estimated duration: ([\d.]+)", said.read())
    if length and float(length[1]) > LONGEST:
        raise Failed(TOO_LONG)
    made = target.with_suffix(".wav")
    try:
        with private(made) as out:
            cmd = ["afconvert", "-f", "WAVE", "-d", f"LEI16@{RATE}", str(path), str(made)]
            if not run(number, cmd, out, 1 << 31):
                raise Failed("macOS can't open that file. Try an mp3")
        with wave.open(str(made), "rb") as sound, private(target) as out:
            if sound.getnframes() > LONGEST * sound.getframerate():
                raise Failed(TOO_LONG)
            if sound.getsampwidth() != 2 or not sound.getnframes():
                raise Failed(DAMAGED)
            out.write(head(S16, sound.getframerate(), sound.getnchannels()))
            while block := sound.readframes(1 << 16):
                out.write(block)
    except (wave.Error, EOFError) as error:
        raise Failed(DAMAGED) from error
    finally:
        made.unlink(missing_ok=True)


def samples_in(packet):
    """How many samples an Opus packet has (RFC 6716, 3.1 and 3.2)."""
    config, code = packet[0] >> 3, packet[0] & 3
    if config < 12:
        size = (480, 960, 1920, 2880)[config & 3]
    elif config < 16:
        size = (480, 960)[config & 1]
    else:
        size = (120, 240, 480, 960)[config & 3]
    return size * (packet[1] & 63 if code == 3 else (1, 2, 2)[code])


def read_opus(data):
    """An Ogg Opus file as (packets, channels, samples before the sound, gain, samples of sound). None if it isn't one
    that can be sent as it is: another sound, more than two channels, several files in one, or damaged."""
    packets, part, ends, at, serial = [], b"", [], 0, None
    while at + 27 <= len(data):
        magic, version, kind, granule, stream, _, _, n = struct.unpack_from("<4sBBqIIIB", data, at)
        sizes = data[at + 27 : at + 27 + n]
        start, end = at + 27 + n, at + 27 + n + sum(sizes)
        if magic != b"OggS" or version or end > len(data):
            break  # the end is missing
        page = data[at:end]
        at = end
        if serial is None:
            serial = stream
        elif kind & 2:
            return None
        if stream != serial or crc(page[:22] + bytes(4) + page[26:]) != struct.unpack_from("<I", page, 22)[0]:
            continue
        lost = kind & 1 and not part  # it goes on with a packet whose start is missing
        if not kind & 1:
            part = b""
        for size in sizes:
            part += data[start : start + size]
            start += size
            if size < 255:
                if not lost:
                    packets.append(part)
                part, lost = b"", False
        if granule > 0 and len(packets) > 2:
            ends.append((len(packets) - 2, granule))
    if len(packets) < 3 or len(packets[0]) < 19 or packets[0][:8] != b"OpusHead":
        return None
    _, channels, skip, _, gain, family = struct.unpack_from("<BBHIhB", packets[0], 8)
    packets = packets[2:]
    if not 1 <= channels <= 2 or family or not ends:
        return None
    if any(not p or len(p) > 61440 or (p[0] & 3 == 3 and len(p) < 2) for p in packets):
        return None
    lengths = [samples_in(p) for p in packets]
    if not all(0 < n <= 5760 for n in lengths):
        return None
    # The last page may end before its last packet does. A stream that was cut out of a longer one starts late
    count, first = ends[0]
    late = max(0, first - sum(lengths[:count])) if len(ends) > 1 else 0
    total = min(ends[-1][1] - late, sum(lengths)) - skip
    return (packets, channels, skip, gain, total) if total > 0 else None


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
    if magic != b"OVM1" or not frames or count not in (0, frames + 1) or at != len(data):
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


_TURNED = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


def crc(page):
    """Ogg's checksum. It's zlib's with the bits the other way round, and nothing added at either end."""
    turned = zlib.crc32(page.translate(_TURNED), 0xFFFFFFFF) ^ 0xFFFFFFFF
    return int.from_bytes(turned.to_bytes(4, "little").translate(_TURNED), "big")


def _page(kind, granule, sequence, packets):
    lacing = bytearray()
    for p in packets:
        lacing += b"\xff" * (len(p) // 255) + bytes([len(p) % 255])
    head = struct.pack("<4sBBqIII", b"OggS", 0, kind, granule, 1, sequence, 0)
    page = bytearray(head + bytes([len(lacing)]) + lacing + b"".join(packets))
    struct.pack_into("<I", page, 22, crc(page))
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


def ogg(packets, end, channels=1, skip=PRE_SKIP):
    """An .ogg of the packets that plays the samples from `skip` to `end`."""
    head = struct.pack("<8sBBHIhB", b"OpusHead", 1, channels, skip, RATE, 0, 0)
    tags = struct.pack("<8sI6sI", b"OpusTags", 6, b"oncord", 0)
    out = [_page(2, 0, 0, [head]), _page(0, 0, 1, [tags])]
    done = played = 0
    for sequence, group in enumerate(_pages(packets), 2):
        done += len(group)
        played += sum(map(samples_in, group))
        out.append(_page(4 if done == len(packets) else 0, min(end, played), sequence, group))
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
        if not status:  # nothing is in the channel yet
            raise Failed("The upload failed. Try again") from None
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


clean()  # what an oncord that was ended in the middle left
