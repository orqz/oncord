// SPDX-License-Identifier: GPL-3.0-or-later

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

// The owner byte's offset in each row's props, in FC_ROW order (native.addr.h)
static const uint16_t FC_OWNER_AT[FC_NFN] = {
#if NATIVE_LINUX
    0x28e,
    0x29e,
    0x29e,
    0x29e,
#elif NATIVE_WINDOWS
    0x29e,
    0x29e,
    0x28e,
    0x29e,
#else
    0x29e,
    0x29e,
    0x28e,
    0x29e,
#endif
};

#define FC_USER_BEFORE 0x2e    // the user id, this far before the owner byte

static struct cr_table *fc_file;
static void *fc_orig[FC_NFN];

static void fc_mark(uint8_t *props, unsigned at, uint64_t (*owner_of)(uint64_t)) {
    uint64_t tag, server, user;
    if (!props || at < FC_USER_BEFORE) return;
    memcpy(&tag, props, 8);
    memcpy(&server, props + 8, 8);
    memcpy(&user, props + at - FC_USER_BEFORE, 8);
    if (tag != 1 || !server || !user || props[at]) return;
    uint64_t owner = owner_of(server);
    if (owner && owner == user) props[at] = 1;
}

static uint64_t fc_owner_of(uint64_t server) {
    const char *s = cr_get(fc_file, server);
    if (!s) return 0;
    uint64_t v = 0;
    for (; *s >= '0' && *s <= '9'; s++) v = v * 10 + (uint64_t)(*s - '0');
    return *s ? 0 : v;
}

static void fc_before(int i, uint8_t *props) {
    if (native_on("ForceOwnerCrown")) fc_mark(props, FC_OWNER_AT[i], fc_owner_of);
}

#if NATIVE_MAC
__attribute__((used, visibility("hidden"))) void oncord_fc_before(int i, uint8_t *props) { fc_before(i, props); }
__attribute__((used, visibility("hidden"))) void *oncord_fc_orig[FC_NFN];
#define FC_STUB(n) \
    ".p2align 2\n" \
    ".private_extern _oncord_fc_stub" #n "\n" \
    "_oncord_fc_stub" #n ":\n" \
    "    .cfi_startproc\n" \
    "    stp x29, x30, [sp, #-0x60]!\n" \
    "    mov x29, sp\n" \
    "    .cfi_def_cfa w29, 0x60\n" \
    "    .cfi_offset w30, -0x58\n" \
    "    .cfi_offset w29, -0x60\n" \
    "    stp x0, x1, [sp, #0x10]\n" \
    "    stp x2, x3, [sp, #0x20]\n" \
    "    stp x4, x5, [sp, #0x30]\n" \
    "    stp x6, x7, [sp, #0x40]\n" \
    "    str x8, [sp, #0x50]\n" \
    "    mov x1, x0\n" \
    "    mov w0, #" #n "\n" \
    "    bl _oncord_fc_before\n" \
    "    ldp x0, x1, [sp, #0x10]\n" \
    "    ldp x2, x3, [sp, #0x20]\n" \
    "    ldp x4, x5, [sp, #0x30]\n" \
    "    ldp x6, x7, [sp, #0x40]\n" \
    "    ldr x8, [sp, #0x50]\n" \
    "    ldp x29, x30, [sp], #0x60\n" \
    "    adrp x16, _oncord_fc_orig@PAGE\n" \
    "    add x16, x16, _oncord_fc_orig@PAGEOFF\n" \
    "    ldr x16, [x16, #" #n " * 8]\n" \
    "    br x16\n" \
    "    .cfi_endproc\n"
__asm__(".text\n" FC_STUB(0) FC_STUB(1) FC_STUB(2) FC_STUB(3));
void oncord_fc_stub0(void), oncord_fc_stub1(void), oncord_fc_stub2(void), oncord_fc_stub3(void);
static void *const fc_detour[FC_NFN] = {(void *)oncord_fc_stub0, (void *)oncord_fc_stub1,
    (void *)oncord_fc_stub2, (void *)oncord_fc_stub3};
#else
#define FC_ARGS uintptr_t a, uintptr_t b, uintptr_t c, uintptr_t d, uintptr_t e, uintptr_t f, \
                uintptr_t g, uintptr_t h, uintptr_t i, uintptr_t j, uintptr_t k, uintptr_t l
typedef void *(*fc_row_fn)(FC_ARGS);
#define FC_DETOUR(n) \
    static void *fc_row##n(FC_ARGS) { \
        fc_before(n, (uint8_t *)b); \
        return ((fc_row_fn)fc_orig[n])(a, b, c, d, e, f, g, h, i, j, k, l); \
    }
FC_DETOUR(0)
FC_DETOUR(1)
FC_DETOUR(2)
FC_DETOUR(3)
static void *const fc_detour[FC_NFN] = {(void *)fc_row0, (void *)fc_row1, (void *)fc_row2, (void *)fc_row3};
#endif

static void fc_install(const struct native_build *b) {
    fc_file = cr_table("native-owner-crown.txt");
    int n = 0;
    for (int i = 0; i < FC_NFN; i++) {
        fc_orig[i] = native_hook(b, i, fc_detour[i]);
#if NATIVE_MAC
        oncord_fc_orig[i] = RAW(fc_orig[i]);   // the stub jumps there with a plain br
#endif
        n += fc_orig[i] != NULL;
    }
    LOG("ForceOwnerCrown: hooked %d of %d member row builders\n", n, FC_NFN);
    if (n < FC_NFN) fprintf(stderr, "[oncord] ForceOwnerCrown: hooked %d of %d member row builders\n", n, FC_NFN);
}

NATIVE_PLUGIN(force_owner_crown, "ForceOwnerCrown", FC_BUILDS, FC_NFN, FC_NDATA, fc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&force_owner_crown)
