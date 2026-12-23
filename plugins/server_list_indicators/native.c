// SPDX-License-Identifier: GPL-3.0-or-later
// ServerListIndicators: how many friends are online and how many servers you're in, under the Home
// button (rail.h). plugin.py writes
// native-server-list-indicators.txt:
//     @friends<TAB>"3 online"        (empty: not shown)
//     @servers<TAB>"42 servers"

#include "../../preload/native/rail.h"
#include "native.addr.h"

#define SLI_TEXT 14          // Mana's text style: 12 px, semibold
#define SLI_LINE 16          // its height
#define SLI_BELOW 4

static const char *const SLI_KEYS[] = {"friends", "servers"};
static struct cr_table *sli_file;

static const char *sli_text(size_t i) {
    const char *text = native_on("ServerListIndicators") ? cr_opt(sli_file, SLI_KEYS[i]) : NULL;
    return text && *text ? text : NULL;
}

static float sli_measure(uint64_t *stamp) {
    float h = 0;
    cr_reload(sli_file);
    for (size_t i = 0; i < 2; i++) {
        const char *text = sli_text(i);
        for (const char *p = text; p && *p; p++) *stamp = (*stamp ^ (uint8_t)*p) * 0x100000001b3ull + i;
        if (text) h += SLI_LINE;
    }
    return h > 0 ? h + SLI_BELOW : 0;
}

static int sli_build(void *any, void **cx) {
    bx_box column;
    uint8_t *s = bx_column(column, 0);
    if (!s) return 0;
    s[BX_ALIGN] = 4;
    bx_side(s, BX_PADDING, BX_BOTTOM, SLI_BELOW);
    uint32_t colour = bx_colour(cx, "text-default", 0xdbdee1ff);
    int n = 0;
    for (size_t i = 0; i < 2; i++) {
        const char *text = sli_text(i);
        if (!text) continue;
        bx_text(column, text, SLI_TEXT, colour);
        n++;
    }
    bx_done(column, any);
    return n > 0;
}

static void sli_install(const struct native_build *b) {
    sli_file = cr_table("native-server-list-indicators.txt");
    if (rail_add(b, 0, sli_measure, sli_build))
        fprintf(stderr, "[oncord] ServerListIndicators: couldn't get into the server list, off\n");
    else LOG("ServerListIndicators: under Home\n");
}

NATIVE_PLUGIN(server_list_indicators, "ServerListIndicators", SLI_BUILDS, SLI_NFN, SLI_NDATA, sli_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&server_list_indicators)
