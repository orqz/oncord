// SPDX-License-Identifier: GPL-3.0-or-later
// MessageMenuAPI: plugins' entries in the menu of a message.
// Phoenix builds the menu every frame while it's open; the hook appends rows made with Phoenix's
// own functions (menu_entries.h), so Phoenix owns and frees them.

#include "../../preload/native/menu_entries.h"
#include "native.addr.h"

#define MM_NAME "MessageMenuAPI"
#define MM_IN_CHANNEL 0x90        // the builder's input: channel id, message id
#define MM_IN_MESSAGE 0x98
#define MM_IN_TEXT 0x10           // Option<String>: the marked text (its capacity is -1: none)
#define MM_IN_EMOJI 0x60          // Option<emoji>: a String, with these in the capacity's place:
#define MM_EMOJI_NONE (-2ll)
#define MM_EMOJI_OWN INT64_MIN    // a server's own, its id next
#define MM_IN_PICTURE 0xa8        // Option<&item>: the picture, video or sound

static const struct native_build *mm_b;
static struct me_item_fns mm_fns;

// The f32 is in xmm0 on Linux, but in a stack slot on Windows, where a 64-bit integer copies it.
#if NATIVE_WINDOWS
typedef uint64_t mm_f32;
#else
typedef float mm_f32;
#endif
// Is the file at this address a video or a sound? Goes by the end of its name.
static int mm_plays(const char *url, size_t n) {
    static const char *const KIND[] = {"mp4", "webm", "mov", "m4v", "mkv", "avi", "mp3", "ogg", "wav", "flac", "m4a"};
    size_t end = 0;
    while (end < n && url[end] != '?' && url[end] != '#') end++;
    for (size_t i = 0; i < sizeof KIND / sizeof *KIND; i++) {
        size_t k = strlen(KIND[i]), same = 0;
        if (end <= k || url[end - k - 1] != '.') continue;
        while (same < k && (url[end - k + same] | 0x20) == KIND[i][same]) same++;
        if (same == k) return 1;
    }
    return 0;
}

// What the menu was opened on, for the plugins' entries about that (me_target)
static void mm_note_target(const uint8_t *in, uint64_t message) {
    me_target.message = message;
    for (int k = 0; k < 3; k++) me_target.text[k][0] = 0;
    const int64_t *text = (const int64_t *)(in + MM_IN_TEXT), *emoji = (const int64_t *)(in + MM_IN_EMOJI);
    if (text[0] != -1) me_target_set(ME_TEXT, (const void *)text[1], (size_t)text[2]);
    me_custom = emoji[0] == MM_EMOJI_OWN;
    if (me_custom) {
        char id[24];
        me_target_set(ME_EMOJI, id, (size_t)snprintf(id, sizeof id, "%llu", (unsigned long long)emoji[1]));
    } else if (emoji[0] != MM_EMOJI_NONE && emoji[0] >= 0) {
        me_target_set(ME_EMOJI, (const void *)emoji[1], (size_t)emoji[2]);
    }
    void *picture = *(void *const *)(in + MM_IN_PICTURE);
    if (picture) {
        uint64_t file[6] = {0};   // its address first: pointer, length
        CALL_OUT((void *(*)(void *, void *))NATIVE_AT(mm_b, MM_SOURCE), file, picture);
        if (file[0] && file[1] < ME_TARGET && !mm_plays((const char *)file[0], file[1]))
            me_target_set(ME_PICTURE, (const void *)file[0], file[1]);
    }
}

static void mm_add(struct me_vec *v, uint64_t channel, uint64_t message) {
    if (!channel || !message) return;
    me_add_target_items(v, &mm_fns, MM_NAME, channel, message);
    me_add_menu_items(v, &mm_fns, ME_MESSAGE, MM_NAME, channel, message);
}

typedef void *(*mm_build_fn)(void *out, void *input, void *a, void *b, mm_f32 f, void *c, void *d);
static mm_build_fn mm_orig_build;

__attribute__((unused)) static void *mm_build(void *out, void *input, void *a, void *b, mm_f32 f, void *c,
    void *d) {
    // the input first: Phoenix takes it by value and is done with it when it returns
    uint64_t channel = input ? *(uint64_t *)((uint8_t *)input + MM_IN_CHANNEL) : 0;
    uint64_t message = input ? *(uint64_t *)((uint8_t *)input + MM_IN_MESSAGE) : 0;
    if (input && native_on(MM_NAME)) mm_note_target(input, message);
    void *r = mm_orig_build(out, input, a, b, f, c, d);
    mm_add(out, channel, message);
    return r;
}

#if NATIVE_MAC
// arm64: out in x8, input in x0, the f32 in s0, nothing on the stack. The stub hands the input to
// oncord_mm_before, calls Phoenix's builder with every argument register as it came, then adds our
// rows to out.
__attribute__((used, visibility("hidden"))) void *oncord_mm_orig;
static uint64_t mm_ids[2];   // UI thread only, and Phoenix's builder doesn't call itself
__attribute__((used, visibility("hidden"))) void oncord_mm_before(const uint8_t *input) {
    mm_ids[0] = input ? *(const uint64_t *)(input + MM_IN_CHANNEL) : 0;
    mm_ids[1] = input ? *(const uint64_t *)(input + MM_IN_MESSAGE) : 0;
    if (input && native_on(MM_NAME)) mm_note_target(input, mm_ids[1]);
}
__attribute__((used, visibility("hidden"))) void oncord_mm_after(void *out) { mm_add(out, mm_ids[0], mm_ids[1]); }
// clang-format off: the #if inside the string list would push every line after it right
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_mm_build_stub\n"
    "_oncord_mm_build_stub:\n"
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x60]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x60\n"
    "    .cfi_offset w30, -0x58\n"
    "    .cfi_offset w29, -0x60\n"
    "    stp x0, x1, [sp, #0x10]\n"
    "    stp x2, x3, [sp, #0x20]\n"
    "    stp x4, x5, [sp, #0x30]\n"
    "    stp x6, x7, [sp, #0x40]\n"
    "    str x8, [sp, #0x50]\n"   // out
    "    str d0, [sp, #0x58]\n"
    "    bl _oncord_mm_before\n"
    "    ldp x0, x1, [sp, #0x10]\n"
    "    ldp x2, x3, [sp, #0x20]\n"
    "    ldp x4, x5, [sp, #0x30]\n"
    "    ldp x6, x7, [sp, #0x40]\n"
    "    ldr x8, [sp, #0x50]\n"
    "    ldr d0, [sp, #0x58]\n"
    "    adrp x16, _oncord_mm_orig@PAGE\n"
    "    ldr x16, [x16, _oncord_mm_orig@PAGEOFF]\n"
#if defined(__arm64e__)
    "    blraaz x16\n"   // the trampoline is a signed pointer there (CODE)
#else
    "    blr x16\n"
#endif
    "    ldr x0, [sp, #0x50]\n"
    "    bl _oncord_mm_after\n"
    "    ldr x0, [sp, #0x50]\n"
    "    ldp x29, x30, [sp], #0x60\n"
    "    ret\n"
    "    .cfi_endproc\n");
// clang-format on
void oncord_mm_build_stub(void);
#define MM_DETOUR ((void *)oncord_mm_build_stub)
#else
#define MM_DETOUR ((void *)mm_build)
#endif

static void mm_install(const struct native_build *b) {
    mm_b = b;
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
