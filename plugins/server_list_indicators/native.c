// SPDX-License-Identifier: GPL-3.0-or-later
// ServerListIndicators: how many friends are online and how many servers you're in, as a line in
// the user panel (panel.h). plugin.py writes
// native-server-list-indicators.txt:
//     @text<TAB>"3 online · 42 servers" (empty: no row)

#include "../../preload/native/panel.h"
#include "native.addr.h"

static struct cr_table *sli_file;

static void sli_fill(struct panel_row *r) {
    cr_reload(sli_file);
    const char *text = cr_opt(sli_file, "text");
    if (!text || !*text) return;
    panel_fit(r->text, sizeof r->text, text, 40);
}

static void sli_install(const struct native_build *b) {
    sli_file = cr_table("native-server-list-indicators.txt");
    if (panel_add(b, "ServerListIndicators", sli_fill, NULL))
        fprintf(stderr, "[oncord] ServerListIndicators: couldn't get into the user panel, off\n");
    else LOG("ServerListIndicators: in the user panel\n");
}

NATIVE_PLUGIN(server_list_indicators, "ServerListIndicators", SLI_BUILDS, SLI_NFN, SLI_NDATA, sli_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&server_list_indicators)
