# SPDX-License-Identifier: GPL-3.0-or-later
"""VoiceMessages: the file native.c leaves, the .ogg made from it, and the requests. No microphone, no Discord."""

import base64
import pathlib
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import CC, function
from native_c import struct as c_struct

from parity_common import P, turn_on

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE / "native.c").read_text(encoding="utf-8")
FRAMES = 700

# An encoder that makes a packet of a known length: frame n has 200 + n % 100 bytes, and 20 ms by its first byte
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define SN_FRAME 960
#define SN_BYTES 1920
struct native_build { int x; };
static const struct native_build *vm_b;
static int made;
static int32_t encode(void *e, const float *pcm, int n, uint8_t *out, int32_t room) {
    if (n != SN_FRAME || room != 1500 || pcm[0] > 1 || pcm[0] < -1) return -1;
    memset(out, made, 200 + made % 100);
    out[0] = 0xfc;
    return 200 + made++ % 100;
}
#define NATIVE_AT(b, i) ((void *)encode)
PARTS
int main(int argc, char **argv) {
    (void)argc;
    static struct vm_clip c;
    static int16_t pcm[SN_FRAME];
    for (int i = 0; i < FRAMES; i++) {
        for (int k = 0; k < SN_FRAME; k++) pcm[k] = (int16_t)((k % 2 ? 1 : -1) * i * 40);
        if (vm_take(&c, &c, pcm)) return 1;
    }
    memset(pcm, 0, sizeof pcm);
    if (vm_encode(&c, &c, pcm) || vm_save(&c, argv[1])) return 2;
    printf("%d %d %d %d %d", c.frames, c.npackets, c.loudest, (int)vm_root(1ull << 40), (int)vm_root(24));
    printf(" %d", vm_save(&c, "/nowhere/at/all"));
    char t[16];
    vm_time(t, 3000 * 9 + 50 * 7 + 49);
    printf(" %s", t);
    printf(" %.2f %.2f", vm_bar(&c, c.frames, 0, 71), vm_bar(&c, 40, 1, 0));
    printf(" [%s] [%s] [%s]\n", vm_answer("12 No luck", 12), vm_answer("12", 12), vm_answer("13 old", 12) ? "" : "none");
    return 0;
}
"""


def recording(path):
    """The file native.c writes for FRAMES frames that get louder."""
    if not CC or sys.platform == "win32":
        levels = [i * 40 for i in range(FRAMES)]
        packets = [b"\xfc" + bytes([i % 256]) * (199 + i % 100) for i in range(FRAMES + 1)]
        data = struct.pack("<4sII", b"OVM1", FRAMES, FRAMES + 1) + struct.pack(f"<{FRAMES}H", *levels)
        path.write_bytes(data + b"".join(struct.pack("<H", len(p)) + p for p in packets))
        return
    parts = "\n".join(re.findall(r"^#define VM_(?!GET|SET).*", SRC, re.M)) + "\n"
    parts += "\n".join(re.findall(r"^#define VM_(?:GET|SET).*", SRC, re.M)) + "\n" + c_struct(SRC, "vm_clip") + "\n"
    parts += "typedef int32_t (*vm_encode_fn)(void *, const float *, int, uint8_t *, int32_t);\n"
    names = ("root", "loudness", "encode", "take", "u32", "save", "time", "bar", "answer")
    parts += "\n".join(function(SRC, f"vm_{n}") for n in names)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        c, exe = pathlib.Path(d) / "t.c", pathlib.Path(d) / "t"
        c.write_text(HARNESS.replace("PARTS", parts).replace("FRAMES", str(FRAMES)), encoding="utf-8")
        subprocess.run([CC, "-w", "-o", str(exe), str(c)], check=True)
        said = subprocess.run([str(exe), str(path)], check=True, capture_output=True, text=True).stdout
    assert said == f"{FRAMES} {FRAMES + 1} 27960 1048576 4 -1 9:07 1.00 0.00 [No luck] [] [none]\n", said


CLOSING = """
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
PARTS
#define DL_MSG 0xb000
#define LOG(...) (void)0
static const char *vm_why;
static int vm_open, cp_not_real;
static unsigned long long vm_sending;
static struct vm_clip *vm_clip;
static void dl_own_window(int open) { (void)open; }
static void vm_start(void) {}
static void vm_pick(void) {}
static unsigned long long vm_picking;
static int dropped;
static void vm_drop_file(void) { dropped++, vm_picking = 0; }
static void vm_send(void) {}
static void vm_play(void *c) { (void)c; }
static int vm_run(struct vm_clip *c, int *flag, void (*fn)(void *)) { return 0; }
static void vm_start_beat(void) {}
FUNCTIONS
int main(void) {
    static const uint32_t ways[] = {DL_BESIDE, DL_CLOSE};
    // no clip yet, recording, not sent yet, on its way
    for (int state = 0; state < 4; state++)
        for (int way = 0; way < 2; way++) {
            struct vm_clip *c = state ? calloc(1, sizeof *c) : NULL;
            if (c) c->holders = 2, c->recording = state == 1;   // the window and the thread
            vm_open = 1, vm_clip = c, vm_sending = state == 3;
            vm_clicked(DL_MSG + ways[way]);
            int stays = c && !way;
            assert(vm_open == stays && vm_clip == (stays ? c : NULL));
            if (c) assert(c->stop == !stays && c->holders == (stays ? 2 : 1));   // stop frees the microphone
            free(c);
        }
    // a file is being chosen: only the X and Cancel close it
    vm_open = 1, vm_clip = NULL, vm_sending = 0, vm_picking = 7, dropped = 0;
    vm_clicked(DL_MSG + DL_BESIDE);
    vm_clicked(DL_MSG + VM_B_RECORD);
    assert(vm_open && vm_picking == 7 && !vm_clip);
    vm_clicked(DL_MSG + DL_CLOSE);
    assert(!vm_open && !vm_picking && dropped == 1);
    return 0;
}
"""


def test_closing():
    """A click beside the window never drops a recording. The X and Cancel do, and free the microphone."""
    if not CC:
        return
    dialog = (HERE.parents[1] / "preload" / "native" / "dialog.h").read_text(encoding="utf-8")
    parts = "\n".join(re.findall(r"^#define VM_(?:LONGEST|FILE_LONGEST|GET|SET).*", SRC, re.M))
    parts += "\n" + "\n".join(re.findall(r"^#define DL_(?:CLOSE|BESIDE).*", dialog, re.M))
    parts += "\n" + c_struct(SRC, "vm_clip") + "\n" + re.search(r"^enum \{\s*VM_B_RECORD.*?\};", SRC, re.M | re.S)[0]
    names = ("let_go", "busy", "drop_clip", "close", "clicked")
    code = CLOSING.replace("PARTS", parts).replace("FUNCTIONS", "\n".join(function(SRC, f"vm_{n}") for n in names))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        c, exe = pathlib.Path(d) / "t.c", pathlib.Path(d) / "t"
        c.write_text(code, encoding="utf-8")
        subprocess.run([CC, "-w", "-o", str(exe), str(c)], check=True)
        subprocess.run([str(exe)], check=True)


def pages(sound):
    """The pages of an .ogg, each checked: [(kind, granule, sequence, packets)]."""
    plugin, out, at = P["VoiceMessages"], [], 0
    while at < len(sound):
        magic, version, kind, granule, serial, sequence, crc, n = struct.unpack_from("<4sBBqIIIB", sound, at)
        assert (magic, version, serial) == (b"OggS", 0, 1)
        lacing = sound[at + 27 : at + 27 + n]
        end = at + 27 + n + sum(lacing)
        page = bytearray(sound[at:end])
        page[22:26] = bytes(4)
        assert plugin.crc(page) == crc
        packets, size, start = [], 0, at + 27 + n
        for value in lacing:
            size += value
            if value < 255:
                packets.append(sound[start : start + size])
                start, size = start + size, 0
        assert size == 0, "no packet goes on in the next page"
        out.append((kind, granule, sequence, packets))
        at = end
    return out


def test_ogg():
    p = P["VoiceMessages"]
    assert p.crc(b"\1") == 0x04C11DB7 and p.crc(b"\xff") == 0xB1F740B4, "the numbers everyone has"
    packets = [b"\xfc" + bytes([i]) * (size - 1) for i, size in enumerate((3, 255, 510, 1, 1275, *[4] * 120, 254, 256))]
    got = pages(p.ogg(packets, 312 + (len(packets) - 1) * 960))
    assert [g[2] for g in got] == list(range(len(got)))
    assert got[0][0] == 2 and got[0][3][0][:8] == b"OpusHead" and got[1][3][0][:8] == b"OpusTags"
    assert [x for g in got[2:] for x in g[3]] == packets
    assert [g[0] for g in got[1:]] == [0] * (len(got) - 2) + [4], "only the last page ends it"
    assert got[-1][1] == 312 + (len(packets) - 1) * 960
    assert all(a[1] < b[1] for a, b in zip(got[2:], got[3:], strict=False))
    assert len(pages(p.ogg([bytes(1275)] * 100, 312))) > 4, "a page holds 255 lacing values"


def test_waveform():
    p = P["VoiceMessages"]

    def bars(levels):
        return base64.b64decode(p.waveform(levels))

    assert len(bars([5] * 10)) == 32 and set(bars([5] * 10)) == {255}
    assert len(bars([5] * 500)) == 100, "ten a second"
    assert len(bars([5] * 30000)) == 256
    assert set(bars([0] * 50)) == {0}
    rising = bars(range(1000))
    assert list(rising) == sorted(rising) and rising[-1] == 255


class Discord:
    """What the plugin asks for, and answers for it."""

    def __init__(self, upload=None, message=(200, {"id": "9"}), broken=False):
        self.asked, self.put, self.message, self.broken = [], [], message, broken
        slot = {"id": 0, "upload_url": "https://storage.example/x", "upload_filename": "a/voice-message.ogg"}
        self.upload = upload or (200, {"attachments": [slot]})

    def api(self, method, path, body=None, timeout=10):
        self.asked.append((method, path, body))
        return self.upload if path.endswith("/attachments") else self.message

    def store(self, url, data):
        if self.broken:
            raise OSError("no network")
        self.put.append((url, data))
        return 200


def send(discord, make=recording, *kept):
    """A click on Send, up to the answer the window gets."""
    import chat_rows

    p = P["VoiceMessages"]
    file, old = (chat_rows.DIR / f"voice-message-{n}.tmp" for n in (77, 5))
    chat_rows.DIR.mkdir(parents=True, exist_ok=True)
    old.write_bytes(b"left behind")
    make(file)
    before = p.api, p.put, p.my_id
    p.api, p.put, p.my_id = discord.api, discord.store, lambda: "1"
    try:
        p.send("30", "77", *kept)
    finally:
        p.api, p.put, p.my_id = before
    assert not file.exists() and not old.exists(), "a recording never stays on the disk"
    return p.answer.path.read_text(encoding="utf-8")


def test_send():
    turn_on("VoiceMessages")
    d = Discord()
    assert send(d) == "@sent\t77\n"
    (url, sound), (first, second) = d.put[0], d.asked
    assert url == "https://storage.example/x" and len(d.put) == 1
    file = {"filename": "voice-message.ogg", "file_size": len(sound), "id": "0", "is_clip": False}
    assert first == ("POST", "/channels/30/attachments", {"files": [file]})
    assert second[:2] == ("POST", "/channels/30/messages")
    body = second[2]
    assert body["flags"] == 8192 and body["content"] == "" and body["nonce"].isdigit()
    (a,) = body["attachments"]
    assert a["uploaded_filename"] == "a/voice-message.ogg" and a["duration_secs"] == FRAMES * 0.02
    bars = base64.b64decode(a["waveform"])
    assert len(bars) == 140 and bars[-1] == 255 and list(bars) == sorted(bars)
    heard = [x for page in pages(sound)[2:] for x in page[3]]
    assert [len(x) for x in heard] == [200 + i % 100 for i in range(FRAMES + 1)]


def test_send_file():
    """An Ogg Opus file goes out as it is, and can be sent again if that failed."""
    turn_on("VoiceMessages")
    p = P["VoiceMessages"]

    def levels(path):
        path.write_bytes(struct.pack("<4sII4H", b"OVM1", 4, 0, 1, 2, 3, 4))

    p.kept = "5", b"OggS and the rest"
    d = Discord(broken=True)
    assert "The upload failed" in send(d, levels, "5") and p.kept
    d = Discord()
    assert send(d, levels, "5") == "@sent\t77\n" and p.kept is None
    assert d.put[0][1] == b"OggS and the rest" and d.asked[1][2]["attachments"][0]["duration_secs"] == 0.08
    d = Discord()
    assert "is gone" in send(d, levels, "5") and not d.asked


def test_failures():
    no = (403, {"message": "Missing\tPermissions", "code": 50013})
    d = Discord(upload=no)
    assert send(d) == "@failed\t77 Discord didn't take the upload: Missing Permissions\n"
    assert len(d.asked) == 1 and not d.put
    d = Discord(broken=True)
    assert "The upload failed" in send(d) and len(d.asked) == 1, "no message without its file"
    assert "didn't take the message: 500" in send(Discord(message=(500, None)))
    d = Discord(upload=(0, None))
    assert "The upload failed. Try again" in send(d) and len(d.asked) == 1, "nothing can be in the channel"
    assert "No answer" in send(Discord(message=(0, None))), "it may have arrived"
    assert "wait a little" in send(Discord(upload=(429, {"oncord": True, "retry_after": 40})))
    d = Discord()
    assert "is damaged" in send(d, lambda path: path.write_bytes(b"OVM1\1\0\0\0")) and not d.asked
    assert "is gone" in send(d, lambda path: None) and not d.asked


def test_only_send():
    """Nothing but native.c's own line starts it."""
    p, started = P["VoiceMessages"], []
    before, p.threading.Thread = p.threading.Thread, lambda **k: started.append(k["args"]) or _Idle()
    try:
        for bad in (
            "",
            None,
            "send",
            "send 30",
            "send 30 ../x",
            "send 30 77 1",
            "record 30 77",
            "send x 77",
            "send-file 30 77",
        ):
            p.on_command(bad)
        assert not started
        p.on_command("send 30 77")
    finally:
        p.threading.Thread = before
    assert started == [("30", "77")]
    before, p.threading.Thread = p.threading.Thread, lambda **k: started.append(k["args"]) or _Idle()
    try:
        p.on_command("send-file 30 77 5")
    finally:
        p.threading.Thread = before
    assert started[1:] == [("30", "77", "5")]


class _Idle:
    def start(self):
        pass


if __name__ == "__main__":
    test_ogg()
    test_waveform()
    test_send()
    test_send_file()
    test_failures()
    test_only_send()
    test_closing()
    print("VoiceMessages ok")
