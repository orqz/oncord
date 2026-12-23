// SPDX-License-Identifier: GPL-3.0-or-later
// ShowHiddenChannels: a server's channel list also has the channels you can't open.

// SHC_LIST      makes the list as if you owned the server, only when SHC_BUILDER asks for the
//               sidebar (SHC_SIDEBAR): "jump to the next channel" uses the same builder and must
//               skip them
// SHC_MODEL     adds "(No Access)" to the name of a hidden channel that Discord sent in full
// SHC_NAVIGATE  doesn't open a listed hidden channel; plugin.py says what is known about it

// Their ids are in native-hidden-channels.txt before Phoenix gets the list; core/hidden_channels.py
// answers what Phoenix asks about them. If that can't be written, they aren't listed.

#include "../../preload/native/menu_entries.h"
#include "../../preload/native/panel.h"
#include "native.addr.h"

#define SHC_NAME "ShowHiddenChannels"
#define SHC_FILE "native-hidden-channels.txt"
#define SHC_MARK " (No Access)"
#define SHC_MAX 4096                    // hidden channels, in all servers opened
#define SHC_FOREVER (1ull << 62)        // our Arcs' count: never released to 0
#ifndef SHC_BY_VISIBLE                  // SHC_VISIBLE is hooked, as there's no SHC_VIEWER to call
#define SHC_BY_VISIBLE NATIVE_MAC
#endif

// On arm64 what these return through "out" goes where x8 says: CALL_OUT, and a stub before each hook
#if NATIVE_MAC
#define SHC_HOOK __attribute__((used, visibility("hidden")))
#else
#define SHC_HOOK static
#endif

typedef void *(*shc_list_fn)(void *out, void *store, uint64_t server, uint64_t opt, uint64_t channel);
typedef void *(*shc_sidebar_fn)(void *out, void *store, uint64_t server, uint64_t opt, uint64_t channel, void *x, uint8_t y);
typedef void *(*shc_viewer_fn)(void *ctx, void *store, uint64_t server);
typedef void *(*shc_visible_fn)(uint64_t *refs, void *ctx, uint64_t opt, uint64_t channel);
typedef void *(*shc_rows_fn)(void *out, uint64_t *refs);
typedef uint8_t (*shc_can_see_fn)(void *store, uint64_t channel);
typedef const uint8_t *(*shc_channel_fn)(void *channels, const uint64_t *id);
typedef uint64_t *(*shc_model_fn)(uint64_t *out, void *store, uint64_t x, uint64_t server, void *row, void *y, uint64_t z);
typedef void (*shc_nav_fn)(void *nav, uint64_t channel, int join, void *x, void *cx);

static const struct native_build *shc_b;
static shc_list_fn shc_orig_list;
#if SHC_BY_VISIBLE
static shc_visible_fn shc_orig_visible;
#endif
static shc_sidebar_fn shc_orig_sidebar;
static shc_model_fn shc_orig_model;
static shc_nav_fn shc_orig_nav;

// Is this thread making the sidebar's list? Phoenix makes lists on several threads at the same
// time.
THREAD_VAR(int, shc_in_sidebar)

struct shc_channel {
    uint64_t id, server;
    unsigned list;       // the list that noted it (shc_begun)
    uint64_t *name;      // "name (No Access)", an Arc of ours; NULL: Phoenix's own text
    size_t len;
    char *line;          // its line in the file
};
static char shc_busy;           // the lock of the table and the names, never held for long: drawing a row waits for it
static struct shc_channel shc_all[SHC_MAX];
static size_t shc_n;
static char shc_file_busy;      // the lock of the file, taken before shc_busy where both are needed
static int shc_written;         // the file says what the table does
static unsigned shc_begun;      // lists begun so far: threads can finish them in another order

static struct shc_channel *shc_find(uint64_t id) {
    for (size_t i = 0; i < shc_n; i++)
        if (shc_all[i].id == id) return &shc_all[i];
    return NULL;
}

static const uint8_t *shc_channel_of(void *store, uint64_t id) {
    return ((shc_channel_fn)NATIVE_AT(shc_b, SHC_CHANNEL))((uint8_t *)store + SHC_CHANNELS, &id);
}

// Which roles a channel's overwrites let in and keep out, and how many people they let in, as
// "<allowed>\t<denied>\t<people>" with role ids between commas
static void shc_who(char *out, size_t n, const uint8_t *ch) {
    const uint8_t *arc = *(const uint8_t *const *)(ch + SHC_CH_OVERWRITES);
    const uint8_t *ow = arc ? *(const uint8_t *const *)(arc + 0x18) : NULL;
    size_t count = arc ? *(const size_t *)(arc + 0x20) : 0, at = 0;
    unsigned people = 0;
    const uint64_t see = 1 << 10;
    out[0] = 0;
    for (int denied = 0; denied < 2; denied++) {
        for (size_t i = 0; i < count; i++) {
            const uint64_t *o = (const uint64_t *)(ow + i * SHC_OW_SIZE);
            if (!(o[1 + denied] & see)) continue;
            if ((uint8_t)o[3]) {
                people += !denied;
                continue;
            }
            if (at + 40 < n)   // room left for the tabs and the count
                at += (size_t)snprintf(out + at, n - at, "%llu,", (unsigned long long)o[0]);
        }
        if (at + 2 < n) at += (size_t)snprintf(out + at, n - at, "\t");
    }
    if (at + 12 < n) snprintf(out + at, n - at, "%u", people);
}

// The names given out, each once and kept: a drawn row may still hold one.
struct shc_name {
    struct shc_name *next;
    size_t len;
    uint64_t arc[];      // the two counts, then the text
};
static struct shc_name *shc_names[256];

static uint64_t *shc_arc(const char *text, size_t len) {
    struct shc_name **bucket = &shc_names[fnv1a((const uint8_t *)text, len) & 255];
    lock(&shc_busy);
    struct shc_name *k = *bucket;
    while (k && (k->len != len || memcmp(k->arc + 2, text, len))) k = k->next;
    if (!k && (k = malloc(sizeof *k + 16 + len))) {
        *k = (struct shc_name){*bucket, len};
        k->arc[0] = SHC_FOREVER;
        k->arc[1] = 1;
        memcpy(k->arc + 2, text, len);
        *bucket = k;
    }
    unlock(&shc_busy);
    return k ? k->arc : NULL;
}

// Fills c for one hidden channel. 0 without memory.
static int shc_describe(struct shc_channel *c, uint64_t id, uint64_t server, const uint8_t *ch) {
    int obfuscated = (*(const uint64_t *)(ch + SHC_CH_FLAGS) & SHC_OBFUSCATED) != 0;
    const uint64_t *arc = *(const uint64_t *const *)(ch + SHC_CH_NAME);
    size_t len = arc ? *(const size_t *)(ch + SHC_CH_NAME + 8) : 0;
    char name[256] = "", who[4096], line[4600];
    if (obfuscated || len + sizeof SHC_MARK > sizeof name) len = 0;
    if (len) memcpy(name, arc + 2, len);
    for (size_t i = 0; i < len; i++)
        if ((unsigned char)name[i] < ' ') name[i] = ' ';
    shc_who(who, sizeof who, ch);
    snprintf(line, sizeof line, "%llu\t%llu\t%u\t%c\t%s\t%s\n", (unsigned long long)id, (unsigned long long)server,
        *(const uint16_t *)(ch + SHC_CH_TYPE), obfuscated ? 'o' : '-', obfuscated ? "\t\t0" : who, name);
    *c = (struct shc_channel){.id = id, .server = server, .line = strdup(line)};
    if (!c->line) return 0;
    if (len) {
        memcpy(name + len, SHC_MARK, sizeof SHC_MARK);
        c->len = len + sizeof SHC_MARK - 1;
        c->name = shc_arc(name, c->len);
        if (!c->name) {
            free(c->line);
            return 0;
        }
    }
    return 1;
}

// Finds the rows Phoenix itself would have left out (found has room for n). 0 if one couldn't be
// noted. A category you can't see is also listed when it has a channel you can; those come right
// after it. Without a lock, as this asks Phoenix.
static int shc_look(void *store, uint64_t server, const uint8_t *rows, size_t n, struct shc_channel *found, size_t *nfound) {
    shc_can_see_fn can_see = (shc_can_see_fn)NATIVE_AT(shc_b, SHC_CAN_SEE);
    for (size_t i = 0; i < n; i++) {
        const uint8_t *row = rows + i * SHC_ROW_SIZE;
        uint64_t id = *(const uint64_t *)(row + SHC_ROW_ID);
        int seen = can_see(store, id);
        if (row[SHC_ROW_CATEGORY])
            for (size_t k = i + 1; !seen && k < n && !rows[k * SHC_ROW_SIZE + SHC_ROW_CATEGORY]; k++)
                seen = can_see(store, *(const uint64_t *)(rows + k * SHC_ROW_SIZE + SHC_ROW_ID));
        if (seen) continue;
        const uint8_t *ch = shc_channel_of(store, id);
        if (!ch || !shc_describe(&found[*nfound], id, server, ch)) return 0;
        ++*nfound;
    }
    return 1;
}

// Puts what list number `list` found of a server in the table. What a list begun later noted stays:
// a channel too many is only not opened, one too few could be asked for. Takes the lines. -1 if
// there's no room, 1 if the table changed.
static int shc_merge(uint64_t server, unsigned list, struct shc_channel *found, size_t n) {
    int changed = 0;
    size_t kept = 0;
    for (size_t i = 0; i < shc_n; i++) {
        struct shc_channel c = shc_all[i];
        if (c.server == server) {
            int later = (int)(c.list - list) > 0;
            size_t k = 0;
            while (k < n && (found[k].id != c.id || !found[k].line)) k++;
            char *old = later ? k < n ? found[k].line : NULL : c.line;   // which of the two goes
            changed |= !later && (k == n || strcmp(found[k].line, c.line));
            if (!later && k < n) {
                c = found[k];
                c.list = list;
            }
            if (k < n) found[k].line = NULL;
            free(old);
            if (!later && k == n) continue;
        }
        shc_all[kept++] = c;
    }
    shc_n = kept;
    for (size_t k = 0; k < n; k++) {
        if (!found[k].line) continue;
        if (shc_n == SHC_MAX) return -1;
        found[k].list = list;
        shc_all[shc_n++] = found[k];
        found[k].line = NULL;
        changed = 1;
    }
    return changed;
}

// The file's text: this Phoenix's pid, then a line per channel.
static char *shc_text(void) {
    size_t size = 32, at;
    for (size_t i = 0; i < shc_n; i++) size += strlen(shc_all[i].line);
    char *text = malloc(size);
    if (!text) return NULL;
    at = (size_t)snprintf(text, size, "%ld\n", (long)getpid());
    for (size_t i = 0; i < shc_n; i++) {
        size_t len = strlen(shc_all[i].line);
        memcpy(text + at, shc_all[i].line, len + 1);
        at += len;
    }
    return text;
}

// Writes the file in one step. 0 if it couldn't.
static int shc_write(const char *path, const char *text) {
    char tmp[520];
    snprintf(tmp, sizeof tmp, "%s.tmp", path);
    FILE *f = fopen(tmp, "w");
    if (!f) return 0;
    fputs(text, f);
    int bad = ferror(f);
    return !fclose(f) && !bad && !rename(tmp, path);
}

// Notes what a list found, in the table and the file. 0 if it couldn't: then none may be listed.
static int shc_note(uint64_t server, unsigned list, struct shc_channel *found, size_t n) {
    char path[512];
    path_of(path, sizeof path, SHC_FILE);
    struct stat st;
    lock(&shc_file_busy);   // until it's written, also for a list that finds everything noted already
    int there = shc_written && !stat(path, &st);
    lock(&shc_busy);
    int changed = shc_merge(server, list, found, n);
    size_t total = shc_n;
    char *text = changed > 0 || (!changed && !there) ? shc_text() : NULL;
    unlock(&shc_busy);
    int ok = changed >= 0 && (text ? shc_write(path, text) : !changed && there);
    free(text);
    shc_written = ok;
    if (!ok) {
        lock(&shc_busy);
        size_t kept = 0;
        for (size_t i = 0; i < shc_n; i++) {
            if (shc_all[i].server == server && shc_all[i].list == list) free(shc_all[i].line);
            else shc_all[kept++] = shc_all[i];
        }
        shc_n = kept;
        unlock(&shc_busy);
    }
    static size_t logged = (size_t)-1;   // the list is made again on every change in it
    if (ok && total != logged) {
        LOG(SHC_NAME ": listed, %zu hidden channels in the servers opened so far\n", total);
        logged = total;
    }
    unlock(&shc_file_busy);
    return ok;
}

// Makes the viewer the server's owner. 0 if nobody is signed in or there's no such server.
static int shc_own(uint8_t *ctx) {
    if (*(uint32_t *)(ctx + SHC_CTX_YOU) != 1 || *(uint64_t *)(ctx + SHC_CTX_HAS_OWNER) == 2) return 0;
    *(uint64_t *)(ctx + SHC_CTX_HAS_OWNER) = 1;
    *(uint64_t *)(ctx + SHC_CTX_OWNER) = *(uint64_t *)(ctx + SHC_CTX_USER);
    *(uint64_t *)(ctx + SHC_CTX_BASE) = SHC_EVERYTHING;
    return 1;
}

// Puts every channel's row in out (Vec: room, items, number) and returns 1, or Phoenix's own list
// and returns 0.
#if SHC_BY_VISIBLE
enum {
    SHC_AS_YOU,
    SHC_AS_OWNER,
    SHC_OWNED
};
THREAD_VAR(int, shc_viewer)   // of the list this thread makes. SHC_OWNED: shc_visible has changed it

// SHC_LIST made the viewer and doesn't look at it again after this
SHC_HOOK void *shc_visible(uint64_t *refs, void *ctx, uint64_t opt, uint64_t channel) {
    if (*shc_viewer() == SHC_AS_OWNER) *shc_viewer() = shc_own(ctx) ? SHC_OWNED : SHC_AS_YOU;
    CALL_OUT(shc_orig_visible, refs, ctx, opt, channel);
    return refs;
}

static int shc_all_rows(uint64_t *out, void *store, uint64_t server, uint64_t opt, uint64_t channel) {
    *shc_viewer() = SHC_AS_OWNER;
    CALL_OUT(shc_orig_list, out, store, server, opt, channel);
    int all = *shc_viewer() == SHC_OWNED;
    *shc_viewer() = SHC_AS_YOU;
    return all;
}
#else
static int shc_all_rows(uint64_t *out, void *store, uint64_t server, uint64_t opt, uint64_t channel) {
    _Alignas(16) uint8_t ctx[SHC_CTX_SIZE];
    ((shc_viewer_fn)NATIVE_AT(shc_b, SHC_VIEWER))(ctx, store, server);
    if (!shc_own(ctx)) {
        shc_orig_list(out, store, server, opt, channel);
        return 0;
    }
    uint64_t refs[3];      // a Vec too
    ((shc_visible_fn)NATIVE_AT(shc_b, SHC_VISIBLE))(refs, ctx, opt, channel);
    uint64_t it[4] = {refs[1], refs[1], refs[0], refs[1] + refs[2] * 16};   // its items in turn: buffer, at, room, end
    ((shc_rows_fn)NATIVE_AT(shc_b, SHC_ROWS))(out, it);
    return 1;
}
#endif

SHC_HOOK void *shc_list(void *out, void *store, uint64_t server, uint64_t opt, uint64_t channel) {
    uintptr_t from = (uintptr_t)__builtin_return_address(0) - (uintptr_t)NATIVE_AT(shc_b, SHC_BUILDER);
    if (from >= shc_b->fn[SHC_BUILDER].len || !*shc_in_sidebar()) {
        CALL_OUT(shc_orig_list, out, store, server, opt, channel);
        return out;
    }
    unsigned list = __atomic_add_fetch(&shc_begun, 1, __ATOMIC_RELAXED);   // before anything is read
    uint64_t rows[3];
    if (!shc_all_rows(rows, store, server, opt, channel)) {
        memcpy(out, rows, sizeof rows);
        return out;
    }
    size_t n = 0;
    struct shc_channel *found = calloc(rows[2] ? rows[2] : 1, sizeof *found);
    int ok = found && shc_look(store, server, (const uint8_t *)rows[1], rows[2], found, &n) &&
        shc_note(server, list, found, n);
    for (size_t i = 0; i < n; i++) free(found[i].line);   // those the table didn't take
    free(found);
    if (!ok) {
        LOG(SHC_NAME ": couldn't note the hidden channels, not listed\n");
        CALL_OUT(shc_orig_list, out, store, server, opt, channel);   // the rows made above are leaked: a rare failure
        return out;
    }
    memcpy(out, rows, sizeof rows);
    return out;
}

SHC_HOOK void *shc_sidebar(void *out, void *store, uint64_t server, uint64_t opt, uint64_t channel, void *x, uint8_t y) {
    ++*shc_in_sidebar();
    CALL_OUT(shc_orig_sidebar, out, store, server, opt, channel, x, y);
    --*shc_in_sidebar();
    return out;
}

SHC_HOOK uint64_t *shc_model(uint64_t *out, void *store, uint64_t x, uint64_t server, void *row, void *y, uint64_t z) {
    CALL_OUT(shc_orig_model, out, store, x, server, row, y, z);
    if (out[0] == SHC_MODEL_NONE) return out;
    lock(&shc_busy);
    const struct shc_channel *c = shc_find(out[SHC_MODEL_ID / 8]);
    uint64_t *marked = c ? c->name : NULL;   // never freed
    size_t len = c ? c->len : 0;
    unlock(&shc_busy);
    if (!marked) return out;
    uint64_t **name = (uint64_t **)&out[SHC_MODEL_NAME / 8];
    __atomic_fetch_sub(&(*name)[0], 1, __ATOMIC_RELEASE);     // the channel holds another, so this is never the last
    __atomic_fetch_add(&marked[0], 1, __ATOMIC_RELAXED);
    *name = marked;
    out[SHC_MODEL_NAME / 8 + 1] = len;
    return out;
}

static void shc_navigate(void *nav, uint64_t channel, int join, void *x, void *cx) {
    lock(&shc_busy);
    int hidden = shc_find(channel) != NULL;
    unlock(&shc_busy);
    if (!hidden) {
        shc_orig_nav(nav, channel, join, x, cx);
        return;
    }
    LOG(SHC_NAME ": a hidden channel, not opened\n");
    char command[40];
    snprintf(command, sizeof command, "about %llu", (unsigned long long)channel);
    panel_request(SHC_NAME, command);
}

#if NATIVE_MAC
ME_X8_STUB(oncord_shc_list_stub, shc_list);
ME_X8_STUB(oncord_shc_visible_stub, shc_visible);
ME_X8_STUB(oncord_shc_sidebar_stub, shc_sidebar);
ME_X8_STUB(oncord_shc_model_stub, shc_model);
#define SHC_DETOUR(name) ((void *)oncord_shc_##name##_stub)
#else
#define SHC_DETOUR(name) ((void *)shc_##name)
#endif

static void shc_install(const struct native_build *b) {
    shc_b = b;
    char path[512];
    path_of(path, sizeof path, SHC_FILE);
    remove(path);   // the last Phoenix's
    if (!native_on(SHC_NAME)) return;   // read at start only
    // The list goes last: without the others it must stay Phoenix's own.
    shc_orig_nav = (shc_nav_fn)native_hook(b, SHC_NAVIGATE, (void *)shc_navigate);
    if (shc_orig_nav) shc_orig_model = (shc_model_fn)native_hook(b, SHC_MODEL, SHC_DETOUR(model));
    if (shc_orig_model) shc_orig_sidebar = (shc_sidebar_fn)native_hook(b, SHC_SIDEBAR, SHC_DETOUR(sidebar));
    int ready = shc_orig_sidebar != NULL;
#if SHC_BY_VISIBLE
    if (ready) shc_orig_visible = (shc_visible_fn)native_hook(b, SHC_VISIBLE, SHC_DETOUR(visible));
    ready = shc_orig_visible != NULL;
#endif
    if (ready) shc_orig_list = (shc_list_fn)native_hook(b, SHC_LIST, SHC_DETOUR(list));
    if (shc_orig_list) LOG(SHC_NAME ": hooked the channel list\n");
    else fprintf(stderr, "[oncord] " SHC_NAME ": couldn't hook the channel list, off\n");
}

NATIVE_PLUGIN(show_hidden_channels, "ShowHiddenChannels", SHC_BUILDS, SHC_NFN, SHC_NDATA, shc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&show_hidden_channels)
