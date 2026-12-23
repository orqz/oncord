// SPDX-License-Identifier: GPL-3.0-or-later
// TypingTweaks: with four or more people typing, "**Ana**, **Ben**, and **3 others** are
// typing...".

// typing_line makes the chat's line from a list of names, typing_text the one for a list of
// channels. For more than three we pass a copy with three: the first two and "N others", which is
// always English. The names are text only, so there are no pictures or colours.

#include "native.addr.h"

#define TT_NAME "TypingTweaks"

// A name in typing_line's list: an Arc<str>, whose text comes after two counts.
struct tt_arc {
    uint64_t strong, weak;
    char text[32];
};
struct tt_name {
    const struct tt_arc *arc;
    size_t len;
};
// What typing_line reads of its line is all in here; it never changes it.
struct tt_line {
    size_t cap;
    const struct tt_name *names;
    size_t count;
    uint8_t rest[0x40];
};
typedef void *(*tt_line_fn)(void *out, const struct tt_line *line, void *a, void *b);
static tt_line_fn tt_orig_line;

static size_t tt_others(char *buf, size_t size, size_t count) {
    int n = snprintf(buf, size, "%zu others", count);
    return n > 0 ? (size_t)n : 0;
}

static __attribute__((used)) void *tt_line(void *out, const struct tt_line *line, void *a, void *b) {
    if (line->count <= 3 || !line->names || !native_on(TT_NAME)) return CALL_OUT(tt_orig_line, out, line, a, b);
    struct tt_arc others = {1, 1, ""};
    size_t len = tt_others(others.text, sizeof others.text, line->count - 2);
    const struct tt_name three[3] = {line->names[0], line->names[1], {&others, len}};
    struct tt_line ours = *line;
    ours.names = three;
    ours.count = 3;
    return CALL_OUT(tt_orig_line, out, &ours, a, b);
}

struct tt_string {
    size_t cap;
    const char *ptr;
    size_t len;
};
typedef void *(*tt_text_fn)(void *out, const struct tt_string *names, size_t count, void *intl, const void *vtable);
static tt_text_fn tt_orig;

static void *tt_text(void *out, const struct tt_string *names, size_t count, void *intl, const void *vtable) {
    if (count <= 3 || !names || !native_on(TT_NAME)) return CALL_OUT(tt_orig, out, names, count, intl, vtable);
    char others[32];
    size_t len = tt_others(others, sizeof others, count - 2);
    const struct tt_string three[3] = {names[0], names[1], {0, others, len}};
    return CALL_OUT(tt_orig, out, three, 3, intl, vtable);
}

#if NATIVE_MAC
// arm64: out comes in x8; the stubs move it to the first argument.
__attribute__((used, visibility("hidden"))) void *oncord_tt_text(void *out, const struct tt_string *names, size_t count,
    void *intl, const void *vtable) {
    return tt_text(out, names, count, intl, vtable);
}
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_tt_stub\n"
    "_oncord_tt_stub:\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_tt_text\n"
    ".p2align 2\n"
    ".private_extern _oncord_tt_line_stub\n"
    "_oncord_tt_line_stub:\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _tt_line\n");
void oncord_tt_stub(void);
void oncord_tt_line_stub(void);
#define TT_DETOUR ((void *)oncord_tt_stub)
#define TT_LINE_DETOUR ((void *)oncord_tt_line_stub)
#else
#define TT_DETOUR ((void *)tt_text)
#define TT_LINE_DETOUR ((void *)tt_line)
#endif

static void tt_install(const struct native_build *b) {
    tt_orig_line = (tt_line_fn)native_hook(b, TT_LINE, TT_LINE_DETOUR);
    tt_orig = (tt_text_fn)native_hook(b, TT_TEXT, TT_DETOUR);
    if (!tt_orig_line) fprintf(stderr, "[oncord] " TT_NAME ": couldn't hook, off\n");
    else LOG(TT_NAME ": names in the typing line for 4+ people\n");
}

NATIVE_PLUGIN(typing_tweaks, "TypingTweaks", TT_BUILDS, TT_NFN, TT_NDATA, tt_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&typing_tweaks)
