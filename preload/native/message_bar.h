// SPDX-License-Identifier: GPL-3.0-or-later
// Plugins' buttons on the bar over a message, and their notes under a message (MessageButtonsAPI).
// What a plugin does to get one: docs/writing-plugins.md. The files: docs/native-ipc.md.

// A button is one of Phoenix's own, made by the function that makes Edit and Reply, so its size,
// colours, hover look and tooltip are Discord's. The bar is built only for the row under the mouse.

// MB_FIRST  the bar's first step, "Add Reaction": step(node, &shown, &&ctx) -> node. Ours go in
//           before it. ctx: {&props, &colours, &message id, &the open button's kind}
// MB_BUTTON button(ctx, id, id len, icon, &label, kind, red, enabled) -> node
// MB_TAKE   and MB_TAKE2: (window, app, handler, click): the two receivers of a row's clicks
// MB_CLICK  (click) -> &MessagesMsg, as both receivers read it
// MB_UNDER  (node, &{&flag, row, colours, ..}) -> node: the last thing that goes in the column with
//           the message's text, in every row and both display modes
// MB_ITALIC (node) -> node
#ifndef ONCORD_MESSAGE_BAR_H
#define ONCORD_MESSAGE_BAR_H

#include "chat_pane.h"
#include "chat_rows.h"
#include "menu_entries.h"
#include "redraw.h"

enum {
    MB_FIRST = CP_NFN,
    MB_BUTTON,
    MB_TAKE,
    MB_TAKE2,
    MB_CLICK,
    MB_UNDER,
    MB_ITALIC,
    MB_NODE_NEW,
    MB_NODE_ADD,
    MB_TEXT_SET,
    MB_TEXT_HSLA,
    MB_BOUNDS,                 // redraw.h's RD_BOUNDS_AT
    MB_NFN
};
enum {
    MB_NDATA = CP_NDATA
};

// A click's message: {0xab, the command, message id, the button's kind (u8)}. The kinds are Phoenix's
// numbers of its own buttons, below 0x20; it only compares and keeps them.
#define MB_MSG_TAG 0xabu
#define MB_MSG_BAR 0x800000000000003eull
#define MB_KIND 0x40               // ours: MB_KIND + the entry's slot
#define MB_MAX 12                  // buttons on one bar at most

#define MB_ROW_MESSAGE 0x1f8       // MessageRow: the message id
#define MB_MUTED 0xd38             // colours: the grey of "Forwarded"

typedef void *(*mb_step_fn)(void *node, const uint8_t *shown, void *const **ctx);
typedef void *(*mb_button_fn)(void *const *ctx, const char *id, size_t len, uint32_t icon, void *label, uint32_t kind,
    uint32_t red, uint32_t enabled);
typedef void (*mb_take_fn)(void *window, void *app, void *handler, void *click);
typedef const uint64_t *(*mb_click_fn)(void *click);
typedef void *(*mb_under_fn)(void *node, void *const *args);

static const struct native_build *mb_b;
static const char *mb_gate;                // the API plugin's name: its switch
static mb_step_fn mb_orig_first;
static mb_take_fn mb_orig_take[2];
static mb_under_fn mb_orig_under;

static uint8_t *mb_window;                 // the window of the last mouse or key event, and its App
static void *mb_app;
#define MB_VIEWS_AT 0x2e30                 // window: the views being drawn, a Vec (capacity, pointer, length)

// The view being drawn; 0 if it can't be told
static uint64_t mb_view(void) {
    uint64_t v[3], view;
    if (!mb_window || !fits(B, CURRENT_VIEW)) return 0;
    if (!mem_read(v, mb_window + MB_VIEWS_AT, sizeof v) || !v[2] || v[2] > v[0] || v[0] > 4096) return 0;
    return mem_read(&view, (const void *)(uintptr_t)(v[1] + 8 * (v[2] - 1)), sizeof view) ? view : 0;
}

// The mouse on a message

// Entries of kind "hover" run once the mouse has rested on their message for MB_REST ms. The bar is
// built each frame while the mouse is there, so only the first one starts the wait.
#define MB_REST 300
static uint64_t mb_over, mb_asked;
static long long mb_since;                 // when the mouse came on mb_over

static void mb_rested(void) {
    if (!mb_over || cp_hover != mb_over || mb_asked == mb_over) return;
    long long left = mb_since + MB_REST - oncord_now_ms();
    if (left > 20) {   // the wait began on another message
        rd_after((int)left, mb_rested);
        return;
    }
    mb_asked = mb_over;
    me_when_reload();
    for (size_t i = 0; i < me_n; i++) {
        const struct me_entry *e = &me_list[i];
        if (e->kind != ME_HOVER || !me_applies(e, mb_over)) continue;
        struct me_click d = {e->plugin, e->action, mb_gate, 0, mb_over, ME_HOVER, 0};
        me_clicked(&d, NULL, NULL, NULL);
    }
}

static void mb_hovered(uint64_t mid) {
    if (mid == mb_over) return;
    mb_over = mid;
    mb_asked = 0;
    mb_since = oncord_now_ms();
    if (me_count(ME_HOVER, mid, 0)) rd_after(MB_REST, mb_rested);
}

// Buttons

// The views that drew the bar lately. More than one: when a message gets shorter, the mouse is on the
// next one for a moment.
#define MB_BARS 4
static uint64_t mb_bars[MB_BARS];

static void mb_bar_drawn(void) {
    uint64_t view = mb_view();
    size_t i = 0;
    while (i < MB_BARS - 1 && mb_bars[i] != view) i++;
    memmove(mb_bars + 1, mb_bars, i * sizeof *mb_bars);
    mb_bars[0] = view;
}

static struct cr_table *mb_names;          // message id -> the label of its own_label button

// In a narrow chat the bar would be cut off on its left. How many of our buttons fit: Phoenix has four of its own
// besides the quick reactions, each is MB_EACH wide, and MB_AROUND is the bar's padding and its distance from the edge.
#define MB_EACH 28
#define MB_AROUND 48
static int mb_fit(float width, int quick) {
    int n = (int)((width - MB_AROUND) / MB_EACH) - 4 - quick;
    return width <= 0 || n > MB_MAX ? MB_MAX : n > 0 ? n
                                                     : 0;
}

static void *mb_first_hook(void *node, const uint8_t *shown, void *const **ctx_at) {
    void *const *ctx = ctx_at ? *ctx_at : NULL;
    const uint64_t *id = ctx ? ctx[2] : NULL;
    if (id && *id && native_on(mb_gate)) {
        mb_hovered(*id);
        mb_bar_drawn();
    }
    if (node && id && *id && native_on(mb_gate) && me_count(ME_BUTTON, *id, 0)) {
        int n = 0, may_send = ((const uint8_t *)ctx[0])[CP_PROPS_REPLY] != 0;   // "Reply" is there
        int quick = native_on("MoreQuickReactions") ? native_setting_int("MoreQuickReactions", "reactionCount", 5, 1, 20) : 3;
        int room = mb_fit(rd_width(mb_window), quick);
        for (size_t i = 0; i < me_n && n < room; i++) {
            struct me_entry *e = &me_list[i];
            if (e->kind != ME_BUTTON || (e->needs_send && !may_send) || !me_applies(e, *id)) continue;
            if (e->icon == 0xffff && e->icon_name && icon_list() && icon_list()[0]) e->icon = icon_named(e->icon_name, 0xffff);
            if (e->icon == 0xffff) continue;   // a button is only its icon
            const char *name = e->own_label ? cr_get(mb_names, *id) : e->label;
            if (!name || !*name) continue;
            buf label;
            if (e->own_label) smol_static(label, intern(name, strlen(name)));
            else text(label, name);
            void *b = ((mb_button_fn)NATIVE_AT(mb_b, MB_BUTTON))(ctx, e->id, strlen(e->id), e->icon, label,
                MB_KIND + (uint32_t)e->slot, 0, 1);
            node = cr_add(node, b);
            n++;
        }
    }
    return mb_orig_first(node, shown, ctx_at);
}

// Notes

// native-message-notes.txt: "message id<TAB>notes", MB_NEXT between two plugins' notes. In one,
// MB_LINE is a line break and MB_FOOT comes before a small last line.
#define MB_NEXT '\x1e'
#define MB_LINE '\v'
#define MB_FOOT '\f'
static struct cr_table *mb_notes;

// The rows drawn lately, to draw them again when their note changed
#define MB_ROWS 128
static struct {
    uint64_t mid, view;
    const char *shown;
} mb_rows[MB_ROWS];
static size_t mb_next;

static const char *mb_note(uint64_t mid) {
    const char *t = native_on(mb_gate) ? cr_get(mb_notes, mid) : NULL;
    return t && *t ? t : NULL;
}

static void mb_drawn(uint64_t mid, const char *shown) {
    uint64_t view = mb_view();
    if (!view) return;
    size_t i = 0;
    while (i < MB_ROWS && (mb_rows[i].mid != mid || mb_rows[i].view != view)) i++;
    if (i == MB_ROWS) {
        i = mb_next;
        mb_next = (mb_next + 1) % MB_ROWS;
        mb_rows[i].mid = mid;
        mb_rows[i].view = view;
    }
    mb_rows[i].shown = shown;
}

static void mb_redraw(size_t row) {
    rd_notify(mb_app, (uint32_t)mb_rows[row].view, (uint32_t)(mb_rows[row].view >> 32));
}

// The bar under the mouse stays as it was built: a button that switched gets its other icon here.
static void mb_bar_tick(void) {
    static struct timespec was;
    me_when_reload();
    if (me_when_mtime.tv_sec == was.tv_sec && me_when_mtime.tv_nsec == was.tv_nsec) return;
    was = me_when_mtime;
    if (!mb_app || !rd_notify) return;
    for (size_t i = 0; i < MB_BARS; i++)
        if (mb_bars[i]) rd_notify(mb_app, (uint32_t)mb_bars[i], (uint32_t)(mb_bars[i] >> 32));
}

static void mb_tick(void) {
    mb_bar_tick();
    static const struct nf_data *was;
    cr_reload(mb_notes);
    const struct nf_data *now = __atomic_load_n(&mb_notes->file.cur, __ATOMIC_SEQ_CST);
    static int was_on = -1;
    int on = native_on(mb_gate);
    if ((now == was && on == was_on) || !mb_app || !rd_notify) return;
    was = now;
    was_on = on;
    for (size_t i = 0; i < MB_ROWS; i++) {
        if (!mb_rows[i].mid) continue;
        const char *want = mb_note(mb_rows[i].mid);
        if (want == mb_rows[i].shown || (want && mb_rows[i].shown && !strcmp(want, mb_rows[i].shown))) continue;
        mb_rows[i].shown = want;
        mb_redraw(i);
    }
}

// After a click, look for its note a few times sooner than the tick would.
static int mb_hurry;
static void mb_soon(void) {
    mb_tick();
    if (mb_hurry-- > 0) rd_after(80, mb_soon);
}

static void *mb_line(const char *s, size_t n, uint32_t rgba, int foot) {
    char line[4001];
    if (n > sizeof line - 1) n = sizeof line - 1;
    for (size_t i = 0; i < n; i++) line[i] = s[i] == MB_LINE ? '\n' : s[i];
    line[n] = 0;
    void *t = cr_text_node(line, rgba);
    if (!t) return NULL;
    if (foot) return have_looks() ? ((text_style_fn)at(TEXT_STYLE))(t, 15) : t;
    return ((void *(*)(void *))NATIVE_AT(mb_b, MB_ITALIC))(t);
}

static void *mb_under_hook(void *node, void *const *args) {
    uint64_t mid = 0;
    const uint8_t *row = args ? args[1] : NULL, *colours = args ? args[2] : NULL;
    if (row) memcpy(&mid, row + MB_ROW_MESSAGE, sizeof mid);
    if (node && mid && colours) {
        const char *note = mb_note(mid);
        rd_start();
        mb_drawn(mid, note);
        if (note) {
            uint32_t grey = *(const uint32_t *)(colours + MB_MUTED);
            for (const char *p = note; *p;) {
                size_t n = strcspn(p, (char[]){MB_NEXT, 0}), body = strcspn(p, (char[]){MB_NEXT, MB_FOOT, 0});
                if (body) node = cr_add(node, mb_line(p, body, grey, 0));
                if (body + 1 < n) node = cr_add(node, mb_line(p + body + 1, n - body - 1, grey, 1));
                p += n + (p[n] != 0);
            }
        }
    }
    return mb_orig_under(node, args);
}

// Clicks

// 1 if the click was on one of our buttons: the proxy runs the plugin's handler.
static int mb_taken(void *click) {
    const uint64_t *m = ((mb_click_fn)NATIVE_AT(mb_b, MB_CLICK))(click);
    if (!m || m[0] != MB_MSG_TAG || m[1] != MB_MSG_BAR || (uint8_t)m[3] < MB_KIND) return 0;
    int slot = (uint8_t)m[3] - MB_KIND;
    if (slot < me_nslots && me_slots[slot].kind == ME_BUTTON) {
        struct me_click d = {me_slots[slot].plugin, me_slots[slot].action, mb_gate, 0, m[2], ME_BUTTON, 0};
        me_clicked(&d, NULL, NULL, NULL);
        cp_clicked_ours = oncord_now_ms();
        if (mb_hurry <= 0) rd_after(80, mb_soon);
        mb_hurry = 60;
    }
    return 1;
}
static void mb_take_hook(void *window, void *app, void *handler, void *click) {
    if (!mb_taken(click)) mb_orig_take[0](window, app, handler, click);
}
static void mb_take2_hook(void *window, void *app, void *handler, void *click) {
    if (!mb_taken(click)) mb_orig_take[1](window, app, handler, click);
}

static int mb_event(void *window, uint8_t *event, void *app) {
    (void)event;
    mb_window = window;
    mb_app = app;
    return 0;
}

static int mb_install(const struct native_build *b, const char *gate) {
    mb_b = b;
    mb_gate = gate;
    mb_notes = cr_table("native-message-notes.txt");
    mb_names = cr_table("native-button-names.txt");
    if (!mb_notes || !mb_names) return -1;
    cr_nodes(b, MB_NODE_NEW, MB_NODE_ADD, MB_TEXT_SET, MB_TEXT_HSLA);
    rd_set_notify(at(APP_NOTIFY));
    mb_orig_take[0] = (mb_take_fn)native_hook(b, MB_TAKE, (void *)mb_take_hook);
    mb_orig_take[1] = (mb_take_fn)native_hook(b, MB_TAKE2, (void *)mb_take2_hook);
    if (!mb_orig_take[0] || !mb_orig_take[1]) return -1;   // no buttons then: a click would do nothing
#if NATIVE_LINUX   // its first bytes end at a jump
    mb_orig_first = (mb_step_fn)hook_branch(NATIVE_AT(b, MB_FIRST), b->start[MB_FIRST].p, b->start[MB_FIRST].n, (void *)mb_first_hook);
#else
    mb_orig_first = (mb_step_fn)native_hook(b, MB_FIRST, (void *)mb_first_hook);
#endif
    mb_orig_under = (mb_under_fn)native_hook(b, MB_UNDER, (void *)mb_under_hook);
    rd_on_tick(mb_tick);
    return mb_orig_first && mb_orig_under && !cp_install(b, mb_event) ? 0 : -1;
}

#endif
