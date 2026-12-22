// SPDX-License-Identifier: GPL-3.0-or-later

#include "../../preload/native/menu_entries.h"
#include "native.addr.h"

#define MM_NAME "MessageMenuAPI"
#define MM_IN_CHANNEL 0x90        // the builder's input: channel id, message id
#define MM_IN_MESSAGE 0x98
#define MM_STR_(x) #x
#define MM_STR(x) MM_STR_(x)

static struct me_item_fns mm_fns;

#if NATIVE_WINDOWS
typedef uint64_t mm_f32;
#else
typedef float mm_f32;
#endif
typedef void *(*mm_build_fn)(void *out, void *input, void *a, void *b, mm_f32 f, void *c, void *d);
static mm_build_fn mm_orig_build;

__attribute__((unused)) static void *mm_build(void *out, void *input, void *a, void *b, mm_f32 f, void *c,
    void *d) {
    // the ids first: Phoenix takes the input by value and is done with it when it returns
    uint64_t channel = input ? *(uint64_t *)((uint8_t *)input + MM_IN_CHANNEL) : 0;
    uint64_t message = input ? *(uint64_t *)((uint8_t *)input + MM_IN_MESSAGE) : 0;
    void *r = mm_orig_build(out, input, a, b, f, c, d);
    if (channel && message) me_add_menu_items((struct me_vec *)out, &mm_fns, ME_MESSAGE, MM_NAME, channel, message);
    return r;
}

#if NATIVE_MAC
// arm64: out in x8, input in x0, the f32 in s0, nothing on the stack. The stub
// keeps the two ids, calls Phoenix's builder with every argument register as it
// came, then adds our rows to out.
__attribute__((used, visibility("hidden"))) void *oncord_mm_orig;
__attribute__((used, visibility("hidden"))) void oncord_mm_after(void *out, uint64_t channel, uint64_t message) {
    if (channel && message) me_add_menu_items((struct me_vec *)out, &mm_fns, ME_MESSAGE, MM_NAME, channel, message);
}
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_mm_build_stub\n"
    "_oncord_mm_build_stub:\n"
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
    "    ldr x20, [x0, #" MM_STR(MM_IN_CHANNEL) "]\n"
                                                "    ldr x21, [x0, #" MM_STR(MM_IN_MESSAGE) "]\n"
                                                                                            "1:  adrp x16, _oncord_mm_orig@PAGE\n"
                                                                                            "    ldr x16, [x16, _oncord_mm_orig@PAGEOFF]\n"
#if defined(__arm64e__)
                                                                                            "    blraaz x16\n"                     // the trampoline is a signed pointer there (CODE)
#else
                                                                                            "    blr x16\n"
#endif
                                                                                            "    mov x0, x19\n"
                                                                                            "    mov x1, x20\n"
                                                                                            "    mov x2, x21\n"
                                                                                            "    bl _oncord_mm_after\n"
                                                                                            "    mov x0, x19\n"
                                                                                            "    ldr x21, [sp, #0x20]\n"
                                                                                            "    ldp x19, x20, [sp, #0x10]\n"
                                                                                            "    ldp x29, x30, [sp], #0x30\n"
                                                                                            "    ret\n"
                                                                                            "    .cfi_endproc\n");
void oncord_mm_build_stub(void);
#define MM_DETOUR ((void *)oncord_mm_build_stub)
#else
#define MM_DETOUR ((void *)mm_build)
#endif

static void mm_install(const struct native_build *b) {
    mm_fns.props = (void *)NATIVE_AT(b, MM_PROPS);
    mm_fns.with_id = (void *)NATIVE_AT(b, MM_WITH_ID);
    mm_fns.with_icon = (void *)NATIVE_AT(b, MM_WITH_ICON);
    mm_fns.grow = (void *)NATIVE_AT(b, MM_GROW);
    mm_orig_build = (mm_build_fn)native_hook(b, MM_BUILD, MM_DETOUR);
#if NATIVE_MAC
    oncord_mm_orig = (void *)mm_orig_build;
#endif
    if (!mm_orig_build) fprintf(stderr, "[oncord] " MM_NAME ": couldn't hook the message menu, off\n");
    else LOG(MM_NAME ": hooked the message menu\n");
}

NATIVE_PLUGIN(message_menu_api, "MessageMenuAPI", MM_BUILDS, MM_NFN, MM_NDATA, mm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&message_menu_api)
