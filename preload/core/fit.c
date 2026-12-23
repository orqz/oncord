// SPDX-License-Identifier: GPL-3.0-or-later
// Writes what doesn't fit the running Phoenix to native-fit.txt (docs/native-ipc.md), for the
// proxy's notice and the plugin cards.

static const char *unfit[128];   // NAMEs, filled at start and never changed after
static size_t nunfit;

static int is_unfit(const char *name) {
    for (size_t i = 0; i < nunfit; i++)
        if (!strcmp(unfit[i], name)) return 1;
    return 0;
}

static void set_unfit(const char *name) {
    if (nunfit < sizeof unfit / sizeof *unfit && !is_unfit(name)) unfit[nunfit++] = name;
}

// What a plugin's card says when its native part doesn't fit this Phoenix, or NULL.
static const char *fit_note(const struct plugin *p) {
    if (!is_unfit(p->name)) return NULL;
    return p->partly ? "Part of this is off with this Discord version. It comes back with an oncord update."
                     : "Off with this Discord version. It comes back with an oncord update.";
}
// Off as a whole: a switch would do nothing.
static int is_off(const struct plugin *p) { return is_unfit(p->name) && !p->partly; }

// The version in a path like ".../phoenix-2.0.101989/bin/discord-phoenix". 0 if it has none.
static int version_in(const char *path, char *out, size_t n) {
    static const char folder[] = "phoenix-";
    const char *found = NULL;
    for (const char *p = path; *p; p++)
        if (!strncmp(p, folder, sizeof folder - 1) && p[sizeof folder - 1] >= '0' && p[sizeof folder - 1] <= '9')
            found = p + sizeof folder - 1;
    size_t len = 0;
    if (found)
        while (((found[len] >= '0' && found[len] <= '9') || found[len] == '.') && len + 1 < n) len++;
    if (!len) return 0;
    memcpy(out, found, len);
    out[len] = 0;
    return 1;
}

// Phoenix's version: its folder's, else the known build's, else a number made from its code
// (oncord's copy on macOS has no version in its path)
static void phoenix_version(char *out, size_t n) {
    char exe[1024] = {0};
#ifdef _WIN32
    extern uint32_t __attribute__((ms_abi)) GetModuleFileNameA(void *, char *, uint32_t);
    GetModuleFileNameA(NULL, exe, sizeof exe - 1);
#elif !defined(__APPLE__)
    if (readlink("/proc/self/exe", exe, sizeof exe - 1) < 0) exe[0] = 0;
#endif
    if (version_in(exe, out, n)) return;
    if (B) {
        snprintf(out, n, "%s", B->version);
        return;
    }
    size_t size = code_end - code_start;
    uint64_t h = fnv1a((const uint8_t *)(base + code_start), size < 0x10000 ? size : 0x10000);
    snprintf(out, n, "build-%x-%08x", (unsigned)size, (unsigned)h);
}

// native-fit.txt: "pid, version, is oncord's page in", then a line per plugin that doesn't fit.
static void fit_write(int page) {
    char path[512], tmp[520], version[64];
    path_of(path, sizeof path, "native-fit.txt");
    snprintf(tmp, sizeof tmp, "%s.new", path);
    phoenix_version(version, sizeof version);
    FILE *f = fopen(tmp, "w");
    if (!f) return;
    fprintf(f, "%d\t%s\t%d\n", (int)getpid(), version, page != 0);
    for (size_t i = 0; i < nunfit; i++) fprintf(f, "%s\n", unfit[i]);
    fclose(f);
    rename(tmp, path);
}
