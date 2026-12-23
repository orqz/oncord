# SPDX-License-Identifier: GPL-3.0-or-later
"""FakeNitro: what is sent instead of emojis and stickers that need Nitro, and native.c with stand-ins for
Phoenix's functions. How the pickers look needs a signed-in live test."""

import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native
from native_c import FILES, LOCK, run

from parity_common import P, notes, send, set_setting, turn_on

import oncord_guilds

FOLDER = pathlib.Path(__file__).resolve().parent
NAME = "FakeNitro"
p = P[NAME]
HERE, OTHER = "900000000000001000", "900000000000002000"  # servers
CHAT, NO_LINKS, DM, UNSURE, THREAD, UNSEEN = (f"9000000000000030{n:02}" for n in range(6))  # channels
WAVE, SPIN, MINE, DANCE, FREE = (f"9000000000000040{n:02}" for n in range(5))  # emojis
PNG, APNG, LOTTIE, GIF, OURS = (f"9000000000000050{n:02}" for n in range(5))  # stickers
LINES = [
    f"emojis\t{CHAT}\t{HERE}\t1\t0\t0",
    f"emojis\t{NO_LINKS}\t{HERE}\t0\t0\t0",
    f"emojis\t{UNSURE}\t{HERE}\t?\t0\t0",
    f"emojis\t{DM}\t0\t1\t0\t0",
    f"emoji\t{WAVE}\t{OTHER}\t0",
    f"emoji\t{SPIN}\t{OTHER}\t1",
    f"emoji\t{DANCE}\t{HERE}\t1",  # moves, from this server
    f"emoji\t{MINE}\t{HERE}\t0",  # was picked in a DM
    f"stickers\t{CHAT}\t{HERE}\t1\t0",
    f"sticker\t{PNG}\t{OTHER}\t1",
    f"sticker\t{APNG}\t{OTHER}\t2",
    f"sticker\t{LOTTIE}\t{OTHER}\t3",
    f"sticker\t{GIF}\t{OTHER}\t4",
    f"sticker\t{OURS}\t{HERE}\t1",
]
E_WAVE, E_SPIN, E_MINE = f"<:wave:{WAVE}>", f"<a:spin_it:{SPIN}>", f"<:mine:{MINE}>"
E_DANCE, E_FREE = f"<a:dance:{DANCE}>", f"<:free:{FREE}>"


def write(lines=LINES, pid=None, end="\n"):
    p.FILE.parent.mkdir(parents=True, exist_ok=True)
    p.FILE.write_text("\n".join([str(pid or os.getpid()), *lines]) + end, encoding="utf-8")


def picture(emoji_id, name, size=48, ending="png"):
    return f"https://cdn.discordapp.com/emojis/{emoji_id}.{ending}?size={size}&name={name}"


def link(emoji_id, name, **how):
    return f"[{name}]({picture(emoji_id, name, **how)})"


L_WAVE, L_SPIN = link(WAVE, "wave"), link(SPIN, "spin_it", ending="gif")


def sticker(sticker_id, ending="png", size=160):
    return f"https://media.discordapp.net/stickers/{sticker_id}.{ending}?size={size}"


def post(content, channel=CHAT, **more):
    """What Discord gets for a message, and the notices shown."""
    del notes[:]
    f, out = send("POST", f"/api/v9/channels/{channel}/messages", {"content": content, "nonce": "1", **more})
    assert f.response is None  # it always goes out, once
    return out


def said(content, channel=CHAT, **more):
    return post(content, channel, **more)["content"]


def unchanged(content, channel=CHAT, notice=None, **more):
    assert post(content, channel, **more) == {"content": content, "nonce": "1", **more}, content
    assert notes == ([notice] if notice else []), (content, notes)


def start():
    oncord_guilds.reset()
    turn_on(NAME)
    write()


def test_table():
    t = check_native.native_plugins()["fake_nitro"]
    assert t["name"] == NAME and set(t["os"]) == {"linux", "windows", "mac"}
    for builds in t["os"].values():
        assert set(builds["2.0.101989"]["start"]) == {"FNIT_EMOJI", "FNIT_WHERE", "FNIT_STICKER"}


def test_emojis():
    start()
    # alone: the bare address, of which Discord shows only the picture
    assert said(E_WAVE) == picture(WAVE, "wave")
    assert said(E_SPIN) == picture(SPIN, "spin_it", ending="gif")
    assert said(f"hi {E_WAVE}!") == f"hi {L_WAVE}!"
    assert notes == []
    # several, side by side, twice the same, and with ones that may stay
    assert said(E_WAVE + E_SPIN) == L_WAVE + L_SPIN
    assert said(f"{E_WAVE} {E_WAVE}") == f"{L_WAVE} {L_WAVE}"
    assert (
        said(f"{E_MINE} a {E_WAVE}\n> {E_SPIN} ||{E_WAVE}|| 👋") == f"{E_MINE} a {L_WAVE}\n> {L_SPIN} ||{L_WAVE}|| 👋"
    )
    # moving ones need Nitro in their own server too
    assert said(f"x {E_DANCE}") == "x " + link(DANCE, "dance", ending="gif")
    unchanged(E_MINE)
    unchanged(f"{E_FREE} {E_MINE} text")  # FREE: never seen as locked
    unchanged("no emoji, :wave: <:x:1> <a:b> 👋")


def test_other_channels():
    start()
    assert said(f"x {E_MINE}", DM) == "x " + link(MINE, "mine")  # a DM is outside every server
    assert said(f"x {E_WAVE}", UNSURE) == f"x {L_WAVE}"
    unchanged(f"x {E_WAVE}", NO_LINKS, p.NO_LINKS)
    unchanged(E_MINE, NO_LINKS)
    unchanged(f"x {E_WAVE}", UNSEEN)  # which server that is isn't known
    oncord_guilds.on_dispatch("THREAD_CREATE", {"id": THREAD, "guild_id": HERE, "parent_id": NO_LINKS, "type": 11})
    unchanged(f"x {E_WAVE}", THREAD, p.NO_LINKS)
    oncord_guilds.on_dispatch("CHANNEL_CREATE", {"id": UNSEEN, "guild_id": HERE, "type": 0})
    assert said(f"x {E_WAVE} {E_MINE}", UNSEEN) == f"x {L_WAVE} {E_MINE}"


def test_code_and_links():
    start()
    for text in (
        f"`{E_WAVE}`",
        f"``a ` {E_WAVE}``",
        f"```\n{E_WAVE}\n```",
        f"```py\n{E_WAVE}\n{E_SPIN}```",
        f"\\{E_WAVE}",
    ):
        unchanged(text)
        assert said(f"{text} {E_WAVE}") == f"{text} {L_WAVE}"
    assert said(f"a ` b {E_WAVE}") == f"a ` b {L_WAVE}"  # one backtick is no code
    assert said(f"\\`{E_WAVE}\\`") == f"\\`{L_WAVE}\\`"
    unchanged(f"[see {E_WAVE}](https://example.com) {E_SPIN}", notice=p.IN_LINK)
    unchanged(f"[see {E_MINE}](https://example.com)")
    assert said(f"[see](https://example.com) {E_WAVE}") == f"[see](https://example.com) {L_WAVE}"
    # an address right before it doesn't swallow the link
    assert said(f"https://example.com/a{E_WAVE}") == f"https://example.com/a {L_WAVE}"


def test_too_long_and_no_previews():
    start()
    room = 2000 - len(L_WAVE)
    assert said("x" * room + E_WAVE) == "x" * room + L_WAVE
    unchanged("x" * (room + 1) + E_WAVE, notice=p.TOO_LONG)
    unchanged("👋" * (room // 2 + 1) + E_WAVE, notice=p.TOO_LONG)  # Discord's clients count these as two
    unchanged(f"x {E_WAVE}", notice=p.NO_LINKS, flags=4)
    assert said(f"x {E_WAVE}", flags=4096) == f"x {L_WAVE}"  # @silent


def test_edits_replies_and_posts():
    start()
    path = f"/api/v9/channels/{CHAT}/messages/900000000000009000"
    assert send("PATCH", path, {"content": f"x {E_WAVE}"})[1] == {"content": f"x {L_WAVE}"}
    assert send("PATCH", path, {"content": f"x {L_WAVE}"})[1] == {"content": f"x {L_WAVE}"}  # editing it again
    assert send("PATCH", path, {"flags": 4})[1] == {"flags": 4}
    reply = {"message_reference": {"channel_id": CHAT, "message_id": "5"}, "allowed_mentions": {"replied_user": False}}
    assert post(f"x {E_WAVE}", **reply) == {"content": f"x {L_WAVE}", "nonce": "1", **reply}
    forum = {"name": f"title {E_WAVE}", "message": {"content": f"x {E_WAVE}", "sticker_ids": [PNG]}}
    out = send("POST", f"/api/v9/channels/{CHAT}/threads", forum)[1]
    assert out == {"name": forum["name"], "message": {"content": f"x {L_WAVE}\n[sticker]({sticker(PNG)})"}}
    # nothing else that has text in it
    status = {"custom_status": {"text": E_WAVE}, "content": E_WAVE}
    assert send("PATCH", "/api/v9/users/@me/settings", status)[1] == status


def test_with_nitro():
    start()
    write([f"emojis\t{CHAT}\t{HERE}\t1\t1\t1", f"stickers\t{CHAT}\t{HERE}\t1\t1"])  # locked for nobody
    unchanged(f"{E_WAVE} {E_SPIN}", sticker_ids=[PNG])
    write([*LINES, f"emojis\t{CHAT}\t{HERE}\t1\t1\t1", f"stickers\t{CHAT}\t{HERE}\t1\t1"])  # bought just now
    unchanged(f"{E_WAVE} {E_SPIN}", sticker_ids=[PNG])
    oncord_guilds.on_dispatch("CHANNEL_CREATE", {"id": UNSEEN, "guild_id": HERE, "type": 0})
    unchanged(f"{E_WAVE} {E_SPIN}", UNSEEN, sticker_ids=[PNG])


def test_stickers():
    start()
    assert post("", sticker_ids=[PNG]) == {"content": sticker(PNG), "nonce": "1"}
    assert said("", sticker_ids=[APNG]) == sticker(APNG)
    assert said("", sticker_ids=[GIF]) == sticker(GIF, "gif")
    assert said(f"hi {E_WAVE}", sticker_ids=[PNG]) == f"hi {L_WAVE}\n[sticker]({sticker(PNG)})"
    out = post("", sticker_ids=[OURS, PNG, GIF])
    assert out["sticker_ids"] == [OURS]
    assert out["content"] == f"[sticker]({sticker(PNG)})\n[sticker]({sticker(GIF, 'gif')})"
    unchanged("hi", sticker_ids=[OURS])
    unchanged("hi", sticker_ids=["749054660769218631"])  # one of Discord's own, never locked
    # all or nothing
    unchanged(f"hi {E_WAVE}", notice=p.NO_PICTURE, sticker_ids=[PNG, LOTTIE])
    unchanged("", NO_LINKS, p.NO_LINKS, sticker_ids=[PNG])
    unchanged("", UNSEEN, sticker_ids=[PNG])


def test_sizes():
    start()
    set_setting(NAME, "emojiSize", "96")
    set_setting(NAME, "stickerSize", "320")
    assert said(f"x {E_WAVE}") == "x " + link(WAVE, "wave", size=96)
    assert said("", sticker_ids=[PNG]) == sticker(PNG, size=320)


def test_with_other_plugins():
    start()
    turn_on(NAME, "StickerPaste", "TextReplace")
    set_setting("TextReplace", "replacements", f"brb => {E_WAVE} back soon")
    assert said("brb") == f"{L_WAVE} back soon"
    f, _ = send("POST", f"/api/v9/channels/{CHAT}/messages", {"content": "", "nonce": "1", "sticker_ids": [PNG]})
    assert f.response is not None  # held, not sent
    assert post("now") == {"content": f"now\n[sticker]({sticker(PNG)})", "nonce": "1"}


def test_only_what_is_known():
    start()
    write(pid=2**22 + 12345)  # above any pid Linux gives out: a Phoenix that isn't running any more
    unchanged(f"x {E_WAVE}")
    write([*LINES[:4], "emoji\tx\ty\tz", "emoji", "", "what\t1", LINES[4][:-3]], end="")  # broken or half written
    unchanged(f"x {E_WAVE}")
    p.FILE.unlink()
    unchanged(f"x {E_WAVE}")
    write()
    for body in ({"content": 5}, {"content": None}, {"content": E_WAVE, "sticker_ids": "x"}, [E_WAVE], {"message": 1}):
        for path in (f"/api/v9/channels/{CHAT}/messages", f"/api/v9/channels/{CHAT}/threads"):
            assert send("POST", path, body)[1] == body
    turn_on()
    unchanged(f"x {E_WAVE}")


HARNESS = r"""
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#define LOG(...) ((void)0)
#define NATIVE_LINUX 1
#ifdef _WIN32
#define NATIVE_WINDOWS 0
#endif
%(files)s
struct native_fn { uintptr_t addr; size_t len; uint64_t fnv; };
struct native_start { const uint8_t *p; size_t n; };
struct native_build { const char *version; struct native_fn fn[24]; struct native_start start[24]; };
#define START(...) {(const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__})}
static char folder[300];
static void path_of(char *out, size_t n, const char *file) { snprintf(out, n, "%%s/%%s", folder, file); }
static int on = 1;
static int native_on(const char *name) { return on && !strcmp(name, "FakeNitro"); }
static void *fakes[8];
#define NATIVE_AT(b, i) ((void)(b), fakes[i])
#define native_hook(b, i, f) ((void)(f), fakes[i])
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#define NATIVE_PLUGIN(var, name, builds, nfn, ndata, install) typedef int var##_done
%(code)s

static int answer;                    // what Phoenix says
static uint64_t may = 1ull << 14;
static uint8_t f_emoji(const uint8_t *w, uint64_t s, const void *r, uint64_t n, const uint8_t *e) {
    (void)w; (void)s; (void)e; if (r != (void *)7 || n != 3) printf("BAD ARGS\n"); return (uint8_t)answer;
}
static uint8_t f_sticker(const uint8_t *w, const uint8_t *s) { (void)w; (void)s; return (uint8_t)answer; }
static uint64_t f_allowed(void *store, uint64_t channel) { (void)channel; if (store != (void *)5) printf("BAD STORE\n"); return may; }
static uint64_t in_server;
static uint8_t nitro;
static void *f_where(void *out, void *store, uint64_t channel, uint32_t use) {
    uint8_t *o = out; (void)store; (void)channel; memset(o, 0, 0x20);
    *(uint64_t *)o = in_server != 0; *(uint64_t *)(o + 8) = in_server; o[0x1a] = o[0x1b] = nitro; o[0x1c] = (uint8_t)use;
    return out;
}
static int emoji(int says, int use, uint64_t id, uint64_t server, int animated) {
    uint8_t w[0x20] = {0}, e[0x50] = {1};
    answer = says; w[0x1c] = (uint8_t)use; *(uint64_t *)(e + 8) = id; e[0x48] = (uint8_t)animated;
    return fnit_emoji(w, server, (void *)7, 3, e);
}
static int stick(int says, uint64_t in, uint64_t id, int format) {
    uint8_t w[0x38] = {0}, s[0x120] = {0};
    answer = says; *(uint64_t *)(w + 0x10) = in; *(uint64_t *)(w + 0x18) = %(here)sull; *(uint64_t *)(w + 0x20) = 5;
    *(uint64_t *)(w + 0x28) = %(chat)sull; s[0x10] = 1; *(uint64_t *)(s + 0x18) = %(other)sull;
    *(uint64_t *)(s + 0x110) = id; s[0x11a] = (uint8_t)format;
    return fnit_sticker(w, s);
}
static void where(uint64_t channel, uint64_t server, int use) { uint8_t w[0x20]; in_server = server; if (fnit_where(w, (void *)5, channel, (uint32_t)use) != w) printf("BAD OUT\n"); }
int main(int argc, char **argv) {
    (void)argc; snprintf(folder, sizeof folder, "%%s", argv[1]);
    fakes[FNIT_EMOJI] = f_emoji; fakes[FNIT_WHERE] = f_where; fakes[FNIT_STICKER] = f_sticker; fakes[FNIT_ALLOWED] = f_allowed;
    fnit_install(FNIT_BUILDS);
    on = 0;
    printf("off %%d %%d\n", emoji(2, 3, 1, 2, 0), stick(1, 1, 1, 1)); where(1, 2, 3);
    on = 1;
    printf("file %%d\n", fnit_file != NULL);
    where(%(chat)sull, %(here)sull, 3); where(%(chat)sull, %(here)sull, 3); where(9, 9, 0);
    may = 1; where(%(nolinks)sull, %(here)sull, 3);
    may = 0; where(%(unsure)sull, %(here)sull, 3); where(%(dm)sull, 0, 3);
    may = 1ull << 14;
    printf("answers");
    for (int i = 0; i < 6; i++) printf(" %%d", emoji(i, 3, i == 2 ? %(wave)sull : 77, %(other)sull, 0));
    printf(" %%d\nuses", emoji(255, 3, 77, 1, 0));
    for (int i = 0; i < 16; i++) printf(" %%d", emoji(2, i, %(spin)sull, %(other)sull, 1));
    printf("\nstickers %%d %%d %%d %%d no channel %%d formats", stick(0, 1, 88, 1), stick(1, 1, %(png)sull, 1), stick(2, 1, 88, 1), stick(3, 1, 88, 1), stick(2, 2, 88, 1));
    for (int i = 0; i < 6; i++) printf(" %%d", stick(1, 1, i == 4 ? %(gif)sull : 88 + i, i));
    long long size = 0; struct stat st; char path[400]; path_of(path, sizeof path, FNIT_FILE);
    if (!stat(path, &st)) size = st.st_size;
    emoji(2, 3, %(wave)sull, %(other)sull, 0); stick(1, 1, %(png)sull, 1); where(%(chat)sull, %(here)sull, 3);
    printf("\ntwice %%d\n", !stat(path, &st) && st.st_size == size);
    if (argc > 2) { nitro = 1; where(%(chat)sull, %(here)sull, 3); }
    int locked = 0;
    for (uint64_t i = 1; i <= FNIT_IDS; i++) locked += emoji(2, 3, i << 22, 5, 0) == 2;
    printf("full %%d %%d\n", locked > 0, emoji(2, 3, %(wave)sull, %(other)sull, 0));
    return 0;
}
"""


def test_native():
    code = (FOLDER / "native.c").read_text(encoding="utf-8").replace('#include "native.addr.h"', "")
    header = (FOLDER / "native.addr.h").read_text(encoding="utf-8")
    ids = {"here": HERE, "other": OTHER, "chat": CHAT, "nolinks": NO_LINKS, "unsure": UNSURE, "dm": DM}
    ids |= {"wave": WAVE, "spin": SPIN, "png": PNG, "gif": GIF}
    program = HARNESS % {**ids, "files": LOCK + FILES, "code": header + code}
    with tempfile.TemporaryDirectory() as folder:
        out = run(program, folder)
        if out is None:
            print("fake nitro: no C compiler, native part skipped")
            return
        assert out.splitlines() == [
            "off 2 1",
            "file 0",
            "answers 0 1 255 3 4 5 255",
            "uses 2 2 2 255 " + " ".join(["2"] * 12),
            "stickers 0 0 2 3 no channel 2 formats 1 0 0 1 0 1",
            "twice 1",
            "full 1 255",
        ], out
        text = (pathlib.Path(folder) / "native-fake-nitro.txt").read_text(encoding="utf-8")
        # this program has ended, so its pid is replaced by one that runs
        start()
        p.FILE.write_text(str(os.getpid()) + "\n" + text.split("\n", 1)[1], encoding="utf-8")
        assert said(f"{E_WAVE} {E_SPIN}", sticker_ids=[PNG]) == f"{L_WAVE} {L_SPIN}\n[sticker]({sticker(PNG)})"
        assert said(f"x {E_WAVE}", DM) == f"x {L_WAVE}"
        assert said(f"x {E_WAVE}", UNSURE) == f"x {L_WAVE}"
        unchanged(f"x {E_WAVE}", NO_LINKS, p.NO_LINKS)
        run(program, folder, "nitro")
        text = (pathlib.Path(folder) / "native-fake-nitro.txt").read_text(encoding="utf-8")
        p.FILE.write_text(str(os.getpid()) + "\n" + text.split("\n", 1)[1], encoding="utf-8")
        unchanged(f"{E_WAVE} {E_SPIN}")
    if sys.platform == "linux":
        slow_file(program.replace(header + code, "#define fputs slow_fputs\n" + header + code + "\n#undef fputs\n"))


# Phoenix asks about the same emojis on several threads while the disk is slow: each is written once, all may
# be used, and the threads that wait don't keep a processor busy.
THREADS = r"""
#include <pthread.h>
static int locked;
static void *asks(void *cpu_ms) {
    for (uint64_t i = 1; i <= 40; i++)
        if (emoji(2, 3, i, 5, 0) != 255) __atomic_fetch_add(&locked, 1, __ATOMIC_RELAXED);
    struct timespec t;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
    *(long *)cpu_ms = t.tv_sec * 1000 + t.tv_nsec / 1000000;
    return NULL;
}
int main(int argc, char **argv) {
    (void)argc; snprintf(folder, sizeof folder, "%s", argv[1]);
    fakes[FNIT_EMOJI] = f_emoji; fakes[FNIT_WHERE] = f_where; fakes[FNIT_STICKER] = f_sticker; fakes[FNIT_ALLOWED] = f_allowed;
    fnit_install(FNIT_BUILDS);
    answer = 2;
    pthread_t t[4];
    long ms[4], sum = 0;
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, asks, &ms[i]);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL), sum += ms[i];
    printf("%d %ld\n", locked, sum);
    return 0;
}
"""


def slow_file(program):
    slow = "static int slow_fputs(const char *s, FILE *f) { usleep(5000); return fputs(s, f); }\n#define fputs slow_fputs\n"
    program = program.replace("#define fputs slow_fputs\n", slow).replace("int main(", "int unused_main(") + THREADS
    with tempfile.TemporaryDirectory() as folder:
        locked, cpu = map(int, run(program, folder).split())
        lines = (pathlib.Path(folder) / "native-fake-nitro.txt").read_text(encoding="utf-8").splitlines()[1:]
    assert not locked and sorted(lines) == sorted(f"emoji\t{i}\t5\t0" for i in range(1, 41)), (locked, lines)
    assert cpu < 100, f"{cpu} ms of processor time spent waiting for about 200 ms of writing"


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
print("fake nitro ok")
