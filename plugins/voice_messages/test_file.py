# SPDX-License-Identifier: GPL-3.0-or-later
"""VoiceMessages: a sound file on its way to a voice message. Sounds made here go through the decoders this system has,
native.file.h, libopus in the place of Phoenix's own, and the .ogg, and must come out as the same tone. No Discord."""

import array
import math
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from native_c import CC

from parity_common import P

chat_rows = P["VoiceMessages"].chat_rows
TMP = pathlib.Path(tempfile.mkdtemp(prefix="oncord-voice-"))
UNIX = CC and sys.platform != "win32"

# HARNESS file out [packets]: every frame native.file.h makes of a voice-file, encoded too if `packets` is given
HARNESS = r"""
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NATIVE_WINDOWS 0
#define SN_RATE 48000
#define SN_FRAME 960
struct native_build { int x; };
static const struct native_build *vm_b;
static void *opus[6];
enum { VM_CREATE, VM_ENCODE, VM_DESTROY, VM_DECODER, VM_DECODE };
#define NATIVE_AT(b, i) (opus[i])
#include "native.file.h"
int main(int argc, char **argv) {
    static const char *const names[] = {"opus_encoder_create", "opus_encode_float", "opus_encoder_destroy", "opus_decoder_create", "opus_decode_float"};
    void *lib = dlopen("libopus.so.0", RTLD_NOW);
    if (!lib) lib = dlopen("libopus.0.dylib", RTLD_NOW);
    for (int i = 0; lib && i < 5; i++) opus[i] = dlsym(lib, names[i]);
    if (argc < 3) return lib ? 0 : 9;
    static struct vf_file v;
    static int16_t pcm[SN_FRAME];
    static float samples[SN_FRAME];
    static uint8_t packet[1500];
    int error = 0, frames = 0;
    const char *why = vf_open(&v, argv[1]);
    FILE *out = fopen(argv[2], "wb"), *packets = argc > 3 ? fopen(argv[3], "wb") : NULL;
    void *encoder = packets ? ((void *(*)(int32_t, int, int, int *))opus[0])(SN_RATE, 1, 2049, &error) : NULL;
    for (int more = !why; more;) {
        more = vf_next(&v, pcm);
        if (more) fwrite(pcm, 2, SN_FRAME, out), frames++;
        else memset(pcm, 0, sizeof pcm);
        for (int i = 0; i < SN_FRAME; i++) samples[i] = (float)pcm[i] / 32768;
        if (!encoder) continue;
        int32_t n = ((int32_t(*)(void *, const float *, int, uint8_t *, int32_t))opus[1])(encoder, samples, SN_FRAME, packet, 1500);
        fputc(n, packets), fputc(n >> 8, packets), fwrite(packet, 1, (size_t)n, packets);
    }
    if (!why) why = v.why;
    vf_close(&v);
    fclose(out);
    if (packets) fclose(packets);
    printf("%d %s", frames, why ? why : "");
    return 0;
}
"""


def build(*flags):
    exe = TMP / ("t" + "".join(flags).replace("=", "").replace(",", ""))
    (TMP / "t.c").write_text(HARNESS, encoding="utf-8")
    cmd = [CC, "-O2", "-w", *flags, f"-I{HERE}", "-o", str(exe), str(TMP / "t.c"), "-ldl"]
    subprocess.run(cmd, check=True)
    return exe


def frames_of(exe, file, *more):
    """(samples, what native.c would say) of a voice-file, which is gone afterwards."""
    said = subprocess.run([exe, file, TMP / "pcm", *more], check=True, capture_output=True, text=True).stdout
    assert not pathlib.Path(file).exists(), "the sound never stays on the disk"
    pcm = array.array("h", (TMP / "pcm").read_bytes())
    count, _, why = said.partition(" ")
    assert len(pcm) == int(count) * 960
    return pcm, why


def strength(pcm, hz, rate=48000):
    """How loud that tone is, 0 to 1 (Goertzel)."""
    k, a, b = 2 * math.cos(2 * math.pi * hz / rate), 0.0, 0.0
    for v in pcm:
        a, b = v / 32768 + k * a - b, a
    return 2 * math.sqrt(max(0, a * a + b * b - k * a * b)) / len(pcm)


def tone(hz, seconds, rate, loud=0.5):
    return [loud * math.sin(2 * math.pi * hz * i / rate) for i in range(round(seconds * rate))]


def wav(path, sides, rate):
    pcm = array.array("h", (round(32767 * v) for frame in zip(*sides, strict=True) for v in frame))
    with wave.open(str(path), "wb") as f:
        f.setnchannels(len(sides))
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())
    return path


def opened(path, number="7"):
    """What open_file leaves for native.c."""
    p = P["VoiceMessages"]
    chat_rows.DIR.mkdir(parents=True, exist_ok=True)
    p.wanted = number
    p.open_file(number, path)
    return chat_rows.DIR / f"voice-file-{number}.tmp"


def test_rates():
    """Every rate becomes 48 kHz with the same tone, as loud, as long, and nothing next to it."""
    exe = build()
    p = P["VoiceMessages"]
    for rate in (8000, 11025, 22050, 32000, 44099, 44100, 48000, 88200, 96000, 192000, 768000):
        seconds = 0.31 if rate < 200000 else 0.1
        samples = tone(1000, seconds, rate)
        body = array.array("f", (v for s in samples for v in (s, s / 2))).tobytes()  # the right side is quieter
        (TMP / "f").write_bytes(p.head(p.F32, rate, 2) + body)
        pcm, why = frames_of(exe, TMP / "f")
        assert not why and len(pcm) == math.ceil(round(seconds * 48000) / 960) * 960, (rate, len(pcm))
        middle = pcm[960:3840]  # whole waves
        assert abs(strength(middle, 1000) - 0.375) < 0.004, rate
        rest = [v - 32768 * 0.375 * math.sin(2 * math.pi * 1000 * (i + 960) / 48000) for i, v in enumerate(middle)]
        assert max(map(abs, rest)) < 12, (rate, max(map(abs, rest)))
        assert not any(pcm[round(seconds * 48000) + 60 :]), "silence fills the last frame"
    # what 48 kHz can't hold is gone instead of coming back as another tone
    body = array.array("f", tone(30000, 0.3, 96000)).tobytes()
    (TMP / "f").write_bytes(p.head(p.F32, 96000, 1) + body)
    pcm, _ = frames_of(exe, TMP / "f")
    assert max(map(abs, pcm[960:9600])) < 12
    # 48 kHz in 16 bits stays as it is
    noise = array.array("h", (random.Random(1).randrange(-32768, 32768) for _ in range(9601)))
    (TMP / "f").write_bytes(p.head(p.S16, 48000, 1) + noise.tobytes())
    pcm, _ = frames_of(exe, TMP / "f")
    assert len(pcm) == 11 * 960 and max(abs(a - b) for a, b in zip(pcm, noise, strict=False)) <= 1


def test_whole_way():
    """A file, its frames, the encoder, the .ogg, and back."""
    p, exe = P["VoiceMessages"], build()
    if subprocess.run([exe]).returncode or not sys.platform.startswith("linux"):
        return print("no libopus: the whole way isn't tested")
    left, right = tone(440, 2.5, 44100), tone(3000, 2.5, 44100)
    source = wav(TMP / "a song \u00fc $(x) ' \".wav", (left, right), 44100)
    files = [source]
    if shutil.which("ffmpeg"):
        for ending in ("mp3", "flac", "ogg", "opus", "m4a"):
            codec = ["-c:a", "libvorbis"] if ending == "ogg" else []
            files.append(TMP / f"-x.{ending}")
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", f"file:{source}", *codec, f"file:{files[-1]}"]
            if subprocess.run(cmd).returncode:
                files.pop()
    for file in files:
        opus = file.suffix == ".opus"
        pcm, why = frames_of(exe, opened(file), *([] if opus else [TMP / "packets"]))
        assert not why, (file, why)
        if opus:
            sound = p.kept[1]
        else:
            data, packets = (TMP / "packets").read_bytes(), []
            while data:
                n = 2 + int.from_bytes(data[:2], "little")
                packets.append(data[2:n])
                data = data[n:]
            assert len(packets) == len(pcm) // 960 + 1
            sound = p.ogg(packets, p.PRE_SKIP + len(pcm))
        (TMP / "out.ogg").write_bytes(sound)
        # read back by another decoder than the one that made it, where there is one
        back = p.read_opus(sound)
        assert back, file
        heard, why = frames_of(exe, opened(TMP / "out.ogg"))
        assert not why
        for what in (pcm, heard):
            assert 2.5 <= len(what) / 48000 < 2.6, (file, len(what) / 48000)
            middle = what[9600:105600]
            assert abs(strength(middle, 440) - 0.25) < 0.02 and abs(strength(middle, 3000) - 0.25) < 0.02, file
            assert strength(middle, 1700) < 0.005, file


def test_libraries():
    """decode.py alone, as on a system without ffmpeg."""
    if not sys.platform.startswith("linux"):
        return
    p = P["VoiceMessages"]
    file = wav(TMP / "b.wav", (tone(440, 1, 44100),), 44100)
    which, p.shutil = p.shutil, type("", (), {"which": staticmethod(lambda name: None)})
    try:
        try:
            made = opened(file)
        except p.Failed as why:
            assert "ffmpeg" in str(why)
            return print("no libsndfile: not tested")
        _, kind, rate, channels, *_ = p.HEAD.unpack(made.read_bytes()[: p.HEAD.size])
        assert (kind, rate, channels) == (p.F32, 44100, 1) and made.stat().st_size == p.HEAD.size + 44100 * 4
        (TMP / "junk.mp3").write_bytes(random.Random(2).randbytes(50000))
        try:
            opened(TMP / "junk.mp3")
        except p.Failed:
            pass
    finally:
        p.shutil = which
        p.clean()


def test_other_systems():
    """What is asked of Windows and macOS, whose decoders aren't here."""
    p = P["VoiceMessages"]
    file = wav(TMP / "c \u00e9.wav", (tone(440, 1, 48000), tone(880, 1, 48000)), 48000)
    asked, length = [], b"estimated duration: 1.000000 sec"

    def run(number, cmd, out, most, source=None):
        asked.append(cmd)
        if cmd[0] == "afinfo":
            out.write(length)
        else:
            shutil.copy(cmd[-2], cmd[-1])
        return True

    before = p.sys, p.run
    try:
        p.sys = type("", (), {"platform": "win32"})
        data = opened(file).read_bytes()
        assert data == p.head(p.PATH, 48000, 1) + str(file).encode()
        p.sys, p.run = type("", (), {"platform": "darwin"}), run
        data = opened(file).read_bytes()
        assert data[: p.HEAD.size] == p.head(p.S16, 48000, 2) and len(data) == p.HEAD.size + 48000 * 4
        assert [cmd[0] for cmd in asked] == ["afinfo", "afconvert"]
        assert [x.name for x in chat_rows.DIR.glob("voice-file-*")] == ["voice-file-7.tmp"]
        length = b"estimated duration: 1200.5 sec"
        assert refused(file) == p.TOO_LONG and len(asked) == 3
    finally:
        p.sys, p.run = before
        p.clean()


def refused(path):
    p = P["VoiceMessages"]
    try:
        opened(path)
    except p.Failed as why:
        p.clean()
        return str(why)
    raise AssertionError("it was taken")


def test_refused():
    p = P["VoiceMessages"]
    (TMP / "empty.mp3").write_bytes(b"")
    assert "is empty" in refused(TMP / "empty.mp3") and "is empty" in refused(TMP / "nothing.mp3")
    assert "is empty" in refused(TMP), "a folder"
    # 21 minutes, said by a header; the packets are silence
    packets = [b"\xfb\x03"] * (21 * 60 * 1000 // 60)
    (TMP / "long.ogg").write_bytes(p.ogg(packets, len(packets) * 2880))
    assert refused(TMP / "long.ogg") == p.TOO_LONG
    if sys.platform.startswith("linux"):
        (TMP / "text.mp3").write_text("#EXTM3U\n/etc/passwd\n" * 50)
        assert refused(TMP / "text.mp3")
        with wave.open(str(TMP / "long.wav"), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(8000)
            f.writeframes(bytes(2 * 8000 * (20 * 60 + 1)))
        if shutil.which("ffmpeg"):
            assert refused(TMP / "long.wav") == p.TOO_LONG
    assert not list(chat_rows.DIR.glob("voice-file-*"))


def test_ogg_opus():
    """read_opus against ogg, and against damage."""
    p, dice = P["VoiceMessages"], random.Random(3)
    packets = [bytes([0xFC]) + dice.randbytes(dice.choice((3, 254, 255, 700))) for _ in range(300)]
    good = p.ogg(packets, 312 + 300 * 960 - 400, 2, 312)
    assert p.read_opus(good) == (packets, 2, 312, 0, 300 * 960 - 400)
    assert p.ogg(*(lambda k, c, s, g, t: (k, s + t, c, s))(*p.read_opus(good))) == good
    assert [p.samples_in(x) for x in (b"\xfc", b"\xfd", b"\xfb\x03", b"\x18", b"\x60", b"\x80")] == [
        960,
        1920,
        2880,
        2880,
        480,
        120,
    ]
    assert p.read_opus(good + good) is None, "two files in one"
    assert len(p.read_opus(good[: len(good) // 2])[0]) < 300, "the end is missing"
    for _ in range(400):
        bad = bytearray(good)
        for _ in range(dice.choice((1, 5, 50))):
            bad[dice.randrange(len(bad))] = dice.randrange(256)
        got = p.read_opus(bytes(bad[: dice.randrange(len(bad))]))
        assert got is None or (got[4] > 0 and all(0 < p.samples_in(x) <= 5760 for x in got[0]))


class Picker:
    """The system's window, which answers when it's told to."""

    def __init__(self):
        self.asked, self.answer, self.go = 0, None, threading.Semaphore(0)

    def pick(self, title, ending, about):
        assert ".mp3" in ending
        self.asked += 1
        self.go.acquire()
        return self.answer


def test_choosing():
    p, picker, said = P["VoiceMessages"], Picker(), []
    before = p.file_picker, p.open_file, p.say, p.kept
    gate = threading.Event()

    def open_file(number, path):
        (chat_rows.DIR / f"voice-file-{number}.tmp").write_bytes(b"sound")
        gate.wait(5)

    def wait(count):
        end = time.monotonic() + 5
        while len(said) < count or p.picking and count:
            assert time.monotonic() < end, said
            time.sleep(0.01)
        time.sleep(0.05)
        return said[count - 1 :]

    p.file_picker, p.open_file, p.say = picker, open_file, lambda *words: said.append(words)
    left = lambda: sorted(x.name for x in chat_rows.DIR.glob("voice-file-*"))  # noqa: E731
    try:
        # two clicks, one window: the last one gets the file
        p.on_command("pick 1")
        p.on_command("pick 2")
        picker.answer = [pathlib.Path("/x/my\tsong.mp3")]
        gate.set()
        picker.go.release()
        assert wait(2) == [("file", "2 my\tsong.mp3")] and said[0] == ("picked", "2 my\tsong.mp3") and picker.asked == 1
        assert left() == ["voice-file-2.tmp"]
        p.kept = "2", b"ogg"
        p.on_command("drop 2")  # the window was closed
        assert p.kept is None and not left()
        # closed while the system's window is open, and while the file is read
        p.on_command("pick 3")
        p.on_command("drop 3")
        picker.go.release()
        end = time.monotonic() + 5
        while p.picking and time.monotonic() < end:
            time.sleep(0.01)
        time.sleep(0.05)
        assert len(said) == 2 and not left()
        gate.clear()
        p.on_command("pick 4")
        picker.go.release()
        wait(3)
        p.on_command("drop 4")
        gate.set()
        time.sleep(0.2)
        assert len(said) == 3 and not left(), said
        # nothing chosen, and no window at all
        for picker.answer, key in (([], "cancelled"), (None, "failed")):
            p.on_command(f"pick {len(said) + 5}")
            picker.go.release()
            assert wait(len(said) + 1)[0][0] == key
        for bad in ("pick", "pick x", "pick 1 2", "drop ../x", "pick 1\n"):
            p.on_command(bad)
        assert picker.asked == 5
    finally:
        p.file_picker, p.open_file, p.say, p.kept = before
        p.wanted = None


def test_stopped():
    """A decoder ends when the window is closed."""
    if sys.platform == "win32":
        return
    p = P["VoiceMessages"]
    p.wanted = "1"
    threading.Timer(0.2, p.drop, ("1",)).start()
    began = time.monotonic()
    with tempfile.TemporaryFile() as out:
        try:
            p.run("1", ["sleep", "20"], out, 1000)
        except p.Stopped:
            assert time.monotonic() - began < 5
        else:
            raise AssertionError
        p.wanted = "1"
        try:
            p.run("1", ["sh", "-c", "head -c 5000 /dev/zero; sleep 20"], out, 1000)
        except p.Failed as why:
            assert str(why) == p.TOO_LONG
    assert not p.run("1", ["/no/such/program"], None, 1000)


if __name__ == "__main__":
    if UNIX:
        test_rates()
        test_whole_way()
    test_libraries()
    test_other_systems()
    test_refused()
    test_ogg_opus()
    test_choosing()
    test_stopped()
    shutil.rmtree(TMP, ignore_errors=True)
    print("VoiceMessages' files ok")
