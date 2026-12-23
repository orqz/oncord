// SPDX-License-Identifier: GPL-3.0-or-later
// Our nodes as an element, to go where Phoenix builds elements, with buttons that work there. For
// profile.h and dialog.h.

// NH_TO_ANY    to_any(out, element id, node, click handler, its vtable) -> element. The handler is
//              an Rc<dyn Fn(&(), window, app)>.
// NH_CALL      call(&handler, &message, window, app): gives such an element's messages to its handler.
//              It panics on any type but (), and our buttons send SystemMsg, so the hook takes those
//              of our own handlers first.
#ifndef ONCORD_NODE_HOST_H
#define ONCORD_NODE_HOST_H

typedef void *(*nh_to_any_fn)(void *out, void *id, void *node, void *handler, const void *vtable);
typedef void *(*nh_call_fn)(void **handler, void **msg, void *window, void *app);
static nh_to_any_fn nh_to_any;
static nh_call_fn nh_orig_call;

// Told which button of ours was clicked: what follows VIEW_MSG in its message.
typedef void (*nh_click_fn)(uint32_t button);
// Told of any other message for an element of ours, and which handler it has: a text field's (edit_users).
typedef void (*nh_other_fn)(nh_click_fn click, void **msg);
#define NH_MAX_OTHERS 8
static nh_other_fn nh_others[NH_MAX_OTHERS];
static __attribute__((unused)) void nh_on_other(nh_other_fn fn) {
    for (int i = 0; i < NH_MAX_OTHERS; i++)
        if (!nh_others[i]) {
            nh_others[i] = fn;
            return;
        }
}

struct nh_rc {
    size_t strong, weak;
    nh_click_fn click;
};

static void nh_nothing(void *data, void *msg, void *window, void *app) {
    (void)data;
    (void)msg;
    (void)window;
    (void)app;
}

static const struct {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
} NH_VTABLE = {NULL, sizeof(nh_click_fn), _Alignof(nh_click_fn), (void *)nh_nothing, (void *)nh_nothing, (void *)nh_nothing};

static void *nh_call(void **handler, void **msg, void *window, void *app) {
    if (!handler || handler[1] != (const void *)&NH_VTABLE) return nh_orig_call(handler, msg, window, app);
    uint64_t *m = msg ? our_msg(msg) : NULL;
    if (m) ((struct nh_rc *)handler[0])->click((uint32_t)m[0] - VIEW_MSG);
    for (int i = 0; !m && msg && i < NH_MAX_OTHERS && nh_others[i]; i++) nh_others[i](((struct nh_rc *)handler[0])->click, msg);
    return NULL;
}

// i_to_any, i_call: the two functions in the plugin's table. 0 when in.
static int nh_install(const struct native_build *b, int i_to_any, int i_call) {
    if (!nh_orig_call) nh_orig_call = (nh_call_fn)native_hook(b, i_call, (void *)nh_call);
    if (!nh_orig_call) return -1;
    nh_to_any = (nh_to_any_fn)NATIVE_AT(b, i_to_any);
    return 0;
}

// Turns the node into an element (0x20 bytes at out). id: a literal. 0 when made.
static int nh_element(void *out, const char *id, void *node, nh_click_fn click) {
    struct nh_rc *rc = nh_to_any ? ((alloc_fn)at(RUST_ALLOC))(sizeof *rc, _Alignof(struct nh_rc)) : NULL;
    if (!rc) return -1;
    *rc = (struct nh_rc){1, 1, click};
    uint8_t name[0x28] __attribute__((aligned(8))) = {2};   // ElementId::Name
    smol_static(name + 8, intern(id, strlen(id)));
    CALL_OUT(nh_to_any, out, name, node, rc, &NH_VTABLE);
    return 0;
}

#endif
