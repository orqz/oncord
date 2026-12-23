// SPDX-License-Identifier: GPL-3.0-or-later
// StickerPaste: a sticker you pick waits above the chat bar, also when there's no text yet.
// Phoenix does that itself for a message that has text, a file or a sticker already. Here its answer to "does
// this sticker wait?" is always yes.

#include "native.addr.h"

// store: the account's data, place: where you picked it (0 the sticker picker, 1 the suggestions), text and
// len: what the message says so far
typedef uint32_t (*sp_chat_fn)(void *store, uint64_t channel, uint32_t place, const char *text, size_t len);
typedef uint32_t (*sp_post_fn)(void *store, uint64_t channel, uint32_t kind, uint32_t place, const char *text, size_t len);
static sp_chat_fn sp_chat_orig;
static sp_post_fn sp_post_orig;

static uint32_t sp_chat(void *store, uint64_t channel, uint32_t place, const char *text, size_t len) {
    return native_on("StickerPaste") ? 1 : sp_chat_orig(store, channel, place, text, len);
}
static uint32_t sp_post(void *store, uint64_t channel, uint32_t kind, uint32_t place, const char *text, size_t len) {
    return native_on("StickerPaste") ? 1 : sp_post_orig(store, channel, kind, place, text, len);
}

static void sp_install(const struct native_build *b) {
    sp_chat_orig = (sp_chat_fn)native_hook(b, SP_CHAT, (void *)sp_chat);
    sp_post_orig = (sp_post_fn)native_hook(b, SP_POST, (void *)sp_post);
    LOG("StickerPaste: %s\n", sp_chat_orig && sp_post_orig ? "picked stickers wait" : "couldn't hook");
}

NATIVE_PLUGIN(sticker_paste, "StickerPaste", SP_BUILDS, SP_NFN, SP_NDATA, sp_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&sticker_paste)
