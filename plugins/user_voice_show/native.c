// SPDX-License-Identifier: GPL-3.0-or-later
// UserVoiceShow: who is in voice, in the member list (native.list.c), and the channel the person is in, in the
// full profile (profile.h). The small one has Phoenix's own card, which the full profile keeps behind its
// Activity tab.

#include "../../preload/native/profile.h"
#include "native.addr.h"
#include "native.list.c"

static void uvs_install(const struct native_build *b) {
    if (pf_add(b, "UserVoiceShow", "native-profile-voice.txt", PF_FULL, 0))
        fprintf(stderr, "[oncord] UserVoiceShow: couldn't get into the profile\n");
}

// Registered twice, as the two parts have a table each: one still works where the other doesn't fit.
NATIVE_PLUGIN(user_voice_show, "UserVoiceShow", UVS_BUILDS, UVS_NFN, UVS_NDATA, uvl_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&user_voice_show)
NATIVE_PLUGIN(user_voice_profile, "UserVoiceShow", PF_BUILDS, PF_NFN, PF_NDATA, uvs_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&user_voice_profile)
