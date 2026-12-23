// SPDX-License-Identifier: GPL-3.0-or-later

static char palette_path[512];          // native-palette.txt
#ifdef HAVE_THEME_START                  // the build tables say where THEME starts
#define PALETTE_THEMES 4                 // built-in themes: they stay, so each keeps its place
#define PALETTE_TABLES (PALETTE_THEMES + 4)   // and after them the last few Arcs
#define PALETTE_THEME_SIZE 0xc28         // one built-in theme...
#define PALETTE_THEME_COLOURS 0x60       //   ...and its colours in it
struct palette_entry {
    uint32_t token, rgba;
};
static struct palette_entry *palette;   // what native-palette.txt asks for
static size_t npalette;
static unsigned palette_gen = 1;        // + 1 each time it changes
static struct timespec palette_mtime;
static int palette_file_seen, palette_ticking;
static struct palette_table {           // tables we have written to
    uint32_t *t;
    unsigned gen;
    uint32_t *was;                      // Phoenix's own colour, per token...
    uint8_t *kept;                      // ...where we have written ours
} palette_tables[PALETTE_TABLES];
static size_t palette_next;
static uint8_t *(*orig_theme)(void *cx);

static const struct str *palette_names(void) { return (const struct str *)(base + B->token_names); }

static long palette_token(const char *name, size_t n) {
    const struct str *names = palette_names();
    for (uint32_t i = 0; i < B->ntokens; i++)
        if (names[i].n == n && !memcmp(names[i].p, name, n)) return i;
    return -1;
}

// Read native-palette.txt if it changed. 1: the palette changed.
static int palette_load(void) {
    struct stat st;
    if (stat(palette_path, &st) != 0) {
        if (!palette_file_seen) return 0;
        palette_file_seen = 0;   // gone: Phoenix's own colours again
        palette_mtime.tv_sec = palette_mtime.tv_nsec = 0;
        npalette = 0;
        palette_gen++;
        return 1;
    }
    if (palette_file_seen && st.st_mtim.tv_sec == palette_mtime.tv_sec && st.st_mtim.tv_nsec == palette_mtime.tv_nsec)
        return 0;
    FILE *f = fopen(palette_path, "r");
    if (!f) return 0;
    palette_file_seen = 1;
    palette_mtime = st.st_mtim;
    struct palette_entry *list = NULL;
    size_t n = 0, cap = 0, unknown = 0;
    char *line = NULL;
    size_t len = 0;
    while (getline(&line, &len, f) > 0) {
        line[strcspn(line, "\r\n")] = 0;
        char *tab = strchr(line, '\t');
        if (line[0] == '#' || !tab) continue;
        long token = palette_token(line, tab - line);
        char *end;
        unsigned long long rgba = strtoull(tab + 1, &end, 16);
        if (token < 0 || end == tab + 1 || rgba > 0xffffffffull) {
            unknown++;
            continue;
        }
        if (n == cap) {
            size_t more = cap ? cap * 2 : 64;
            struct palette_entry *p = realloc(list, more * sizeof *p);
            if (!p) break;   // no memory: the colours that fit
            list = p;
            cap = more;
        }
        list[n++] = (struct palette_entry){(uint32_t)token, (uint32_t)rgba};
    }
    free(line);
    fclose(f);
    free(palette);   // only this thread reads it
    palette = list;
    npalette = n;
    palette_gen++;
    LOG("QuickCSS: %zu colours (%zu lines this Phoenix doesn't know)\n", n, unknown);
    return 1;
}

static void palette_paint(struct palette_table *p) {
    if (p->gen == palette_gen) memset(p->kept, 0, B->ntokens);   // Phoenix wrote it anew: its colours are its own
    for (uint32_t i = 0; i < B->ntokens; i++)
        if (p->kept[i]) {
            p->t[i] = p->was[i];
            p->kept[i] = 0;
        }
    for (size_t k = 0; k < npalette; k++) {
        uint32_t i = palette[k].token;
        if (!p->kept[i]) {
            p->was[i] = p->t[i];
            p->kept[i] = 1;
        }
        p->t[i] = palette[k].rgba;
    }
    p->gen = palette_gen;
}

// Which built-in theme's colours t is, or -1.
static long palette_builtin(const uint32_t *t) {
    if (!B->themes) return -1;
    uintptr_t off = (uintptr_t)t - (uintptr_t)(base + B->themes) - PALETTE_THEME_COLOURS;   // huge if t is before
    return off % PALETTE_THEME_SIZE || off / PALETTE_THEME_SIZE >= PALETTE_THEMES ? -1 : (long)(off / PALETTE_THEME_SIZE);
}

static uint8_t *theme_hook(void *cx) {
    uint8_t *theme = orig_theme(cx);
    if (!palette_ticking) {
        palette_ticking = 1;
        palette_load();
#ifdef HAVE_PALETTE_TIMER
        if (!palette_timer_start()) LOG("QuickCSS: no timer, changes show after a restart\n");
#endif
    }
#ifndef HAVE_PALETTE_TIMER
    static long long palette_next_check;
    long long now = oncord_now_ms();
    if (now >= palette_next_check) {
        palette_next_check = now + 500;
        palette_load();
    }
#endif
    uint32_t *t = theme_colours(theme + THEME_COLOURS);
    if (!t) return theme;
    long builtin = palette_builtin(t);
    if (!*(uint64_t *)(theme + THEME_COLOURS) && builtin < 0) {   // not ours to write
        static int said;
        if (npalette && !said++) LOG("QuickCSS: a theme whose colours aren't where they should be, left alone\n");
        return theme;
    }
    struct palette_table *p = NULL;
    for (size_t k = 0; k < PALETTE_TABLES; k++)
        if (palette_tables[k].t == t) p = &palette_tables[k];
    if (!p) {
        if (!npalette) return theme;   // nothing to write
        p = &palette_tables[builtin >= 0 ? (size_t)builtin
                                         : PALETTE_THEMES + palette_next++ % (PALETTE_TABLES - PALETTE_THEMES)];
        LOG("QuickCSS: colouring %s %ld\n", builtin >= 0 ? "built-in theme" : "a theme of kind",
            builtin >= 0 ? builtin : (long)*(uint64_t *)(theme + THEME_COLOURS));
        if (!p->was) {
            p->was = malloc(B->ntokens * sizeof *p->was);
            p->kept = calloc(B->ntokens, 1);
            if (!p->was || !p->kept) return theme;
        }
        memset(p->kept, 0, B->ntokens);
        p->t = t;
        p->gen = 0;
    }
    // Phoenix may rewrite a table in place: our first colour gone means it did
    int anew = !p->gen;
    if (p->gen != palette_gen || (npalette && t[palette[0].token] != palette[0].rgba)) palette_paint(p);
    long from = anew ? palette_builtin(theme_colours(theme + THEME_BASE)) : -1;
    if (from >= 0 && builtin < 0 && palette_tables[from].t)
        for (uint32_t i = 0; i < B->ntokens; i++)
            if (p->kept[i] && palette_tables[from].kept[i]) p->was[i] = palette_tables[from].was[i];
    return theme;
}

#endif

static void install_palette(void) {
#ifdef HAVE_THEME_START
    if (!B->token_names || !fits(B, THEME)) {
        fprintf(stderr, "[oncord] QuickCSS: not ported to Phoenix %s yet, off\n", B->version);
        return;
    }
    // the names, as this build has them (the order is the palette's)
    const struct str *names = palette_names();
    uint64_t h = 0xcbf29ce484222325ull;
    for (uint32_t i = 0; i < B->ntokens; i++) {
        if (names[i].n > 128) {
            h = 0;
            break;
        }
        for (size_t k = 0; k <= names[i].n; k++)
            h = (h ^ (k < names[i].n ? (uint8_t)names[i].p[k] : '\n')) * 0x100000001b3ull;
    }
    if (h != B->tokens_fnv) {
        fprintf(stderr, "[oncord] QuickCSS: Phoenix's colour names aren't the ones expected, off\n");
        return;
    }
#ifdef __APPLE__
    orig_theme = hook(at(THEME), THEME_START, sizeof THEME_START, (void *)theme_hook);
#else
    orig_theme = hook_call(at(THEME), THEME_START, sizeof THEME_START, (void *)theme_hook);
#endif
    if (!orig_theme) fprintf(stderr, "[oncord] QuickCSS: couldn't hook the theme, off\n");
    else LOG("QuickCSS: %u colour tokens, reading %s\n", B->ntokens, palette_path);
#else
    fprintf(stderr, "[oncord] QuickCSS: not ported to Phoenix %s yet, off\n", B->version);
#endif
}
