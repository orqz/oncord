# SPDX-License-Identifier: GPL-3.0-or-later
"""A Phoenix that oncord doesn't fully know, on the native side: native-fit.txt, what a plugin's card says,
and that nothing is hooked by halves."""

import os
import pathlib
import platform
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import CC, FILES, KNOWN, function, run
from own_processes import only_ours

if CC is None or sys.platform != "linux" or platform.machine() != "x86_64":
    print("skipped: the native sources only run here on 64-bit Linux")
    sys.exit(0)

only_ours()  # it starts a program called like Phoenix

PRE = ROOT / "preload"
FIT = (PRE / "core" / "fit.c").read_text(encoding="utf-8")
STATE = (PRE / "core" / "state.c").read_text(encoding="utf-8")
IMAGE = (PRE / "core" / "image.c").read_text(encoding="utf-8")
PAGE = (PRE / "ui" / "page.c").read_text(encoding="utf-8")
SIDEBAR = (PRE / "ui" / "sidebar.c").read_text(encoding="utf-8")
SVG = (PRE / "ui" / "svg.c").read_text(encoding="utf-8")
IN_LIST = {
    re.search(r'NATIVE(?:_PATCH)?_PLUGIN\(\w+,\s*("?\w+"?)', (ROOT / "plugins" / p / "native.c").read_text("utf-8"))[1]
    for p in re.findall(r"plugins/(\w+)/native\.c", (PRE / "native" / "plugins.list").read_text(encoding="utf-8"))
}


def test_unknown_build():
    """The real library in a program called like Phoenix: no known build."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d = pathlib.Path(d)
        exe = d / "phoenix-9.8.7654" / "bin" / "discord-phoenix"
        exe.parent.mkdir(parents=True)
        subprocess.run(
            [CC, "-xc", "-", "-o", str(exe)],
            input=b'#include <stdio.h>\n#include <unistd.h>\nint main(void) { printf("%d\\n", getpid()); return 0; }',
            check=True,
        )
        lib = d / "lib.so"
        subprocess.run([CC, "-w", "-shared", "-fPIC", "-o", str(lib), str(PRE / "oncord_native.c"), "-ldl"], check=True)
        (d / "oncord").mkdir()
        fit = d / "oncord" / "native-fit.txt"
        fit.write_text("1\t1.0\t1\n")  # an earlier start's
        env = dict(os.environ, LD_PRELOAD=str(lib), XDG_CONFIG_HOME=str(d))
        env.pop("ONCORD_NATIVE", None)
        done = subprocess.run([str(exe)], env=env, capture_output=True, text=True, check=True)
        assert "no Phoenix build oncord knows" in done.stderr, done.stderr
        first, *off = fit.read_text(encoding="utf-8").splitlines()
        assert first == f"{done.stdout.strip()}\t9.8.7654\t0", first
        assert not (d / "oncord" / "native-active").exists() and not fit.with_name("native-fit.txt.new").exists()
        assert len(off) == len(set(off)) == len(IN_LIST) + 4, off
        assert {n.strip('"') for n in IN_LIST if n[0] == '"'} < set(off)
        assert {"PlatformIndicators", "WhoReacted", "QuickCSS", "ClientTheme"} < set(off)
        fit.unlink()
        subprocess.run([str(exe)], env=dict(env, ONCORD_NATIVE="0"), capture_output=True, check=True)
        assert not fit.exists(), "switched off by hand: nothing to tell"


PLUGINS = r"""
static int installed;
static void put_in(const struct native_build *b) { (void)b; installed++; }
#define FAKE(var, NAME, VERSION, FNV, FROM_) \
    static const struct native_build var##_builds[] = { \
        {VERSION, .fn = {{0x100, 0x40, FNV}}, .patch = {{0x200, FROM(FROM_), TO(0x90)}}}, {0}}; \
    NATIVE_PLUGIN(var, NAME, var##_builds, 1, 0, put_in)
FAKE(p_fits, "Fits", "2.0", CODE_FNV, 0x55);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&p_fits)
FAKE(p_changed, "Changed", "2.0", CODE_FNV + 1, 0x55);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&p_changed)
FAKE(p_patch, "OtherPatch", "2.0", CODE_FNV, 0x56);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&p_patch)
FAKE(p_old, "OnlyOld", "1.9", CODE_FNV, 0x55);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&p_old)
"""


def test_some_plugins_differ():
    code = b"\x55" * 0x40
    fnv = 0xCBF29CE484222325
    for byte in code:
        fnv = (fnv ^ byte) * 0x100000001B3 % 2**64
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d = pathlib.Path(d)
        (d / "plugins.h").write_text((PRE / "native" / "plugins.h").read_text(encoding="utf-8"), encoding="utf-8")
        (d / "plugins.list").write_text(PLUGINS.replace("CODE_FNV", f"{fnv:#x}ull"), encoding="utf-8")
        program = (
            "#include <string.h>\n#include <stdint.h>\n#include <unistd.h>\n#define LOG(...)\n"
            '#pragma GCC diagnostic ignored "-Wunused-variable"\n#define CODE(p) ((void *)(p))\n'
            + FILES
            + STATE
            + r"""
static const struct { const char *version; } known = {"2.0"}, *B = &known;
static uint8_t code[0x1000];
static uintptr_t base, code_start, code_end;
static int writes;
static char dir[400];
static void path_of(char *out, size_t n, const char *file) { snprintf(out, n, "%s/%s", dir, file); }
static void *hook(uint8_t *fn, const uint8_t *s, size_t n, void *to) { (void)fn; (void)s; (void)n; (void)to; writes++; return NULL; }
static int make_writable(void *p, size_t n, int on) { (void)p; (void)n; (void)on; writes++; return 0; }
"""
            + FIT
            + KNOWN
            + f'\n#include "{d / "plugins.h"}"\n'
            + r"""
int main(int argc, char **argv) {
    (void)argc;
    snprintf(dir, sizeof dir, "%s", argv[1]);
    path_of(state_path, sizeof state_path, "native-state.txt");
    memset(code, 0x55, sizeof code);
    base = (uintptr_t)code;
    code_end = sizeof code;
    native_plugins_check();
    native_plugins_install();
    printf("installed %d, writes %d\n", installed, writes);
    fit_write(1);
    load_state();
    for (size_t i = 0; i < nplugins; i++)
        printf("%s|%d|%s\n", plugins[i].name, is_off(&plugins[i]), fit_note(&plugins[i]) ? fit_note(&plugins[i]) : "");
    char v[64];
    const char *paths[] = {"/a/phoenix-1.2/phoenix-2.0.5/bin/x", "C:\\Discord\\phoenix-2.0.101989\\Discord.exe", "/phoenix-x/y", ""};
    for (int i = 0; i < 4; i++) printf("%s;", version_in(paths[i], v, sizeof v) ? v : "none");
    B = NULL;
    phoenix_version(v, sizeof v);
    printf("\n%.11s %d\n", v, (int)strlen(v));
    return 0;
}
"""
        )
        (d / "native-state.txt").write_text(
            "Fits\t1\tx\nChanged\t1\tx\nOtherPatch\t0\tx\nOnlyOld\t1\tx\n"
            "%Changed\t*\tplugin\tChanged\tChat\t0\t1\n%OnlyOld\t*\tplugin\tOnly Old\tChat\t0\n"
        )
        lines = run(program, d).splitlines()
        assert lines[0] == "installed 1, writes 0", lines
        fit = (d / "native-fit.txt").read_text(encoding="utf-8").splitlines()
        assert fit[0].split("\t")[1:] == ["2.0", "1"] and sorted(fit[1:]) == ["Changed", "OnlyOld", "OtherPatch"], fit
        off = "Off with this Discord version. It comes back with an oncord update."
        assert lines[1:5] == [
            "Fits|0|",
            "Changed|0|Part of this is off with this Discord version. It comes back with an oncord update.",
            f"OtherPatch|1|{off}",
            f"OnlyOld|1|{off}",
        ], lines
        assert lines[5] == "2.0.5;2.0.101989;none;none;", lines
        assert lines[6] == "build-1000- 19", lines
    card = function(PAGE, "view_plugin_card")
    assert (
        "off = p->locked || is_off(p)" in card
        and "off ? NULL : view_bare_switch" in card
        and "ADD(card, view_coloured(DESC_TEXT, note" in card
    ), card


def test_page_is_all_or_nothing():
    """Whatever one function of the page or the sidebar differs, no hook goes in."""
    names = "msg_rc_hook phx_msg_hook phx_msg2_hook phx_render_hook SVG_DETOUR page_selected ROW_DETOUR".split()
    out = run(
        '#include <string.h>\n#include <stdint.h>\n#include <sys/mman.h>\n#pragma GCC diagnostic ignored "-Wunused-variable"\n'
        "#define CODE(p) ((void *)(p))\n#define LOG(...)\n"
        f'#include "{PRE / "core" / "build.h"}"\n'
        + "\n".join(
            re.findall(r"^static const uint8_t \w+_START\[\d+\] = \{.*?^\};", PAGE + SIDEBAR + SVG, re.M | re.S)
        )
        + "\n"
        + "\n".join(f"static void {n}(void) {{}}" for n in names)
        + r"""
static uint8_t ok[NALL];
static int hooks, fail_at;
static int fits(const struct build *b, int i) { (void)b; return ok[i]; }
static void *hook(uint8_t *fn, const uint8_t *s, size_t n, void *to) { (void)to; return ++hooks == fail_at || memcmp(fn, s, n) ? NULL : fn; }
static int replace(uint8_t *fn, size_t n, void *to) { (void)fn; (void)n; (void)to; hooks++; return 0; }
static void *orig_msg_rc, *orig_phx_msg, *orig_phx_msg2, *orig_phx_render, *orig_svg_render, *orig_row;
static int svg_hooked;
enum { TAB_PLUGINS };
#define PLUG_ICON "x"
static struct { const char *icon; } TABS[1];
"""
        + function(PAGE, "install_view_page")
        + "\n"
        + function(SIDEBAR, "install_menu")
        + r"""
static int page_in(void) { hooks = 0; return !install_view_page() && !install_menu(); }
int main(void) {
    B = &BUILDS[0];
    base = (uintptr_t)mmap(NULL, 0x20000000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if ((void *)base == MAP_FAILED) return 1;
#define PUT(f, s) memcpy((void *)(base + FN[f].addr), s, sizeof s)
    PUT(MSG_RC, MSG_RC_START); PUT(PHX_MSG, PHX_MSG_START); PUT(PHX_MSG2, PHX_MSG2_START);
    PUT(PHX_RENDER, PHX_RENDER_START); PUT(SVG_RENDER, SVG_RENDER_START); PUT(SIDEBAR_ROW, ROW_START);
    memset(ok, 1, sizeof ok);
    int in = page_in();
    printf("all fit: %d, %d hooks\n", in, hooks);
    int needed = 0;
    for (int i = 0; i < NALL; i++) {
        ok[i] = 0;
        if (!page_in()) { needed++; if (hooks) printf("function %d: %d hooks went in\n", i, hooks); }
        ok[i] = 1;
    }
    const int start[] = {MSG_RC, PHX_MSG, PHX_MSG2, PHX_RENDER, SIDEBAR_ROW};
    for (int i = 0; i < 5; i++) {
        uint8_t *p = (uint8_t *)(base + FN[start[i]].addr);
        p[13] ^= 1;
        if (page_in() || hooks) printf("start of %d: %d hooks went in\n", start[i], hooks);
        p[13] ^= 1;
    }
    fail_at = 7;   // the sidebar's hook itself fails, after all others
    printf("needed %d, without rows: %d\n", needed, page_in());
    return 0;
}
"""
    )
    first, last = out.splitlines()
    assert first == "all fit: 1, 7 hooks", out
    assert re.fullmatch(r"needed (\d+), without rows: 0", last) and int(last.split()[1].strip(",")) > 20, out


def test_marker_comes_after_the_rows():
    start = function(
        (PRE / "oncord_native.c").read_text(encoding="utf-8").split("static int start_known_build(void);")[1],
        "start_known_build",
    )
    assert start.index("install_menu()") < start.index('active_path, "w"') < start.index("rename_page()"), start
    assert start.index("native_plugins_check()") < start.index("install_platforms()"), "checks come before any hook"


if __name__ == "__main__":
    test_unknown_build()
    test_some_plugins_differ()
    test_page_is_all_or_nothing()
    test_marker_comes_after_the_rows()
    print("native fit ok")
