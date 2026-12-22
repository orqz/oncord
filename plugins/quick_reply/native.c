// SPDX-License-Identifier: GPL-3.0-or-later

#include "native.addr.h"

#define QR_NAME "QuickReply"
#define QR_FRESH 2000
#define QR_IDLE 30000            // ms without a step: start from the newest again

static uint64_t qr_target;
static long long qr_last;
static const struct native_build *qr_b;

struct qr_listener {
    uint8_t pane[CP_HANDLE];
    uintptr_t fn;
};
typedef void(CP_ABI *qr_listen_fn)(const struct qr_listener *self, const void *event, void *window, void *app);

// Closes the reply bar, as its X button does. 1 if it ran.
static int qr_cancel(void *window, void *app) {
    if (!qr_b || !cp_have_pane || !app || !cp_handle_ok(cp_pane)) return 0;
    struct qr_listener l;
    memcpy(l.pane, cp_pane, CP_HANDLE);
    l.fn = (uintptr_t)RAW(NATIVE_AT(qr_b, QR_CANCEL));   // Phoenix calls it plainly
    ((qr_listen_fn)NATIVE_AT(qr_b, QR_LISTEN))(&l, NULL, window, app);
    return 1;
}

static int qr_can(const struct cp_seen *s, int edit) {
    return edit ? s->edit : s->reply || s->edit;
}

static uint64_t qr_pick(const struct cp_seen *seen, size_t n, uint64_t from, int up, int edit) {
    long long newest = 0;
    for (size_t i = 0; i < n; i++)
        if (seen[i].when > newest) newest = seen[i].when;
    int from_shown = 0;
    for (size_t i = 0; i < n; i++)
        if (seen[i].id == from && seen[i].when >= newest - QR_FRESH) from_shown = 1;
    uint64_t best = 0;
    for (size_t i = 0; i < n; i++) {
        const struct cp_seen *s = &seen[i];
        if (s->when < newest - QR_FRESH || !qr_can(s, edit)) continue;
        if (!from_shown) {
            if (up && s->id > best) best = s->id;                       // the newest
        } else if (up ? s->id < from && s->id > best : s->id > from && (!best || s->id < best)) {
            best = s->id;
        }
    }
    return best;
}

static int qr_past_newest(const struct cp_seen *seen, size_t n, uint64_t from, int up, int edit) {
    if (up || edit || !from) return 0;
    long long newest = 0;
    for (size_t i = 0; i < n; i++)
        if (seen[i].when > newest) newest = seen[i].when;
    for (size_t i = 0; i < n; i++)
        if (seen[i].id == from && seen[i].when >= newest - QR_FRESH) return 1;
    return 0;
}

static int qr_event(void *window, uint8_t *event, void *app) {
    uint32_t tag;
    memcpy(&tag, event, 4);
    if (tag != CP_TAG_KEY_DOWN || !event[CP_KEY_CMD] || event[CP_KEY_ALT] || event[CP_KEY_NOT_CMD]) return 0;
    const char *key;
    size_t len;
    memcpy(&key, event + CP_KEY_PTR, sizeof key);
    memcpy(&len, event + CP_KEY_LEN, sizeof len);
    char k[5] = {0};
    if (len < 2 || len > 4 || !mem_read(k, key, len)) return 0;
    int up = !strcmp(k, "up");
    if (!up && strcmp(k, "down")) return 0;
    if (!native_on(QR_NAME)) return 0;
    int edit = event[CP_KEY_SHIFT] != 0;
    long long now = oncord_now_ms();
    if (now - qr_last > QR_IDLE) qr_target = 0;
    uint64_t to = qr_pick(cp_seen, cp_nseen, qr_target, up, edit);
    if (!to && qr_past_newest(cp_seen, cp_nseen, qr_target, up, edit)) {   // down past the newest
        if (!qr_cancel(window, app)) return 0;
        LOG("QuickReply: reply closed\n");
        qr_target = 0;
        return 1;
    }
    if (!to) {   // why not, for the log: what's on screen
        long long newest = 0;
        int shown = 0, can = 0;
        for (size_t i = 0; i < cp_nseen; i++)
            if (cp_seen[i].when > newest) newest = cp_seen[i].when;
        for (size_t i = 0; i < cp_nseen; i++)
            if (cp_seen[i].when >= newest - QR_FRESH) shown++, can += qr_can(&cp_seen[i], edit);
        LOG("QuickReply: no message to %s (%d on screen, %d of them can be; from %llu)\n", edit ? "edit" : "reply to",
            shown, can, (unsigned long long)qr_target);
        return 0;
    }
    if (!cp_run(edit ? CP_CMD_EDIT : CP_CMD_REPLY, to, window, app)) return 0;
    qr_target = to;
    qr_last = now;
    LOG("QuickReply: %s %llu\n", edit ? "editing" : "replying to", (unsigned long long)to);
    return 1;
}

static void qr_install(const struct native_build *b) {
    qr_b = b;
    if (cp_install(b, qr_event)) return;
    LOG("QuickReply: %s+Up/Down to reply, with Shift to edit\n", NATIVE_MAC ? "Cmd" : "Ctrl");
}

NATIVE_PLUGIN(quick_reply, "QuickReply", QR_BUILDS, QR_NFN, CP_NDATA, qr_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&quick_reply)
