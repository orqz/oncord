// SPDX-License-Identifier: GPL-3.0-or-later
// BetterRoleDot: a click on a role's dot in a profile copies its colour. The dot goes into a box of ours that takes the click; plugin.py writes the colour in
// the format set and copies it.

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/panel.h"
#include "native.addr.h"

typedef void *(*brd_dot_fn)(void *out, void *id, uint32_t one, uint32_t rgb, void *a, void *b, void *app);
static brd_dot_fn brd_orig;

// A gpui Div: its boxed Interactivity is at +8, its children at +0x40. In the Interactivity: the
// click listeners, a Vec<Rc<dyn Fn(&ClickEvent, &mut Window, &mut App)>>, the element id they need,
// an Option of 0x28 bytes (first byte 0xff: none; 2: a name, a SharedString at +8), and the style.
#define BRD_CLICKS 0x2e8
#define BRD_ID 0x3c8
#define BRD_STYLE 0x448
#define BRD_CURSOR 0x27d   // in the style, u8: 5 a pointing hand

struct brd_listener {   // an Rc of a closure that has the colour
    uint64_t strong, weak, rgb;
};
static void brd_clicked(const uint64_t *rgb, const void *event, void *window, void *app) {
    (void)event, (void)window, (void)app;
    char command[16];
    snprintf(command, sizeof command, "%06x", (unsigned)*rgb);
    if (native_on("BetterRoleDot")) panel_request("BetterRoleDot", command);
}
static const struct {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
} BRD_VTABLE = {NULL, sizeof(uint64_t), _Alignof(uint64_t), (void *)brd_clicked, (void *)brd_clicked, (void *)brd_clicked};

// Gives a new Div our click. 0 when it has it.
static int brd_listen(uint8_t *box, uint32_t rgb) {
    uint8_t *inter = *(uint8_t **)(box + 0x8), *style = inter ? *(uint8_t **)(inter + BRD_STYLE) : NULL;
    uint64_t now[3];
    if (!style) return -1;
    memcpy(now, inter + BRD_CLICKS, sizeof now);
    if (now[0] || now[1] != 8 || now[2] || inter[BRD_ID] != 0xff) return -1;   // not a new element
    struct brd_listener *rc = ((alloc_fn)at(RUST_ALLOC))(sizeof *rc, _Alignof(struct brd_listener));
    const void **entry = ((alloc_fn)at(RUST_ALLOC))(2 * sizeof *entry, _Alignof(void *));
    if (!rc || !entry) return -1;
    *rc = (struct brd_listener){1, 1, rgb};
    entry[0] = rc, entry[1] = &BRD_VTABLE;
    uint64_t one[3] = {1, (uint64_t)(uintptr_t)entry, 1};
    memcpy(inter + BRD_CLICKS, one, sizeof one);
    inter[BRD_ID] = 2;
    smol_static(inter + BRD_ID + 8, intern("oncord-role-dot", 15));
    style[BRD_CURSOR] = 5;
    return 0;
}

#if NATIVE_MAC
__attribute__((used, visibility("hidden")))
#else
static
#endif
void *oncord_brd_dot(void *out, void *id, uint32_t one, uint32_t rgb, void *a, void *b, void *app) {
    (void)app;   // macOS' CALL_OUT hands on fewer
    uint8_t dot[32] __attribute__((aligned(16)));   // an AnyElement
    if (!native_on("BetterRoleDot") || rgb == BRD_NO_COLOUR) return CALL_OUT(brd_orig, out, id, one, rgb, a, b, app);
    CALL_OUT(brd_orig, dot, id, one, rgb, a, b, app);
    static uint8_t box[0x100] __attribute__((aligned(16)));   // more than a Div (0x88)
    CALL_OUT((div_new_fn)at(DIV_NEW), box, (void *)(base + B->div_location));
    if (brd_listen(box, rgb)) {
        memcpy(out, dot, sizeof dot);   // as Phoenix has it
        return out;
    }
    ((push_fn)at(CHILDREN_PUSH))(box + 0x40, dot);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), out, box);
    return out;
}

#if NATIVE_MAC
// arm64: out comes in x8; the stub moves it to the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_brd_stub\n"
    "_oncord_brd_stub:\n"
    "    mov x6, x5\n"
    "    mov x5, x4\n"
    "    mov x4, x3\n"
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_brd_dot\n");
void oncord_brd_stub(void);
#define BRD_DETOUR ((void *)oncord_brd_stub)
#else
#define BRD_DETOUR ((void *)oncord_brd_dot)
#endif

static void brd_install(const struct native_build *b) {
    if (fits(B, DIV_NEW) && fits(B, DIV_INTO_ANY) && fits(B, CHILDREN_PUSH) && fits(B, RUST_ALLOC)) brd_orig = (brd_dot_fn)native_hook(b, BRD_DOT, BRD_DETOUR);
    if (brd_orig) LOG("BetterRoleDot: a click on a role's dot\n");
    else fprintf(stderr, "[oncord] BetterRoleDot: couldn't hook the dot, only in the menu\n");
}

NATIVE_PLUGIN(better_role_dot, "BetterRoleDot", BRD_BUILDS, BRD_NFN, BRD_NDATA, brd_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&better_role_dot)
