// SPDX-License-Identifier: GPL-3.0-or-later
// UserVoiceShow's marks after names in the member list (member_list.h). plugin.py writes
// native-voice-marks.txt: "user id<TAB>on", "muted" or "deaf".

#include "../../preload/native/member_list.h"
#include "../../preload/native/panel.h"

static struct cr_table *uvl_file;

static uint64_t uvl_value(uint64_t server, uint64_t user) {
    static int was_on;
    int on = native_on("UserVoiceShow");
    (void)server;
    if (on && !was_on) panel_request("UserVoiceShow", "marks");   // the file is as old as the switch
    was_on = on;
    const char *kind = on ? cr_get(uvl_file, user) : NULL;
    if (!kind) return 0;
    if (*kind == 'd') return 3;
    return *kind == 'm' ? 2 : 1;
}

static void *uvl_draw(uint64_t value, void **cx) {
    static const char *const ICON[] = {"icons/VoiceNormal.svg", "icons/MicrophoneSlash.svg", "icons/HeadphonesSlash.svg"};
    return ml_icon(ICON[value - 1], bx_colour(cx, "icon-subtle", 0x949ba4ff), 16);
}

// b: the plugin's build entry, with member_list.h's rows first
static void uvl_install(const struct native_build *b) {
    uvl_file = cr_table("native-voice-marks.txt");
    if (ml_after_names(b, 2, uvl_value, uvl_draw)) fprintf(stderr, "[oncord] UserVoiceShow: couldn't mark names in the member list\n");
    else LOG("UserVoiceShow: in the member list\n");
}
