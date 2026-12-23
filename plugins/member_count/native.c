// SPDX-License-Identifier: GPL-3.0-or-later
// MemberCount: online and all members, and who is in voice, above the member list and in a server
// icon's tooltip.

// plugin.py writes native-member-count.txt. A server's line is "id<TAB>online total voice", each a
// ready text or "-". A channel with a member list of its own has "id + 2^63<TAB>online": the
// server's first channel can have the server's id.

#include "../../preload/native/member_list.h"
#include "native.addr.h"

#define MC_NAME "MemberCount"
#define MC_TEXT 19             // Mana's text style: 16 px, medium
#define MC_WAIT_MS 4000        // how long Discord's own numbers may take

struct mc_shown {
    struct ml_place place;
    char online[16], total[16], voice[16];
};
static struct cr_table *mc_file;
typedef void *(*mc_tip_fn)(uint64_t *out, uint64_t *props, void *window, void *app);
static mc_tip_fn mc_orig_tip;
static struct mc_shown mc_drawn;      // the line as last built
static struct mc_shown mc_asked;      // what the last redraw was for
static uint64_t mc_waiting;           // a server without a total, open since mc_since
static long long mc_since;
static uint64_t mc_requested[64];     // servers plugin.py was asked to look up, the newest ones
static size_t mc_nrequested;

// The numbers for a place. Zeroed first, as two are compared with memcmp.
static void mc_read(struct mc_shown *s, const struct ml_place *place, const char *setting) {
    memset(s, 0, sizeof *s);
    s->place.server = place->server, s->place.channel = place->channel, s->place.thread = place->thread;
    if (!native_on(MC_NAME) || !native_setting_on(MC_NAME, setting, 1)) return;
    const char *line = cr_get(mc_file, place->server);
    char *part[] = {s->online, s->total, s->voice};
    for (size_t k = 0; line && k < 3; k++) {
        size_t n = strcspn(line, " ");
        if (n && n < sizeof s->online && !(n == 1 && *line == '-')) memcpy(part[k], line, n);
        line += n + (line[n] == ' ');
    }
    const char *own = place->channel ? cr_get(mc_file, place->channel | 1ull << 63) : NULL;
    size_t n = own ? strlen(own) : 0;
    if (n && n < sizeof s->online) memcpy(s->online, own, n + 1);
}

// One count: a dot, a ring or an icon, and the number.
static void mc_count(uint8_t *row, const char *number, int kind, void **cx) {
    static const char *const SHAPE[] = {"icon-status-online", "icon-status-offline", "text-muted"};
    static const char *const TEXT[] = {"text-status-online", "text-muted", "text-muted"};
    uint32_t shape = bx_colour(cx, SHAPE[kind], kind ? 0x949ba4ff : 0x23a55aff);
    uint32_t colour = bx_colour(cx, TEXT[kind], kind ? 0x949ba4ff : 0x23a55aff);
    bx_box pair, dot;
    if (!bx_row(pair, 7)) return;
    if (kind == 2) bx_icon(pair, "VoiceNormal", shape, 1, cx);
    else {
        uint8_t *s = bx_new(dot);
        if (s) {
            bx_len(s, BX_SIZE, 12);
            bx_len(s, BX_SIZE + 8, 12);
            bx_sides(s, BX_RADIUS, 6);
            if (kind) bx_border(s, 3, shape);
            else bx_fill(s, shape);
        }
        bx_add(pair, dot);
    }
    bx_text(pair, number, MC_TEXT, colour);
    bx_add(row, pair);
}

static int mc_line(void *any, const struct ml_place *place, void **cx) {
    mc_read(&mc_drawn, place, "memberList");
    if (!mc_drawn.total[0]) return 0;
    bx_box row;
    uint8_t *s = bx_row(row, 14);
    if (!s) return 0;
    s[BX_WRAP] = 1, s[BX_JUSTIFY] = 4;
    bx_side(s, BX_PADDING, BX_TOP, 16);
    bx_side(s, BX_PADDING, BX_LEFT, 12);
    bx_side(s, BX_PADDING, BX_RIGHT, 12);
    mc_count(row, mc_drawn.online[0] ? mc_drawn.online : "?", 0, cx);
    mc_count(row, mc_drawn.total, 1, cx);
    if (mc_drawn.voice[0]) mc_count(row, mc_drawn.voice, 2, cx);
    bx_done(row, any);
    return 1;
}

// Asks plugin.py for a server Discord said nothing about, once.
static void mc_look_up(uint64_t server) {
    size_t n = sizeof mc_requested / sizeof *mc_requested;
    for (size_t i = 0; i < n; i++)
        if (mc_requested[i] == server) return;
    mc_requested[mc_nrequested++ % n] = server;
    FILE *f = fopen(requests_path, "a");
    if (!f) return;
    fprintf(f, "!" MC_NAME "\tcount %llu\n", (unsigned long long)server);
    fclose(f);
}

static void mc_tick(void) {
    if (!mc_drawn.place.server) return;
    struct mc_shown now;
    mc_read(&now, &mc_drawn.place, "memberList");
    if (memcmp(&now, &mc_drawn, sizeof now) && memcmp(&now, &mc_asked, sizeof now)) {
        mc_asked = now;   // once: the list may be closed, and then nothing draws it
        ml_redraw();
    }
    if (now.total[0] || !native_on(MC_NAME) || !native_setting_on(MC_NAME, "memberList", 1)) {
        mc_waiting = 0;
        return;
    }
    if (mc_waiting != now.place.server) mc_waiting = now.place.server, mc_since = oncord_now_ms();
    else if (oncord_now_ms() - mc_since > MC_WAIT_MS) mc_look_up(now.place.server);
}

// A server icon's tooltip: online and all members under what Phoenix has there. Only what is known
// already, nothing is looked up for it.
static void *mc_tip_hook(uint64_t *out, uint64_t *props, void *window, void *app) {
    void *r = CALL_OUT(mc_orig_tip, out, props, window, app);
    void **cx = &app;
    struct ml_place place = {.server = props[8]};
    struct mc_shown now;
    mc_read(&now, &place, "toolTip");
    bx_box column, row;
    if (!now.total[0] || !bx_column(column, 4)) return r;
    if (out[0]) bx_push(column, out);
    if (!bx_row(row, 12)) return r;
    if (now.online[0]) mc_count(row, now.online, 0, cx);
    mc_count(row, now.total, 1, cx);
    bx_add(column, row);
    bx_done(column, out);
    return r;
}

#if NATIVE_MAC
// x8, where the answer goes, becomes the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_mc_tip_thunk\n"
    "_oncord_mc_tip_thunk:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_mc_tip\n");
void oncord_mc_tip_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_mc_tip(uint64_t *out, uint64_t *props, void *window, void *app) {
    return mc_tip_hook(out, props, window, app);
}
#define MC_TIP_DETOUR ((void *)oncord_mc_tip_thunk)
#else
#define MC_TIP_DETOUR ((void *)mc_tip_hook)
#endif

static void mc_install(const struct native_build *b) {
    mc_file = cr_table("native-member-count.txt");
    rd_set_notify(at(APP_NOTIFY));
#if NATIVE_LINUX
    rd_set_wait(b, MC_WAIT);
#endif
    if (!fits(B, APP_NOTIFY) || bx_use(b, MC_TEXT_NEW, MC_TEXT_ANY, MC_STYLE) || ml_on_top(b, MC_ROUTE, MC_TOP, mc_line)) {
        fprintf(stderr, "[oncord] MemberCount: couldn't get above the member list, off\n");
        return;
    }
    rd_on_tick(mc_tick);
    mc_orig_tip = (mc_tip_fn)native_hook(b, MC_TIP, MC_TIP_DETOUR);
    LOG("MemberCount: above the member list%s\n", mc_orig_tip ? " and in the servers' tooltips" : "");
}

NATIVE_PLUGIN(member_count, "MemberCount", MC_BUILDS, MC_NFN, MC_NDATA, mc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&member_count)
