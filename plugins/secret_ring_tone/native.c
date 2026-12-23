// SPDX-License-Identifier: GPL-3.0-or-later
// SecretRingToneEnabler: calls always ring with one of Discord's two secret ringtones; with
// onlySnow, always the Snow Halation one. Phoenix's once in
// a thousand calls roll is patched at start; it keeps its first pick for the session anyway.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

static void sr_install(const struct native_build *b) {
    if (!native_on("SecretRingToneEnabler")) return;
    if (native_patch_all(b)) {
        fprintf(stderr, "[oncord] SecretRingToneEnabler: couldn't patch the ringtone picker, off\n");
        return;
    }
    char v[8];
    const char *snow = cr_read_opt("native-secret-ring-tone.txt", "onlySnow", v, sizeof v);
    int snowed = 0;
    if (snow && !strcmp(snow, "1")) {
        size_t n = 0;
        while (SR_SNOW[n].addr) n++;
        snowed = 1;
        for (size_t i = 0; i < n; i++)
            if (!native_patch_fits(&SR_SNOW[i])) snowed = 0;
        for (size_t i = 0; snowed && i < n; i++)
            if (native_poke((uint8_t *)(base + SR_SNOW[i].addr), SR_SNOW[i].to, SR_SNOW[i].nto)) {
                while (i--) native_poke((uint8_t *)(base + SR_SNOW[i].addr), SR_SNOW[i].from, SR_SNOW[i].nfrom);
                snowed = 0;
            }
        if (!snowed) fprintf(stderr, "[oncord] SecretRingToneEnabler: couldn't set onlySnow, both secret tones then\n");
    }
    LOG("SecretRingToneEnabler: the secret ringtone every time%s\n", snowed ? ", Snow Halation only" : "");
}

NATIVE_PLUGIN(secret_ring_tone, "SecretRingToneEnabler", SR_BUILDS, SR_NFN, SR_NDATA, sr_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&secret_ring_tone)
