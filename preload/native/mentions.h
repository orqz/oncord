// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef ONCORD_MENTIONS_H
#define ONCORD_MENTIONS_H

#define MN_STYLE 0x60          // a run's style, bytes
#define MN_VARIANT_AT 0x28     // u32: how the mention pill is drawn
#define MN_COLOUR_AT 0x3c      // u32: its colour, 0xRRGGBB, with MN_COLOURED
#define MN_PLAIN 2             // the plain (blurple) mention
#define MN_COLOURED 0          // a pill in one colour, as a role mention
#define MN_USER_LINK 6         // a user mention's link kind
#define MN_COLOUR_SLOT 0x50    // the resolver's member colour method
#define MN_MAX_CALLBACKS 4

#define MN_PARAMS void *a0, void *a1, void *a2, void *a3, void *a4, void *a5, void *a6, void *a7, \
                  void *a8, void *a9, void *a10, void *a11
#define MN_PASS a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11
typedef void *(*mn_fwd_fn)(MN_PARAMS);

typedef int (*mn_style_fn)(uint64_t user, uint8_t *style);
static mn_style_fn mn_style_cbs[MN_MAX_CALLBACKS];
static size_t mn_nstyle;
// Lets a plugin push something before a user mention's run.
typedef void (*mn_before_fn)(void *builder, uint64_t user, const uint8_t *style);
static mn_before_fn mn_before_cbs[MN_MAX_CALLBACKS];
static size_t mn_nbefore;
static mn_fwd_fn mn_orig_walk, mn_orig_run;
THREAD_VAR(const uint64_t *, mn_run_link)       // the mention's link, while its before callbacks run
THREAD_VAR(const uintptr_t *, mn_resolver)      // the running walk's {data, vtable}

// The member's colour

#if NATIVE_WINDOWS
__asm__(
    ".text\n"
    ".intel_syntax noprefix\n"
    ".p2align 4\n"
    "oncord_mn_pair:\n"                 // (method rcx, data rdx, user r8) -> tag | colour << 32
    "    sub rsp, 40\n"                 // shadow space, and rsp 16-aligned at the call
    "    mov rax, rcx\n"
    "    mov rcx, rdx\n"
    "    mov rdx, r8\n"
    "    call rax\n"
    "    add rsp, 40\n"
    "    shl rdx, 32\n"
    "    mov eax, eax\n"
    "    or rax, rdx\n"
    "    ret\n"
    ".att_syntax prefix\n");
uint64_t oncord_mn_pair(uintptr_t method, uintptr_t data, uint64_t user);
static uint64_t mn_pair(uintptr_t method, uintptr_t data, uint64_t user) {
    return oncord_mn_pair(method, data, user);
}
#else
struct mn_two {
    uint64_t a, b;
};
static uint64_t mn_pair(uintptr_t method, uintptr_t data, uint64_t user) {
    struct mn_two r = ((struct mn_two (*)(uintptr_t, uint64_t))method)(data, user);
    return (uint32_t)r.a | (uint64_t)(uint32_t)r.b << 32;
}
#endif

static uint32_t mn_member_colour(uint64_t user) {
    const uintptr_t *r = *mn_resolver();
    if (!r || !r[0] || !r[1] || !user) return 0;
    uintptr_t method = ((const uintptr_t *)r[1])[MN_COLOUR_SLOT / 8];
    if (!method) return 0;
    uint64_t got = mn_pair(method, r[0], user);
    if ((uint32_t)got != 1) return 0;          // None
    return (uint32_t)(got >> 32) & 0xffffff;
}

// Styles

static uint32_t mn_u32(const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return v;
}

static int mn_recolour(uint8_t *style, uint32_t rgb) {
    rgb &= 0xffffff;
    if (!rgb || mn_u32(style + MN_VARIANT_AT) != MN_PLAIN) return 0;
    uint32_t v = MN_COLOURED;
    memcpy(style + MN_VARIANT_AT, &v, 4);
    memcpy(style + MN_COLOUR_AT, &rgb, 4);
    return 1;
}

// Hooks

static void *mn_walk_hook(MN_PARAMS) {
    const uintptr_t *before = *mn_resolver();
    *mn_resolver() = (const uintptr_t *)a0;
    void *r = mn_orig_walk(MN_PASS);
    *mn_resolver() = before;
    return r;
}

static void *mn_run_hook(MN_PARAMS) {
    const uint64_t *link = (const uint64_t *)a4;   // run(builder, text, len, &style, &link)
    _Alignas(16) uint8_t copy[MN_STYLE];
    if (*mn_resolver() && a3 && link && link[0] == MN_USER_LINK && link[1]) {
        memcpy(copy, a3, MN_STYLE);
        int changed = 0;
        for (size_t i = 0; i < mn_nstyle; i++) changed |= mn_style_cbs[i](link[1], copy);
        if (changed) a3 = copy;
        *mn_run_link() = link;
        for (size_t i = 0; i < mn_nbefore; i++) mn_before_cbs[i](a0, link[1], (const uint8_t *)a3);
        *mn_run_link() = NULL;
    }
    return mn_orig_run(MN_PASS);
}

__attribute__((unused)) static void mn_push_run(void *builder, const char *text, size_t len, const uint8_t *style) {
    if (!*mn_run_link() || !mn_orig_run) return;
    mn_orig_run(builder, (void *)text, (void *)len, (void *)style, (void *)*mn_run_link(), 0, 0, 0, 0, 0, 0, 0);
}

static int mn_hook_runs(const struct native_build *b, int i_walk, int i_run) {
    if (!mn_orig_run) {
        if (!mn_orig_walk) mn_orig_walk = (mn_fwd_fn)native_hook(b, i_walk, (void *)mn_walk_hook);
        if (!mn_orig_walk) return -1;
        mn_orig_run = (mn_fwd_fn)native_hook(b, i_run, (void *)mn_run_hook);
        LOG("mentions: %s\n", mn_orig_run ? "hooked the markup walk and its runs" : "couldn't hook the runs");
        if (!mn_orig_run) return -1;
    }
    return 0;
}

static int mn_hook_style(const struct native_build *b, int i_walk, int i_run, mn_style_fn f) {
    if (mn_nstyle == MN_MAX_CALLBACKS || mn_hook_runs(b, i_walk, i_run)) return -1;
    mn_style_cbs[mn_nstyle++] = f;
    return 0;
}

// The same hooks, plus a push of the plugin's own before each user mention's run.
static int mn_hook_before(const struct native_build *b, int i_walk, int i_run, mn_before_fn f) {
    if (mn_nbefore == MN_MAX_CALLBACKS || mn_hook_runs(b, i_walk, i_run)) return -1;
    mn_before_cbs[mn_nbefore++] = f;
    return 0;
}

#endif
