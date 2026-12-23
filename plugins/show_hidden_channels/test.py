# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowHiddenChannels: the list and the clicks (native.c with stand-ins for Phoenix's functions), the
notices, and that nothing about a listed channel reaches Discord."""

import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
import check_native
from helpers import remove  # noqa: E402
from native_c import KEEP, LOCK, run

from parity_common import P, dispatch, menu, notes, send, turn_on

import gateway
import hidden_channels
import oncord_api
import oncord_guilds

FOLDER = pathlib.Path(__file__).resolve().parent
NAME = "ShowHiddenChannels"
G, STAFF = "900000000000001000", "900000000000001500"
OPEN, HIDDEN, VOICE, NAMED = (f"9000000000000020{n}" for n in ("01", "02", "03", "04"))
HIDDEN_ROWS = [
    f"{HIDDEN}\t{G}\t0\to\t\t\t0\t",
    f"{VOICE}\t{G}\t2\to\t\t\t0\t",
    f"{NAMED}\t{G}\t0\t-\t{STAFF},\t{G},\t2\tstaff-notes",
]


def write(rows, pid=None):
    hidden_channels.FILE.parent.mkdir(parents=True, exist_ok=True)
    hidden_channels.FILE.write_text("\n".join([str(pid or os.getpid()), *rows]) + "\n", encoding="utf-8")


def gate(payload):
    """What Discord would get of a gateway message from Phoenix, or None."""

    class Msg:
        content = json.dumps(payload).encode()

    return None if gateway.on_client_message(Msg) is oncord_api.DROP else json.loads(Msg.content)


def test_table():
    p = check_native.native_plugins()["show_hidden_channels"]
    assert p["name"] == NAME and set(p["os"]) == {"linux", "windows", "mac"}
    for system, builds in p["os"].items():
        hooked = {"SHC_LIST", "SHC_SIDEBAR", "SHC_MODEL", "SHC_NAVIGATE"} | (
            {"SHC_VISIBLE"} if system == "mac" else set()
        )
        assert set(builds["2.0.101989"]["start"]) == hooked
    assert not P[NAME].ENABLED_BY_DEFAULT and P[NAME].RESTART_NEEDED


def test_requests_stay_here():
    turn_on(NAME)
    write(HIDDEN_ROWS)
    for method, path in (
        ("GET", f"/api/v9/channels/{HIDDEN}/messages?limit=50"),
        ("GET", f"/api/v9/channels/{HIDDEN}"),
        ("POST", f"/api/v9/channels/{HIDDEN}/messages/1/ack"),
        ("POST", f"/api/v9/channels/{VOICE}/call/ring"),
        ("POST", f"/api/v9/channels/{NAMED}/invites"),
        ("GET", f"/api/v9/guilds/{G}/messages/search?channel_id={HIDDEN}"),
    ):
        f, _ = send(method, path, {} if method == "POST" else None)
        assert f.response is not None and f.response.status_code == 403, path
        assert f.response.json()["code"] == 50001
    f, _ = send("GET", f"/api/v9/channels/{OPEN}/messages?limit=50")
    assert f.response is None

    # requests about many channels go on without the hidden ones
    f, out = send(
        "POST",
        "/api/v9/read-states/ack-bulk",
        {"read_states": [{"channel_id": HIDDEN, "message_id": "1"}, {"channel_id": OPEN, "message_id": "2"}]},
    )
    assert f.response is None and out == {"read_states": [{"channel_id": OPEN, "message_id": "2"}]}
    f, _ = send("POST", "/api/v9/read-states/ack-bulk", {"read_states": [{"channel_id": HIDDEN, "message_id": "1"}]})
    assert f.response.status_code == 204
    f, out = send("POST", "/api/v9/channels/preload-messages", {"channels": [HIDDEN, OPEN]})
    assert f.response is None and out == {"channels": [OPEN]}
    f, _ = send("POST", "/api/v9/channels/preload-messages", {"channels": [HIDDEN]})
    assert f.response.status_code == 200 and f.response.json() == []
    # a message of yours that names one is yours to send
    f, out = send("POST", f"/api/v9/channels/{OPEN}/messages", {"content": f"see <#{HIDDEN}>"})
    assert f.response is None and out["content"] == f"see <#{HIDDEN}>"


def test_gateway_stays_here():
    write(HIDDEN_ROWS)
    assert gate({"op": 4, "d": {"guild_id": G, "channel_id": VOICE, "self_mute": False}}) is None
    leave = {"op": 4, "d": {"guild_id": None, "channel_id": None, "self_mute": False}}
    assert gate(leave) == leave
    watch = {"op": 37, "d": {"subscriptions": {G: {"typing": True, "channels": {HIDDEN: [[0, 99]], OPEN: [[0, 99]]}}}}}
    assert gate(watch)["d"] == {"subscriptions": {G: {"typing": True, "channels": {OPEN: [[0, 99]]}}}}
    assert gate({"op": 37, "d": {"subscriptions": {G: {"channels": {HIDDEN: [[0, 99]]}}}}}) is None
    old = {"op": 14, "d": {"guild_id": G, "typing": True, "channels": {HIDDEN: [[0, 99]]}}}
    assert gate(old)["d"] == {"guild_id": G, "typing": True}
    login = {"op": 2, "d": {"token": "x", "client_state": {"guild_versions": {}}, "note": HIDDEN}}
    assert gate(login) == login


def test_goes_on_while_off():
    """The list may still show them until the restart."""
    turn_on()
    write(HIDDEN_ROWS)
    assert send("GET", f"/api/v9/channels/{HIDDEN}/messages")[0].response.status_code == 403
    turn_on(NAME)


def test_only_for_the_running_phoenix():
    write(HIDDEN_ROWS, pid=2**22 + 12345)  # above any pid Linux gives out
    assert hidden_channels.listed() == {}
    assert send("GET", f"/api/v9/channels/{HIDDEN}/messages")[0].response is None
    remove(hidden_channels.FILE)
    assert hidden_channels.listed() == {}


def test_getting_access():
    write(HIDDEN_ROWS)
    gateway._dispatch("CHANNEL_UPDATE", {"id": HIDDEN, "guild_id": G, "type": 0, "name": "secret", "flags": 0})
    assert HIDDEN not in hidden_channels.listed()
    assert send("GET", f"/api/v9/channels/{HIDDEN}/messages")[0].response is None
    # one that Discord always sent in full says nothing about access: the list decides
    gateway._dispatch("CHANNEL_UPDATE", {"id": NAMED, "guild_id": G, "type": 0, "name": "staff", "flags": 0})
    assert NAMED in hidden_channels.listed()
    gateway._dispatch("CHANNEL_UPDATE", {"id": HIDDEN, "guild_id": G, "type": 0, "flags": hidden_channels.OBFUSCATED})
    assert HIDDEN in hidden_channels.listed()


def test_phoenix_data_unchanged():
    channel = {"id": HIDDEN, "guild_id": G, "type": 0, "name": "___hidden___", "flags": hidden_channels.OBFUSCATED}
    assert dispatch("CHANNEL_UPDATE", dict(channel)) == channel


def test_notices():
    write(HIDDEN_ROWS)
    oncord_guilds.reset()
    roles = [
        {"id": G, "name": "@everyone", "permissions": "1024", "position": 0},
        {"id": STAFF, "name": "Staff", "permissions": "0", "position": 1},
        {"id": "900000000000001501", "name": "Admin", "permissions": "8", "position": 2},
        {"id": "900000000000001502", "name": "Guest", "permissions": "1024", "position": 3},
    ]
    oncord_guilds.on_dispatch("GUILD_CREATE", {"id": G, "name": "Mock", "roles": roles, "channels": []})
    p = P[NAME]
    del notes[:]
    p.on_command(f"about {HIDDEN}")
    p.on_command(f"about {VOICE}")
    p.on_command(f"about {NAMED}")
    p.on_command(f"about {OPEN}")
    p.on_command("nonsense")
    assert notes == [
        "You can't open this text channel. Discord doesn't say its name or which roles can see it.",
        "You can't open this voice channel. Discord doesn't say its name or which roles can see it.",
        "You can't open staff-notes. Roles that can see it: Admin, Staff. Also 2 people by name.",
    ]
    assert menu("server", NAME, "hidden", G) == "Hidden in Mock: 2 text channels, 1 voice channel"
    assert "no hidden channels seen" in menu("server", NAME, "hidden", "900000000000001999")
    # Discord's rules: a role kept out, one let in, everyone let in
    c = {"guild": G, "allowed": [], "denied": [STAFF]}
    by_id = {r["id"]: r for r in roles}
    assert p.roles_that_see(c, by_id) == ["Guest", "Admin", "@everyone"]
    assert p.roles_that_see(dict(c, allowed=[G], denied=[]), by_id) == ["Guest", "Admin", "Staff", "@everyone"]


HARNESS = r"""
#include <pthread.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#define LOG(...) ((void)0)
#define NATIVE_LINUX 1
#define SHC_BY_VISIBLE %(by_visible)d
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#ifdef _WIN32   // oncord.dll's own rename (windows/native_libc.c) replaces the file, MinGW's doesn't
#define rename(from, to) (remove(to), rename(from, to))
#endif
struct native_fn { uintptr_t addr; size_t len; uint64_t fnv; };
struct native_start { const uint8_t *p; size_t n; };
struct native_build { const char *version; struct native_fn fn[24]; struct native_start start[24]; };
%(lock)s
%(keep)s
#define START(...) {(const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__})}
%(header)s
static char folder[300];
static void path_of(char *out, size_t n, const char *file) { snprintf(out, n, "%%s/%%s", folder, file); }
static void panel_request(const char *name, const char *command) { printf("request %%s %%s\n", name, command); }
static int native_on(const char *name) { (void)name; return 1; }
static void *fakes[SHC_NFN];
#define NATIVE_AT(b, i) ((void)(b), fakes[i])
#define native_hook(b, i, f) (at_hook(i, f))
static void *at_hook(int i, void *f) { (void)f; return fakes[i]; }
static __thread uintptr_t called_from;   // where in Phoenix the list is asked for
#define BUILDER 0x5000
#define __builtin_return_address(n) ((void *)called_from)
%(code)s

// a store: category 10 {11 open, 12 obfuscated, 13 hidden with its name}, category 20 {21 obfuscated}
struct arc { uint64_t strong, weak; char text[32]; };
static struct arc name13 = {2, 1, "staff"}, name11 = {2, 1, "general"};
static uint64_t entries[3][4] = {{1, 0, 1024, 0}, {5, 1024, 0, 0}, {77, 1024, 0, 1}};
static uint64_t over[5] = {1, 1, 3, 0, 3};
static uint8_t chans[6][0xc0];
static const uint64_t ids[6] = {10, 11, 12, 13, 20, 21};
static uint8_t store[0x4000];
static uint8_t store_open[0x4000];   // the same at another moment: channel 13 can be opened
static const uint8_t *f_channel(void *m, const uint64_t *id) {
    if ((uint8_t *)m != store + SHC_CHANNELS && (uint8_t *)m != store_open + SHC_CHANNELS) return NULL;
    for (int i = 0; i < 6; i++) if (ids[i] == *id) return chans[i];
    return NULL;
}
static int newer;                    // a newer list is made and noted while this one looks
static uint8_t f_can_see(void *s, uint64_t id) {
    if (newer && newer--) {
        uint64_t v[3];
        shc_sidebar(v, store, 1, 0, 0, (void *)7, 9);
    }
    return id == 11 || (id == 13 && s == store_open);
}
static void *f_viewer(void *ctx, void *s, uint64_t server) {
    (void)s; memset(ctx, 0, SHC_CTX_SIZE);
    *(uint64_t *)((uint8_t *)ctx + SHC_CTX_YOU) = 1;
    *(uint64_t *)((uint8_t *)ctx + SHC_CTX_HAS_OWNER) = server == 2 ? 2 : 1;
    *(uint64_t *)((uint8_t *)ctx + SHC_CTX_OWNER) = 900; *(uint64_t *)((uint8_t *)ctx + SHC_CTX_USER) = 42;
    return ctx;
}
static void *f_visible(uint64_t *refs, void *ctx, uint64_t opt, uint64_t ch) {
    (void)opt; (void)ch; uint8_t *c = ctx;
    int all = *(uint64_t *)(c + SHC_CTX_OWNER) == 42 && *(uint64_t *)(c + SHC_CTX_BASE) == SHC_EVERYTHING;
    refs[0] = 8; refs[1] = 0x1000; refs[2] = all ? 6 : 2;
    return refs;
}
static uint8_t rows[6][SHC_ROW_SIZE];
static void *f_rows(void *out, uint64_t *it) {
    uint64_t *v = out; v[0] = 6; v[1] = (uint64_t)rows; v[2] = (it[3] - it[1]) / 16;
    if (it[0] != it[1] || it[2] != 8) printf("BAD ITERATOR\n");
    return out;
}
static void *f_list(void *out, void *s, uint64_t server, uint64_t opt, uint64_t ch) {
#if SHC_BY_VISIBLE   // as Phoenix's own does it, through the hook
    _Alignas(16) uint8_t ctx[SHC_CTX_SIZE];
    uint64_t refs[3];
    f_viewer(ctx, s, server);
    shc_visible(refs, ctx, opt, ch);
    uint64_t it[4] = {refs[1], refs[1], refs[0], refs[1] + refs[2] * 16};
    return f_rows(out, it);
#endif
    (void)s; (void)server; (void)opt; (void)ch; uint64_t *v = out; v[0] = v[1] = 0; v[2] = 2; return out;
}
static void *f_sidebar(void *out, void *s, uint64_t server, uint64_t opt, uint64_t ch, void *x, uint8_t y) {
    if (x != (void *)7 || y != 9) printf("BAD ARGS\n");
    // something else that the sidebar runs gets Phoenix's own list
    called_from = BUILDER + shc_b->fn[SHC_BUILDER].len;
    shc_list(out, s, server, opt, ch);
    if (((uint64_t *)out)[2] != 2) printf("BAD CALLER\n");
    called_from = BUILDER + 0x100;
    return shc_list(out, s, server, opt, ch);
}
static uint64_t *f_model(uint64_t *out, void *s, uint64_t x, uint64_t server, void *row, void *y, uint64_t z) {
    (void)s; (void)x; (void)server; (void)y; (void)z;
    uint64_t id = *(uint64_t *)row;
    out[0] = id ? 1 : SHC_MODEL_NONE;
    out[SHC_MODEL_ID / 8] = id;
    out[SHC_MODEL_NAME / 8] = (uint64_t)(id == 13 ? &name13 : &name11);
    out[SHC_MODEL_NAME / 8 + 1] = id == 13 ? 5 : 7;
    return out;
}
static void f_nav(void *nav, uint64_t ch, int join, void *x, void *cx) { (void)nav; (void)x; (void)cx; printf("open %%lu %%d\n", (unsigned long)ch, join); }
static void show(const char *what, uint64_t *v) {
    char path[400], line[5000]; path_of(path, sizeof path, SHC_FILE);
    printf("%%s: %%lu rows, %%lu noted\n", what, (unsigned long)v[2], (unsigned long)shc_n);
    FILE *f = fopen(path, "r");
    if (!f) return;
    if (fgets(line, sizeof line, f) && atol(line) != (long)getpid()) printf("BAD PID\n");
    while (fgets(line, sizeof line, f)) { for (char *c = line; *c; c++) if (*c == '\t') *c = '|'; printf("%%s", line); }
    fclose(f);
}
// Phoenix makes lists on several threads at once. Whatever it gets is in the file by then.
static void *maker(void *which) {
    uint64_t v[3], id = 13;
    called_from = BUILDER + 0x100;
    for (int i = 0; i < 300; i++) {
        uint64_t server = which == store ? 1 : 1 + 2 * (i %% 2);   // 3: another server
        shc_sidebar(v, which, server, 0, 0, (void *)7, 9);
        uint64_t m[64] = {0};
        shc_model(m, which, 0, 1, &id, NULL, 0);
        char path[400], text[1000], want[40];
        path_of(path, sizeof path, SHC_FILE);
        FILE *f = fopen(path, "rb");   // (Windows can't open it while it's replaced)
        if (!f) continue;
        text[fread(text, 1, sizeof text - 1, f)] = 0;
        fclose(f);
        snprintf(want, sizeof want, "\n12\t%%d\t", (int)server);
        if (v[2] != 6 || !strstr(text, want)) printf("NOT NOTED\n");
    }
    return NULL;
}
int main(void) {
    if (!fgets(folder, sizeof folder, stdin)) return 1;
    folder[strcspn(folder, "\n")] = 0;
    over[3] = (uint64_t)entries;
    uint16_t types[6] = {4, 0, 0, 0, 4, 2};
    for (int i = 0; i < 6; i++) {
        *(uint64_t *)(rows[i] + SHC_ROW_ID) = ids[i]; rows[i][SHC_ROW_CATEGORY] = types[i] == 4;
        *(uint16_t *)(chans[i] + SHC_CH_TYPE) = types[i];
        if (ids[i] == 12 || ids[i] == 20 || ids[i] == 21) *(uint64_t *)(chans[i] + SHC_CH_FLAGS) = SHC_OBFUSCATED;
    }
    *(void **)(chans[3] + SHC_CH_NAME) = &name13; *(size_t *)(chans[3] + SHC_CH_NAME + 8) = 5;
    *(void **)(chans[3] + SHC_CH_OVERWRITES) = over;
    void *f[SHC_NFN] = {[SHC_LIST] = f_list, [SHC_VIEWER] = f_viewer, [SHC_VISIBLE] = f_visible, [SHC_ROWS] = f_rows,
        [SHC_CAN_SEE] = f_can_see, [SHC_CHANNEL] = f_channel, [SHC_SIDEBAR] = f_sidebar, [SHC_MODEL] = f_model, [SHC_NAVIGATE] = f_nav,
        [SHC_BUILDER] = (void *)BUILDER};
    memcpy(fakes, f, sizeof f);
    shc_install(SHC_BUILDS);
    uint64_t v[3];
    called_from = BUILDER + 0x100;
    shc_list(v, store, 1, 0, 0); show("not the sidebar", v);
    shc_sidebar(v, store, 1, 0, 0, (void *)7, 9); show("sidebar", v);
    shc_sidebar(v, store, 1, 0, 0, (void *)7, 9); printf("again: %%lu noted\n", (unsigned long)shc_n);
    int names = 0;
    for (int i = 0; i < 256; i++) for (struct shc_name *k = shc_names[i]; k; k = k->next) names++;
    printf("%%d name kept\n", names);
    shc_list(v, store, 1, 0, 0); show("jump", v);
    for (uint64_t id = 11; id < 14; id++) {
        uint64_t m[64] = {0}; shc_model(m, store, 0, 1, &id, NULL, 0);
        struct arc *a = (struct arc *)m[SHC_MODEL_NAME / 8];
        printf("%%lu '%%.*s'\n", (unsigned long)id, (int)m[SHC_MODEL_NAME / 8 + 1], a->text);
    }
    printf("counts %%lu %%lu\n", (unsigned long)name11.strong, (unsigned long)name13.strong);
    shc_navigate(NULL, 12, 1, NULL, NULL); shc_navigate(NULL, 11, 1, NULL, NULL);
    shc_sidebar(v, store, 2, 0, 0, (void *)7, 9); printf("unknown server: %%lu rows\n", (unsigned long)v[2]);
    pthread_t t[4];
    for (int i = 0; i < 4; i++) pthread_create(&t[i], NULL, maker, i %% 2 ? store_open : store);
    for (int i = 0; i < 4; i++) pthread_join(t[i], NULL);
    called_from = BUILDER + 0x100;
    shc_sidebar(v, store, 1, 0, 0, (void *)7, 9); shc_sidebar(v, store, 3, 0, 0, (void *)7, 9);
    printf("threads: %%lu noted\n", (unsigned long)shc_n);
    shc_sidebar(v, store_open, 1, 0, 0, (void *)7, 9); printf("13 opens: %%lu noted\n", (unsigned long)shc_n);
    newer = 1;
    shc_sidebar(v, store_open, 1, 0, 0, (void *)7, 9); printf("a newer list was first: %%lu noted\n", (unsigned long)shc_n);
    snprintf(folder, sizeof folder, "/nowhere/at/all");
    shc_sidebar(v, store, 1, 0, 0, (void *)7, 9); printf("can't write: %%lu rows, %%lu noted\n", (unsigned long)v[2], (unsigned long)shc_n);
    return 0;
}
"""


def test_native(folder, sanitizer=None, by_visible=False):
    code = (FOLDER / "native.c").read_text(encoding="utf-8")
    code = code[code.index("#define SHC_NAME") : code.index("NATIVE_PLUGIN(")]
    header = (FOLDER / "native.addr.h").read_text(encoding="utf-8")
    source = HARNESS % {"lock": LOCK, "keep": KEEP, "header": header, "code": code, "by_visible": by_visible}
    out = run(source, stdin=folder + "\n", sanitizer=sanitizer)
    if out is None:
        print(f"no C compiler{' with the ' + sanitizer + ' sanitizer' if sanitizer else ''}, C half skipped")
        return
    named = "13|1|0|-|5,|1,|1|staff"
    assert out.splitlines() == [
        "not the sidebar: 2 rows, 0 noted",
        "sidebar: 6 rows, 4 noted",  # category 10 has a channel you can open, so it isn't hidden
        "12|1|0|o|||0|",
        named,
        "20|1|4|o|||0|",
        "21|1|2|o|||0|",
        "again: 4 noted",
        "1 name kept",  # not one more for each list
        "jump: 2 rows, 4 noted",
        "12|1|0|o|||0|",
        named,
        "20|1|4|o|||0|",
        "21|1|2|o|||0|",
        "11 'general'",
        "12 'general'",  # Phoenix's own text stays
        "13 'staff (No Access)'",
        "counts 2 1",
        "request ShowHiddenChannels about 12",
        "open 11 1",
        "unknown server: 2 rows",
        "threads: 8 noted",  # two servers
        "13 opens: 7 noted",
        "a newer list was first: 8 noted",
        "can't write: 2 rows, 4 noted",  # the other server's
    ], out


if __name__ == "__main__":
    if NAME not in P:
        sys.exit(print("ShowHiddenChannels: not on this system"))
    test_table()
    test_requests_stay_here()
    test_gateway_stays_here()
    test_goes_on_while_off()
    test_only_for_the_running_phoenix()
    test_getting_access()
    test_phoenix_data_unchanged()
    test_notices()
    for how in (None, "address", "thread"):
        test_native(str(hidden_channels.FILE.parent), how)
        test_native(str(hidden_channels.FILE.parent), how, by_visible=True)  # the way it goes on macOS
    print("ShowHiddenChannels ok")
