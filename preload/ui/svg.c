// SPDX-License-Identifier: GPL-3.0-or-later

static int svg_hooked;                // that hook is in
#define PLUG_ICON "ExperimentalPineappleHouse"
#define LOGO_PATH "oncord/logo.svg"   // made up: the svg hook serves LOGO_SVG for it
static const char PLUG_SVG[] =
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\">"
    "<path fill=\"#000\" d=\"M8 2a1 1 0 0 1 1 1v4h6V3a1 1 0 1 1 2 0v4h1.5A1.5 1.5 0 0 1 20 8.5V11a7 7 0 0 1-6 6.93"
    "V20a2 2 0 0 1-2 2h-1a1 1 0 1 1 0-2h1v-2.07A7 7 0 0 1 4 11V8.5A1.5 1.5 0 0 1 5.5 7H7V3a1 1 0 0 1 1-1z\"/></svg>";
static const char LOGO_SVG[] =
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"48\" height=\"48\" viewBox=\"88 88 336 336\">"
    "<rect x=\"190\" y=\"96\" width=\"34\" height=\"96\" rx=\"17\" fill=\"#fff\"/>"
    "<rect x=\"288\" y=\"96\" width=\"34\" height=\"96\" rx=\"17\" fill=\"#fff\"/>"
    "<path fill=\"#fff\" fill-rule=\"evenodd\" d=\"M168 172H344A48 48 0 0 1 392 220V300A116 116 0 0 1 276 416H236"
    "A116 116 0 0 1 120 300V220A48 48 0 0 1 168 172Z"
    "M182 280a26 32 0 1 0 52 0a26 32 0 1 0-52 0Z M278 280a26 32 0 1 0 52 0a26 32 0 1 0-52 0Z"
    "M220 345Q256 378 292 345L282 335Q256 356 230 335Z\"/></svg>";
struct str {
    const char *p;
    size_t n;
};

// The svg bytes to render for a path instead of loading it, or NULL if it isn't ours.
static const struct str *our_svg(const char *p, size_t n) {
    static const char plug[] = "icons/" PLUG_ICON ".svg";
    static const struct str PLUG = {PLUG_SVG, sizeof PLUG_SVG - 1}, LOGO = {LOGO_SVG, sizeof LOGO_SVG - 1};
    if (n == sizeof plug - 1 && !memcmp(p, plug, n)) return &PLUG;
    if (n == sizeof LOGO_PATH - 1 && !memcmp(p, LOGO_PATH, n)) return &LOGO;
    return NULL;
}
#ifdef _WIN32
#include "../../windows/native_win.h"   // its own svg hook (gpui's arguments differ there)
#else
typedef struct str (*str_of_fn)(const void *shared);
#ifndef __APPLE__   // macOS: its render takes the svg bytes in registers, see macos/native_mac.c
typedef void *(*svg_render_fn)(void *out, void **args);
static svg_render_fn orig_svg_render;

static void *svg_render_hook(void *out, void **args) {
    struct str path = ((str_of_fn)at(STR_OF))(args[1]);
    const struct str *bytes = our_svg(path.p, path.n);
    if (!bytes) return orig_svg_render(out, args);
    void *saved = args[2];
    args[2] = (void *)bytes;   // Some(&[u8]): render these, load nothing
    void *r = orig_svg_render(out, args);
    args[2] = saved;
    return r;
}

static const uint8_t SVG_RENDER_START[16] = {
    // push r15, r14, r13, r12, rbx; sub rsp, 0x50; mov rbx, rdi
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x55,
    0x41,
    0x54,
    0x53,
    0x48,
    0x83,
    0xec,
    0x50,
    0x48,
    0x89,
    0xfb,
};
#define SVG_DETOUR svg_render_hook
#endif
#endif
