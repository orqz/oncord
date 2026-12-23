// SPDX-License-Identifier: GPL-3.0-or-later
// DisableCallIdle: no leaving a DM call after 3 minutes alone, no move to a server's AFK channel
// when idle.
// Each timer is an async block that sleeps and then acts; its hooked Future::poll answers Ready at
// once.

#include "native.addr.h"

typedef uint8_t (*dci_poll_fn)(void *self, void *cx);   // Poll<()>: 0 = Ready, 1 = Pending
static dci_poll_fn dci_orig[DCI_NFN];

static uint8_t dci_dm(void *self, void *cx) {
    if (native_on("DisableCallIdle")) return 0;
    return dci_orig[DCI_DM](self, cx);
}
static uint8_t dci_afk_move(void *self, void *cx) {
    if (native_on("DisableCallIdle")) return 0;
    return dci_orig[DCI_AFK_MOVE](self, cx);
}
static uint8_t dci_afk_disconnect(void *self, void *cx) {
    if (native_on("DisableCallIdle")) return 0;
    return dci_orig[DCI_AFK_DISCONNECT](self, cx);
}

static void dci_install(const struct native_build *b) {
    static void *const detours[DCI_NFN] = {
        [DCI_DM] = (void *)dci_dm,
        [DCI_AFK_MOVE] = (void *)dci_afk_move,
        [DCI_AFK_DISCONNECT] = (void *)dci_afk_disconnect,
    };
    int n = 0;
    for (int i = 0; i < DCI_NFN; i++)
        if ((dci_orig[i] = (dci_poll_fn)native_hook(b, i, detours[i]))) n++;
    LOG("DisableCallIdle: %d of %d timers hooked\n", n, DCI_NFN);
}

NATIVE_PLUGIN(disable_call_idle, "DisableCallIdle", DCI_BUILDS, DCI_NFN, DCI_NDATA, dci_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&disable_call_idle)
