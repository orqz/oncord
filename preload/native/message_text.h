// SPDX-License-Identifier: GPL-3.0-or-later
// Where Phoenix builds the text a person wrote in a message, the only place its inline pictures are
// sure to be drawn. Not system messages, reply previews, topics or titles.

// mt_hook(b, prep, sites) hooks MA_PREP of mention_avatars/native.addr.h, which says how it was found. Linux and
// macOS: prep(out, context, nodes, count, ...). On Windows that is the generic markup builder, (out, nodes, count,
// ...), and counts only when it returns to one of the two calls in the table's data, `sites` and `sites` + 1.
#ifndef ONCORD_MESSAGE_TEXT_H
#define ONCORD_MESSAGE_TEXT_H

#include "mentions.h"

THREAD_VAR(int, mt_inside)

// Freed once the text is built.
struct mt_extra {
    struct mt_extra *next;
    uint64_t bytes[];
};
__attribute__((unused)) static void *mt_new(struct mt_extra **extra, size_t n) {
    struct mt_extra *e = malloc(sizeof *e + n);
    if (!e) return NULL;
    e->next = *extra;
    *extra = e;
    return e->bytes;
}

// Other nodes than the message has, for this text only: they stay the caller's.
typedef const void *(*mt_nodes_fn)(const void *nodes, uint64_t *count, struct mt_extra **extra);
static mt_nodes_fn mt_nodes_cb;

// at: the words {nodes, count}, changed in place
static struct mt_extra *mt_enter(void **at_) {
    struct mt_extra *extra = NULL;
    ++*mt_inside();
    if (mt_nodes_cb && at_[0] && at_[1]) {
        uint64_t n = (uint64_t)(uintptr_t)at_[1];
        at_[0] = (void *)(uintptr_t)mt_nodes_cb(at_[0], &n, &extra);
        at_[1] = (void *)(uintptr_t)n;
    }
    return extra;
}
static void mt_leave(struct mt_extra *extra) {
    --*mt_inside();
    while (extra) {
        struct mt_extra *next = extra->next;
        free(extra);
        extra = next;
    }
}

#if NATIVE_MAC
// arm64: out in x8, up to eight arguments in x0 .. x7 and one word on the stack, which the stub copies to sp for
// Phoenix's function. `in` gets the saved x0 .. x7 and may change them; `done` gets what it returned.
#define MT_AROUND_STUB(name, orig, in, done) \
    __asm__(".text\n.p2align 2\n.private_extern _" #name "\n_" #name ":\n" \
            "    .cfi_startproc\n    stp x29, x30, [sp, #-0x60]!\n    mov x29, sp\n" \
            "    .cfi_def_cfa w29, 0x60\n    .cfi_offset w30, -0x58\n    .cfi_offset w29, -0x60\n" \
            "    stp x0, x1, [sp, #0x10]\n    stp x2, x3, [sp, #0x20]\n    stp x4, x5, [sp, #0x30]\n" \
            "    stp x6, x7, [sp, #0x40]\n    str x8, [sp, #0x50]\n    add x0, sp, #0x10\n    bl _" #in "\n" \
            "    str x0, [sp, #0x58]\n" \
            "    ldp x0, x1, [sp, #0x10]\n    ldp x2, x3, [sp, #0x20]\n    ldp x4, x5, [sp, #0x30]\n" \
            "    ldp x6, x7, [sp, #0x40]\n    ldr x8, [sp, #0x50]\n" \
            "    ldr x9, [x29, #0x60]\n    sub sp, sp, #0x10\n    str x9, [sp]\n" \
            "    adrp x16, _" #orig "@PAGE\n    ldr x16, [x16, _" #orig "@PAGEOFF]\n" \
            "    blr x16\n    add sp, sp, #0x10\n    str x0, [sp, #0x10]\n    ldr x0, [sp, #0x58]\n    bl _" #done "\n" \
            "    ldr x0, [sp, #0x10]\n    ldp x29, x30, [sp], #0x60\n    ret\n    .cfi_endproc\n"); \
    void name(void);
__attribute__((used, visibility("hidden"))) void *oncord_mt_orig;
__attribute__((used, visibility("hidden"))) void *oncord_mt_in(void **x) { return mt_enter(x + 1); }
__attribute__((used, visibility("hidden"))) void oncord_mt_out(void *extra) { mt_leave(extra); }
MT_AROUND_STUB(oncord_mt_stub, oncord_mt_orig, oncord_mt_in, oncord_mt_out)
#define MT_DETOUR ((void *)oncord_mt_stub)
#else
static mn_fwd_fn mt_orig;
#if NATIVE_WINDOWS
static uintptr_t mt_sites[2];
#endif
static void *mt_prep(MN_PARAMS) {
#if NATIVE_WINDOWS
    uintptr_t from = (uintptr_t)__builtin_return_address(0);
    if (from != mt_sites[0] && from != mt_sites[1]) return mt_orig(MN_PASS);
    void *text[2] = {a1, a2};
    struct mt_extra *extra = mt_enter(text);
    a1 = text[0];
    a2 = text[1];
#else
    void *text[2] = {a2, a3};
    struct mt_extra *extra = mt_enter(text);
    a2 = text[0];
    a3 = text[1];
#endif
    void *r = mt_orig(MN_PASS);
    mt_leave(extra);
    return r;
}
#define MT_DETOUR ((void *)mt_prep)
#endif

static int mt_hook(const struct native_build *b, int i_prep, int i_sites) {
    static int in;
    if (in) return 0;
#if NATIVE_WINDOWS
    if (!b->data[i_sites].addr || !b->data[i_sites + 1].addr) return -1;
    for (int i = 0; i < 2; i++) mt_sites[i] = base + b->data[i_sites + i].addr + b->data[i_sites + i].len;
#else
    (void)i_sites;
#endif
    void *orig = native_hook(b, i_prep, MT_DETOUR);
#if NATIVE_MAC
    oncord_mt_orig = RAW(orig);   // the stub calls it with a plain blr
#else
    mt_orig = (mn_fwd_fn)orig;
#endif
    in = orig != NULL;
    LOG("message text: %s\n", in ? "hooked" : "couldn't hook");
    return in ? 0 : -1;
}

#endif
