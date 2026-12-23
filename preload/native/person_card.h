// SPDX-License-Identifier: GPL-3.0-or-later
// Opens someone's small profile at a point in the window, as Phoenix does it. AccountPanelServerProfile has the
// addresses and calls pc_use(); WhoReacted opens profiles with them too.

// The workspace opens it. A Context keeps its view's handle, and the overlay list (overlay.h) is built with the
// workspace's. The handle's TypeId and ref counts are checked, and Phoenix borrows the view itself (view.h).
#ifndef ONCORD_PERSON_CARD_H
#define ONCORD_PERSON_CARD_H

#include "overlay.h"
#include "view.h"

// Rows of the plugin's table
struct pc_rows {
    struct view_rows view;
    int type, name, guild, open;     // data: Workspace's TypeId and name; fn: the open server, the profile
    size_t name_len;
};
struct pc_click {
    uint64_t person;                 // 0: only ask if a server is open
    float at[2];
    void *window;
    int anywhere;                    // also without an open server
    int server, opened;              // answers
};
typedef void (*pc_open_fn)(void *workspace, uint64_t user, uint64_t has_channel, uint64_t channel, float x, float y, void *window, void **cx);
static struct pc_rows pc_r;
static uint8_t pc_workspace[CP_HANDLE] __attribute__((aligned(8)));
static int pc_have_workspace;

static void pc_overlays(struct ov_vec *v, void *window, void **cx) {
    (void)v;
    (void)window;
    const uint8_t *handle = (const uint8_t *)(cx + 1);
    pc_have_workspace = cx && !memcmp(handle + 16, NATIVE_DATA(pc_r.view.b, pc_r.type), 16) && cp_handle_ok(handle);
    if (pc_have_workspace) memcpy(pc_workspace, handle, CP_HANDLE);
}

static void pc_go(void *data, uint8_t *workspace, void **cx) {
    struct pc_click *k = data;
    const struct native_build *b = pc_r.view.b;
    k->server = view_id(NATIVE_AT(b, pc_r.guild), workspace, cx[0]) != 0;
    if (!k->person || (!k->server && !k->anywhere)) return;
    ((pc_open_fn)NATIVE_AT(b, pc_r.open))(workspace, k->person, 0, 0, k->at[0], k->at[1], k->window, cx);
    k->opened = 1;
}

static int pc_ready(void) { return pc_have_workspace && cp_handle_ok(pc_workspace); }

// UI thread, while no view is being drawn: from chat_pane.h's callback. 1 if the workspace was asked.
static int pc_run(struct pc_click *k, void *app) {
    if (!pc_ready()) return 0;
    return view_update(&pc_r.view, app, pc_workspace, NATIVE_DATA(pc_r.view.b, pc_r.type),
        (const char *)NATIVE_DATA(pc_r.view.b, pc_r.name), pc_r.name_len, pc_go, k);
}

// overlays: the OVERLAYS row. 0 when it can be used.
static int pc_use(const struct pc_rows *r, int overlays) {
    pc_r = *r;
    return ov_on_list(r->view.b, overlays, pc_overlays);
}

#endif
