// SPDX-License-Identifier: GPL-3.0-or-later
// WhoReacted's avatars in reaction pills. The Python half (plugin.py) finds out who reacted.

#include "../../preload/native/redraw.h"

static char reactors_path[512];

// native-reactors.txt, written by plugin.py, one line per reaction (a custom emoji is its id):
//   "message id<TAB>emoji<TAB>avatar url<TAB>name<TAB>user id<TAB>avatar url<TAB>name<TAB>user id..."
// and at the end "<TAB>+41" when more people reacted than have an avatar here.
#define MAX_REACTORS 5
struct reactors {
    uint64_t mid;
    struct rstr key, url[MAX_REACTORS], more;   // more: "+41", or empty
    uint64_t user[MAX_REACTORS];
    int n;
};
static struct reactors *rx_table;
static size_t rx_mask;
static struct timespec rx_mtime;


static uint64_t rx_hash(uint64_t mid, const char *key, size_t n) {
    return NF_HASH(mid) ^ fnv1a((const uint8_t *)key, n);
}

static void load_reactors(void) {
    FILE *f = nf_changed(reactors_path, &rx_mtime, NULL);
    if (!f) return;
    size_t slots = nf_slots(nf_lines(f));
    struct reactors *t = calloc(slots, sizeof *t);
    if (!t) {
        fclose(f);
        return;
    }
    char *line = NULL;
    size_t len = 0;
    ssize_t got;
    while ((got = getline(&line, &len, f)) > 0) {
        while (got && (line[got - 1] == '\n' || line[got - 1] == '\r')) line[--got] = 0;
        char *field[2 + 3 * MAX_REACTORS + 1];
        int nf = 0;
        for (char *p = line; nf < (int)(sizeof field / sizeof *field);) {
            field[nf++] = p;
            char *tab = strchr(p, '\t');
            if (!tab) break;
            *tab = 0;
            p = tab + 1;
        }
        if (nf < 5) continue;
        char *end;
        uint64_t mid = strtoull(field[0], &end, 10);
        if (!mid || *end) continue;
        struct reactors r = {.mid = mid};
        r.key = intern(field[1], strlen(field[1]));
        for (int k = 2; k + 2 < nf && r.n < MAX_REACTORS; k += 3) {
            uint64_t user = strtoull(field[k + 2], &end, 10);
            if (!user || *end) break;   // a file from before the ids were in it
            r.user[r.n] = user;
            r.url[r.n++] = intern(field[k], strlen(field[k]));
        }
        if (!r.n) continue;
        if (nf % 3 == 0) r.more = intern(field[nf - 1], strlen(field[nf - 1]));
        size_t i = rx_hash(mid, r.key.p, r.key.n) & (slots - 1);
        while (t[i].mid) i = (i + 1) & (slots - 1);
        t[i] = r;
    }
    free(line);
    fclose(f);
    free(rx_table);   // only the render thread reads it, and this runs on it
    rx_table = t;
    rx_mask = slots - 1;
}

static const struct reactors *reactors_for(uint64_t mid, const char *key, size_t n) {
    if (!rx_table || !mid) return NULL;
    for (size_t i = rx_hash(mid, key, n) & rx_mask; rx_table[i].mid; i = (i + 1) & rx_mask)
        if (rx_table[i].mid == mid && rx_table[i].key.n == n && !memcmp(rx_table[i].key.p, key, n))
            return &rx_table[i];
    return NULL;
}

#define WR "WhoReacted"
static int whoreacted_on(void) { return plugin_on(WR); }

// The pill's render closure (Rc<dyn Fn>): the message id at +0x308; at +0x2a0 its element id,
// "reaction-<message>-<emoji>-n", where a custom emoji is its id (+0x2b8 has only its name). At
// +0x2d0 the message, an Rc: its id at +0x130 from the Rc, its channel's at +0x148 (Windows; read
// only when the id there is the pill's).
#define PILL_MESSAGE 0x308
#define PILL_ELEMENT 0x2a0
#define PILL_MESSAGE_RC 0x2d0
#define MSG_RC_ID 0x130
#define MSG_RC_CHANNEL 0x148

// The channel of the pill's message, or 0 if not known here.
static uint64_t pill_channel(const uint8_t *self, uint64_t mid) {
    uintptr_t rc;
    uint64_t v[4];   // the id, .., .., the channel
    if (!mem_read(&rc, self + PILL_MESSAGE_RC, sizeof rc) || rc < 0x10000 || (rc & 7)) return 0;
    if (!mem_read(v, (const void *)(rc + MSG_RC_ID), sizeof v) || v[0] != mid) return 0;
    return v[(MSG_RC_CHANNEL - MSG_RC_ID) / 8];
}

// The emoji in a pill's element id. 0 if the id isn't what we know.
static size_t pill_emoji(const uint8_t *self, uint64_t mid, const char **key) {
    char start[40];
    const char *id;
    size_t n = smol_get(self + PILL_ELEMENT, &id);
    size_t at = (size_t)snprintf(start, sizeof start, "reaction-%llu-", (unsigned long long)mid);
    if (n <= at || n > 128 || memcmp(id, start, at)) return 0;
    while (n > at && id[n - 1] != '-') n--;
    if (n <= at + 1) return 0;
    *key = id + at;
    return n - 1 - at;
}

// Pills on screen or not long ago, drawn again when who reacted, or the switch, changed
#define PILLS 256
#define VIEWS_AT 0x2e30   // in the window: the views being drawn, a Vec (capacity, pointer, length)
struct pill {
    uint64_t mid, view, shown;   // view: the row's entity; shown: reactors_sum() of what was drawn
    struct rstr key;
    void *app;
};
static struct pill pills[PILLS];
static size_t pills_next;

static uint64_t reactors_sum(const struct reactors *e) {
    uint64_t h = 0;
    for (int i = 0; e && i < e->n; i++) h = (h ^ e->user[i] ^ fnv1a((const uint8_t *)e->url[i].p, e->url[i].n)) * 0x100000001b3ull;
    if (e && e->more.n) h ^= fnv1a((const uint8_t *)e->more.p, e->more.n);
    return h;
}

static void pill_drawn(const uint8_t *window, void *app, uint64_t mid, const char *key, size_t kn, uint64_t shown) {
    uint64_t v[3], view;
    if (!mem_read(v, window + VIEWS_AT, sizeof v) || !v[2] || v[2] > v[0] || v[0] > 4096) return;
    if (!mem_read(&view, (const void *)(uintptr_t)(v[1] + 8 * (v[2] - 1)), sizeof view)) return;
    struct pill *p = NULL;
    for (size_t i = 0; i < PILLS && !p; i++)
        if (pills[i].mid == mid && pills[i].view == view && pills[i].key.n == kn && !memcmp(pills[i].key.p, key, kn))
            p = &pills[i];
    if (!p) {
        p = &pills[pills_next];
        pills_next = (pills_next + 1) % PILLS;
        *p = (struct pill){.mid = mid, .view = view, .key = intern(key, kn)};
    }
    p->app = app;
    p->shown = shown;
}

// Reactions on screen with nobody in native-reactors.txt yet. native-reactor-requests.txt has the
// last RQ_MAX of them for plugin.py, oldest first:
//   "message id<TAB>emoji<TAB>channel id (0: not known here)<TAB>."
// The "." marks a whole line. It's written as soon as a new pill is drawn, because Phoenix draws no
// next frame while nothing moves. A pill that still has nobody is asked for again after RQ_AGAIN
// ms.
#define RQ_MAX 64
#define RQ_AGAIN 15000
struct rq {
    uint64_t mid, cid;
    struct rstr key;
    long long at, first;
};
static struct rq rq_list[RQ_MAX];
static size_t rq_next;
static char reactor_requests_path[512];

static void rq_write(long long now) {
    FILE *f = fopen(reactor_requests_path, "w");
    if (!f) return;   // the next new pill tries again
    int n = 0;
    for (size_t i = 0; i < RQ_MAX; i++) {   // oldest first
        const struct rq *r = &rq_list[(rq_next + i) % RQ_MAX];
        if (r->mid && now - r->at < RQ_AGAIN) {
            fprintf(f, "%llu\t%s\t%llu\t.\n", (unsigned long long)r->mid, r->key.p, (unsigned long long)r->cid);
            n++;
        }
    }
    fclose(f);
    LOG("whoreacted: asking for %d reactions\n", n);
}

// Runs on the UI thread each time a pill with nobody is drawn, so it has to be cheap for known
// ones.
static void rq_note(const uint8_t *self, uint64_t mid, const char *key, size_t kn) {
    if (!mid || !kn || kn > 64) return;
    for (size_t i = 0; i < kn; i++)
        if (key[i] == '\t' || key[i] == '\n' || key[i] == '\r' || !key[i]) return;
    long long now = oncord_now_ms();
    struct rq *r = NULL;
    for (size_t i = 0; i < RQ_MAX && !r; i++)
        if (rq_list[i].mid == mid && rq_list[i].key.n == kn && !memcmp(rq_list[i].key.p, key, kn))
            r = &rq_list[i];
    if (r) {
        if (now - r->at < RQ_AGAIN) return;
        r->at = now;
        if (!r->cid) r->cid = pill_channel(self, mid);
    } else {
        rq_list[rq_next] = (struct rq){mid, pill_channel(self, mid), intern(key, kn), now, now};
        rq_next = (rq_next + 1) % RQ_MAX;
        r = &rq_list[(rq_next + RQ_MAX - 1) % RQ_MAX];
    }
    LOG("whoreacted: %llu %s on screen with nobody yet (channel %s)\n",
        (unsigned long long)mid, r->key.p, r->cid ? "known" : "not known");
    rq_write(now);
}

// Not in a channel you can't write in, if that's set (chat_pane.h's row hook looked).
static int pill_allowed(uint64_t mid) { return !native_setting_on(WR, "disableReadOnlyChannels", 0) || !cp_is_shut(mid); }

// 1 once after the switch or a setting changed: a pill that was left out may be asked for now.
static int pills_changed(int on) {
    static int was = -1;
    int now = on | native_setting_on(WR, "disableReadOnlyChannels", 0) << 1 | native_setting_int(WR, "reactionLimit", 8, 0, 99) << 2 |
        native_setting_int(WR, "reactorLimit", 0, 0, 1 << 20) << 9;
    int changed = was >= 0 && now != was;
    was = now;
    return changed;
}

static void pills_tick(void) {
    load_reactors();
    int on = whoreacted_on(), changed = pills_changed(on);
    if (changed) memset(rq_list, 0, sizeof rq_list);
    for (size_t i = 0; i < PILLS; i++) {
        struct pill *p = &pills[i];
        if (!p->mid) continue;
        int may = on && pill_allowed(p->mid);
        uint64_t want = may ? reactors_sum(reactors_for(p->mid, p->key.p, p->key.n)) : 0;
        if (want == p->shown && !(changed && may && !want)) continue;
        p->shown = want;   // asked once; drawing it says what's there
        rd_notify(p->app, (uint32_t)p->view, (uint32_t)(p->view >> 32));
    }
}

// Debug log: how long a reaction waited for its avatars, from its first drawing.
static void rq_shown(uint64_t mid, const char *key, size_t kn) {
    if (!log_on) return;
    for (size_t i = 0; i < RQ_MAX; i++) {
        struct rq *r = &rq_list[i];
        if (r->first && r->mid == mid && r->key.n == kn && !memcmp(r->key.p, key, kn)) {
            LOG("whoreacted: %llu %s drawn with avatars %lld ms after it was first drawn\n",
                (unsigned long long)mid, r->key.p, oncord_now_ms() - r->first);
            r->first = 0;
        }
    }
}

// Reactions are a tree of Phoenix's own nodes. PILL_CONTENTS builds the emoji and count in a row
// (phoecord found this on Linux). The avatars go after the count as round image leaves (0xa8
// bytes), each in a node that carries its margin.
#define LEAF_SIZE 0xa8
#define AVATAR_SIDE 24.0f
#define AVATAR_GAP 4.0f
#define AVATAR_OVERLAP -4.0f

#ifdef HAVE_REACTION_SLOT_START
typedef void *(*slot_fn)(void *out, void **arg, void *window, void **cx);
typedef void *(*contents_fn)(void *row, void *parts);
typedef void *(*leaf_fn)(void *out, void *url, float side, uint32_t round);
typedef void *(*node_push_fn)(void *node, void *leaf);
typedef void *(*node_new_fn)(void);
typedef void *(*node_margin_fn)(void *node, float px);
typedef void *(*node_add_fn)(void *node, void *child);
// The vtable of the pill's render closure: {drop, size 800, align 8, ...}. The row is the two
// numbers after drop, which is a pointer.
static const struct {
    const char *version;
    struct fn after_drop;
} PILL_CLOSURES[] = {
#if defined(_WIN32)
    {"2.0.101989", {0x1446e460, 0x10, 0x3a83f077c6b3389c}},
    {"2.0.102170", {0x14473470, 0x10, 0x3a83f077c6b3389c}},
#elif defined(__APPLE__)
    {"2.0.101989", {0x119e358e8, 0x10, 0x3a83f077c6b3389c}},
    {"2.0.102170", {0x119e358e8, 0x10, 0x3a83f077c6b3389c}},
#else
    {"2.0.101989", {0x1ac7b040, 0x10, 0x3a83f077c6b3389c}},
    {"2.0.102170", {0x1ac7b540, 0x10, 0x3a83f077c6b3389c}},
#endif
};
static uintptr_t pill_closure;   // its address in memory, once checked
static slot_fn orig_slot;
static contents_fn orig_contents;
static const struct reactors *pill_reactors;   // the pill being built, if it has any
static void *pill_style;
#ifndef SLOT_DETOUR   // macOS: an arm64 stub hands slot_hook its x8 (macos/native_builds.h)
#define SLOT_DETOUR slot_hook
#endif

// A pill's slot runs its closure, which builds the contents, so the slot says whose pill it is. arg
// -> {Rc<dyn Fn>, ...}: the Rc at +0x10 of what arg points to, as (box, vtable) at +0x18 and +0x20.
static void *slot_hook(void *out, void **arg, void *window, void **cx) {
    uint8_t *rc = arg ? *(uint8_t **)arg : NULL;
    uint8_t *box_ = rc ? *(uint8_t **)(rc + 0x18) : NULL;
    uintptr_t *vt = rc ? *(uintptr_t **)(rc + 0x20) : NULL;
    pill_reactors = NULL;
    if (box_ && vt && (uintptr_t)vt == pill_closure) {
        // Rust's Rc<dyn>: the value after the two counts, aligned as the vtable says
        uint8_t *self = box_ + (((vt[2] ? vt[2] : 1) - 1) & ~(uintptr_t)15) + 16;
        const char *kp;
        uint64_t mid = *(uint64_t *)(self + PILL_MESSAGE);
        size_t kn = pill_emoji(self, mid, &kp);
        int on = whoreacted_on() && pill_allowed(mid);
        load_reactors();
        const struct reactors *e = kn && on ? reactors_for(mid, kp, kn) : NULL;
        if (kn) {
            rd_start();
            pill_drawn(window, cx[0], mid, kp, kn, reactors_sum(e));
        }
        if (e && e->n) {
            pill_reactors = e;
            pill_style = e->more.n ? theme_style(cx[0]) : NULL;
            rq_shown(mid, kp, kn);
        } else if (on) rq_note(self, mid, kp, kn);
    }
    void *r = CALL_OUT(orig_slot, out, arg, window, cx);
    pill_reactors = NULL;
    return r;
}

// "+41" after the avatars, as high as they are
#define MORE_WIDTH 30
#define MORE_STYLE 12   // Discord's small text
static void *more_node(const char *s) {
    static const int need[] = {JUSTIFY_CENTER, ITEMS_CENTER, NODE_FLEX, FLEX_NONE, ROUNDED, SIZE, BG, REM};
    if (!have_looks() || !pill_style) return NULL;
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return NULL;
    uint32_t rgb = *(uint32_t *)((uint8_t *)pill_style + STYLE_TITLE) & ~0xffu;
    void *n = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ROW(NEW())));
    n = F(ROUNDED, U(BG, F(SIZE, n, ZOOMED(AVATAR_SIDE)), rgb | 0x20), ZOOMED(AVATAR_SIDE / 2));
    n = ADD_FIXED(n, DO(FLEX_NONE, view_styled(s, MORE_STYLE, rgb | 0xe0)));
    return F(NODE_MARGIN_LEFT, DO(FLEX_NONE, F(MIN_W, n, ZOOMED(MORE_WIDTH))), AVATAR_GAP);
}

// Clicks on an avatar open that person's profile (person_card.h)

// A clear box over each avatar hears the mouse (mouse.h). Phoenix tells the boxes about a move of the mouse from the
// bottom to the top, so where two avatars overlap the last one told is the one you see. Rows move under a mouse that
// stays where it is, so before a press counts, Phoenix gets the last move once more, which tells the boxes again.
#define WR_S_INSET 0x1c8        // StyleRefinement, as in dialog.h: top, right, bottom, left
#define WR_S_POSITION 0x275     // u8: 1 absolute
#define WR_MOVE_AT 0x4          // MouseMove in a PlatformInput: its position, two f32
#define WR_MOVE_END 0x18
static int faces_ready;
static uint64_t *faces;         // the people whose avatar was drawn; a box knows its place in here
static int nfaces, faces_cap;
static int face_over = -1;      // the one under the mouse
static int face_pressed = -1;   // the one the button went down on
static uint8_t face_move[WR_MOVE_END] __attribute__((aligned(8)));   // the last move

static int face_of(uint64_t user) {
    for (int i = 0; i < nfaces; i++)
        if (faces[i] == user) return i;
    if (nfaces == faces_cap) {
        uint64_t *more = realloc(faces, (size_t)(faces_cap + 256) * sizeof *more);
        if (!more) return -1;
        faces = more;
        faces_cap += 256;
    }
    faces[nfaces] = user;
    return nfaces++;
}

static void face_heard(int which, const struct ms_event *e) {
    if (e->kind == MS_MOVE && e->over) face_over = which;
}

static void face_box(bx_box box, int which) {
    uint8_t *s = bx_new(box);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);   // all of the node
    cr_put(s, BX_SIZE + 8, 2, 1);
    ms_listen(box, face_heard, which);
}

static void *face_node(uint64_t user) {
    int which = faces_ready ? face_of(user) : -1;
    void *ear = which < 0 ? NULL : ((node_new_fn)at(NODE_NEW))();
    if (!ear) return NULL;
    uint8_t *s = cr_node_style(&ear);
    s[WR_S_POSITION] = 1;
    for (int k = 0; k < 4; k++) cr_put(s, WR_S_INSET + 8 * (size_t)k, 0, 0);
    ms_node(ear, face_box, which);
    return ear;
}

// The avatar at a press or release, or -1.
static int face_at(void *window, const uint8_t *event, void *app) {
    static uint8_t again[0x100] __attribute__((aligned(16)));   // more than a PlatformInput; a move owns nothing
    float was[2], now[2];
    uint32_t tag;
    memcpy(&tag, face_move, sizeof tag);
    memcpy(was, face_move + WR_MOVE_AT, sizeof was);
    memcpy(now, event + CP_MOUSE_AT, sizeof now);
    face_over = -1;
    for (int k = 0; k < 2; k++)
        if (!(was[k] - now[k] < 2 && now[k] - was[k] < 2)) return -1;
    if (tag != CP_TAG_MOUSE_MOVE) return -1;
    memset(again, 0, sizeof again);
    memcpy(again, face_move, sizeof face_move);
    memcpy(again + WR_MOVE_AT, now, sizeof now);
    ((void (*)(void *, void *, void *))oncord_cp_orig_dispatch)(window, again, app);
    return face_over;
}

// Takes a left click on an avatar, both halves: the pill under it would add or remove your reaction.
static int face_event(void *window, uint8_t *event, void *app) {
    uint32_t tag;
    memcpy(&tag, event, sizeof tag);
    if (tag == CP_TAG_MOUSE_MOVE) memcpy(face_move, event, sizeof face_move);
    if ((tag != CP_TAG_MOUSE_DOWN && tag != CP_TAG_MOUSE_UP) || event[CP_MOUSE_BUTTON] != CP_LEFT) return 0;
    int pressed = face_pressed;
    face_pressed = -1;
    if (tag == CP_TAG_MOUSE_DOWN) {
        if (!nfaces || cp_not_real || !pc_ready() || !whoreacted_on() || !native_setting_on(WR, "clickableAvatars", 1)) return 0;
        face_pressed = face_at(window, event, app);
        return face_pressed >= 0 ? CP_TAKE : 0;
    }
    if (pressed < 0) return 0;
    if (face_at(window, event, app) == pressed) {
        struct pc_click go = {.person = faces[pressed], .window = window, .anywhere = 1};
        memcpy(go.at, event + CP_MOUSE_AT, sizeof go.at);
        pc_run(&go, app);
        cp_clicked_ours = oncord_now_ms();
        LOG("whoreacted: profile of %llu %s\n", (unsigned long long)go.person, go.opened ? "opened" : "not opened");
    }
    return CP_TAKE;
}

// After the plugins' own hooks: AccountPanelServerProfile's table has the addresses.
static void install_reactor_clicks(void) {
    faces_ready = orig_slot && pc_r.view.b && ms_is_over && cr_node_style && cp_b && !cp_install(cp_b, face_event);
    LOG("whoreacted: clicks on avatars %s\n", faces_ready ? "open profiles" : "not ported to this Phoenix build");
}

static void *contents_hook(void *row, void *parts) {
    const struct reactors *e = pill_reactors;
    pill_reactors = NULL;                       // only this pill's own row
    void *node = orig_contents(row, parts);
    if (!e || !node) return node;
    for (int k = 0; k < e->n; k++) {
        static uint8_t leaf[LEAF_SIZE + 0x18] __attribute__((aligned(16)));
        uint8_t url[24] __attribute__((aligned(8)));
        memset(leaf, 0, sizeof leaf);
        smol_static(url, e->url[k]);
#ifdef __APPLE__   // arm64: the leaf goes where x8 says, which C does for a returned struct
        typedef struct {
            uint8_t b[LEAF_SIZE];
        } leaf_t;
        *(leaf_t *)leaf = ((leaf_t (*)(void *, float, uint32_t))at(NODE_IMAGE))(url, AVATAR_SIDE, 1);
#else
        ((leaf_fn)at(NODE_IMAGE))(leaf, url, AVATAR_SIDE, 1);
#endif
        void *one = ((node_new_fn)at(NODE_NEW))();
        if (!one) break;
        one = ((node_margin_fn)at(NODE_MARGIN_LEFT))(one, k ? AVATAR_OVERLAP : AVATAR_GAP);
        one = ((node_push_fn)at(NODE_PUSH))(one, leaf);
        void *ear = face_node(e->user[k]);
        if (ear) one = ((node_add_fn)at(NODE_ADD))(one, ear);
        node = ((node_add_fn)at(NODE_ADD))(node, one);
        if (!node) break;
    }
    void *more = node && e->more.n ? more_node(e->more.p) : NULL;
    if (more) node = ((node_add_fn)at(NODE_ADD))(node, more);
    return node;
}
#endif

static void install_reactors(void) {
#ifdef HAVE_REACTION_SLOT_START
    static const int need[] = {REACTION_SLOT, PILL_CONTENTS, NODE_IMAGE, NODE_PUSH, NODE_NEW, NODE_MARGIN_LEFT, NODE_ADD,
        CURRENT_VIEW, APP_NOTIFY};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) {
            LOG("whoreacted: not ported to this Phoenix build (function %d)\n", need[i]);
            return;
        }
    for (size_t i = 0; i < sizeof PILL_CLOSURES / sizeof *PILL_CLOSURES; i++) {
        struct fn f = PILL_CLOSURES[i].after_drop;
        if (!strcmp(PILL_CLOSURES[i].version, table_version()) && here(&f) && fnv1a((const uint8_t *)(base + f.addr), f.len) == f.fnv)
            pill_closure = base + f.addr - 8;
    }
    if (!pill_closure) {
        LOG("whoreacted: not ported to this Phoenix build (the pill's closure)\n");
        return;
    }
    orig_contents = hook(at(PILL_CONTENTS), PILL_CONTENTS_START, sizeof PILL_CONTENTS_START, (void *)contents_hook);
    if (orig_contents)
        orig_slot = hook(at(REACTION_SLOT), REACTION_SLOT_START, sizeof REACTION_SLOT_START, (void *)SLOT_DETOUR);
    if (orig_slot) {
        rd_set_notify(at(APP_NOTIFY));
        rd_on_tick(pills_tick);
    }
    LOG("whoreacted: %s\n", orig_slot ? "hooked reactions" : "couldn't hook reactions");
#else
    LOG("whoreacted: not ported to this Phoenix build\n");
#endif
}
