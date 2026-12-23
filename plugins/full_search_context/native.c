// SPDX-License-Identifier: GPL-3.0-or-later
// FullSearchContext: the menu of a message in the search results gets the entries plugins add to
// message menus.

// FSC_BUILD is hooked as MessageMenuAPI does. No Reply, Edit, Forward, reactions or threads:
// Phoenix runs those on the channel's open chat pane, which a search result doesn't have.

#include "../../preload/native/menu_entries.h"
#include "native.addr.h"

#define FSC_NAME "FullSearchContext"
#define FSC_IN_CHANNEL 0x1f0      // the menu's input: channel id, message id
#define FSC_IN_MESSAGE 0x1e8

static struct me_item_fns fsc_fns;

typedef void *(*fsc_build_fn)(void *out, void *input, void *a, void *b, void *c, void *d, void *e);
static fsc_build_fn fsc_orig_build;

__attribute__((unused)) static void *fsc_build(void *out, void *input, void *a, void *b, void *c, void *d, void *e) {
    // the ids first: the input may be gone once Phoenix returns
    uint64_t channel = 0, message = 0;
    if (input && native_on(FSC_NAME)) {
        mem_read(&channel, (uint8_t *)input + FSC_IN_CHANNEL, sizeof channel);
        mem_read(&message, (uint8_t *)input + FSC_IN_MESSAGE, sizeof message);
    }
    void *r = fsc_orig_build(out, input, a, b, c, d, e);
    if (channel && message) me_add_menu_items((struct me_vec *)out, &fsc_fns, ME_MESSAGE, FSC_NAME, channel, message);
    return r;
}

#define FSC_STR_(x) #x
#define FSC_STR(x) FSC_STR_(x)
#if NATIVE_MAC
// arm64: out in x8, the input in x0, the rest in x1..x5, nothing on the stack. The stub keeps the
// two ids, runs the trampoline with the argument registers untouched, then adds our rows to out.
__attribute__((used, visibility("hidden"))) void *oncord_fsc_orig;
__attribute__((used, visibility("hidden"))) void oncord_fsc_after(void *out, uint64_t channel, uint64_t message) {
    if (channel && message && native_on(FSC_NAME))
        me_add_menu_items((struct me_vec *)out, &fsc_fns, ME_MESSAGE, FSC_NAME, channel, message);
}
// clang-format off: the #if inside the string list would push every line after it right
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_fsc_build_stub\n"
    "_oncord_fsc_build_stub:\n"
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x30]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x30\n"
    "    .cfi_offset w30, -0x28\n"
    "    .cfi_offset w29, -0x30\n"
    "    stp x19, x20, [sp, #0x10]\n"
    "    .cfi_offset w19, -0x20\n"
    "    .cfi_offset w20, -0x18\n"
    "    str x21, [sp, #0x20]\n"
    "    .cfi_offset w21, -0x10\n"
    "    mov x19, x8\n"                     // out
    "    mov x20, #0\n"
    "    mov x21, #0\n"
    "    cbz x0, 1f\n"
    "    ldr x20, [x0, #" FSC_STR(FSC_IN_CHANNEL) "]\n"
    "    ldr x21, [x0, #" FSC_STR(FSC_IN_MESSAGE) "]\n"
    "1:  adrp x16, _oncord_fsc_orig@PAGE\n"
    "    ldr x16, [x16, _oncord_fsc_orig@PAGEOFF]\n"
#if defined(__arm64e__)
    "    blraaz x16\n"                     // the trampoline is a signed pointer there (CODE)
#else
    "    blr x16\n"
#endif
    "    mov x0, x19\n"
    "    mov x1, x20\n"
    "    mov x2, x21\n"
    "    bl _oncord_fsc_after\n"
    "    mov x0, x19\n"
    "    ldr x21, [sp, #0x20]\n"
    "    ldp x19, x20, [sp, #0x10]\n"
    "    ldp x29, x30, [sp], #0x30\n"
    "    ret\n"
    "    .cfi_endproc\n");
// clang-format on
void oncord_fsc_build_stub(void);
#define FSC_DETOUR ((void *)oncord_fsc_build_stub)
#else
#define FSC_DETOUR ((void *)fsc_build)
#endif

static void fsc_install(const struct native_build *b) {
    fsc_fns.props = (void *)NATIVE_AT(b, FSC_PROPS);
    fsc_fns.with_id = (void *)NATIVE_AT(b, FSC_WITH_ID);
    fsc_fns.with_icon = (void *)NATIVE_AT(b, FSC_WITH_ICON);
    fsc_fns.grow = (void *)NATIVE_AT(b, FSC_GROW);
    fsc_orig_build = (fsc_build_fn)native_hook(b, FSC_BUILD, FSC_DETOUR);
#if NATIVE_MAC
    oncord_fsc_orig = (void *)fsc_orig_build;
#endif
    if (!fsc_orig_build) fprintf(stderr, "[oncord] " FSC_NAME ": couldn't hook the search result menu, off\n");
    else LOG(FSC_NAME ": hooked the search result menu\n");
}

NATIVE_PLUGIN(full_search_context, "FullSearchContext", FSC_BUILDS, FSC_NFN, FSC_NDATA, fsc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&full_search_context)
