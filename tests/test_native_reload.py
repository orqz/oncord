# SPDX-License-Identifier: GPL-3.0-or-later
"""The message tables (chat_rows.h) and native-state.txt read again thousands of times while other threads
read them: every answer must be one a file gave, a text must outlive its table, and memory must not grow.
Again with sanitizers.

    python tests/test_native_reload.py [reloads]
"""

import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from native_c import CC, COMPAT, CORE, FILES, NATIVE

if sys.platform != "linux" or not CC:
    print("native reload: Linux with a C compiler only, skipped")
    sys.exit(0)

rows = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")
TABLES = rows[rows.index("#define CR_MAX_TABLES") : rows.index("// Reads one option from `file` right now")]
HARNESS = (
    r"""
#undef NF_RECHECK_MS
#define NF_RECHECK_MS 1
#include <malloc.h>
#include <pthread.h>
#include <unistd.h>
#define LOG(...) do {} while (0)
"""
    + FILES
    + (CORE / "state.c").read_text(encoding="utf-8")
    + r"""
static char dir[400];
static void path_of(char *out, size_t n, const char *file) { snprintf(out, n, "%s/%s", dir, file); }
"""
    + TABLES
    + r"""
#define LINES 5000
#define HELD 4096
static int stop;
static long bad, asks;
static struct cr_table *table;

// Text k of message id. Long, as an avatar's address is: Phoenix gets a pointer to it.
static void text_of(char *out, size_t n, uint64_t id, int k) {
    snprintf(out, n, "https://cdn.example/avatars/%llu/version-%d.webp", (unsigned long long)id, k);
}
static void replace_file(const char *name, void (*fill)(FILE *, int), int k) {
    char path[512], tmp[520];
    path_of(path, sizeof path, name);
    snprintf(tmp, sizeof tmp, "%s.tmp", path);
    FILE *f = fopen(tmp, "w");
    fill(f, k);
    fclose(f);
    rename(tmp, path);
}
static void fill_table(FILE *f, int k) {
    char t[128];
    fprintf(f, "@color\t%s\n", k ? "f23f43" : "23a55a");
    for (uint64_t id = 1; id <= LINES; id++) {
        text_of(t, sizeof t, id, k);
        fprintf(f, "%llu\t%s\n", (unsigned long long)id, t);
    }
}
static void fill_state(FILE *f, int k) {
    for (int i = 0; i < 60; i++) fprintf(f, "Plugin%d\t%d\tdescription %d\n", i, (i + k) % 2, i);
    for (int i = 0; i < 60; i++) fprintf(f, "%%Plugin%d\tlevel\tstring\ta longer value, number %d\tLabel\n", i, k);
}
static int right(const char *got, uint64_t id) {
    char a[128], b[128];
    text_of(a, sizeof a, id, 0);
    text_of(b, sizeof b, id, 1);
    return got && (!strcmp(got, a) || !strcmp(got, b));
}
static void *reader(void *seed) {
    static __thread struct { const char *text; uint64_t id; } held[HELD];   // what Phoenix would still draw
    uint64_t r = (uint64_t)(uintptr_t)seed;
    long wrong = 0, n = 0;
    for (; !__atomic_load_n(&stop, __ATOMIC_RELAXED); n++) {
        r = r * 6364136223846793005ull + 1442695040888963407ull;
        uint64_t id = (r >> 33) % LINES + 1;
        size_t h = (r >> 20) % HELD;
        if (held[h].text) wrong += !right(held[h].text, held[h].id);
        held[h].text = cr_get(table, id);
        held[h].id = id;
        wrong += !right(held[h].text, id);
        wrong += cr_get(table, LINES + 1) != NULL;
        const char *o = cr_opt(table, "color");
        wrong += !o || (strcmp(o, "f23f43") && strcmp(o, "23a55a"));
        const char *v = native_setting("Plugin7", "level", "string");
        wrong += !v || strncmp(v, "a longer value, number ", 23);
        if (n % 64 == 0) {   // a thread with a page open
            load_state();
            for (size_t i = 0; i < nplugins; i++) wrong += plugins[i].name[0] != 'P';
        }
    }
    if (*state_mine() != &state_empty) nf_unpin(&(*state_mine())->file);   // it ends here; Phoenix's UI thread never does
    __atomic_add_fetch(&bad, wrong, __ATOMIC_RELAXED);
    __atomic_add_fetch(&asks, n, __ATOMIC_RELAXED);
    return NULL;
}
static size_t used(void) {
    struct mallinfo2 m = mallinfo2();
    return m.uordblks + m.hblkhd;
}
// One more version of both files, read by the time this returns.
static void reload(int k) {
    replace_file("native-table.txt", fill_table, k % 2);
    replace_file("native-state.txt", fill_state, k % 2);
    unsigned gen = state_gen();
    const void *was = __atomic_load_n(&table->file.cur, __ATOMIC_RELAXED);
    for (int i = 0; i < 1000 && (state_gen() == gen || __atomic_load_n(&table->file.cur, __ATOMIC_RELAXED) == was); i++) {
        cr_reload(table);
        usleep(200);
    }
}
int main(int argc, char **argv) {
    snprintf(dir, sizeof dir, "%s", argv[1]);
    int reloads = atoi(argv[2]);
    path_of(state_path, sizeof state_path, "native-state.txt");
    table = cr_table("native-table.txt");
    replace_file("native-table.txt", fill_table, 0);
    replace_file("native-state.txt", fill_state, 0);
    pthread_t t[2];
    for (int i = 0; i < 2; i++) pthread_create(&t[i], NULL, reader, (void *)(uintptr_t)(i + 1));
    size_t early = 0, late = 0;   // the most in use, over the first and the last tenth
    unsigned first = state_gen();
    for (int k = 1; k <= reloads; k++) {
        reload(k);
        size_t now = used();
        if (k > 10 && k <= 10 + reloads / 10 && now > early) early = now;
        if (k > reloads - reloads / 10 && now > late) late = now;
    }
    __atomic_store_n(&stop, 1, __ATOMIC_RELAXED);
    for (int i = 0; i < 2; i++) pthread_join(t[i], NULL);
    size_t left = 0;
    for (struct nf_data *d = nf_replaced; d; d = d->next) left++;
    printf("%u %ld %ld %zu %zu %zu\n", state_gen() - first, asks, bad, early / 1024, late / 1024, left);
    (void)argc;
    return 0;
}
"""
)


def build(folder, *flags):
    """The harness built with flags, or None if this compiler can't."""
    c, exe = folder / "t.c", folder / "t"
    c.write_text(COMPAT + HARNESS)
    probe = folder / "probe.c"
    probe.write_text("int main(void) { return 0; }\n")
    if flags and (
        subprocess.run([CC, *flags, "-o", str(exe), str(probe)], capture_output=True).returncode
        or subprocess.run([str(exe)], capture_output=True).returncode
    ):
        return None
    subprocess.run(
        [CC, "-std=gnu11", "-O1", "-g", "-Wno-unused-function", *flags, "-o", str(exe), str(c), "-lpthread"], check=True
    )
    return exe


def check(name, reloads, *flags):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        exe = build(pathlib.Path(d), *flags)
        if not exe:
            print(f"{name}: not with this compiler, skipped")
            return
        out = subprocess.run([str(exe), d, str(reloads)], capture_output=True, text=True)
        assert out.returncode == 0 and not out.stderr, out.stderr[-4000:]
    done, asks, bad, early, late, left = map(int, out.stdout.split())
    assert bad == 0, f"{bad} wrong answers"
    assert done >= reloads * 0.9 and asks > reloads, out.stdout
    memory = ""
    if not flags:  # (a sanitizer has a heap of its own)
        assert late < early + 1024, f"memory grew from {early} to {late} KB"
        memory = f", {early} KB in use at first, {late} KB at the end"
    assert left <= 2, f"{left} replaced tables never freed"
    print(f"{name}: {done} reloads, {asks} reads{memory}")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    check("native reload", n)
    check("with the address sanitizer", n // 4, "-fsanitize=address,undefined", "-fno-sanitize-recover=all")
    check("with the thread sanitizer", n // 4, "-fsanitize=thread")
