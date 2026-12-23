// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysAnimate: what can move, moves.
// Emojis, GIFs and stickers: the getters of Discord's three settings are patched at start.
// Server icons and avatars: "is the mouse on it" is patched to be always so, also at start.
// Server banners: the clock that stops them is wound up again, which its switch turns on and off.
// Discord's own checks (reduced motion, battery) are left in place everywhere.

#include "native.addr.h"

// The server banner's clock: it plays for 5 seconds after the server is opened
#define AA_CLOCK_SET 0x00      // u32: 1 if it plays
#define AA_CLOCK_END 0x08      // u64: until when, in ms
#define AA_CLOCK_SEEN 0x10     // u8: the banner was already there the last time
#define AA_CLOCK_SOON 1000     // ms before the end at which it's wound up again

typedef void (*aa_clock_fn)(uint8_t *clock, const void *motion, uint32_t moves, uint32_t shown, uint64_t now);
static aa_clock_fn aa_orig_clock;

static int aa_wants(const char *kind) { return native_on("AlwaysAnimate") && native_setting_on("AlwaysAnimate", kind, 0); }

// Winding the clock up again needs a banner that "wasn't there before"
static void aa_clock(uint8_t *clock, const void *motion, uint32_t moves, uint32_t shown, uint64_t now) {
    uint64_t end;
    memcpy(&end, clock + AA_CLOCK_END, sizeof end);
    if ((!(clock[AA_CLOCK_SET] & 1) || end < now + AA_CLOCK_SOON) && aa_wants("banners")) clock[AA_CLOCK_SEEN] = 0;
    aa_orig_clock(clock, motion, moves, shown, now);
}

// Writes the patches [from, to) of the build, all or none. 0 when done.
static int aa_patch(const struct native_build *b, size_t from, size_t to) {
    for (size_t i = from; i < to; i++)
        if (!native_patch_fits(&b->patch[i])) return -1;
    for (size_t i = from; i < to; i++)
        if (native_poke((uint8_t *)(base + b->patch[i].addr), b->patch[i].to, b->patch[i].nto)) {
            while (i-- > from) native_poke((uint8_t *)(base + b->patch[i].addr), b->patch[i].from, b->patch[i].nfrom);
            return -1;
        }
    return 0;
}

static void aa_install(const struct native_build *b) {
    aa_orig_clock = (aa_clock_fn)native_hook(b, AA_CLOCK, (void *)aa_clock);
    if (!aa_orig_clock) fprintf(stderr, "[oncord] AlwaysAnimate: couldn't hook, server banners stop as usual\n");
    if (!native_on("AlwaysAnimate")) return;
    int icons = aa_wants("icons"), avatars = aa_wants("avatars");
    if (aa_patch(b, 0, AA_ICONS)) fprintf(stderr, "[oncord] AlwaysAnimate: couldn't patch, emojis and GIFs as set\n");
    if (icons && aa_patch(b, AA_ICONS, AA_AVATARS)) icons = 0;
    if (avatars && aa_patch(b, AA_AVATARS, AA_AVATARS + 1)) avatars = 0;
    LOG("AlwaysAnimate: emojis, GIFs and stickers%s%s\n", icons ? ", server icons" : "", avatars ? ", avatars" : "");
}

NATIVE_PLUGIN(always_animate, "AlwaysAnimate", AA_BUILDS, AA_NFN, AA_NDATA, aa_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&always_animate)
