// SPDX-License-Identifier: GPL-3.0-or-later
// NotificationVolume: Discord's own sounds at 0 to 100 % of their volume.

// Every sound goes through one player that takes its volume as a float, which the hook scales by
// "@volume" of native-notification-volume.txt. Sounds may play from several threads: one at a time
// reads the file, the others use the last value.

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

#define NV_FILE "native-notification-volume.txt"
#define NV_CHECK_MS 500

typedef void (*nv_play_fn)(void *a, void *b, void *c, float volume, uintptr_t play, void *d, void *e, uintptr_t f);

static nv_play_fn nv_orig;
static int nv_pct = 100;
static long long nv_checked;       // when the file was last looked at
static struct timespec nv_mtime;
static char nv_busy;

// The percentage in the file's text, 0..100, or -1 if it has none.
static int nv_parse(const char *s) {
    for (const char *p = s; p && *p; p = strchr(p, '\n') ? strchr(p, '\n') + 1 : NULL) {
        if (strncmp(p, "@volume\t", 8)) continue;
        p += 8;
        if (*p < '0' || *p > '9') return -1;
        long v = 0;
        while (*p >= '0' && *p <= '9' && v < 1000) v = v * 10 + (*p++ - '0');
        return v > 100 ? 100 : (int)v;
    }
    return -1;
}

static float nv_scale(float volume, int pct) {
    if (pct >= 100 || !(volume > 0)) return volume;
    if (pct <= 0) return 0.0f;
    return volume * (float)pct / 100.0f;
}

static int nv_current(void) {
    long long now = oncord_now_ms();
    if (now - __atomic_load_n(&nv_checked, __ATOMIC_RELAXED) < NV_CHECK_MS) return __atomic_load_n(&nv_pct, __ATOMIC_RELAXED);
    if (__atomic_test_and_set(&nv_busy, __ATOMIC_ACQUIRE)) return __atomic_load_n(&nv_pct, __ATOMIC_RELAXED);
    __atomic_store_n(&nv_checked, now, __ATOMIC_RELAXED);
    char path[512];
    struct stat st;
    cr_path(path, sizeof path, NV_FILE);
    if (stat(path, &st) != 0) {
        __atomic_store_n(&nv_pct, 100, __ATOMIC_RELAXED);         // no file: Discord's own volume
        nv_mtime = (struct timespec){0, 0};
    } else if (st.st_mtim.tv_sec != nv_mtime.tv_sec || st.st_mtim.tv_nsec != nv_mtime.tv_nsec) {
        FILE *f = fopen(path, "r");
        if (f) {
            char line[128];
            int pct = -1;
            while (fgets(line, sizeof line, f)) {
                int v = nv_parse(line);
                if (v >= 0) pct = v;
            }
            fclose(f);
            __atomic_store_n(&nv_pct, pct < 0 ? 100 : pct, __ATOMIC_RELAXED);
            nv_mtime = st.st_mtim;
        }
    }
    __atomic_clear(&nv_busy, __ATOMIC_RELEASE);
    return __atomic_load_n(&nv_pct, __ATOMIC_RELAXED);
}

static void nv_hook(void *a, void *b, void *c, float volume, uintptr_t play, void *d, void *e, uintptr_t f) {
    if (native_on("NotificationVolume")) volume = nv_scale(volume, nv_current());
    nv_orig(a, b, c, volume, play, d, e, f);
}

static void nv_install(const struct native_build *b) {
    nv_orig = (nv_play_fn)native_hook(b, NV_PLAY, (void *)nv_hook);
    LOG("NotificationVolume: %s\n", nv_orig ? "hooked the sound player" : "couldn't hook");
    if (!nv_orig) fprintf(stderr, "[oncord] NotificationVolume: couldn't hook the sound player, off\n");
}

NATIVE_PLUGIN(notification_volume, "NotificationVolume", NV_BUILDS, NV_NFN, NV_NDATA, nv_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&notification_volume)
