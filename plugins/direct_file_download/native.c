// SPDX-License-Identifier: GPL-3.0-or-later
// A click on a file's name or its download button sends the link to plugin.py, not to the browser.
// Phoenix has asked about dangerous files before that.

// Pictures and videos stay in the browser: "Open Link" in their menu comes here too.

#include "native.addr.h"
#include "../../preload/native/links.h"
#include "../../preload/native/panel.h"

#define DFD_NAME "DirectFileDownload"

static int dfd_is_file(const char *url, size_t n) {
    static const char *const hosts[] = {"https://cdn.discordapp.com", "https://media.discordapp.net"};
    static const char *const paths[] = {"/attachments/", "/ephemeral-attachments/"};
    static const char *const seen[] = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".mp4", ".webm", ".mov"};
    size_t at = 0, end = 0;
    int found = 0;
    for (size_t i = 0; i < 2 && !at; i++)
        if (lk_starts(url, n, hosts[i])) at = strlen(hosts[i]);
    for (size_t i = 0; i < 2 && at && !found; i++) found = lk_starts(url + at, n - at, paths[i]);
    if (!found || !lk_scheme(url, n)) return 0;
    while (end < n && url[end] != '?' && url[end] != '#') end++;
    for (size_t i = 0; i < sizeof seen / sizeof *seen; i++) {
        size_t k = strlen(seen[i]);
        if (lk_starts(url + end - k, k, seen[i])) return 0;
    }
    return 1;
}

static size_t dfd_link(const char *url, size_t len, char *out, size_t cap) {
    if (!native_on(DFD_NAME) || !dfd_is_file(url, len) || len >= cap) return 0;
    memcpy(out, url, len);
    out[len] = 0;
    panel_request(DFD_NAME, out);
    return LK_TAKEN;
}

static void dfd_install(const struct native_build *b) {
    if (lk_listen(b, DFD_HAND, dfd_link)) fprintf(stderr, "[oncord] DirectFileDownload: couldn't hook the OS link hand-off, off\n");
}

NATIVE_PLUGIN(direct_file_download, "DirectFileDownload", DFD_BUILDS, DFD_NFN, DFD_NDATA, dfd_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&direct_file_download)
