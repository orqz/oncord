// SPDX-License-Identifier: GPL-3.0-or-later
// MessageLogger's looks: a deleted message in red (text or row, deleteStyle), earlier versions of
// an edited one darker than the text. native-message-logger.txt:
//     message id<TAB>channel id<TAB>flags<TAB>number of old versions
// Flags: d (deleted), h (its highlight is off), - (none). plugin.py puts the old versions above the
// text as subtext lines, each ending in "(edited)".

// Text: MLOG_PREP turns a message's markup into one string and a list of runs, all through
// MLOG_PUSH, and MLOG_COLOR gives a run its colour when the row is drawn. So PREP says which
// message it is, PUSH gets a style whose custom colour is a mark of ours, and COLOR answers for the
// mark. Phoenix keeps the prepared message until something in it is different, hence the flag
// plugin.py adds (LOOKS).

// Red row: MessageRow's render hands every row to MLOG_BACK with an optional background.

// collapseDeleted: Phoenix folds messages in a row with the same "why hidden" value. MLOG_KIND says
// "blocked" for ours; MLOG_GROUP and MLOG_FOLDED note the group before MLOG_LABEL makes its text.

// native-message-logger-active gets this Phoenix's pid once the hooks are in, 0 if they couldn't.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"          // and chat_pane.h

#define MLOG_NAME "MessageLogger"

// ---------------------------------------------------------------- the file

enum {
    MLOG_DELETED = 1,
    MLOG_NO_HIGHLIGHT = 2
};

struct mlog_entry {
    uint64_t id;                  // 0: empty
    uint32_t flags, old;
};
// Messages are prepared on more than one thread: see struct nf_file.
struct mlog_table {
    struct nf_data file;
    size_t mask;
    struct mlog_entry slots[];
};
static char mlog_path[512];

static struct nf_data *mlog_parse(FILE *f, const struct nf_data *was) {
    (void)was;
    size_t slots = nf_slots(nf_lines(f));
    struct mlog_table *t = calloc(1, sizeof *t + slots * sizeof *t->slots);
    if (!t) return NULL;
    t->mask = slots - 1;
    char line[128];
    size_t used = 0;
    while (used < slots / 2 && fgets(line, sizeof line, f)) {
        char *end;
        uint64_t id = strtoull(line, &end, 10);
        if (!id || *end != '\t') continue;
        const char *flags = strchr(end + 1, '\t');
        const char *old = flags ? strchr(flags + 1, '\t') : NULL;
        if (!old) continue;
        struct mlog_entry e = {id, 0, 0};
        for (const char *c = flags + 1; c < old; c++)
            e.flags |= *c == 'd' ? MLOG_DELETED : *c == 'h' ? MLOG_NO_HIGHLIGHT
                                                            : 0;
        unsigned long long n = strtoull(old + 1, NULL, 10);
        e.old = n > 1000 ? 1000 : (uint32_t)n;
        size_t i = (size_t)(NF_HASH(id) >> 17) & t->mask;
        while (t->slots[i].id && t->slots[i].id != id) i = (i + 1) & t->mask;
        used += !t->slots[i].id;
        t->slots[i] = e;
    }
    return &t->file;
}
static struct nf_file mlog_file = {.path = mlog_path, .parse = mlog_parse};

// What the file says about message `id` (all 0: nothing). Any thread.
static struct mlog_entry mlog_get(uint64_t id) {
    struct mlog_entry e = {0};
    nf_enter();
    const struct mlog_table *t = (const struct mlog_table *)nf_get(&mlog_file);
    if (t && id)
        for (size_t i = (size_t)(NF_HASH(id) >> 17) & t->mask; t->slots[i].id && !e.id; i = (i + 1) & t->mask)
            if (t->slots[i].id == id) e = t->slots[i];
    nf_leave();
    return e;
}

static int mlog_rows;             // the row hook is in; without it "overlay" is red text too
static int mlog_overlay(void) {
    const char *v = native_setting(MLOG_NAME, "deleteStyle", NULL);
    return mlog_rows && v && !strcmp(v, "overlay");
}

// Deleted, and its highlight not switched off.
static int mlog_red(struct mlog_entry e) {
    return (e.flags & (MLOG_DELETED | MLOG_NO_HIGHLIGHT)) == MLOG_DELETED;
}

// ---------------------------------------------------------------- marking the text

// A run's style (0x60 bytes): its custom colour, an Option<u32> 0xRRGGBB
#define MLOG_STYLE 0x60
#define MLOG_S_TAG 0x20
#define MLOG_S_RGB 0x24
#define MLOG_S_PILL 0x28          // u32: a mention's look, -1 none
#define MLOG_S_SUBTEXT 0x4d       // u8: a "-# " line
#define MLOG_S_SPECIAL 0x57       // u8: a chip with colours of its own
// Our marks: a colour Phoenix never has (its own are 0xRRGGBB), near ours should anything else read
// it
#define MLOG_RED 0xf04747u
#define MLOG_MARK_RED 0x5a000000u
#define MLOG_MARK_OLD 0x5b000000u
#define MLOG_MARK_OLD_RED 0x5c000000u
#define MLOG_M_ID 0x1e8           // Message: its id

struct mlog_text {
    int red;
    uint32_t old;                 // earlier versions still to come
};
#define MLOG_DEPTH 8              // preparations inside one another
struct mlog_inside {
    int depth;
    struct mlog_text text[MLOG_DEPTH];
};
THREAD_VAR(struct mlog_inside, mlog_inside)

static void mlog_enter(const void *message) {
    struct mlog_text t = {0};
    if (message && native_on(MLOG_NAME)) {
        struct mlog_entry e = mlog_get(*(const uint64_t *)((const uint8_t *)message + MLOG_M_ID));
        t.red = mlog_red(e) && !mlog_overlay();
        t.old = e.old;
    }
    struct mlog_inside *in = mlog_inside();
    if (in->depth >= 0 && in->depth < MLOG_DEPTH) in->text[in->depth] = t;
    in->depth++;
}
static void mlog_leave(void) { mlog_inside()->depth--; }

static int mlog_blank(const char *s, size_t n) {
    while (n && (*s == ' ' || *s == '\n')) {
        s++;
        n--;
    }
    return !n;
}

// The mark for this piece of text, 0 for none. The earlier versions are the subtext the message
// starts with, up to the last "(edited)".
static uint32_t mlog_mark(struct mlog_text *t, const char *s, size_t n, const uint8_t *style) {
    static const char END[] = "(edited)";
    int old = 0;
    if (t->old && !mlog_blank(s, n)) {
        old = style[MLOG_S_SUBTEXT] != 0;
        if (!old) t->old = 0;
        else if (n >= sizeof END - 1 && !memcmp(s + n - (sizeof END - 1), END, sizeof END - 1)) t->old--;
    }
    return old ? (t->red ? MLOG_MARK_OLD_RED : MLOG_MARK_OLD) : t->red ? MLOG_MARK_RED
                                                                       : 0;
}

typedef void (*mlog_push_fn)(void *builder, const char *s, size_t n, const uint8_t *style);
static mlog_push_fn mlog_orig_push;

static void mlog_push(void *builder, const char *s, size_t n, const uint8_t *style) {
    struct mlog_inside *in = mlog_inside();
    if (in->depth > 0 && in->depth <= MLOG_DEPTH && s && style) {
        uint32_t mark = mlog_mark(&in->text[in->depth - 1], s, n, style);
        uint32_t tag, pill;
        memcpy(&tag, style + MLOG_S_TAG, 4);
        memcpy(&pill, style + MLOG_S_PILL, 4);
        // an old version's role colours stay
        if (mark && pill == UINT32_MAX && !style[MLOG_S_SPECIAL] && !(mark == MLOG_MARK_OLD && (tag & 1))) {
            _Alignas(16) uint8_t ours[MLOG_STYLE];
            memcpy(ours, style, sizeof ours);
            tag = 1;
            mark |= mark == MLOG_MARK_OLD ? 0x9b9ca3u : MLOG_RED;
            memcpy(ours + MLOG_S_TAG, &tag, 4);
            memcpy(ours + MLOG_S_RGB, &mark, 4);
            mlog_orig_push(builder, s, n, ours);   // copies the style
            return;
        }
    }
    mlog_orig_push(builder, s, n, style);
}

// ---------------------------------------------------------------- the colour

// CSS brightness(80%) on an Hsla.
static void mlog_darken(float c[4]) {
    float l = c[2] * 0.8f;
    float was = c[2] < 0.5f ? 2.0f * c[2] : 2.0f - 2.0f * c[2];
    float now = l < 0.5f ? 2.0f * l : 2.0f - 2.0f * l;
    if (now > 0.0f) c[1] = c[1] * was * 0.8f / now;
    c[2] = l;
}

typedef void *(*mlog_color_fn)(float *out, const void *theme, const void *flags, const float *inherited,
    const uint8_t *style);
static mlog_color_fn mlog_orig_color;

static void *mlog_color(float *out, const void *theme, const void *flags, const float *inherited,
    const uint8_t *style) {
    uint32_t tag, rgb;
    memcpy(&tag, style + MLOG_S_TAG, 4);
    memcpy(&rgb, style + MLOG_S_RGB, 4);
    uint32_t mark = rgb & 0xff000000u;
    if (!(tag & 1) || (mark != MLOG_MARK_RED && mark != MLOG_MARK_OLD && mark != MLOG_MARK_OLD_RED))
        return CALL_OUT(mlog_orig_color, out, theme, flags, inherited, style);
    _Alignas(16) uint8_t plain[MLOG_STYLE];
    memcpy(plain, style, sizeof plain);
    memset(plain + MLOG_S_TAG, 0, 4);
    void *r = CALL_OUT(mlog_orig_color, out, theme, flags, inherited, plain);
    if (mark != MLOG_MARK_OLD) {
        float a = out[3];
        cr_hsla(MLOG_RED << 8 | 0xff, out);
        out[3] = a;
    }
    if (mark != MLOG_MARK_RED) mlog_darken(out);
    return r;
}

// ---------------------------------------------------------------- the row

#define MLOG_ROW_RED 0xf0474726u  // 15%
struct mlog_back {
    const void *ptr;
    uint32_t on, back, bar;       // 0xRRGGBBAA; the bar at the row's left
};
typedef void *(*mlog_back_fn)(void *node, const struct mlog_back *b);
static mlog_back_fn mlog_orig_back;

// The background for the row of message `id`; a mention keeps its bar.
static struct mlog_back mlog_row_back(struct mlog_back b, uint64_t id) {
    if (id && native_on(MLOG_NAME) && mlog_overlay() && mlog_red(mlog_get(id))) {
        if (b.on != 1) b.bar = MLOG_ROW_RED & 0xffffff00u;   // see-through
        b.on = 1;
        b.back = MLOG_ROW_RED;
    }
    return b;
}
static void *mlog_back(void *node, const struct mlog_back *b) {
    struct mlog_back ours = mlog_row_back(*b, cp_row);
    return mlog_orig_back(node, &ours);
}
static int mlog_event(void *window, uint8_t *event, void *app) {   // chat_pane.h wants one; takes nothing
    (void)window;
    (void)event;
    (void)app;
    return 0;
}

// ---------------------------------------------------------------- deleted messages folded away

enum {                            // why a message is hidden
    MLOG_BLOCKED = 1,
    MLOG_SHOWN = 0xff
};
#define MLOG_M_TYPE 0x2ab
#define MLOG_T_NEVER 0x18         // Phoenix never puts this type in a group

static int mlog_folds;            // all four hooks are in
static int mlog_fold(uint64_t id) {
    if (!mlog_folds || !id || !native_on(MLOG_NAME)) return 0;
    const char *v = native_setting(MLOG_NAME, "collapseDeleted", "bool");
    return v && v[0] == '1' && (mlog_get(id).flags & MLOG_DELETED);
}

typedef uint32_t (*mlog_kind_fn)(void *store, const uint8_t *message, uint32_t in_server);
static mlog_kind_fn mlog_orig_kind;
static uint32_t mlog_kind(void *store, const uint8_t *message, uint32_t in_server) {
    uint32_t kind = mlog_orig_kind(store, message, in_server);
    if ((kind & 0xff) != MLOG_SHOWN || message[MLOG_M_TYPE] == MLOG_T_NEVER) return kind;
    return mlog_fold(*(const uint64_t *)(message + MLOG_M_ID)) ? MLOG_BLOCKED : kind;
}

// The group whose text comes next on this thread.
struct mlog_group {
    uint64_t first, count;        // its first message's id
    uint8_t kind;
};
THREAD_VAR(struct mlog_group, mlog_next)
static void mlog_see(const struct mlog_group *g) { *mlog_next() = *g; }

struct mlog_label {               // the start of what MLOG_LABEL returns, all of it 'static
    const char *key;
    size_t key_len;
    const char *fallback;         // used when no translation has the key
    size_t fallback_len;
};
static void mlog_relabel(struct mlog_label *out, uint8_t kind, uint64_t count) {
    static const char KEY[] = "ONCORD_DELETED_MESSAGE_COUNT";
    static const char TEXT[] = "{count, plural, one {# deleted message} other {# deleted messages}}";
    struct mlog_group g = *mlog_next();
    mlog_next()->first = 0;
    if (kind != MLOG_BLOCKED || g.kind != kind || g.count != count || !mlog_fold(g.first)) return;
    *out = (struct mlog_label){KEY, sizeof KEY - 1, TEXT, sizeof TEXT - 1};
}

// ---------------------------------------------------------------- the detours

#if NATIVE_MAC
// arm64: prep(out: x8, message: x0, .. x7, a float in s0, five words on the stack). The stub keeps
// all of them and copies the stack's words (six, to stay aligned).
__attribute__((used, visibility("hidden"))) void *oncord_mlog_orig_prep;
__attribute__((used, visibility("hidden"))) void oncord_mlog_enter(const void *message) { mlog_enter(message); }
__attribute__((used, visibility("hidden"))) void oncord_mlog_leave(void) { mlog_leave(); }
__asm__(".text\n.p2align 2\n.private_extern _oncord_mlog_prep_stub\n_oncord_mlog_prep_stub:\n"
        "    .cfi_startproc\n    stp x29, x30, [sp, #-0x70]!\n    mov x29, sp\n"
        "    .cfi_def_cfa w29, 0x70\n    .cfi_offset w30, -0x68\n    .cfi_offset w29, -0x70\n"
        "    stp x0, x1, [sp, #0x10]\n    stp x2, x3, [sp, #0x20]\n    stp x4, x5, [sp, #0x30]\n"
        "    stp x6, x7, [sp, #0x40]\n    str x8, [sp, #0x50]\n    str d0, [sp, #0x58]\n"
        "    bl _oncord_mlog_enter\n"
        "    ldp x9, x10, [x29, #0x70]\n    ldp x11, x12, [x29, #0x80]\n    ldp x13, x14, [x29, #0x90]\n"
        "    ldp x0, x1, [sp, #0x10]\n    ldp x2, x3, [sp, #0x20]\n    ldp x4, x5, [sp, #0x30]\n"
        "    ldp x6, x7, [sp, #0x40]\n    ldr x8, [sp, #0x50]\n    ldr d0, [sp, #0x58]\n"
        "    sub sp, sp, #0x30\n    stp x9, x10, [sp]\n    stp x11, x12, [sp, #0x10]\n    stp x13, x14, [sp, #0x20]\n"
        "    adrp x16, _oncord_mlog_orig_prep@PAGE\n    ldr x16, [x16, _oncord_mlog_orig_prep@PAGEOFF]\n"
        "    blr x16\n    add sp, sp, #0x30\n    str x0, [sp, #0x10]\n    bl _oncord_mlog_leave\n"
        "    ldr x0, [sp, #0x10]\n    ldp x29, x30, [sp], #0x70\n    ret\n    .cfi_endproc\n");
void oncord_mlog_prep_stub(void);
// color(out: x8, theme: x0, flags: x1, inherited: x2, style: x3)
__attribute__((used, visibility("hidden"))) void *oncord_mlog_color(float *out, const void *theme,
    const void *flags, const float *inherited, const uint8_t *style) {
    return mlog_color(out, theme, flags, inherited, style);
}
__asm__(".text\n.p2align 2\n.private_extern _oncord_mlog_color_stub\n_oncord_mlog_color_stub:\n"
        "    mov x4, x3\n    mov x3, x2\n    mov x2, x1\n    mov x1, x0\n    mov x0, x8\n    b _oncord_mlog_color\n");
void oncord_mlog_color_stub(void);
// group(group: x0, ...) and folded(self: x0, props: x1, ...), out in x8: look at the group, then go
// on with everything as it was
__attribute__((used, visibility("hidden"))) void *oncord_mlog_orig_group, *oncord_mlog_orig_folded;
__attribute__((used, visibility("hidden"))) void oncord_mlog_see(const uint8_t *g) {
    mlog_see((const struct mlog_group *)g);
}
#define MLOG_SEE_STUB(name, group) \
    __asm__(".text\n.p2align 2\n.private_extern _oncord_mlog_" name "_stub\n_oncord_mlog_" name "_stub:\n" \
            "    .cfi_startproc\n    stp x29, x30, [sp, #-0x70]!\n    mov x29, sp\n" \
            "    .cfi_def_cfa w29, 0x70\n    .cfi_offset w30, -0x68\n    .cfi_offset w29, -0x70\n" \
            "    stp x0, x1, [sp, #0x10]\n    stp x2, x3, [sp, #0x20]\n    stp x4, x5, [sp, #0x30]\n" \
            "    stp x6, x7, [sp, #0x40]\n    str x8, [sp, #0x50]\n    stp d0, d1, [sp, #0x58]\n" \
            "    add x0, " group "\n    bl _oncord_mlog_see\n" \
            "    ldp x0, x1, [sp, #0x10]\n    ldp x2, x3, [sp, #0x20]\n    ldp x4, x5, [sp, #0x30]\n" \
            "    ldp x6, x7, [sp, #0x40]\n    ldr x8, [sp, #0x50]\n    ldp d0, d1, [sp, #0x58]\n" \
            "    ldp x29, x30, [sp], #0x70\n" \
            "    .cfi_def_cfa wsp, 0\n    .cfi_restore w30\n    .cfi_restore w29\n" \
            "    adrp x16, _oncord_mlog_orig_" name "@PAGE\n    ldr x16, [x16, _oncord_mlog_orig_" name "@PAGEOFF]\n" \
            "    br x16\n    .cfi_endproc\n")
MLOG_SEE_STUB("group", "x0, #8");
MLOG_SEE_STUB("folded", "x1, #0x10");
void oncord_mlog_group_stub(void);
void oncord_mlog_folded_stub(void);
// label(out: x8, kind: w0, count: x1, authors: x2, how many: x3)
__attribute__((used, visibility("hidden"))) void *oncord_mlog_orig_label;
__attribute__((used, visibility("hidden"))) void oncord_mlog_relabel(void *out, uint32_t kind, uint64_t count) {
    mlog_relabel(out, (uint8_t)kind, count);
}
__asm__(".text\n.p2align 2\n.private_extern _oncord_mlog_label_stub\n_oncord_mlog_label_stub:\n"
        "    .cfi_startproc\n    stp x29, x30, [sp, #-0x30]!\n    mov x29, sp\n"
        "    .cfi_def_cfa w29, 0x30\n    .cfi_offset w30, -0x28\n    .cfi_offset w29, -0x30\n"
        "    stp x8, x0, [sp, #0x10]\n    str x1, [sp, #0x20]\n"
        "    adrp x16, _oncord_mlog_orig_label@PAGE\n    ldr x16, [x16, _oncord_mlog_orig_label@PAGEOFF]\n"
        "    blr x16\n    ldp x0, x1, [sp, #0x10]\n    ldr x2, [sp, #0x20]\n    bl _oncord_mlog_relabel\n"
        "    ldp x29, x30, [sp], #0x30\n    ret\n    .cfi_endproc\n");
void oncord_mlog_label_stub(void);
#define MLOG_GROUP_DETOUR ((void *)oncord_mlog_group_stub)
#define MLOG_FOLDED_DETOUR ((void *)oncord_mlog_folded_stub)
#define MLOG_LABEL_DETOUR ((void *)oncord_mlog_label_stub)
#define MLOG_PREP_DETOUR ((void *)oncord_mlog_prep_stub)
#define MLOG_COLOR_DETOUR ((void *)oncord_mlog_color_stub)
#else
// prep(out, message, ...): 15 words on Windows, its float among those on the stack; on Linux 14
// words and the float in xmm0
#if NATIVE_WINDOWS
#define MLOG_PARAMS CR_PARAMS, void *a14, void *a15
#define MLOG_PASS CR_PASS, a14, a15
#else
#define MLOG_PARAMS float f0, CR_PARAMS
#define MLOG_PASS f0, CR_PASS
#endif
typedef void *(*mlog_prep_fn)(MLOG_PARAMS);
static mlog_prep_fn mlog_orig_prep;
static void *mlog_prep(MLOG_PARAMS) {
    mlog_enter(a1);
    void *r = mlog_orig_prep(MLOG_PASS);
    mlog_leave();
    return r;
}
// group(out, group, messages, how many)
typedef void *(*mlog_group_fn)(void *out, const uint8_t *group, void *messages, size_t n);
static mlog_group_fn mlog_orig_group;
static void *mlog_group(void *out, const uint8_t *group, void *messages, size_t n) {
    mlog_see((const struct mlog_group *)(group + 8));   // the first message's place is before it
    return mlog_orig_group(out, group, messages, n);
}
// folded(out, self, props, ...): the row of a folded group; its props start with the authors
typedef void *(*mlog_folded_fn)(void *out, void *self, const uint8_t *props, void *a, void *b, void *c);
static mlog_folded_fn mlog_orig_folded;
static void *mlog_folded(void *out, void *self, const uint8_t *props, void *a, void *b, void *c) {
    mlog_see((const struct mlog_group *)(props + 0x10));
    return mlog_orig_folded(out, self, props, a, b, c);
}
typedef void *(*mlog_label_fn)(void *out, uint32_t kind, uint64_t count, void *authors, size_t n);
static mlog_label_fn mlog_orig_label;
static void *mlog_label(void *out, uint32_t kind, uint64_t count, void *authors, size_t n) {
    void *r = mlog_orig_label(out, kind, count, authors, n);
    mlog_relabel(out, (uint8_t)kind, count);
    return r;
}
#define MLOG_GROUP_DETOUR ((void *)mlog_group)
#define MLOG_FOLDED_DETOUR ((void *)mlog_folded)
#define MLOG_LABEL_DETOUR ((void *)mlog_label)
#define MLOG_PREP_DETOUR ((void *)mlog_prep)
#define MLOG_COLOR_DETOUR ((void *)mlog_color)
#endif

static void mlog_say_active(int pid) {
    char path[512];
    cr_path(path, sizeof path, "native-message-logger-active");
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "%d\n", pid);
    fclose(f);
}

static void mlog_install_fold(const struct native_build *b) {
    void *label = native_hook(b, MLOG_LABEL, MLOG_LABEL_DETOUR);
#if NATIVE_MAC
    oncord_mlog_orig_label = RAW(label);
    void *group = label ? native_hook(b, MLOG_GROUP, MLOG_GROUP_DETOUR) : NULL;
    oncord_mlog_orig_group = RAW(group);
    void *folded = group ? native_hook(b, MLOG_FOLDED, MLOG_FOLDED_DETOUR) : NULL;
    oncord_mlog_orig_folded = RAW(folded);
#else
    mlog_orig_label = (mlog_label_fn)label;
    void *group = label ? native_hook(b, MLOG_GROUP, MLOG_GROUP_DETOUR) : NULL;
    mlog_orig_group = (mlog_group_fn)group;
    void *folded = group ? native_hook(b, MLOG_FOLDED, MLOG_FOLDED_DETOUR) : NULL;
    mlog_orig_folded = (mlog_folded_fn)folded;
#endif
    // the one that folds goes in last, when the others can name the group
#if NATIVE_LINUX   // its first call comes too early for a plain hook
    const struct native_start *s = &b->start[MLOG_KIND];
    if (folded) mlog_orig_kind = (mlog_kind_fn)hook_call(NATIVE_AT(b, MLOG_KIND), s->p, s->n, (void *)mlog_kind);
#else
    if (folded) mlog_orig_kind = (mlog_kind_fn)native_hook(b, MLOG_KIND, (void *)mlog_kind);
#endif
    mlog_folds = mlog_orig_kind != NULL;
    if (!mlog_folds) fprintf(stderr, "[oncord] " MLOG_NAME ": couldn't hook the groups, nothing collapsed\n");
}

static void mlog_install(const struct native_build *b) {
    cr_path(mlog_path, sizeof mlog_path, "native-message-logger.txt");
    if (!cp_install(b, mlog_event)) mlog_orig_back = (mlog_back_fn)native_hook(b, MLOG_BACK, (void *)mlog_back);
    mlog_rows = mlog_orig_back != NULL;
    if (!mlog_rows) fprintf(stderr, "[oncord] " MLOG_NAME ": couldn't hook the rows, no red background\n");
    mlog_install_fold(b);
    // the last one makes the marks, so it only goes in when the others did
    mlog_orig_color = (mlog_color_fn)native_hook(b, MLOG_COLOR, MLOG_COLOR_DETOUR);
    mlog_orig_push = mlog_orig_color ? (mlog_push_fn)native_hook(b, MLOG_PUSH, (void *)mlog_push) : NULL;
    void *prep = mlog_orig_push ? native_hook(b, MLOG_PREP, MLOG_PREP_DETOUR) : NULL;
#if NATIVE_MAC
    oncord_mlog_orig_prep = RAW(prep);   // the stub calls it with a plain blr
#else
    mlog_orig_prep = (mlog_prep_fn)prep;
#endif
    if (!prep) fprintf(stderr, "[oncord] " MLOG_NAME ": couldn't hook the text, no red\n");
    else LOG(MLOG_NAME ": deleted and edited text\n");
    mlog_say_active(prep ? (int)getpid() : 0);
}

NATIVE_PLUGIN(message_logger, "MessageLogger", MLOG_BUILDS, MLOG_NFN, MLOG_NDATA, mlog_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&message_logger)
