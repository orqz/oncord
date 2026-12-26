// SPDX-License-Identifier: GPL-3.0-or-later
// Double click a message of yours to edit it, anyone else's to reply. Nothing is sent.

// The double click runs the chat pane's own Edit or Reply and is swallowed: passed on, it would
// focus the chat bar, closing the edit box, and select a word.

// A clear box over the row hears the mouse (mouse.h) and says which message it is. The hover bar
// can't: Phoenix also builds it for the row the mouse has left.

#include "../../preload/native/chat_rows.h"
#include "../../preload/native/mouse.h"
#include "native.addr.h"

#define MCA_NAME "MessageClickActions"

#define MCA_S_INSET 0x1c8       // StyleRefinement, as in dialog.h: top, right, bottom, left
#define MCA_S_POSITION 0x275    // u8: 1 absolute
#define MCA_MOVE_AT 0x4         // MouseMove in a PlatformInput: its position, two f32
#define MCA_MOVE_END 0x18
#define MCA_ROWS 512

static struct {
    uint64_t id;
    int edit, reply;
    int number;
} mca_row[MCA_ROWS];            // the rows drawn lately. One that didn't change isn't drawn again
static int mca_over;
static uint8_t mca_move[MCA_MOVE_END] __attribute__((aligned(8)));
static int mca_edit = 1, mca_reply = 1, mca_modifier = 0;

static void mca_settings(void) {
    mca_edit = native_setting_on(MCA_NAME, "enableDoubleClickToEdit", 1);
    mca_reply = native_setting_on(MCA_NAME, "enableDoubleClickToReply", 1);
    mca_modifier = native_setting_on(MCA_NAME, "requireModifier", 0);
}

static int mca_decide(int edit_shown, int reply_shown, int modifier_held) {
    if (mca_modifier && !modifier_held) return -1;
    if (edit_shown) return mca_edit ? CP_CMD_EDIT : -1;
    if (reply_shown) return mca_reply ? CP_CMD_REPLY : -1;
    return -1;
}

// Its place is number % MCA_ROWS, until another row gets that.
static int mca_place(uint64_t id, int edit, int reply) {
    static int last;
    int i = 0;
    while (i < MCA_ROWS && mca_row[i].id != id) i++;
    if (i == MCA_ROWS) {
        last = last % 0x3fffffff + 1;
        i = last % MCA_ROWS;
        mca_row[i].id = id, mca_row[i].number = last;
    }
    mca_row[i].edit = edit, mca_row[i].reply = reply;
    return mca_row[i].number;
}

static void mca_heard(int which, const struct ms_event *e) {
    if (e->kind == MS_MOVE && e->over) mca_over = which;
}

static void mca_box(bx_box box, int which) {
    uint8_t *s = bx_new(box);
    if (!s) return;
    cr_put(s, BX_SIZE, 2, 1);
    cr_put(s, BX_SIZE + 8, 2, 1);
    ms_listen(box, mca_heard, which);
}

static void *mca_node(void *row, uint64_t id, int edit, int reply) {
    if (!native_on(MCA_NAME)) return row;
    void *ear = NEW();
    uint8_t *s = cr_node_style(&ear);
    s[MCA_S_POSITION] = 1;
    for (int k = 0; k < 4; k++) cr_put(s, MCA_S_INSET + 8 * (size_t)k, 0, 0);
    ms_node(ear, mca_box, mca_place(id, edit, reply));
    return ADD_FIXED(row, ear);
}

// The row at a press, or -1. Rows move under a mouse that stays where it is, so Phoenix gets the
// last move once more, which tells the boxes.
static int mca_at(void *window, const uint8_t *event, void *app) {
    static uint8_t again[0x100] __attribute__((aligned(16)));   // more than a PlatformInput; a move owns nothing
    uint32_t tag;
    memcpy(&tag, mca_move, sizeof tag);
    mca_over = 0;
    if (tag != CP_TAG_MOUSE_MOVE) return -1;
    memset(again, 0, sizeof again);
    memcpy(again, mca_move, sizeof mca_move);
    memcpy(again + MCA_MOVE_AT, event + CP_MOUSE_AT, 2 * sizeof(float));
    ((void (*)(void *, void *, void *))oncord_cp_orig_dispatch)(window, again, app);
    int i = mca_over % MCA_ROWS;
    return mca_over && mca_row[i].number == mca_over ? i : -1;
}

static int mca_event(void *window, uint8_t *event, void *app) {
    uint32_t tag;
    memcpy(&tag, event, 4);
    if (tag == CP_TAG_MOUSE_MOVE) memcpy(mca_move, event, sizeof mca_move);
    if (tag != CP_TAG_MOUSE_DOWN) return 0;
    uint64_t clicks;
    memcpy(&clicks, event + CP_MOUSE_CLICKS, 8);
    if (clicks != 2 || event[CP_MOUSE_BUTTON] != CP_LEFT || !native_on(MCA_NAME)) return 0;
    mca_settings();
    int row = mca_at(window, event, app);
    if (row < 0) return 0;
    int cmd = mca_decide(mca_row[row].edit, mca_row[row].reply, event[CP_MOUSE_CMD] || event[CP_MOUSE_SHIFT]);
    if (cmd < 0) return 0;
    uint64_t message = mca_row[row].id;
    if (!cp_run(cmd, message, window, app)) return 0;
    LOG("MessageClickActions: %s %llu\n", cmd == CP_CMD_EDIT ? "editing" : "replying to",
        (unsigned long long)message);
    return 1;
}

static void mca_install(const struct native_build *b) {
    cr_styles(b, MCA_NODE_STYLE);
    if (bx_use(b, MCA_TEXT_NEW, MCA_TEXT_INTO_ANY, MCA_STYLE_DEBUG) || ms_use(b, MCA_NODE_DATA, MCA_NODE_RARE, MCA_IS_OVER) ||
        cp_install(b, mca_event)) {
        LOG("MessageClickActions: couldn't hook\n");
        return;
    }
    cp_on_node = mca_node;
    LOG("MessageClickActions: double click a message to edit or reply\n");
}

NATIVE_PLUGIN(message_click_actions, "MessageClickActions", MCA_BUILDS, MCA_NFN, CP_NDATA, mca_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&message_click_actions)
