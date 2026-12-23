// SPDX-License-Identifier: GPL-3.0-or-later
// MoreQuickReactions: more of your most used emojis on the message hover bar. Phoenix's constant take(3) becomes the reactionCount setting at
// start.

#include "native.addr.h"

#define MQR_DEFAULT 5
#define MQR_MOST 20

// "%MoreQuickReactions<TAB>reactionCount<TAB>number<TAB>5..." in native-state.txt
static int mqr_count(void) {
    return native_setting_int("MoreQuickReactions", "reactionCount", MQR_DEFAULT, 1, MQR_MOST);
}

// Copies the take's instruction from `from` to `to` with n as its count.
static void mqr_encode(const uint8_t *from, size_t len, int n, uint8_t *to) {
    memcpy(to, from, len);
#if NATIVE_MAC
    // movz: the immediate is bits 5..20
    uint32_t w;
    memcpy(&w, to, 4);
    w = (w & ~(0xffffu << 5)) | ((uint32_t)n << 5);
    memcpy(to, &w, 4);
#else
    // the imm32 is the instruction's last four bytes
    to[len - 4] = (uint8_t)n;
#endif
}

static void mqr_install(const struct native_build *b) {
    if (!native_on("MoreQuickReactions")) return;
    const struct native_patch *p = &b->patch[0];
    int n = mqr_count();
    uint8_t to[8];
    if (p->nfrom > sizeof to) return;
    mqr_encode(p->from, p->nfrom, n, to);
    // FROM was already checked with the build
    if (native_poke((uint8_t *)(base + p->addr), to, p->nfrom))
        fprintf(stderr, "[oncord] MoreQuickReactions: couldn't patch, off\n");
    else LOG("MoreQuickReactions: %d quick reactions\n", n);
}

NATIVE_PLUGIN(more_quick_reactions, "MoreQuickReactions", MQR_BUILDS, MQR_NFN, MQR_NDATA, mqr_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&more_quick_reactions)
