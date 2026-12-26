// SPDX-License-Identifier: GPL-3.0-or-later
// The mentioned person's avatar right before an @mention, and a role's icon right after its name.

// A custom emoji is an inline item {u64::MAX, name, id, animated} (MA_INLINE) whose picture's
// address comes from MA_URL. At each mention we push such an item with the person's or role's id, and
// MA_URL answers with the address from native-mention-avatars.txt (id -> URL).

// Only in a message's own content (message_text.h and MA_CONTENT, counted per thread): other places
// don't draw inline pictures and would show a U+FFFC box.

#include "../../preload/native/message_text.h"
#include "native.addr.h"

#define MA_NAME "MentionAvatars"
#define MA_ITEM 0x48              // an inline item
#define MA_ANIMATED_AT 0x28
#define MA_NOTED 256
#define MA_BLURPLE 0x7c87f5
#define MA_GAP "\xe2\x80\xaf"       // U+202F: no line break between avatar and name

static const struct native_build *ma_b;
static struct cr_table *ma_table;
static uint64_t ma_noted[MA_NOTED];   // messages are prepared on more than one thread: atomics only
static uint32_t ma_tint[MA_NOTED];
static unsigned ma_next;

static int ma_is_noted(uint64_t id) {
    for (int i = 0; i < MA_NOTED; i++)
        if (__atomic_load_n(&ma_noted[i], __ATOMIC_RELAXED) == id) return i;
    return -1;
}

typedef void (*ma_inline_fn)(void *builder, void *item, const void *style);

static int ma_wanted(void *builder, uint64_t id, const uint8_t *style) {
    if (*mt_inside() <= 0 || !native_on(MA_NAME) || !builder || !style) return 0;
    const char *known = cr_get(ma_table, id);   // unknown: no picture rather than a wrong one
    return known && !strncmp(known, "https://", 8);
}

static void ma_picture(void *builder, uint64_t id, const uint8_t *style) {
    _Alignas(16) uint8_t item[MA_ITEM] = {0};
    const uint64_t words[5] = {UINT64_MAX, 0, 1, 0, id};   // a custom emoji with an empty name (nothing to free)
    memcpy(item, words, sizeof words);
    item[MA_ANIMATED_AT] = 0;
    int i = ma_is_noted(id);
    if (i < 0) i = (int)(__atomic_fetch_add(&ma_next, 1, __ATOMIC_RELAXED) % MA_NOTED);
    __atomic_store_n(&ma_tint[i], mn_u32(style + MN_VARIANT_AT) == MN_COLOURED ? mn_u32(style + MN_COLOUR_AT) & 0xffffff : MA_BLURPLE, __ATOMIC_RELAXED);
    __atomic_store_n(&ma_noted[i], id, __ATOMIC_RELAXED);
    ((ma_inline_fn)NATIVE_AT(ma_b, MA_INLINE))(builder, item, style);
}

static void ma_before(void *builder, uint64_t user, const uint8_t *style) {
    if (!ma_wanted(builder, user, style)) return;
    ma_picture(builder, user, style);
    mn_push_run(builder, MA_GAP, sizeof MA_GAP - 1, style);
}

// Without its "@", if that's the setting. The builder copies the text.
static size_t ma_text(const char **text, size_t len) {
    if (*mt_inside() <= 0 || len < 2 || **text != '@' || !native_on(MA_NAME)) return len;
    if (native_setting_on(MA_NAME, "showAtSymbol", 1)) return len;
    ++*text;
    return len - 1;
}

static void ma_after(void *builder, uint64_t role, const uint8_t *style) {
    if (!ma_wanted(builder, role, style)) return;
    mn_push_run(builder, MA_GAP, sizeof MA_GAP - 1, style);
    ma_picture(builder, role, style);
}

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

#if NATIVE_MAC
__attribute__((used, visibility("hidden"))) void *oncord_ma_orig_content;
__attribute__((used, visibility("hidden"))) void *oncord_ma_content_in(void **x) {
    (void)x;
    ++*mt_inside();
    return NULL;
}
__attribute__((used, visibility("hidden"))) void oncord_ma_content_out(void *none) {
    (void)none;
    --*mt_inside();
}
MT_AROUND_STUB(oncord_ma_content_stub, oncord_ma_orig_content, oncord_ma_content_in, oncord_ma_content_out)
#define MA_CONTENT_DETOUR ((void *)oncord_ma_content_stub)
#else
static mn_fwd_fn ma_orig_content;
static void *ma_content(MN_PARAMS) {
    ++*mt_inside();
    void *r = ma_orig_content(MN_PASS);
    --*mt_inside();
    return r;
}
#define MA_CONTENT_DETOUR ((void *)ma_content)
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
    int prep = content && !mt_hook(b, MA_PREP, MA_D_SITE1);
    ma_orig_url = prep ? (ma_url_fn)native_hook(b, MA_URL, MA_DETOUR) : NULL;
    if (!ma_orig_url || mn_hook_before(b, MA_WALK, MA_RUN, ma_before))
        fprintf(stderr, "[oncord] " MA_NAME ": couldn't hook, off\n");
    else {
        mn_role_cb = ma_after;
        mn_text_cb = ma_text;
        LOG(MA_NAME ": avatars before user mentions, icons after role mentions\n");
    }
}

NATIVE_PLUGIN(mention_avatars, "MentionAvatars", MA_BUILDS, MA_NFN, MA_NDATA, ma_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&mention_avatars)
