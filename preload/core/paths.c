// SPDX-License-Identifier: GPL-3.0-or-later
// As in core/oncord_native.py: an empty XDG_CONFIG_HOME counts as unset.

#ifdef _WIN32
#define PATH_SEP "\\"
#else
#define PATH_SEP "/"
#endif

static char oncord_dir[400];    // ends in PATH_SEP
static char logs_dir[400];      // only shown

static void paths_init(void) {
    const char *cfg = getenv("XDG_CONFIG_HOME"), *logs = getenv("ONCORD_DATA_DIR");
#ifdef _WIN32
    const char *home = getenv("USERPROFILE");
    if (cfg && *cfg) snprintf(oncord_dir, sizeof oncord_dir, "%s\\oncord\\", cfg);
    else snprintf(oncord_dir, sizeof oncord_dir, "%s\\.config\\oncord\\", home ? home : ".");
    if (logs && *logs) snprintf(logs_dir, sizeof logs_dir, "%s", logs);
    else snprintf(logs_dir, sizeof logs_dir, "%s\\.local\\share\\oncord\\", home ? home : ".");
#else
    const char *home = getenv("HOME");
    if (cfg && *cfg) snprintf(oncord_dir, sizeof oncord_dir, "%s/oncord/", cfg);
    else snprintf(oncord_dir, sizeof oncord_dir, "%s/.config/oncord/", home ? home : "");
    if (logs && *logs) snprintf(logs_dir, sizeof logs_dir, "%s", logs);
    else snprintf(logs_dir, sizeof logs_dir, "%s/.local/share/oncord/", home ? home : "");
#endif
}

static void path_of(char *out, size_t n, const char *file) {
    snprintf(out, n, "%s%s", oncord_dir, file);
}
