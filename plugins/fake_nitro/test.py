# SPDX-License-Identifier: GPL-3.0-or-later
"""FakeNitro: what is sent instead of emojis and stickers that need Nitro, what links to them show, and the native
code with stand-ins for Phoenix's functions."""

import os
import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native
from helpers import remove  # noqa: E402
from native_c import FILES, LOCK, NATIVE, function, run, struct

from parity_common import P, dispatch, notes, send, set_setting, turn_on

import oncord_guilds
import oncord_native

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
    f"emoji\t{DANCE}\t{HERE}\t1",
    f"emoji\t{MINE}\t{HERE}\t0",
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
    del notes[:]
    f, out = send("POST", f"/api/v9/channels/{channel}/messages", {"content": content, "nonce": "1", **more})
    assert f.response is None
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
    mentions = check_native.native_plugins()["mention_avatars"]["os"]
    for system, builds in t["os"].items():
        for version, b in builds.items():
            assert set(b["start"]) == {"FNIT_EMOJI", "FNIT_WHERE", "FNIT_STICKER", "FNIT_PREP"}
            other = mentions[system][version]
            assert b["fn"]["FNIT_PREP"] == other["fn"]["MA_PREP"], (system, version)
            assert b["start"]["FNIT_PREP"] == other["start"]["MA_PREP"], (system, version)
            for site in ("D_SITE1", "D_SITE2") if system == "windows" else ():
                assert b["data"][f"FNIT_{site}"] == other["data"][f"MA_{site}"], version


def test_emojis():
    start()
    assert said(E_WAVE) == picture(WAVE, "wave")
    assert said(E_SPIN) == picture(SPIN, "spin_it", ending="gif")
    assert said(f"hi {E_WAVE}!") == f"hi {L_WAVE}!"
    assert notes == []
    assert said(E_WAVE + E_SPIN) == L_WAVE + L_SPIN
    assert said(f"{E_WAVE} {E_WAVE}") == f"{L_WAVE} {L_WAVE}"
    assert (
        said(f"{E_MINE} a {E_WAVE}\n> {E_SPIN} ||{E_WAVE}|| 👋") == f"{E_MINE} a {L_WAVE}\n> {L_SPIN} ||{L_WAVE}|| 👋"
    )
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
    assert said(f"https://example.com/a{E_WAVE}") == f"https://example.com/a {L_WAVE}"


def test_too_long_and_no_previews():
    start()
    room = 2000 - len(L_WAVE)
    assert said("x" * room + E_WAVE) == "x" * room + L_WAVE
    unchanged("x" * (room + 1) + E_WAVE, notice=p.TOO_LONG)
    unchanged("👋" * (room // 2 + 1) + E_WAVE, notice=p.TOO_LONG)  # Discord's clients count these as two
    unchanged(f"x {E_WAVE}", notice=p.NO_LINKS, flags=4)
    assert said(f"x {E_WAVE}", flags=4096) == f"x {L_WAVE}"


def test_edits_replies_and_posts():
    start()
    path = f"/api/v9/channels/{CHAT}/messages/900000000000009000"
    assert send("PATCH", path, {"content": f"x {E_WAVE}"})[1] == {"content": f"x {L_WAVE}"}
    assert send("PATCH", path, {"content": f"x {L_WAVE}"})[1] == {"content": f"x {L_WAVE}"}
    assert send("PATCH", path, {"flags": 4})[1] == {"flags": 4}
    reply = {"message_reference": {"channel_id": CHAT, "message_id": "5"}, "allowed_mentions": {"replied_user": False}}
    assert post(f"x {E_WAVE}", **reply) == {"content": f"x {L_WAVE}", "nonce": "1", **reply}
    forum = {"name": f"title {E_WAVE}", "message": {"content": f"x {E_WAVE}", "sticker_ids": [PNG]}}
    out = send("POST", f"/api/v9/channels/{CHAT}/threads", forum)[1]
    assert out == {"name": forum["name"], "message": {"content": f"x {L_WAVE}\n[sticker]({sticker(PNG)})"}}
    status = {"custom_status": {"text": E_WAVE}, "content": E_WAVE}
    assert send("PATCH", "/api/v9/users/@me/settings", status)[1] == status


def test_with_nitro():
    start()
    write([f"emojis\t{CHAT}\t{HERE}\t1\t1\t1", f"stickers\t{CHAT}\t{HERE}\t1\t1"])
    unchanged(f"{E_WAVE} {E_SPIN}", sticker_ids=[PNG])
    write([*LINES, f"emojis\t{CHAT}\t{HERE}\t1\t1\t1", f"stickers\t{CHAT}\t{HERE}\t1\t1"])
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
    unchanged("hi", sticker_ids=["749054660769218631"])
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
    turn_on(NAME, "TextReplace")
    set_setting("TextReplace", "replacements", f"brb => {E_WAVE} back soon")
    assert said("brb") == f"{L_WAVE} back soon"
    assert said("brb", sticker_ids=[PNG]) == f"{L_WAVE} back soon\n[sticker]({sticker(PNG)})"


def test_only_what_is_known():
    start()
    write(pid=2**22 + 12345)  # above any pid Linux gives out: a Phoenix that isn't running any more
    unchanged(f"x {E_WAVE}")
    write([*LINES[:4], "emoji\tx\ty\tz", "emoji", "", "what\t1", LINES[4][:-3]], end="")
    unchanged(f"x {E_WAVE}")
    remove(p.FILE)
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
    code = code.replace('#include "native.links.h"', "#define fnl_install(b) ((void)(b))")
    header = (FOLDER / "native.addr.h").read_text(encoding="utf-8")
    ids = {"here": HERE, "other": OTHER, "chat": CHAT, "nolinks": NO_LINKS, "unsure": UNSURE, "dm": DM}
    ids |= {"wave": WAVE, "spin": SPIN, "png": PNG, "gif": GIF}
    program = HARNESS % {**ids, "files": LOCK + FILES, "code": header + code}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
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
        # so its pid is replaced by one that runs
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


# Phoenix asks about the same emojis on several threads while the disk is slow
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
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        locked, cpu = map(int, run(program, folder).split())
        lines = (pathlib.Path(folder) / "native-fake-nitro.txt").read_text(encoding="utf-8").splitlines()[1:]
    assert not locked and sorted(lines) == sorted(f"emoji\t{i}\t5\t0" for i in range(1, 41)), (locked, lines)
    assert cpu < 100, f"{cpu} ms of processor time spent waiting for about 200 ms of writing"


ACTIVE, STICKERS = oncord_native.DIR / "native-fake-nitro-active", oncord_native.DIR / "native-fake-nitro-stickers.txt"
OTHER_PICTURE = "https://example.com/a.png"


def seen(event, content, *embeds, message_id="900000000000009100", **more):
    data = {"id": message_id, "channel_id": CHAT, "content": content, "author": {"id": "1"}, "timestamp": "x"}
    data["embeds"] = [{"type": "image", "url": url} for url in embeds]
    out = dispatch(event, {**data, **more})
    assert out["content"] == content
    return out


def left(event, content, *embeds, **more):
    return [e["url"] for e in seen(event, content, *embeds, **more)["embeds"]]


def linked():
    lines = STICKERS.read_text(encoding="utf-8").splitlines() if STICKERS.exists() else []
    return {line.split("\t")[0] for line in lines}


def test_previews():
    start()
    new, edited, wave, spin = (
        "MESSAGE_CREATE",
        "MESSAGE_UPDATE",
        picture(WAVE, "wave"),
        picture(SPIN, "x", ending="gif"),
    )
    assert left(new, wave, wave) == [wave]
    ACTIVE.write_text(f"{os.getpid()}\n", encoding="utf-8")
    for event in (new, edited):
        assert left(event, wave, wave) == []
        assert left(
            event, f"hi {L_WAVE} {link(SPIN, 'x', ending='gif')} {OTHER_PICTURE}", wave, OTHER_PICTURE, spin
        ) == [OTHER_PICTURE]
        assert left(event, f"({wave}), **{wave}** ||{wave}||", wave) == []
        assert left(event, f"[wave](<{wave}>)", wave) == []
        for text in (
            f"`{wave}`",
            f"```\n{wave}\n```",
            f"\\{L_WAVE}",
            f"[look at this]({wave})",
            f"[{wave}]({wave})",
            spin,
        ):
            assert left(event, text, wave) == [wave], text
        for url in (
            wave.replace("https", "http"),
            wave.replace("cdn.discordapp.com", "cdn.discordapp.com.example.com"),
            wave.replace("cdn.discordapp.com", "example.com"),
            wave.replace(".png", ".svg"),
            wave.replace("/emojis/", "/attachments/"),
            wave.replace("/emojis/", "/emojis/../"),
            wave.replace(WAVE, "12"),
            wave.replace(WAVE, "9" * 25),
            wave.replace(WAVE, "wave"),
        ):
            assert left(event, url, url) == [url], url
    kept = seen(new, wave, embeds=[{"type": "rich", "url": wave}, "x", None])["embeds"]
    assert len(kept) == 3
    set_setting(NAME, "showLinks", False)
    assert left(new, wave, wave) == [wave]
    set_setting(NAME, "showLinks", True)


def test_shown_stickers():
    start()
    ACTIVE.write_text(f"{os.getpid()}\n", encoding="utf-8")
    png, gif = sticker(PNG), sticker(GIF, "gif")
    out = seen(
        "MESSAGE_CREATE", f"hi\n[sticker]({png})\n{gif}&name=Big+%F0%9F%91%8B+Dog {png}", png, gif, message_id="7"
    )
    assert out["sticker_items"] == [
        {"id": PNG, "name": "sticker", "format_type": 1},
        {"id": GIF, "name": "Big Dog", "format_type": 4},
    ]
    assert out["embeds"] == [] and {PNG, GIF} <= linked()
    # Phoenix takes no stickers from an edit: it keeps those the message had
    assert left("MESSAGE_UPDATE", f"{png} {sticker(APNG)}", png, sticker(APNG), message_id="7") == [sticker(APNG)]
    assert APNG in linked() and OURS not in linked()
    out = seen("MESSAGE_UPDATE", sticker(OURS), message_id="8")
    assert "sticker_items" not in out and OURS not in linked()
    own = {"id": PNG, "name": "real", "format_type": 1}
    assert seen("MESSAGE_CREATE", png, sticker_items=[own])["sticker_items"] == [own]
    inner = {"content": f"{L_WAVE} {png}", "embeds": [{"type": "image", "url": picture(WAVE, "wave")}]}
    out = seen("MESSAGE_CREATE", "", message_snapshots=[{"message": inner}, None])
    inner = out["message_snapshots"][0]["message"]
    assert inner["embeds"] == [] and [s["id"] for s in inner["sticker_items"]] == [PNG]


# where the code for each kind is in the walk of Phoenix 2.0.102204 on Linux
PLACES = (
    "5214, 4651, 553, 553, 530, 530, 1637, 5254, 6265, 3234, 5704, 2342, 6132, 530, 530, 530, 3283, 4253, "
    "701, 6086, 3423, 3733, 5296, 6172, 2605, 1908, 7091, 7393, 6544, 6829, 4681, 4192, 5145, 1418, 803, "
    "7463, 746, 701, 14509 "
)
LINKS = r"""
#include <stdarg.h>
#include <unistd.h>
#define LOG(...) ((void)0)
%(files)s
enum { FNIT_PREP, FNIT_WALK, FNIT_D_SITE1 = 0 };
struct native_build { struct { uintptr_t addr; } fn[2]; };
static uintptr_t base;
static int mem_read(void *out, const void *p, size_t n) { memcpy(out, p, n); return 1; }
static char folder[300];
static void path_of(char *out, size_t n, const char *file) { snprintf(out, n, "%%s/%%s", folder, file); }
static int on = 1, setting = 1, hooks = 1;
static int native_on(const char *name) { return on && !strcmp(name, "FakeNitro"); }
static int native_setting_on(const char *n, const char *k, int def) { return !strcmp(n, "FakeNitro") && !strcmp(k, "showLinks") && def ? setting : 0; }
struct cr_table { int x; };
static struct cr_table *cr_table(const char *file) { static struct cr_table t; return strcmp(file, "native-fake-nitro-stickers.txt") ? NULL : &t; }
static const char *cr_get(struct cr_table *t, uint64_t id) { return t && id == %(png)sull ? "1" : NULL; }
%(extra)s
static mt_nodes_fn mt_nodes_cb;
static int mt_hook(const struct native_build *b, int i, int s) { (void)b; (void)i; (void)s; return hooks ? 0 : -1; }
static FILE *notes;
#undef stderr
#define stderr notes
%(code)s

static struct fnl_node str(int kind, const char *s) {
    struct fnl_node n = {.kind = (uint8_t)kind}; n.w[0] = n.w[2] = strlen(s); n.w[1] = (uintptr_t)s; return n;
}
static struct fnl_node of(int kind, struct fnl_node *in, size_t k) {
    struct fnl_node n = {.kind = (uint8_t)kind}; n.w[0] = n.w[2] = k; n.w[1] = (uintptr_t)in; return n;
}
static struct fnl_node to(const char *url, struct fnl_node *in, size_t k) {
    struct fnl_node n = {.kind = FNL_LINK}; n.w[0] = ~0ull; n.w[3] = n.w[5] = strlen(url); n.w[4] = (uintptr_t)url;
    n.w[6] = n.w[8] = k; n.w[7] = (uintptr_t)in; return n;
}
static void show(const struct fnl_node *n, uint64_t k) {
    for (uint64_t i = 0; i < k; i++) {
        size_t len; const char *s = fnl_string(n[i].w, &len);
        if (n[i].kind == FNL_TEXT) printf("%%.*s", (int)len, s);
        else if (n[i].kind == FNL_URL) printf("URL");
        else if (n[i].kind == FNL_LINK) printf("LINK");
        else if (n[i].kind == FNL_LINE_END) printf("/");
        else if (n[i].kind == 11) printf("CODE");
        else if (n[i].kind == FNL_EMOJI) {
            const char *name = (const char *)(uintptr_t)n[i].w[2];
            printf("<%%s%%.*s:%%d>", n[i].moves ? "a:" : ":", (int)n[i].w[3], name, (int)(n[i].w[0] %% 100));
        } else if (n[i].kind == FNL_LIST) {
            const uint64_t (*v)[3] = (const void *)s;
            for (size_t j = 0; j < len; j++) printf("*"), show((const void *)(uintptr_t)v[j][1], v[j][2]);
        } else printf("%%d{", n[i].kind), show((const void *)s, len), printf("}");
    }
}
static void draw(struct fnl_node *n, uint64_t k) {
    struct mt_extra *extra = NULL; uint64_t was = k; struct fnl_node before[16];
    memcpy(before, n, k * sizeof *n);
    const void *now = mt_nodes_cb(n, &k, &extra);
    show(now, k);
    if (now == n) printf(" same");
    if (memcmp(before, n, was * sizeof *n)) printf(" CHANGED THE MESSAGE");
    printf("\n");
    while (extra) { struct mt_extra *next = extra->next; free(extra); extra = next; }
}
#define DRAW(...) do { struct fnl_node n_[] = {__VA_ARGS__}; draw(n_, sizeof n_ / sizeof *n_); } while (0)
#define T(s) str(FNL_TEXT, s)
#define U(s) str(FNL_URL, s)
#define E "https://cdn.discordapp.com/emojis/%(wave)s"
#define M "https://media.discordapp.net/emojis/%(spin)s"
#define S "https://media.discordapp.net/stickers/"
#define END {.kind = FNL_LINE_END}
// Phoenix's walk with only what fnl_proven() reads: the code that leads to the table, and the table behind it
static struct { uint8_t code[0x400]; int32_t table[FNL_KINDS]; } walk;
static void make_walk(void) {
    static const int32_t places[FNL_KINDS] = {%(places)s};
    int32_t far = (int32_t)(sizeof walk.code - FNL_TABLE_AT - 7);
    memcpy(walk.code + FNL_TABLE_AT, "\x48\x8d\x0d", 3);
    memcpy(walk.code + FNL_TABLE_AT + 3, &far, 4);
    for (int i = 0; i < FNL_KINDS; i++) walk.table[i] = places[i] - (int32_t)sizeof walk.code;
}
// No message is drawn with changes after an odd one, and none of its own nodes is read further than safe
static void odd(const char *what, struct fnl_node *n, uint64_t k) {
    struct mt_extra *extra = NULL; uint64_t was = k; struct fnl_node good[] = {U(E ".png")};
    fnl_off = 0; fnl_say_active(1);
    if (mt_nodes_cb(n, &k, &extra) != n || k != was) printf("CHANGED %%s\n", what);
    if (!fnl_off) printf("STILL ON %%s\n", what);
    k = 1;
    if (mt_nodes_cb(good, &k, &extra) != good) printf("ON AGAIN %%s\n", what);
    char path[400], line[20] = ""; path_of(path, sizeof path, "native-fake-nitro-active");
    FILE *f = fopen(path, "r"); if (!f || !fgets(line, sizeof line, f) || atoi(line)) printf("PROXY NOT TOLD %%s\n", what);
    if (f) fclose(f);
    fnl_off = 0;
}
// n: the odd one. It comes after a link that would be shown, on its own and inside others
static void broken(const char *what, struct fnl_node n) {
    struct fnl_node a[] = {U(E ".png"), n}, in[] = {U(E ".png"), of(4, a, 2)}, link[] = {to(E ".png", a + 1, 1)};
    uint64_t points[1][3] = {{2, (uintptr_t)a, 2}};
    struct fnl_node list[] = {U(E ".png"), {.kind = FNL_LIST, .w = {1, (uintptr_t)points, 1}}};
    odd(what, a, 2); odd(what, in, 2); odd(what, link, 1); odd(what, list, 2);
}
#define ODD(what, node, word, value) do { struct fnl_node o_ = node; o_.w[word] = (value); broken(what, o_); } while (0)
static void all_odd(void) {
    struct fnl_node x[] = {T("x")};
    broken("kind 39", (struct fnl_node){.kind = 39});
    broken("kind 255", (struct fnl_node){.kind = 255});
    for (int k = 0; k < 7; k++) {
        struct fnl_node n = k == 0 ? T("abc") : k == 1 ? U("abc") : of(k == 2 ? 1 : k == 3 ? 10 : k == 4 ? 13 : k == 5 ? 15 : FNL_LIST, x, 1);
        ODD("no address", n, 1, 0);
        ODD("small address", n, 1, 8);
        ODD("address out of reach", n, 1, 0x2f2f3a7370747468);
        ODD("more than fits", n, 2, n.w[0] + 1);
        ODD("huge", n, 2, ~0ull);
        if (k > 1) ODD("crooked address", n, 1, n.w[1] + 4);
    }
    ODD("link's address", to("abc", x, 1), 4, 5);
    ODD("link's text", to(E ".png", x, 1), 7, 0x2f2f3a7370747468);
    ODD("link's text length", to(E ".png", x, 1), 8, 5);
    odd("too many", x, 1ull << 40);
    uint64_t point[1][3] = {{1, 0x2f2f3a7370747468, 1}};
    struct fnl_node list[] = {U(E ".png"), {.kind = FNL_LIST, .w = {1, (uintptr_t)point, 1}}};
    odd("a point of a list", list, 2);
}
int main(int argc, char **argv) {
    (void)argc; snprintf(folder, sizeof folder, "%%s", argv[1]);
    char path[400]; path_of(path, sizeof path, "log"); notes = fopen(path, "w");
    base = (uintptr_t)&walk;
    struct native_build b = {{{1}, {0}}};
    // not proven: off, before anything is hooked
    make_walk(); fnl_install(&b);
    if (mt_nodes_cb) printf("NO WALK\n");
    base -= 16; b.fn[FNIT_WALK].addr = 16;
    for (int i = 0; i < FNL_KINDS; i++) { make_walk(); walk.table[i] += 4; fnl_install(&b); if (mt_nodes_cb) printf("OTHER TABLE %%d\n", i); }
    make_walk(); walk.table[11] ^= walk.table[4]; walk.table[4] ^= walk.table[11]; walk.table[11] ^= walk.table[4]; fnl_install(&b);
    if (mt_nodes_cb) printf("SWAPPED KINDS\n");
    make_walk(); walk.code[FNL_TABLE_AT] = 0; fnl_install(&b);
    if (mt_nodes_cb) printf("OTHER CODE\n");
    make_walk();
    hooks = 0; fnl_install(&b); hooks = 1;
    if (mt_nodes_cb) printf("NOT HOOKED\n");
    fnl_install(&b);
    if (!mt_nodes_cb) { printf("NOT PROVEN\n"); return 0; }
    struct fnl_node name[] = {T("wa"), T("ve!")}, bold[] = {of(4, name, 2)}, words[] = {T("look here")}, one[] = {T("x")};
    DRAW(T("hi "), U(E ".png?size=48&name=dog"), T("!"), U(M ".gif"));
    DRAW(to(E ".webp?animated=true&size=48", bold, 1), T(" "), to(E ".png?name=a-b_c", name, 2), to(M ".png", one, 1));
    DRAW(to(E ".png", words, 1), T("\\"), U(E ".png"), T("\\[a]("), U(E ".png"), T(")"));
    struct fnl_node in[] = {T("q "), U(E ".png")}, code = str(11, E ".png"), mix[] = {code, of(4, in, 2)};
    uint64_t points[2][3] = {{1, (uintptr_t)one, 1}, {2, (uintptr_t)in, 2}};
    struct fnl_node list = {.kind = FNL_LIST, .w = {2, (uintptr_t)points, 2}};
    DRAW(of(13, mix, 2), list, code);
    DRAW(of(13, one, 1), code, T("plain"));
    DRAW(T("a"), END, U(S "%(png)s.png?size=160"));
    DRAW(U(S "%(png)s.png"), END, T("a"), U(S "%(gif)s.gif"));
    DRAW(U(S "%(png)s.png"));
    static const char *const no[] = {"http://cdn.discordapp.com/emojis/%(wave)s.png", "https://cdn.discordapp.com.example.com/emojis/%(wave)s.png",
        "https://example.com/emojis/%(wave)s.png", E ".svg", E, E ".", E ".png#a", E ".png/", E "x.png", "https://cdn.discordapp.com/emojis/12.png",
        "https://cdn.discordapp.com/emojis/99999999999999999999.png", "https://cdn.discordapp.com/emojis/", "https://", "",
        "https://cdn.discordapp.com/attachments/%(wave)s.png"};
    for (size_t i = 0; i < sizeof no / sizeof *no; i++) {
        struct fnl_picture p;
        if (fnl_read(no[i], strlen(no[i]), &p)) printf("TOOK %%s\n", no[i]);
    }
    struct fnl_node deep[40] = {U(E ".png")};
    for (int i = 1; i < 40; i++) deep[i] = of(4, &deep[i - 1], 1);
    struct mt_extra *extra = NULL; uint64_t k = 1;
    if (fnl_text(&deep[39], &k, &extra) != &deep[39] || extra) printf("TOO DEEP\n");
    DRAW(U(E ".png"), {.kind = 38}, {.kind = 24, .w = {1, 2}}, of(4, NULL, 0));
    setting = 0; DRAW(U(E ".png"));
    setting = 1; on = 0; DRAW(U(E ".png"));
    on = 1; all_odd();
    fnl_say_active((int)getpid());
    return 0;
}
"""


def test_native_links():
    code = re.sub(r'^#include ".*\n', "", (FOLDER / "native.links.h").read_text(encoding="utf-8"), flags=re.M)
    shared = (NATIVE / "message_text.h").read_text(encoding="utf-8")
    extra = struct(shared, "mt_extra") + "\n" + function(shared.replace("__attribute__((unused)) ", ""), "mt_new")
    extra += "\n" + re.search(r"^typedef .*mt_nodes_fn.*$", shared, re.M)[0]
    ids = {"wave": WAVE, "spin": SPIN, "png": PNG, "gif": GIF}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        out = run(LINKS % {**ids, "files": LOCK + FILES, "extra": extra, "code": code, "places": PLACES}, folder)
        if out is None:
            print("fake nitro: no C compiler, links skipped")
            return
        assert out.splitlines() == [
            "hi <:dog:0>!<a:emoji:1>",
            "<a:wave:0> <:ab_c:0><:emoji:1>",
            "LINK\\URL\\[a](URL) same",
            "13{CODE4{q <:emoji:0>}}*x*q <:emoji:0>CODE",
            "13{x}CODEplain same",
            "a",
            "aURL",
            "",
            "<:emoji:0>38{}24{}4{}",
            "URL same",
            "URL same",
        ], out
        assert int((pathlib.Path(folder) / "native-fake-nitro-active").read_text(encoding="utf-8")) > 0


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
print("fake nitro ok")
