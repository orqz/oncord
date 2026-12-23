// SPDX-License-Identifier: GPL-3.0-or-later
// GifPaste: a GIF picked in the picker goes into the message box (its link and a space) instead of
// being sent.

// Hooks ChatPaneView's chat_send_gif_link. The send owns three of its arguments (the GIF, an
// optional text and the link), so when it's skipped they must be freed with the same drops in the
// same order.

#include "../../preload/native/composer.h"
#include "native.addr.h"

#define GP_MAX 2048          // bytes; GIF links are far shorter

// The link and a space, into out. 0 when it isn't an http(s) link or too long: Phoenix sends as
// usual.
static size_t gp_text(char *out, size_t cap, const char *ptr, size_t len) {
    if (!ptr || !len || len + 2 > cap || len > GP_MAX) return 0;
    if (!(len > 8 && !memcmp(ptr, "https://", 8)) && !(len > 7 && !memcmp(ptr, "http://", 7))) return 0;
    for (size_t i = 0; i < len; i++)
        if ((unsigned char)ptr[i] <= ' ') return 0;      // one link, nothing else
    memcpy(out, ptr, len);
    out[len] = ' ';
    out[len + 1] = 0;
    return len + 1;
}

static const struct native_build *gp_b;
typedef void (*gp_drop_fn)(void *);

// What the send does to its arguments as it ends. The optional text is None when its first word is
// -1.
static void gp_drop(gp_drop_fn gif, gp_drop_fn text, void *link, void *c, void *d) {
    if (d) gif(d);
    if (c && *(const int64_t *)c != -1) text(c);
    if (link) text(link);
}
typedef void (*gp_send_fn)(void *pane, void *a, void *link, void *c, void *d, void *e, void **cx);
static gp_send_fn gp_orig;

static void gp_send(void *pane, void *a, void *link, void *c, void *d, void *e, void **cx) {
    if (native_on("GifPaste") && pane && link && cx) {
        const struct composer_string *s = link;
        char text[GP_MAX + 2];
        size_t n = gp_text(text, sizeof text, s->ptr, s->len);
        if (n && composer_insert(gp_b, GP_UPDATE, GP_INSERT, GP_NAME, GP_VTABLE, GP_EDITOR, cx[0], pane, text, n)) {
            gp_drop((gp_drop_fn)NATIVE_AT(gp_b, GP_DROP_GIF), (gp_drop_fn)NATIVE_AT(gp_b, GP_DROP_TEXT), link, c, d);
            LOG("GifPaste: typed a %zu-byte link into the message box\n", n);
            return;                                   // not sent
        }
    }
    gp_orig(pane, a, link, c, d, e, cx);
}

static void gp_install(const struct native_build *b) {
    gp_b = b;
    gp_orig = (gp_send_fn)native_hook(b, GP_SEND, (void *)gp_send);
    LOG("GifPaste: %s\n", gp_orig ? "hooked" : "couldn't hook");
}

NATIVE_PLUGIN(gif_paste, "GifPaste", GP_BUILDS, GP_NFN, GP_NDATA, gp_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&gif_paste)
