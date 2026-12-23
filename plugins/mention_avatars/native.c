// SPDX-License-Identifier: GPL-3.0-or-later
// MentionAvatars: the mentioned person's avatar right before an @mention, and a role's icon right after its name.

// A custom emoji is an inline item {u64::MAX, name, id, animated} (MA_INLINE) whose picture's
// address comes from MA_URL. At each mention we push such an item with the person's or role's id, and
// MA_URL answers with the address from native-mention-avatars.txt (id -> URL).

// Only in a message's own content (MA_PREP and MA_CONTENT, counted per thread): system messages,
// reply previews, topics and titles don't draw inline pictures and would show a U+FFFC box.

#include "../../preload/native/mentions.h"
#include "native.addr.h"

#define MA_NAME "MentionAvatars"
#define MA_ITEM 0x48              // an inline item
#define MA_ANIMATED_AT 0x28
#define MA_NOTED 256              // ids remembered (newest win)
#define MA_BLURPLE 0x7c87f5         // for a role without a colour: seen well on light and dark
#define MA_GAP "\xe2\x80\xaf"       // U+202F NARROW NO-BREAK SPACE: no line break between avatar and name

static const struct native_build *ma_b;
static struct cr_table *ma_table;
static uint64_t ma_noted[MA_NOTED];   // messages are prepared on more than one thread: atomics only
static uint32_t ma_tint[MA_NOTED];    // their mention's colour, 0xRRGGBB
static unsigned ma_next;

// Where id is in the list, or -1
static int ma_is_noted(uint64_t id) {
    for (int i = 0; i < MA_NOTED; i++)
        if (__atomic_load_n(&ma_noted[i], __ATOMIC_RELAXED) == id) return i;
    return -1;
}

typedef void (*ma_inline_fn)(void *builder, void *item, const void *style);

// > 0 inside MA_CONTENT or MA_PREP: text whose inline pictures are drawn.
THREAD_VAR(int, ma_content_depth)

static int ma_wanted(void *builder, uint64_t id, const uint8_t *style) {
    if (*ma_content_depth() <= 0 || !native_on(MA_NAME) || !builder || !style) return 0;
    const char *known = cr_get(ma_table, id);   // unknown: no picture rather than a wrong one
    return known && !strncmp(known, "https://", 8);
}

static void ma_picture(void *builder, uint64_t id, const uint8_t *style) {
    _Alignas(16) uint8_t item[MA_ITEM] = {0};
    const uint64_t words[5] = {UINT64_MAX, 0, 1, 0, id};   // a custom emoji with an empty name (nothing to free)
    memcpy(item, words, sizeof words);
    item[MA_ANIMATED_AT] = 0;     // a still picture (the proxy asks for webp)
    int i = ma_is_noted(id);
    if (i < 0) i = (int)(__atomic_fetch_add(&ma_next, 1, __ATOMIC_RELAXED) % MA_NOTED);
    __atomic_store_n(&ma_tint[i], mn_u32(style + MN_VARIANT_AT) == MN_COLOURED ? mn_u32(style + MN_COLOUR_AT) & 0xffffff : MA_BLURPLE, __ATOMIC_RELAXED);
    __atomic_store_n(&ma_noted[i], id, __ATOMIC_RELAXED);
    ((ma_inline_fn)NATIVE_AT(ma_b, MA_INLINE))(builder, item, style);
}

// mentions.h: right before a user mention's run.
static void ma_before(void *builder, uint64_t user, const uint8_t *style) {
    if (!ma_wanted(builder, user, style)) return;
    ma_picture(builder, user, style);
    mn_push_run(builder, MA_GAP, sizeof MA_GAP - 1, style);
}

// Right after a role mention's.
static void ma_after(void *builder, uint64_t role, const uint8_t *style) {
    if (!ma_wanted(builder, role, style)) return;
    mn_push_run(builder, MA_GAP, sizeof MA_GAP - 1, style);
    ma_picture(builder, role, style);
}

// The picture's address for `id`: the proxy's, or a default avatar. One that ends in "/" gets the mention's colour.
static void ma_address(char *out, size_t n, uint64_t id, uint32_t tint) {
    const char *s = cr_get(ma_table, id);
    if (s && !strncmp(s, "https://", 8)) {
        if (s[strlen(s) - 1] == '/') snprintf(out, n, "%s%06x.png", s, tint);
        else snprintf(out, n, "%s", s);
    } else snprintf(out, n, "https://cdn.discordapp.com/embed/avatars/%u.png", (unsigned)((id >> 22) % 6));
}

struct ma_string {
    size_t cap;
    char *ptr;
    size_t len;
};
typedef struct ma_string *(*ma_url_fn)(struct ma_string *out, const void *media, uint64_t id, uint64_t animated,
    const void *options);
typedef void (*ma_dealloc_fn)(void *ptr, size_t size, size_t align);
static ma_url_fn ma_orig_url;

static struct ma_string *ma_url(struct ma_string *out, const void *media, uint64_t id, uint64_t animated,
    const void *options) {
    struct ma_string *r = CALL_OUT(ma_orig_url, out, media, id, animated, options);
    int i = out && id ? ma_is_noted(id) : -1;
    if (i < 0 || !native_on(MA_NAME)) return r;
    char url[512];
    ma_address(url, sizeof url, id, __atomic_load_n(&ma_tint[i], __ATOMIC_RELAXED));
    size_t n = strlen(url);
    char *p = ((alloc_fn)at(RUST_ALLOC))(n, 1);
    if (!p) return r;
    memcpy(p, url, n);
    if (out->cap) ((ma_dealloc_fn)NATIVE_AT(ma_b, MA_DEALLOC))(out->ptr, out->cap, 1);
    *out = (struct ma_string){n, p, n};
    return r;
}

#if NATIVE_MAC
// arm64: out comes in x8, so a stub moves it to the first argument.
__attribute__((used, visibility("hidden"))) struct ma_string *oncord_ma_url(struct ma_string *out, const void *media,
    uint64_t id, uint64_t animated,
    const void *options) {
    return ma_url(out, media, id, animated, options);
}
__asm__(".text\n.p2align 2\n.private_extern _oncord_ma_url_stub\n_oncord_ma_url_stub:\n"
        "    mov x4, x3\n    mov x3, x2\n    mov x2, x1\n    mov x1, x0\n    mov x0, x8\n    b _oncord_ma_url\n");
void oncord_ma_url_stub(void);
#define MA_DETOUR ((void *)oncord_ma_url_stub)
#else
#define MA_DETOUR ((void *)ma_url)
#endif

// The depth goes up while either runs; all arguments are handed on as words. On Windows MA_PREP is
// the generic markup builder, counted only when called from the preparation's two sites.
#if NATIVE_MAC
// arm64: out in x8, up to eight arguments in x0 .. x7 and (MA_PREP) one word on the stack, which
// the stub copies to sp for Phoenix's function
__attribute__((used, visibility("hidden"))) void *oncord_ma_orig_content, *oncord_ma_orig_prep;
__attribute__((used, visibility("hidden"))) void oncord_ma_content_in(void) { ++*ma_content_depth(); }
__attribute__((used, visibility("hidden"))) void oncord_ma_content_out(void) { --*ma_content_depth(); }
#define MA_AROUND_STUB(name, orig) \
    __asm__(".text\n.p2align 2\n.private_extern _" #name "\n_" #name ":\n" \
            "    .cfi_startproc\n    stp x29, x30, [sp, #-0x60]!\n    mov x29, sp\n" \
            "    .cfi_def_cfa w29, 0x60\n    .cfi_offset w30, -0x58\n    .cfi_offset w29, -0x60\n" \
            "    stp x0, x1, [sp, #0x10]\n    stp x2, x3, [sp, #0x20]\n    stp x4, x5, [sp, #0x30]\n" \
            "    stp x6, x7, [sp, #0x40]\n    str x8, [sp, #0x50]\n    bl _oncord_ma_content_in\n" \
            "    ldp x0, x1, [sp, #0x10]\n    ldp x2, x3, [sp, #0x20]\n    ldp x4, x5, [sp, #0x30]\n" \
            "    ldp x6, x7, [sp, #0x40]\n    ldr x8, [sp, #0x50]\n" \
            "    ldr x9, [x29, #0x60]\n    sub sp, sp, #0x10\n    str x9, [sp]\n" \
            "    adrp x16, _" #orig "@PAGE\n    ldr x16, [x16, _" #orig "@PAGEOFF]\n" \
            "    blr x16\n    add sp, sp, #0x10\n    str x0, [sp, #0x10]\n    bl _oncord_ma_content_out\n" \
            "    ldr x0, [sp, #0x10]\n    ldp x29, x30, [sp], #0x60\n    ret\n    .cfi_endproc\n"); \
    void name(void);
MA_AROUND_STUB(oncord_ma_content_stub, oncord_ma_orig_content)
MA_AROUND_STUB(oncord_ma_prep_stub, oncord_ma_orig_prep)
#define MA_CONTENT_DETOUR ((void *)oncord_ma_content_stub)
#define MA_PREP_DETOUR ((void *)oncord_ma_prep_stub)
#else
static mn_fwd_fn ma_orig_content, ma_orig_prep;
static void *ma_content(MN_PARAMS) {
    ++*ma_content_depth();
    void *r = ma_orig_content(MN_PASS);
    --*ma_content_depth();
    return r;
}
#if NATIVE_WINDOWS
static uintptr_t ma_prep_sites[2];   // the preparation's calls of the generic builder: their return addresses
#endif
static void *ma_prep(MN_PARAMS) {
#if NATIVE_WINDOWS
    uintptr_t from = (uintptr_t)__builtin_return_address(0);
    if (from != ma_prep_sites[0] && from != ma_prep_sites[1]) return ma_orig_prep(MN_PASS);
#endif
    ++*ma_content_depth();
    void *r = ma_orig_prep(MN_PASS);
    --*ma_content_depth();
    return r;
}
#define MA_CONTENT_DETOUR ((void *)ma_content)
#define MA_PREP_DETOUR ((void *)ma_prep)
#endif

static void ma_install(const struct native_build *b) {
    ma_b = b;
    ma_table = cr_table("native-mention-avatars.txt");
    void *content = native_hook(b, MA_CONTENT, MA_CONTENT_DETOUR);   // content and prep first: without them, no avatars anywhere
#if NATIVE_MAC
    oncord_ma_orig_content = RAW(content);   // the stub calls it with a plain blr
#else
    ma_orig_content = (mn_fwd_fn)content;
#endif
#if NATIVE_WINDOWS
    if (!b->data[MA_D_SITE1].addr || !b->data[MA_D_SITE2].addr) content = NULL;
    else
        for (int i = 0; i < 2; i++) ma_prep_sites[i] = base + b->data[MA_D_SITE1 + i].addr + b->data[MA_D_SITE1 + i].len;
#endif
    void *prep = content ? native_hook(b, MA_PREP, MA_PREP_DETOUR) : NULL;
#if NATIVE_MAC
    oncord_ma_orig_prep = RAW(prep);
#else
    ma_orig_prep = (mn_fwd_fn)prep;
#endif
    ma_orig_url = prep ? (ma_url_fn)native_hook(b, MA_URL, MA_DETOUR) : NULL;
    if (!ma_orig_url || mn_hook_before(b, MA_WALK, MA_RUN, ma_before))
        fprintf(stderr, "[oncord] " MA_NAME ": couldn't hook, off\n");
    else {
        mn_role_cb = ma_after;
        LOG(MA_NAME ": avatars before user mentions, icons after role mentions\n");
    }
}

NATIVE_PLUGIN(mention_avatars, "MentionAvatars", MA_BUILDS, MA_NFN, MA_NDATA, ma_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&mention_avatars)
