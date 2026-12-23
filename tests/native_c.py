# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile a native plugin's C on its own, with stand-ins for Phoenix (tests/test_native_*.py)."""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
NATIVE = ROOT / "preload" / "native"
CC = next((c for c in ("cc", "gcc", "clang") if shutil.which(c)), None)


def function(src, name):
    """The text of `static ... name(...) {...}` in src (braces matched)."""
    m = re.search(r"^static [^\n;]*\b" + re.escape(name) + r"\(", src, re.M)
    assert m, name
    i, depth = src.index("{", m.end()), 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[m.start() : j + 1]
    raise AssertionError(name)


CORE = ROOT / "preload" / "core"
# the lock
LOCK = (CORE / "lock.h").read_text(encoding="utf-8")
# where a theme's colours are
THEME = (CORE / "theme.h").read_text(encoding="utf-8").replace("#pragma once\n", "")
# each thread's own variables and the texts kept for good
KEEP = (
    "#include <stdint.h>\n#include <string.h>\n"
    + function((CORE / "image.c").read_text(encoding="utf-8"), "fnv1a")
    + "\n"
    + (CORE / "keep.c").read_text(encoding="utf-8")
)
# nf_changed(), nf_get() and friends, which the file loaders read through
FILES = KEEP + (CORE / "files.c").read_text(encoding="utf-8")


def struct(src, name):
    """The text of `struct name {...};` in src."""
    i = src.index(f"struct {name} {{")
    return src[i : src.index("\n};", i) + 3]


def defines(src, *names):
    """The #define lines of src for names."""
    return "\n".join(re.search(r"^#define " + n + r"\b.*$", src, re.M).group(0) for n in names)


# What the plugins expect of Linux's C library, for the other systems. The real builds have
# windows/native_libc.h and the st_mtim line in preload/oncord_native.c.
COMPAT = r"""
#define _GNU_SOURCE
#define __USE_MINGW_ANSI_STDIO 1   // MinGW: C99 printf (%zu, %llu), whichever C runtime it links
#define NF_RECHECK_MS 0   // tests rewrite files faster than the per-frame look
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/stat.h>
#ifdef __APPLE__
#define st_mtim st_mtimespec
#endif
#ifdef _WIN32
// MinGW's C library has _putenv_s only; an empty value removes the variable
static inline int oc_setenv(const char *name, const char *value, int overwrite) {
    return overwrite || !getenv(name) ? _putenv_s(name, value) : 0;
}
#define setenv oc_setenv
#define unsetenv(name) _putenv_s(name, "")
struct oc_stat { struct timespec st_mtim; long long st_size; };
static inline int oc_stat(const char *path, struct oc_stat *out) {
    struct _stat64 st;
    if (_stat64(path, &st)) return -1;
    out->st_mtim.tv_sec = st.st_mtime;
    out->st_mtim.tv_nsec = 0;
    out->st_size = st.st_size;
    return 0;
}
#undef stat
#define stat oc_stat
static inline long long oc_getline(char **line, size_t *cap, FILE *f) {
    size_t n = 0;
    for (int c; (c = fgetc(f)) != EOF;) {
        if (n + 2 > *cap) *line = realloc(*line, *cap = *cap ? *cap * 2 : 256);
        (*line)[n++] = (char)c;
        if (c == '\n') break;
    }
    if (n) (*line)[n] = 0;
    return n ? (long long)n : -1;
}
#define getline oc_getline
#endif
#line 1
"""


SANITIZERS = {
    "address": ("-fsanitize=address,undefined", "-fno-sanitize-recover=all"),
    "thread": ("-fsanitize=thread",),
}


def run(code, *args, stdin=None, sanitizer=None):
    """Returns the program's stdout, or None without a compiler (or one with that sanitizer)."""
    if not CC or (sanitizer and not has_sanitizer(sanitizer)):
        return None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        c, exe = pathlib.Path(d) / "t.c", pathlib.Path(d) / "t"
        c.write_text(COMPAT + code, encoding="utf-8")
        flags = ["-O1", "-g", *SANITIZERS[sanitizer]] if sanitizer else []
        subprocess.run([CC, "-std=gnu11", "-Wall", "-Wno-unused-function", *flags, "-o", str(exe), str(c)], check=True)
        # the programs print UTF-8 ("•••"); Windows would read their output in its ANSI code page
        done = subprocess.run(
            [str(exe), *map(str, args)],
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout[-2000:]}\n{done.stderr[-4000:]}"
        return done.stdout


def has_sanitizer(name):
    """Whether programs built with it run here (Linux only: elsewhere they need more than the compiler)."""
    if sys.platform != "linux":
        return False
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        exe = str(pathlib.Path(d) / "t")
        built = subprocess.run(
            [CC, *SANITIZERS[name], "-xc", "-", "-o", exe], input=b"int main(void) { return 0; }", capture_output=True
        )
        return not built.returncode and not subprocess.run([exe], capture_output=True).returncode
