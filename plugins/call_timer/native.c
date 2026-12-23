// SPDX-License-Identifier: GPL-3.0-or-later
// CallTimer: a row in the user panel (panel.h) with how long you've been in the voice call. Same
// idea as Vencord's callTimer. plugin.py writes native-call-timer.txt:
//     @since<TAB>Unix ms you joined (empty: not in a call)
//     @format<TAB>stopwatch | human   ("1d 02:03:04" / "1d 2h 3m 4s")

#include "../../preload/native/panel.h"
#include "native.addr.h"

static struct cr_table *ct_file;

// Vencord's two formats. Keep in step with format_duration in plugin.py.
static void ct_format(char *out, size_t n, long long ms, int human) {
    long long days = ms / 86400000, hours = ms % 86400000 / 3600000;
    long long minutes = ms % 3600000 / 60000, seconds = ms % 60000 / 1000;
    char day[24] = "";
    if (days) snprintf(day, sizeof day, "%lldd ", days);
    if (human) {
        if (days || hours) snprintf(out, n, "%s%lldh %lldm %llds", day, hours, minutes, seconds);
        else if (minutes) snprintf(out, n, "%lldm %llds", minutes, seconds);
        else snprintf(out, n, "%llds", seconds);
    } else if (days || hours) {
        snprintf(out, n, "%s%02lld:%02lld:%02lld", day, hours, minutes, seconds);
    } else {
        snprintf(out, n, "%02lld:%02lld", minutes, seconds);
    }
}

static void ct_fill(struct panel_row *r) {
    cr_reload(ct_file);
    const char *since = cr_opt(ct_file, "since");
    if (!since || !*since) return;
    long long ms = rd_wall_ms() - (long long)strtoull(since, NULL, 10);
    if (ms < 0) ms = 0;
    const char *format = cr_opt(ct_file, "format");
    char t[64];
    ct_format(t, sizeof t, ms, format && !strcmp(format, "human"));
    snprintf(r->text, sizeof r->text, "In voice for %s", t);
    r->rgba = 0x23a55aff;   // Discord's "Voice Connected" green
}

static void ct_install(const struct native_build *b) {
    ct_file = cr_table("native-call-timer.txt");
    if (panel_add(b, "CallTimer", ct_fill, NULL)) fprintf(stderr, "[oncord] CallTimer: couldn't get into the user panel, off\n");
    else LOG("CallTimer: in the user panel\n");
}

NATIVE_PLUGIN(call_timer, "CallTimer", CT_BUILDS, CT_NFN, CT_NDATA, ct_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&call_timer)
