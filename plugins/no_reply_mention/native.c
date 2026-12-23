// SPDX-License-Identifier: GPL-3.0-or-later
// NoReplyMention: a reply starts with its ping on or off as the settings say.

// A click on Reply works out whether the ping starts on and whether the reply bar offers the
// switch. We change only the first, on the way to the function that opens the bar, so the bar shows
// what will be sent. With Shift held the ping starts off; without a switch it stays as it is.

// native-no-reply-mention.txt has the messages by people on the list.
// native-no-reply-mention-active gets this Phoenix's pid once the hook is in.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

#define NRM_NAME "NoReplyMention"

typedef void (*nrm_start_fn)(void *pane, uint64_t message, uint32_t ping, uint32_t offer);
static nrm_start_fn nrm_orig_start;
static struct cr_table *nrm_table;

// Does the reply start with its ping on? ping, offer: what Phoenix decided.
static int nrm_ping(int ping, int offer, int listed, int ping_listed, int shift_pings) {
    int usual = listed == ping_listed;
    if (ping) return usual;
    return offer && shift_pings && !usual;   // Shift was held
}

static void nrm_start(void *pane, uint64_t message, uint32_t ping, uint32_t offer) {
    ping &= 1;
    offer &= 1;
    if (native_on(NRM_NAME)) {
        const char *who = native_setting(NRM_NAME, "shouldPingListed", NULL);
        int now = nrm_ping((int)ping, (int)offer, cr_get(nrm_table, message) != NULL, !who || strcmp(who, "False"),
            native_setting_on(NRM_NAME, "inverseShiftReply", 0));
        LOG(NRM_NAME ": reply to %llu starts with the ping %s\n", (unsigned long long)message, now ? "on" : "off");
        ping = (uint32_t)now;
    }
    nrm_orig_start(pane, message, ping, offer);
}

static void nrm_say_active(int pid) {
    char path[512];
    cr_path(path, sizeof path, "native-no-reply-mention-active");
    FILE *f = fopen(path, "w");
    if (!f) return;
    fprintf(f, "%d\n", pid);
    fclose(f);
}

static void nrm_install(const struct native_build *b) {
    nrm_table = cr_table("native-no-reply-mention.txt");
    if (nrm_table) nrm_orig_start = (nrm_start_fn)native_hook(b, NRM_START, (void *)nrm_start);
    if (!nrm_orig_start) fprintf(stderr, "[oncord] " NRM_NAME ": couldn't hook the reply bar\n");
    else LOG(NRM_NAME ": the reply bar starts as set\n");
    nrm_say_active(nrm_orig_start ? (int)getpid() : 0);
}

NATIVE_PLUGIN(no_reply_mention, "NoReplyMention", NRM_BUILDS, NRM_NFN, NRM_NDATA, nrm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&no_reply_mention)
