// SPDX-License-Identifier: GPL-3.0-or-later
// oncord's own svgs, served to Phoenix's svg renderer in place of a made-up path or a rarely used
// icon

static int svg_hooked;                // that hook is in
// The Plugins row's plug, a solid 24x24 icon like Phoenix's (a mask in the row's colour)
#define PLUG_ICON "ExperimentalPineappleHouse"
#define LOGO_PATH "oncord/logo.svg"   // made up: the svg hook serves LOGO_SVG for it
static const char PLUG_SVG[] =
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\">"
    "<path fill=\"#000\" d=\"M8 2a1 1 0 0 1 1 1v4h6V3a1 1 0 1 1 2 0v4h1.5A1.5 1.5 0 0 1 20 8.5V11a7 7 0 0 1-6 6.93"
    "V20a2 2 0 0 1-2 2h-1a1 1 0 1 1 0-2h1v-2.07A7 7 0 0 1 4 11V8.5A1.5 1.5 0 0 1 5.5 7H7V3a1 1 0 0 1 1-1z\"/></svg>";
// The logo for the oncord tab's banner, as a mask: white on the blue tile behind it.
#include "logo.h"
struct str {
    const char *p;
    size_t n;
};

// SpotifyControls' buttons, in place of icons Phoenix doesn't use (its skip icons are the 10 second
// ones)
#define PREV_ICON "ExperimentalLootbox"
#define NEXT_ICON "ExperimentalCouch"
#define SHUFFLE_ICON "ExperimentalLfg"
#define REPEAT_ICON "ExperimentalLfgLock"
#define REPEAT_ONE_ICON "ExperimentalMythic"
// SilentTyping's button while it's on: a keyboard, crossed out
#define KEYBOARD_OFF_ICON "ExperimentalSnowflake"
// GameActivityToggle's button while it's off: a controller, crossed out
#define CONTROLLER_OFF_ICON "ExperimentalEpic"
#define MEDIA_SVG(body) "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\">" body "</svg>"
#define MEDIA_LINES(d) "<path fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"" d "\"/>"
#define REPEAT_LINES "M4 11V9.5A3.5 3.5 0 0 1 7.5 6H19M16 3l3 3-3 3M20 13v1.5a3.5 3.5 0 0 1-3.5 3.5H5M8 15l-3 3 3 3"
static const struct {
    const char *name, *svg;
} MEDIA_ICONS[] = {
    {PREV_ICON, MEDIA_SVG("<path fill=\"#000\" d=\"M5 6a1 1 0 0 1 2 0v4.9l10.4-5.7A1.1 1.1 0 0 1 19 6.1v11.8a1.1 1.1 0 0 1-1.6.9L7 13.1V18a1 1 0 1 1-2 0z\"/>")},
    {NEXT_ICON, MEDIA_SVG("<path fill=\"#000\" d=\"M19 6a1 1 0 0 0-2 0v4.9L6.6 5.2A1.1 1.1 0 0 0 5 6.1v11.8a1.1 1.1 0 0 0 1.6.9L17 13.1V18a1 1 0 1 0 2 0z\"/>")},
    {SHUFFLE_ICON, MEDIA_SVG(MEDIA_LINES("M3 7h2.5C11 7 11 17 16.5 17H20M3 17h2.5c1.7 0 2.9-1 3.8-2.3M12.7 9.3C13.6 8 14.8 7 16.5 7H20M17.5 4l3 3-3 3M17.5 14l3 3-3 3"))},
    {REPEAT_ICON, MEDIA_SVG(MEDIA_LINES(REPEAT_LINES))},
    {REPEAT_ONE_ICON, MEDIA_SVG(MEDIA_LINES(REPEAT_LINES "M11 11l1.5-1v4.5"))},
    // the keys are holes; each half ends beside the line
    {KEYBOARD_OFF_ICON, MEDIA_SVG("<path fill=\"#000\" fill-rule=\"evenodd\" d=\"M4 5h11.6L2 18.6V7a2 2 0 0 1 2-2zM5 8v2h2V8zM9 8v2h1.6l.4-.4V8zM5 12v2h1.6l.4-.4V12z\"/>"
                                  "<path fill=\"#000\" fill-rule=\"evenodd\" d=\"M21.4 5.6c.4.4.6.9.6 1.4v10a2 2 0 0 1-2 2H8zM17 12v2h2v-2zM12 15v1h4v-1z\"/>" MEDIA_LINES("M21 3L3 21"))},
    {CONTROLLER_OFF_ICON, MEDIA_SVG("<mask id=\"m\"><path fill=\"#fff\" d=\"M0 0h24v24H0z\"/><path stroke=\"#000\" stroke-width=\"6\" d=\"M24 0 0 24\"/></mask>"
                                    "<path mask=\"url(#m)\" fill=\"#000\" fill-rule=\"evenodd\" d=\"M7 5h10a5 5 0 0 1 4.9 4.2l1 6.4a2.9 2.9 0 0 1-5 2.4l-2.2-2.5H8.3L6.1 18"
                                    "a2.9 2.9 0 0 1-5-2.4l1-6.4A5 5 0 0 1 7 5zM7 7.6v1.6H5.4v1.7H7v1.6h1.7v-1.6h1.6V9.2H8.7V7.6zM15.2 7.4a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z"
                                    "M17.9 10.2a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z\"/>" MEDIA_LINES("M21 3 3 21"))},
};

// The svg bytes to render for a path instead of loading it, or NULL if it isn't ours.
static const struct str *our_svg(const char *p, size_t n) {
    static const char plug[] = "icons/" PLUG_ICON ".svg";
    static const struct str PLUG = {PLUG_SVG, sizeof PLUG_SVG - 1}, LOGO = {LOGO_SVG, sizeof LOGO_SVG - 1};
    if (n == sizeof plug - 1 && !memcmp(p, plug, n)) return &PLUG;
    if (n == sizeof LOGO_PATH - 1 && !memcmp(p, LOGO_PATH, n)) return &LOGO;
    static struct str media;   // UI thread only
    for (size_t i = 0; i < sizeof MEDIA_ICONS / sizeof *MEDIA_ICONS; i++) {
        size_t k = strlen(MEDIA_ICONS[i].name);
        if (n != k + 10 || memcmp(p, "icons/", 6) || memcmp(p + 6, MEDIA_ICONS[i].name, k) || memcmp(p + 6 + k, ".svg", 4)) continue;
        media = (struct str){MEDIA_ICONS[i].svg, strlen(MEDIA_ICONS[i].svg)};
        return &media;
    }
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
