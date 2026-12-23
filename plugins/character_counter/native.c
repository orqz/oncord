// SPDX-License-Identifier: GPL-3.0-or-later
// CharacterCounter: the chat bar shows your message's length, "152/2000", as you type.

// It's Phoenix's own counter, normally shown only near the limit: CC_NEW is made to show it
// whenever there is text, and CC_ITOA (the number) and CC_COLOR are replaced when called from
// CC_RENDER. The edit and forward boxes keep Phoenix's rule but use our format.

#include "native.addr.h"

#define CC_NAME "CharacterCounter"

// Offsets in Phoenix's count value (CC_NEW in native.addr.h).
#define CC_TAG 0x00
#define CC_LEFT 0x08
#define CC_EXTRA 0x28
#define CC_LIMIT 0x30
#define CC_COUNT 0x38
#define CC_FLAIR 0x40
#define CC_HIDDEN 2
#define CC_SHOWN 1

// The text's length in UTF-16 units, as Discord counts it: two for a 4-byte UTF-8 sequence, else
// one
static size_t cc_units(const uint8_t *s, size_t n) {
    size_t units = 0;
    for (size_t i = 0; s && i < n; i++) {
        uint8_t c = s[i];
        if (c < 0x80) units++;
        else if (c >= 0xf0) units += 2;
        else if (c >= 0xc0) units++;
    }
    return units;
}

// If Phoenix chose to show nothing, show the count (unless the draft is empty).
static void cc_force(uint8_t *v, const uint8_t *text, size_t len, size_t limit) {
    if (*(uint64_t *)(v + CC_TAG) != CC_HIDDEN) return;
    size_t n = cc_units(text, len);
    if (!n) return;
    *(uint64_t *)(v + CC_TAG) = CC_SHOWN;
    *(int64_t *)(v + CC_LEFT) = (int64_t)limit - (int64_t)n;
    v[CC_EXTRA] = 0xff;                                     // none, so nothing to drop
    *(uint64_t *)(v + CC_LIMIT) = limit;
    *(uint64_t *)(v + CC_COUNT) = n;
    v[CC_FLAIR] = 0;                                        // no Nitro flair line
}

static int cc_text(char *out, size_t n, uint64_t count, uint64_t limit) {
    return snprintf(out, n, "%llu/%llu", (unsigned long long)count, (unsigned long long)limit);
}

// The warning colour (0xRRGGBBAA; Discord's yellow, orange and red), or 0 to keep Phoenix's
static uint32_t cc_tone(uint64_t count, uint64_t limit) {
    if (!limit) return 0;
    uint64_t pct = count * 100;
    if (pct < limit * 50) return 0;
    if (pct < limit * 75) return 0xf0b232ff;
    if (pct < limit * 90) return 0xf57731ff;
    return 0xf23f43ff;
}

// ---------------------------------------------------------------- hooks

typedef void *(*cc_new_fn)(void *out, const uint8_t *text, size_t len, size_t limit);
typedef void *(*cc_render_fn)(void *count, void *a, void *cx);
typedef void *(*cc_itoa_fn)(void *out, const int64_t *value);
typedef void *(*cc_color_fn)(void *node, uint32_t rgba);
static cc_new_fn cc_orig_new;
static cc_render_fn cc_orig_render;
static cc_itoa_fn cc_orig_itoa;
static cc_color_fn cc_orig_color;

// What CC_RENDER is drawing right now. UI thread only.
static int cc_drawing;
static uint64_t cc_count, cc_limit;

static const struct native_build *cc_b;

static uintptr_t cc_caller(void *ra) {
#if defined(__APPLE__)
#if __has_feature(ptrauth_calls)
    ra = ptrauth_strip(ra, ptrauth_key_return_address);
#endif
#endif
    return (uintptr_t)ra - (uintptr_t)base;
}

// Where a checked call instruction (a data row) returns to.
static uintptr_t cc_after(int call) { return cc_b->data[call].addr + cc_b->data[call].len; }

__attribute__((unused)) static void *cc_new_hook(void *out, const uint8_t *text, size_t len, size_t limit) {
    void *r = CALL_OUT(cc_orig_new, out, text, len, limit);
    if (native_on(CC_NAME)) cc_force((uint8_t *)out, text, len, limit);
    return r;
}

static void *cc_render_hook(void *count, void *a, void *cx) {
    const uint8_t *v = count;
    int outer = cc_drawing;
    // CC_NEW is hooked last: without it a hook failed, so draw nothing of ours
    cc_drawing = cc_orig_new && v && *(const uint64_t *)(v + CC_TAG) == CC_SHOWN && native_on(CC_NAME);
    if (cc_drawing) {
        cc_count = *(const uint64_t *)(v + CC_COUNT);
        cc_limit = *(const uint64_t *)(v + CC_LIMIT);
    }
    void *r = cc_orig_render(count, a, cx);
    cc_drawing = outer;
    return r;
}

// Writes our text to out as a Rust String, which Phoenix frees. 0 on failure.
static int cc_itoa_ours(void *out) {
    char buf[48];
    int n = cc_text(buf, sizeof buf, cc_count, cc_limit);
    uint8_t *p = n > 0 ? ((alloc_fn)at(RUST_ALLOC))((size_t)n, 1) : NULL;
    if (!p) return 0;
    memcpy(p, buf, (size_t)n);
    size_t *s = out;   // String {cap, ptr, len}
    s[0] = (size_t)n;
    s[1] = (size_t)(uintptr_t)p;
    s[2] = (size_t)n;
    return 1;
}

__attribute__((unused)) static void *cc_itoa_hook(void *out, const int64_t *value) {
    if (cc_drawing && cc_caller(__builtin_return_address(0)) == cc_after(CC_ITOA_CALL) && cc_itoa_ours(out)) return out;
    return CALL_OUT(cc_orig_itoa, out, value);
}

static void *cc_color_hook(void *node, uint32_t rgba) {
    if (cc_drawing && cc_caller(__builtin_return_address(0)) == cc_after(CC_COLOR_CALL) && native_setting_on(CC_NAME, "colorEffects", 1)) {
        uint32_t ours = cc_tone(cc_count, cc_limit);
        if (ours) rgba = ours;
    }
    return cc_orig_color(node, rgba);
}

#if NATIVE_MAC
// arm64: CC_NEW and CC_ITOA return through x8, which the stubs make the first argument. The return
// address stays in x30 for cc_caller.
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_character_counter_new_thunk\n"
    "_oncord_character_counter_new_thunk:\n"    // count(out: x8, text: x0, len: x1, limit: x2)
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_character_counter_new\n"
    ".p2align 2\n"
    ".private_extern _oncord_character_counter_itoa_thunk\n"
    "_oncord_character_counter_itoa_thunk:\n"   // itoa(out: x8, value: x0)
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_character_counter_itoa\n");
void oncord_character_counter_new_thunk(void), oncord_character_counter_itoa_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_character_counter_new(void *out, const uint8_t *text, size_t len, size_t limit) {
    return cc_new_hook(out, text, len, limit);
}
__attribute__((used, visibility("hidden"))) void *oncord_character_counter_itoa(void *out, const int64_t *value) {
    // the thunk branched here, so x30 is still Phoenix's return address
    if (cc_drawing && cc_caller(__builtin_return_address(0)) == cc_after(CC_ITOA_CALL) && cc_itoa_ours(out)) return out;
    return CALL_OUT(cc_orig_itoa, out, value);
}
#define CC_NEW_DETOUR ((void *)oncord_character_counter_new_thunk)
#define CC_ITOA_DETOUR ((void *)oncord_character_counter_itoa_thunk)
#else
#define CC_NEW_DETOUR ((void *)cc_new_hook)
#define CC_ITOA_DETOUR ((void *)cc_itoa_hook)
#endif

static void cc_install(const struct native_build *b) {
    cc_b = b;
    // CC_NEW last: it must not show a count the others can't draw
    cc_orig_itoa = native_hook(b, CC_ITOA, CC_ITOA_DETOUR);
    cc_orig_color = cc_orig_itoa ? native_hook(b, CC_COLOR, (void *)cc_color_hook) : NULL;
    cc_orig_render = cc_orig_color ? native_hook(b, CC_RENDER, (void *)cc_render_hook) : NULL;
    cc_orig_new = cc_orig_render ? native_hook(b, CC_NEW, CC_NEW_DETOUR) : NULL;
    if (!cc_orig_new) fprintf(stderr, "[oncord] " CC_NAME ": couldn't hook, off\n");
    else LOG(CC_NAME ": counting in the chat bar\n");
}

NATIVE_PLUGIN(character_counter, "CharacterCounter", CC_BUILDS, CC_NFN, CC_NDATA, cc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&character_counter)
