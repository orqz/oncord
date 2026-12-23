# SPDX-License-Identifier: GPL-3.0-or-later
"""preload/core/state.c: native-state.txt read from two threads while the file is rewritten
(NotificationVolume asks on Phoenix's sound threads). A cached switch must cost well under a microsecond."""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from native_c import FILES, ROOT, run

if sys.platform != "linux":
    print("state threads: Linux only, skipped")
    sys.exit(0)
STATE = (ROOT / "preload" / "core" / "state.c").read_text(encoding="utf-8")
HARNESS = r"""
#undef NF_RECHECK_MS
#define NF_RECHECK_MS 1
#include <pthread.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#define LOG(...) do {} while (0)
%(files)s
%(state)s
static volatile int stop;
static long bad, asks;
static void write_state(const char *dir, int big) {
    char tmp[600], path[600];
    snprintf(tmp, sizeof tmp, "%%s/s.tmp", dir);
    snprintf(path, sizeof path, "%%s/native-state.txt", dir);
    FILE *f = fopen(tmp, "w");
    int n = big ? 60 : 3;
    for (int i = 0; i < n; i++) fprintf(f, "Plugin%%d\t%%d\tdescription number %%d\n", i, (i + big) %% 2, i);
    for (int i = 0; i < n; i++) fprintf(f, "%%%%Plugin%%d\tlevel\tnumber\t%%d\tLabel\n", i, big ? 7 : 3);
    fprintf(f, "#oncord %%s\n", big ? "big" : "small");
    fclose(f);
    rename(tmp, path);
}
static void *asker(void *unused) {
    (void)unused;
    while (!stop) {
        int p1 = plugin_on("Plugin1");                        /* 0 in big, 1 in small */
        int p59 = plugin_on("Plugin59");                      /* 0 in big, absent in small */
        const char *lv = native_setting("Plugin2", "level", "number");
        if (p1 < 0 || p1 > 1 || p59 != 0 || (lv && strcmp(lv, "7") && strcmp(lv, "3"))) __atomic_add_fetch(&bad, 1, __ATOMIC_RELAXED);
        __atomic_add_fetch(&asks, 1, __ATOMIC_RELAXED);
    }
    return NULL;
}
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%%s/native-state.txt", argv[1]);
    write_state(argv[1], 1);
    pthread_t t[2];
    for (int i = 0; i < 2; i++) pthread_create(&t[i], NULL, asker, NULL);
    for (int k = 0; k < 400; k++) {
        write_state(argv[1], k %% 2);
        usleep(1500);
        load_state();                                        /* the "UI thread" too, with its view */
        size_t n = nplugins;
        for (size_t i = 0; i < n; i++) if (!plugins[i].name) bad++;
    }
    stop = 1;
    for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    long sum = 0;
    for (int i = 0; i < 200000; i++) sum += plugin_on("Plugin1");
    clock_gettime(CLOCK_MONOTONIC, &b);
    double ns = ((b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec)) / 200000.0;
    printf("bad %%ld asks %%ld ns %%.0f %%ld\n", bad, asks, ns, sum > 0);
    return 0;
}
"""
code = HARNESS % {"files": FILES, "state": STATE}
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    out = run(code, d)
if out is None:
    print("state threads: no C compiler, skipped")
    sys.exit(0)
bad, asks, ns = (int(x) if i != 2 else float(x) for i, x in enumerate(out.split()[1:6:2]))
assert bad == 0 and asks > 1000, out
assert ns < 1000, f"a switch costs {ns} ns"
print(f"state threads ok ({asks} asks, {ns:.0f} ns a switch)")
