// SPDX-License-Identifier: GPL-3.0-or-later
// WhoReacted's avatars in reaction pills. The Python half (plugin.py) finds out who reacted.

static char reactors_path[512];

#define MAX_REACTORS 5
struct reactors {
    uint64_t mid;
    struct rstr key, id, url[MAX_REACTORS], name[MAX_REACTORS];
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
        char *field[2 + 2 * MAX_REACTORS];
        int nf = 0;
        for (char *p = line; nf < (int)(sizeof field / sizeof *field);) {
            field[nf++] = p;
            char *tab = strchr(p, '\t');
            if (!tab) break;
            *tab = 0;
            p = tab + 1;
        }
        if (nf < 4) continue;
        char *end;
        uint64_t mid = strtoull(field[0], &end, 10);
        if (!mid || *end) continue;
        struct reactors r = {mid};
        r.key = intern(field[1], strlen(field[1]));
        for (int k = 2; k + 1 < nf && r.n < MAX_REACTORS; k += 2) {
            r.url[r.n] = intern(field[k], strlen(field[k]));
            r.name[r.n] = intern(field[k + 1], strlen(field[k + 1]));
            r.n++;
        }
        char id[96];
        int idn = snprintf(id, sizeof id, "whoreacted-%s-%s", field[0], field[1]);
        r.id = intern(id, idn < (int)sizeof id ? (size_t)idn : sizeof id - 1);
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

static int whoreacted_on(void) {
    load_state();
    for (size_t i = 0; i < nplugins; i++)
        if (!strcmp(plugins[i].name, "WhoReacted")) return plugins[i].on;
    return 0;
}

#define PILL_MESSAGE 0x308
#define PILL_EMOJI 0x2b8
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

#define LEAF_SIZE 0xa8
#define AVATAR_SIDE 16.0f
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
static slot_fn orig_slot;
static contents_fn orig_contents;
static const struct reactors *pill_reactors;   // the pill being built, if it has any
#ifndef SLOT_DETOUR   // macOS: an arm64 stub hands slot_hook its x8 (macos/native_builds.h)
#define SLOT_DETOUR slot_hook
#endif

static void *slot_hook(void *out, void **arg, void *window, void **cx) {
    uint8_t *rc = arg ? *(uint8_t **)arg : NULL;
    uint8_t *box_ = rc ? *(uint8_t **)(rc + 0x18) : NULL;
    uintptr_t *vt = rc ? *(uintptr_t **)(rc + 0x20) : NULL;
    pill_reactors = NULL;
    if (box_ && vt && (uintptr_t)vt == base + PILL_CLOSURE_VTABLE && whoreacted_on()) {
        // Rust's Rc<dyn>: the value after the two counts, aligned as the vtable says
        uint8_t *self = box_ + (((vt[2] ? vt[2] : 1) - 1) & ~(uintptr_t)15) + 16;
        const char *kp;
        size_t kn = smol_get(self + PILL_EMOJI, &kp);
        load_reactors();
        uint64_t mid = *(uint64_t *)(self + PILL_MESSAGE);
        const struct reactors *e = reactors_for(mid, kp, kn);
        if (e && e->n) {
            pill_reactors = e;
            rq_shown(mid, kp, kn);
        } else rq_note(self, mid, kp, kn);
    }
    void *r = CALL_OUT(orig_slot, out, arg, window, cx);
    pill_reactors = NULL;
    return r;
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
        node = ((node_add_fn)at(NODE_ADD))(node, one);
        if (!node) break;
    }
    return node;
}
#endif

static void install_reactors(void) {
#ifdef HAVE_REACTION_SLOT_START
    static const int need[] = {REACTION_SLOT, PILL_CONTENTS, NODE_IMAGE, NODE_PUSH, NODE_NEW, NODE_MARGIN_LEFT, NODE_ADD};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) {
            LOG("whoreacted: not ported to this Phoenix build (function %d)\n", need[i]);
            return;
        }
    orig_contents = hook(at(PILL_CONTENTS), PILL_CONTENTS_START, sizeof PILL_CONTENTS_START, (void *)contents_hook);
    if (orig_contents)
        orig_slot = hook(at(REACTION_SLOT), REACTION_SLOT_START, sizeof REACTION_SLOT_START, (void *)SLOT_DETOUR);
    LOG("whoreacted: %s\n", orig_slot ? "hooked reactions" : "couldn't hook reactions");
#else
    LOG("whoreacted: not ported to this Phoenix build\n");
#endif
}
