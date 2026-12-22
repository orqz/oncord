// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

#define TT_NAME "TypingTweaks"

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
    int n = snprintf(others, sizeof others, "%zu others", count - 2);
    const struct tt_string three[3] = {names[0], names[1], {0, others, (size_t)(n > 0 ? n : 0)}};
    return CALL_OUT(tt_orig, out, three, 3, intl, vtable);
}

#if NATIVE_MAC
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
    "    b _oncord_tt_text\n");
void oncord_tt_stub(void);
#define TT_DETOUR ((void *)oncord_tt_stub)
#else
#define TT_DETOUR ((void *)tt_text)
#endif

static void tt_install(const struct native_build *b) {
    tt_orig = (tt_text_fn)native_hook(b, TT_TEXT, TT_DETOUR);
    if (!tt_orig) fprintf(stderr, "[oncord] " TT_NAME ": couldn't hook, off\n");
    else LOG(TT_NAME ": names in the typing line for 4+ people\n");
}

NATIVE_PLUGIN(typing_tweaks, "TypingTweaks", TT_BUILDS, TT_NFN, TT_NDATA, tt_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&typing_tweaks)
