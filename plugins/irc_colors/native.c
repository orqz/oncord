// SPDX-License-Identifier: GPL-3.0-or-later
// IrcColors: each person's name in a colour of its own. In chat (chat_rows.h) a header only knows its message, so
// plugin.py writes each message's colour to native-irc-colors.txt; "@only_uncoloured 1" in it leaves names that have
// a role colour. A row of the member list (member_list.h) knows the person, so its colour is worked out here.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

#define IRC "IrcColors"

static struct cr_table *irc_table;

static int irc_color(uint64_t message, int coloured, uint32_t *rgba) {
    if (!native_on(IRC)) return 0;
    uint32_t c = cr_rgb(cr_get(irc_table, message));
    if (!c) return 0;
    const char *only = cr_opt(irc_table, "only_uncoloured");
    if (coloured && only && *only == '1') return 0;
    *rgba = c;
    return 1;
}

// xxHash64 with seed 0, as in plugin.py
#define XX1 0x9e3779b185ebca87ull
#define XX2 0xc2b2ae3d27d4eb4full
#define XX3 0x165667b19e3779f9ull
#define XX4 0x85ebca77c2b2ae63ull
#define XX5 0x27d4eb2f165667c5ull
static uint64_t xx_turn(uint64_t x, int by) { return x << by | x >> (64 - by); }
static uint64_t xx_round(uint64_t acc, uint64_t lane) { return xx_turn(acc + lane * XX2, 31) * XX1; }

static uint64_t xx_hash(const uint8_t *p, size_t n) {
    const uint8_t *end = p + n;
    uint64_t h = XX5, lane;
    if (n >= 32) {
        uint64_t v[4] = {XX1 + XX2, XX2, 0, -XX1};
        for (; end - p >= 32; p += 32)
            for (int k = 0; k < 4; k++) {
                memcpy(&lane, p + 8 * k, 8);
                v[k] = xx_round(v[k], lane);
            }
        h = xx_turn(v[0], 1) + xx_turn(v[1], 7) + xx_turn(v[2], 12) + xx_turn(v[3], 18);
        for (int k = 0; k < 4; k++) h = (h ^ xx_round(0, v[k])) * XX1 + XX4;
    }
    h += n;
    for (; end - p >= 8; p += 8) {
        memcpy(&lane, p, 8);
        h = xx_turn(h ^ xx_round(0, lane), 27) * XX1 + XX4;
    }
    if (end - p >= 4) {
        uint32_t half;
        memcpy(&half, p, 4);
        h = xx_turn(h ^ half * XX1, 23) * XX2 + XX3;
        p += 4;
    }
    while (p < end) h = xx_turn(h ^ *p++ * XX5, 11) * XX1;
    h = (h ^ h >> 33) * XX2;
    h = (h ^ h >> 29) * XX3;
    return h ^ h >> 32;
}

static int irc_listed(uint64_t server) {
    return native_on(IRC) && native_setting_on(IRC, "memberListColors", 1) && !(server && native_setting_on(IRC, "applyColorOnlyInDms", 0));
}

static int irc_member(uint64_t server, uint64_t user, int coloured, float hsla[4]) {
    if (!irc_listed(server) || (coloured && native_setting_on(IRC, "applyColorOnlyToUsersWithoutColor", 0))) return 0;
    char key[600];
    const char *seed = native_setting(IRC, "seed", "string");
    int n = snprintf(key, sizeof key, "%llu%s", (unsigned long long)user, seed ? seed : "");
    if (n < 0 || (size_t)n >= sizeof key) return 0;
    hsla[0] = (float)(xx_hash((const uint8_t *)key, (size_t)n) % 360) / 360.0f;
    hsla[1] = (float)native_setting_int(IRC, "saturation", 100, 0, 100) / 100.0f;
    hsla[2] = (float)native_setting_int(IRC, "lightness", 70, 0, 100) / 100.0f;
    hsla[3] = 1.0f;
    return 1;
}

// Changes when a row has to be made again
static uint64_t irc_value(uint64_t server, uint64_t user) {
    float hsla[4];
    if (!irc_member(server, user, 0, hsla)) return 0;
    return fnv1a((const uint8_t *)hsla, sizeof hsla) + (uint64_t)native_setting_on(IRC, "applyColorOnlyToUsersWithoutColor", 0);
}

static void irc_install(const struct native_build *b) {
    irc_table = cr_table("native-irc-colors.txt");
    if (cr_hook_names(b, IRC_NAME, irc_color)) fprintf(stderr, "[oncord] " IRC ": couldn't hook, off in chat\n");
    if (ml_after_names(b, 2, irc_value, NULL)) fprintf(stderr, "[oncord] " IRC ": couldn't hook, off in the member list\n");
    else ml_name_colour = irc_member;
}

NATIVE_PLUGIN(irc_colors, "IrcColors", IRC_BUILDS, IRC_NFN, IRC_NDATA, irc_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&irc_colors)
