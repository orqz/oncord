# SPDX-License-Identifier: GPL-3.0-or-later
"""preload/core/files.c: nf_changed opens a file only when its modification time changed, nf_lines counts
lines and rewinds, nf_slots sizes a table to be at most half full (64 at least)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import FILES, run


def test_files():
    code = (
        """#define _GNU_SOURCE
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <time.h>
#include <utime.h>
"""
        + FILES
        + r"""
int main(int argc, char **argv) {
    const char *p = argv[1];
    struct timespec m = {0, 0};
    int gone;
    printf("missing %d", nf_changed(p, &m, &gone) == NULL); printf(" gone %d\n", gone);
    FILE *w = fopen(p, "w"); fputs("1\ta\n2\tb\n3\tc\n", w); fclose(w);
    struct utimbuf t = {1000000000, 1000000000}; utime(p, &t);   // (Windows can't stat a time before 1970 in local time)
    FILE *f = nf_changed(p, &m, &gone);
    printf("new %d gone %d mtime %ld\n", f != NULL, gone, (long)m.tv_sec);
    printf("lines %zu", nf_lines(f)); printf(" first %c\n", fgetc(f)); fclose(f);
    printf("again %d\n", nf_changed(p, &m, NULL) != NULL);
    t.modtime = 1000000001; utime(p, &t);
    f = nf_changed(p, &m, NULL);
    printf("changed %d mtime %ld\n", f != NULL, (long)m.tv_sec); if (f) fclose(f);
    printf("slots %zu %zu %zu %zu\n", nf_slots(0), nf_slots(32), nf_slots(33), nf_slots(1000));
    printf("hash %d\n", (NF_HASH(1) & 63) == ((1 * 0x9e3779b97f4a7c15ull) & 63));
    return 0;
}
"""
    )
    import tempfile

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        out = run(code, pathlib.Path(d) / "native-x.txt")
    if out is None:
        return  # no C compiler here
    assert out.splitlines() == [
        "missing 1 gone 1",
        "new 1 gone 0 mtime 1000000000",
        "lines 3 first 1",
        "again 0",
        "changed 1 mtime 1000000001",
        "slots 64 64 128 2048",
        "hash 1",
    ], out


def test_files_looked_at_once():
    """A file isn't looked at again within NF_RECHECK_MS (1 in oncord), changed or missing."""
    code = (
        "#include <utime.h>\n#undef NF_RECHECK_MS\n#define NF_RECHECK_MS 60000\n"
        + FILES
        + r"""
int main(int argc, char **argv) {
    static char p[512];
    snprintf(p, sizeof p, "%s", argv[1]);
    struct timespec m = {0, 0};
    int gone;
    printf("missing %d", nf_changed(p, &m, &gone) == NULL); printf(" gone %d\n", gone);
    FILE *w = fopen(p, "w"); fputs("1\n", w); fclose(w);
    printf("soon %d", nf_changed(p, &m, &gone) != NULL); printf(" gone %d\n", gone);
    nf_seen[0].at -= 60000;   // a minute later
    FILE *f = nf_changed(p, &m, &gone);
    printf("later %d gone %d\n", f != NULL, gone);
    return 0;
}
"""
    )
    import tempfile

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        out = run(code, pathlib.Path(d) / "native-x.txt")
    if out is None:
        return
    assert out.splitlines() == ["missing 1 gone 1", "soon 0 gone 1", "later 1 gone 0"], out


if __name__ == "__main__":
    test_files()
    test_files_looked_at_once()
