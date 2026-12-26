// SPDX-License-Identifier: GPL-3.0-or-later
// oncord's page in Phoenix's Settings, in place of its PhoenixPage (docs/how-it-works.md,
// docs/native-ipc.md). Every function called or hooked is checked first; if one differs, nothing is
// changed.

// The tables and asm are for x86-64 and Apple's arm64. Elsewhere this builds to a stub.
#if !defined(__x86_64__) && !(defined(__APPLE__) && defined(__aarch64__))
#ifdef _WIN32
void oncord_native_init(void) {}
#else
#include <stdio.h>
#include <stdlib.h>
__attribute__((constructor)) static void oncord_native_off(void) {
    if (getenv("ONCORD_DEBUG"))
        fprintf(stderr, "[oncord] native: not an x86-64 Phoenix, Settings page and native plugins off\n");
}
#endif
#else

#ifdef _WIN32
#include "../windows/native_libc.h"
#else
#ifndef __APPLE__
#define _GNU_SOURCE
#include <link.h>
#endif
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

#ifdef __APPLE__
#define st_mtim st_mtimespec
#endif

// Code addresses we call (CODE) or hand to Phoenix (RAW). They differ on Apple's arm64e, where our
// function pointers are signed and Phoenix's are plain.
#if defined(__APPLE__) && defined(__arm64e__)
#include <ptrauth.h>
#define CODE(p) ptrauth_sign_unauthenticated((void *)(p), ptrauth_key_function_pointer, 0)
#define RAW(p) ptrauth_strip((void *)(p), ptrauth_key_function_pointer)
#else
#define CODE(p) ((void *)(p))
#define RAW(p) ((void *)(p))
#endif

// One translation unit: each part sees the ones before.
#include "core/build.h"
#include "core/log.h"
#include "core/lock.h"
#include "core/image.c"
#include "core/hook_x86.c"
#include "core/paths.c"
#include "core/keep.c"
#include "core/files.c"
#include "core/state.c"
#include "core/fit.c"
#include "core/found.c"
#include "core/theme.h"
#include "ui/ui.h"
#include "ui/gpui.h"
#include "ui/strings.c"
#include "ui/icons.c"
#include "../plugins/platform_indicators/native.c"
#include "ui/sidebar.c"
#include "ui/svg.c"
#include "ui/widgets.c"
#include "ui/search.c"
#include "ui/colours.c"
#include "ui/strip.c"
#include "ui/page.c"
#include "ui/showcase.c"
#include "ui/page_title.c"

static int oncord_native_start(void);

#ifdef _WIN32
// by oncord.dll's DllMain, in Phoenix only
void oncord_native_init(void) {
    find_image();
    oncord_native_start();
}
#elif !defined(__APPLE__)
__attribute__((constructor)) static void oncord_native_init(void) {
    char exe[256] = {0};
    if (readlink("/proc/self/exe", exe, sizeof exe - 1) < 0) return;
    const char *name = strrchr(exe, '/');
    if (strcmp(name ? name + 1 : exe, "discord-phoenix")) return;
    // Phoenix starts helpers (its crash handler) from the same program
    char parent[256] = {0}, ppath[64];
    snprintf(ppath, sizeof ppath, "/proc/%d/exe", (int)getppid());
    if (readlink(ppath, parent, sizeof parent - 1) > 0 && !strcmp(parent, exe)) return;
    dl_iterate_phdr(find_base, NULL);
    oncord_native_start();
}
#else
#include "../macos/native_mac.c"
#endif

// plugins/<plugin>/native.c, all in native/plugins.list (docs/native-plugins.md)
#include "native/plugins.h"
#include "ui/drift.c"   // after plugins.h, like the three below: they use its headers
#include "../plugins/quick_css/native.gradient.c"
#include "../plugins/quick_css/native.c"
#include "../plugins/who_reacted/native.c"
#include "../plugins/platform_indicators/native.chat.c"

static int start_known_build(void);

static int oncord_native_start(void) {
    const char *off = getenv("ONCORD_NATIVE");
    if (off && !strcmp(off, "0")) return 0;
    log_on = getenv("ONCORD_DEBUG") != NULL;
    const char *page = getenv("ONCORD_NATIVE_PAGE");
    if (page) our_page = atoi(page);
    paths_init();

    for (size_t k = 0; k < NBUILDS && !B; k++)
        if (misfit(&BUILDS[k]) < 0) B = &BUILDS[k];
    if (!B) B = build_found();
    if (!B) {
        fprintf(stderr, "[oncord] native: no Phoenix build oncord knows (");
        for (size_t k = 0; k < NBUILDS; k++)
            fprintf(stderr, "%s%s: function %d", k ? ", " : "", BUILDS[k].version, misfit(&BUILDS[k]));
        fprintf(stderr, "), native features off\n");
        for (struct native_plugin *p = native_plugin_list; p; p = p->prev) set_unfit(p->name);
    }
    int in = B && start_known_build();
    // not in plugins.list
    if (!orig_name_render) set_unfit("PlatformIndicators");
#ifdef HAVE_REACTION_SLOT_START
    if (!orig_slot)
#endif
        set_unfit("WhoReacted");
#ifdef HAVE_THEME_START
    if (!orig_theme)
#endif
    {
        set_unfit("QuickCSS");
        set_unfit("ClientTheme");
    }
    fit_write(in);
    return in;
}

static int start_known_build(void) {
    for (int i = 0; i < NALL; i++) b_fits[i] = (uint8_t)fits(B, i);   // before any hook
    b_fits_known = 1;
    path_of(state_path, sizeof state_path, "native-state.txt");
    path_of(requests_path, sizeof requests_path, "native-requests.txt");
    path_of(active_path, sizeof active_path, "native-active");
    path_of(platforms_path, sizeof platforms_path, "native-platforms.txt");
    path_of(reactors_path, sizeof reactors_path, "native-reactors.txt");
    path_of(reactor_requests_path, sizeof reactor_requests_path, "native-reactor-requests.txt");
    path_of(palette_path, sizeof palette_path, "native-palette.txt");
    LOG("Phoenix %s\n", B->version);
    native_plugins_check();
    install_platforms();
    install_reactors();
    install_palette();
    native_plugins_install();
#ifdef HAVE_REACTION_SLOT_START
    install_reactor_clicks();
#endif
    if (!has(B, PHX_RENDER, NVIEW)) {
        fprintf(stderr, "[oncord] native page: not ported to Phoenix %s yet, page off\n", B->version);
        return 0;
    }
    // the rows last: nothing opens the page without them, so the hooks before stay idle
    if (install_view_page() != 0 || install_menu() != 0) {
        fprintf(stderr, "[oncord] native page: couldn't hook settings, page off\n");
        return 0;
    }
    install_page_scroll();
    watch_sidebar();
    // tells the proxy to leave out the plugin switches in the Connections list
    FILE *f = fopen(active_path, "w");
    if (f) {
        fprintf(f, "%d\n", (int)getpid());
        fclose(f);
    }
    LOG("hooked settings (oncord page = %d)\n", our_page);
#ifndef __APPLE__
    rename_page();
#endif
    install_showcase();
    return 1;
}

#endif
