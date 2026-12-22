// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

#define LQ_NAME "LoadingQuotes"
#define LQ_PHOENIX_TIPS 58       // indices 0 .. 0x39
#define LQ_MAX_EXTRA 64

// Written for oncord.
static const char *const LQ_OURS[] = {
    "Polishing every pixel by hand",
    "Asking the servers nicely",
    "Untangling the message queue",
    "Feeding the hamsters that run the gateway",
    "Counting your unread pings so you don't have to",
    "Warming up the emoji oven",
    "Lining up the channels in alphabetical-ish order",
    "Reticulating voice regions",
    "Teaching the bots some manners",
    "Shaking the snow off the status dots",
    "Looking for the server you swore you joined",
    "Rolling out the red carpet for your notifications",
    "Brewing a fresh pot of presence updates",
    "Dusting off old memes from the archive",
    "Making sure nobody is typing forever",
    "Turning it off and on again, carefully",
    "Gathering the role colours from the paint shop",
    "Sweeping stray mentions under the rug",
    "Pressing every button exactly once",
    "Sorting reactions by how loud they are",
};
#define LQ_NOURS (sizeof LQ_OURS / sizeof *LQ_OURS)

static struct timespec lq_seen = {-1, 0};
static int lq_phoenix;
static char *lq_extra_buf;
static const char *lq_extra[LQ_MAX_EXTRA];
static size_t lq_nextra;
static long long lq_index = -1;             // the tip index the line was chosen for
static int lq_choice = -1;                  // into ours + extra, or -1: Phoenix's own
static uint64_t lq_rng;

static void lq_read_string(const char *key, char *out, size_t cap, const char *def) {
    snprintf(out, cap, "%s", def);
    FILE *f = fopen(state_path, "r");
    if (!f) return;
    char want[96];
    int n = snprintf(want, sizeof want, "%%" LQ_NAME "\t%s\t", key);
    char *line = NULL;
    size_t lcap = 0;
    while (n > 0 && (size_t)n < sizeof want && getline(&line, &lcap, f) > 0)
        if (!strncmp(line, want, (size_t)n)) {
            const char *v = strchr(line + n, '\t');
            if (!v) continue;
            v++;
            size_t len = strcspn(v, "\t\r\n");
            if (len >= cap) len = cap - 1;
            memcpy(out, v, len);
            out[len] = 0;
        }
    free(line);
    fclose(f);
}

static size_t lq_split(char *text, const char *delim, const char **parts, size_t max) {
    size_t n = 0, dl = strlen(delim);
    char *p = text;
    while (p && *p && n < max) {
        char *end = NULL;
        for (char *q = p; dl && *q && !end; q++)
            if (!strncmp(q, delim, dl)) end = q;
        if (end) *end = 0;
        while (*p == ' ') p++;
        size_t len = strlen(p);
        while (len && p[len - 1] == ' ') p[--len] = 0;
        if (len) parts[n++] = p;
        p = end ? end + dl : NULL;
    }
    return n;
}

static void lq_settings(void) {
    load_state();
    if (lq_seen.tv_sec == state_mtime.tv_sec && lq_seen.tv_nsec == state_mtime.tv_nsec) return;
    lq_seen = state_mtime;
    char flag[8], delim[16], text[4096];
    lq_read_string("enablePhoenixTips", flag, sizeof flag, "0");
    lq_phoenix = flag[0] == '1';
    lq_read_string("additionalQuotesDelimiter", delim, sizeof delim, "|");
    lq_read_string("additionalQuotes", text, sizeof text, "");
    lq_extra_buf = strdup(text);
    lq_nextra = lq_extra_buf ? lq_split(lq_extra_buf, delim, lq_extra, LQ_MAX_EXTRA) : 0;
    lq_index = -1;                 // choose again with the new lines
}

// Random number r -> an index into ours then extra, or -1 for Phoenix's own tip.
static int lq_pick(uint64_t r, size_t ours, size_t extra, int phoenix) {
    size_t total = ours + extra + (phoenix ? LQ_PHOENIX_TIPS : 0);
    if (!total) return -1;
    size_t k = (size_t)(r % total);
    return k < ours + extra ? (int)k : -1;
}

static uint64_t lq_next(void) {
    if (!lq_rng) lq_rng = (uint64_t)oncord_now_ms() * 0x9e3779b97f4a7c15ull | 1;
    lq_rng ^= lq_rng << 13;
    lq_rng ^= lq_rng >> 7;
    lq_rng ^= lq_rng << 17;
    return lq_rng;
}

typedef void *(*lq_tip_fn)(void *out, size_t index);
static lq_tip_fn lq_orig;

static void *lq_tip(void *out, size_t index) {
    if (!native_on(LQ_NAME) || !B || !fits(B, TRANSLATE)) return CALL_OUT(lq_orig, out, index);
    lq_settings();
    if ((long long)index != lq_index) {   // the screen picked a new tip
        lq_index = (long long)index;
        lq_choice = lq_pick(lq_next(), LQ_NOURS, lq_nextra, lq_phoenix);
        LOG("LoadingQuotes: tip %zu -> %s\n", index, lq_choice < 0 ? "Phoenix's own" : (size_t)lq_choice < LQ_NOURS ? "ours"
                                                                                                                    : "yours");
    }
    if (lq_choice < 0) return CALL_OUT(lq_orig, out, index);
    const char *line = (size_t)lq_choice < LQ_NOURS ? LQ_OURS[lq_choice] : lq_extra[lq_choice - LQ_NOURS];
    memset(out, 0, 8);   // kind 0: plain text
    text((uint8_t *)out + 8, line);
    return out;
}

#if NATIVE_MAC
// arm64: out comes in x8, so a stub moves it to the first argument.
__asm__(
    ".text\n.p2align 2\n"
    ".private_extern _oncord_lq_tip_thunk\n"
    "_oncord_lq_tip_thunk:\n"           // tip(out: x8, index: x0)
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_lq_tip\n");
void oncord_lq_tip_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_lq_tip(void *out, size_t index) { return lq_tip(out, index); }
#define LQ_DETOUR ((void *)oncord_lq_tip_thunk)
#else
#define LQ_DETOUR ((void *)lq_tip)
#endif

static void lq_install(const struct native_build *b) {
    lq_orig = (lq_tip_fn)native_hook(b, LQ_TIP, LQ_DETOUR);
    LOG("LoadingQuotes: %s\n", lq_orig ? "hooked the connecting screen's tip" : "couldn't hook");
}

NATIVE_PLUGIN(loading_quotes, "LoadingQuotes", LQ_BUILDS, LQ_NFN, LQ_NDATA, lq_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&loading_quotes)
