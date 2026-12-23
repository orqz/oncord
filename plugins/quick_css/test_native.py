# SPDX-License-Identifier: GPL-3.0-or-later
"""QuickCSS's native half, compiled on its own: the colours reach each kind of theme Phoenix has (a built-in one, a whole
theme in an Arc, colours in an Arc), and Phoenix's own come back. ClientTheme and Themes go the same way."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import THEME, run

SRC = (pathlib.Path(__file__).parent / "native.c").read_text(encoding="utf-8")

HARNESS = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
#define LOG(...) ((void)fprintf(stderr, __VA_ARGS__))
#undef _WIN32   // the timer of Linux and macOS, on Windows too: its own is in windows/native_win.h
#define HAVE_THEME_START
enum { THEME, SYNC_THEMES, REFRESH, APP_NOTIFY };
static uint8_t *at(int i);
static int can_tell = 1;
#define fits(b, i) can_tell
#define hook(fn, start, n, with) ((void)(start), NULL)
#define hook_call(fn, start, n, with) ((void)(start), NULL)
static const uint8_t THEME_START[16];
struct str { const char *p; size_t n; };
static struct { const char *version; uintptr_t token_names; uint32_t ntokens; uint64_t tokens_fnv; uintptr_t themes; }
    build = {.version = "test", .ntokens = 752}, *B = &build;
static uint8_t *base;
#define RD_MAX_VIEWS 3
static void (*tick)(void);
static int synced, refreshed, woken;
static void rd_set_notify(void *fn) { (void)fn; }
static void rd_start(void) {}
static int rd_on_tick(void (*fn)(void)) { tick = fn; return 0; }
static void rd_redraw(int slot) { (void)slot; woken++; }
"""

MAIN = r"""
static struct { uint8_t before[64]; uint8_t themes[4][0xc28]; uint8_t after[0xc28]; } data;
static struct str names[752];
static uint64_t theme[26];   // a ManaTheme: the colours' tag and pointer at +0x10, what they came from at +0x20
static uint32_t sync_themes(void *next, void *app) { assert(!next && app == &data && !refreshed); return ++synced; }
static void refresh(void *app) { assert(app == &data); refreshed++; }
static uint8_t *at(int i) { return i == SYNC_THEMES ? (uint8_t *)sync_themes : i == REFRESH ? (uint8_t *)refresh : NULL; }
static uint8_t *phoenix(void *cx) { (void)cx; return (uint8_t *)theme; }
static uint32_t *builtin(int i) { return (uint32_t *)(data.themes[i] + 0x60); }
static void use(uint64_t tag, void *p) { theme[2] = tag; theme[3] = (uintptr_t)p; theme[4] = ~0ull; }
static void write_palette(const char *text) {
    static int n;
    FILE *f = fopen(palette_path, "wb");
    fputs(text, f);
    fclose(f);
    palette_mtime.tv_sec = ++n;   // so the next look sees a change
}
static void set_palette(const char *text) {
    write_palette(text);
    palette_load();
}
int main(int argc, char **argv) {
    (void)argc;
    snprintf(palette_path, sizeof palette_path, "%s", argv[1]);
    static char text[752][8];
    for (int i = 0; i < 752; i++) names[i] = (struct str){text[i], (size_t)snprintf(text[i], 8, "t%d", i)};
    base = (uint8_t *)&data;
    build.token_names = (uintptr_t)names - (uintptr_t)base;
    build.themes = (uintptr_t)data.themes - (uintptr_t)base;
    for (int k = 0; k < 4; k++)
        for (int i = 0; i < 752; i++) builtin(k)[i] = 0x1000 * (k + 1) + i;
    memset(data.before, 0xee, sizeof data.before);
    memset(data.after, 0xee, sizeof data.after);
    orig_theme = phoenix;

    // every built-in theme, the first and last colours too, and nothing beside them
    set_palette("t0\t010203ff\nt25\t2a1f3dff\nt751\t0a0b0cff\nnope\t11111111\n");
    for (int k = 0; k < 4; k++) {
        use(0, builtin(k));
        assert(theme_hook(NULL) == (uint8_t *)theme);
        assert(builtin(k)[0] == 0x010203ff && builtin(k)[25] == 0x2a1f3dff && builtin(k)[751] == 0x0a0b0cff);
        assert(builtin(k)[1] == 0x1000u * (k + 1) + 1);
        assert(*(uint32_t *)(data.themes[k] + 0x5c) == 0 && *(uint32_t *)(data.themes[k] + 0xc20) == 0);
    }
    for (size_t i = 0; i < sizeof data.after; i++) assert(data.after[i] == 0xee);
    for (size_t i = 0; i < sizeof data.before; i++) assert(data.before[i] == 0xee);

    // both kinds of Arc; many of them, and the built-in themes still know their own colours
    static uint32_t arcs[9][1024];
    for (int k = 0; k < 9; k++) {
        int off = k % 2 ? 0x70 / 4 : 0x10 / 4;
        for (int i = 0; i < 752; i++) arcs[k][off + i] = 7;
        use(k % 2 ? 1 : 2, arcs[k]);
        theme_hook(NULL);
        assert(arcs[k][off] == 0x010203ff && arcs[k][off + 25] == 0x2a1f3dff && arcs[k][off + 1] == 7);
        assert(!arcs[k][0] && !arcs[k][off - 1] && !arcs[k][off + 752]);
    }

    // colours Phoenix worked out from a theme we had coloured: its own come back, not the tint
    static uint32_t worked_out[1024];
    memcpy(worked_out + 4, builtin(2), 752 * 4);
    use(2, worked_out);
    theme[4] = 0;
    theme[5] = (uintptr_t)builtin(2);
    theme_hook(NULL);
    assert(worked_out[4 + 25] == 0x2a1f3dff);

    // another colour, then none: Phoenix's own again
    set_palette("t25\tff0000ff\n");
    theme_hook(NULL);
    assert(worked_out[4 + 25] == 0xff0000ff && worked_out[4] == 0x3000);
    set_palette("");
    theme_hook(NULL);
    for (int i = 0; i < 752; i++) assert(worked_out[4 + i] == 0x3000u + i);
    for (int k = 0; k < 4; k++) {
        use(0, builtin(k));
        theme_hook(NULL);
        for (int i = 0; i < 752; i++) assert(builtin(k)[i] == 0x1000u * (k + 1) + i);
    }

    // never a fixed table elsewhere, nor a tag we don't know
    static const uint32_t fixed[752] = {5};
    set_palette("t0\t010203ff\n");
    use(0, (void *)fixed);
    theme_hook(NULL);
    use(0, data.after + 0x60);   // right after the last theme
    theme_hook(NULL);
    use(0, data.themes[1] + 0x64);
    theme_hook(NULL);
    use(3, worked_out);
    theme_hook(NULL);
    use(0, NULL);
    theme_hook(NULL);
    assert(fixed[0] == 5 && data.after[0x60] == 0xee && builtin(1)[1] == 0x2001 && worked_out[4] == 0x3000);

    // Phoenix is told once per change, after the colours are in, and never without one
    use(0, builtin(0));
    theme_hook(&data);
    assert(tick && !synced);
    tick();
    assert(!synced && !refreshed && !woken);
    write_palette("t3\t0a0b0cff\n");
    tick();
    assert(synced == 1 && refreshed == 1 && woken == RD_MAX_VIEWS && builtin(0)[3] == 0x0a0b0cff);
    for (int i = 0; i < 5; i++) tick(), theme_hook(&data);
    assert(synced == 1 && refreshed == 1 && woken == RD_MAX_VIEWS);
    can_tell = 0;   // a Phoenix without them: the colours still change
    write_palette("");
    tick();
    assert(synced == 1 && refreshed == 1 && builtin(0)[3] == 0x1003);
    puts("ok");
    return 0;
}
"""


def test_quick_css_native(tmp_path=None):
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(tmp_path or d) / "native-palette.txt"
        for sanitizer in (None, "address"):
            out = run(HARNESS + THEME + SRC + MAIN, path, sanitizer=sanitizer)
            assert out is None or out.strip() == "ok", out
    print("QuickCSS native ok" if out else "QuickCSS native: no compiler, skipped")


if __name__ == "__main__":
    test_quick_css_native()
