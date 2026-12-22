// SPDX-License-Identifier: GPL-3.0-or-later

// Plugins and options

struct plugin {
    char *name, *desc, *id, *label, *category;
    int on, restart, was_on;
    uint32_t hash;
};
// A plugin setting: "%Plugin<TAB>key<TAB>type<TAB>value<TAB>label<TAB>description<TAB>choices"
struct setting {
    char *plugin, *key, *type, *value, *label, *desc, *choices;
};

struct state_table {
    struct plugin *pl, *op;   // the plugins; oncord's own settings ("@key" lines)
    size_t npl, nop;
    char **ab;                // the About tab's lines ("#" lines: version, update status)
    size_t nab;
    struct setting *set;
    size_t nset;
};
static struct state_table state_empty;
static struct state_table *state_cur = &state_empty;
static __thread const struct state_table *state_mine;
static char state_reloading;
static long long state_next_look;

static const struct state_table *state_now(void) { return __atomic_load_n(&state_cur, __ATOMIC_ACQUIRE); }
static const struct state_table *state_ui(void) { return state_mine ? state_mine : state_now(); }
#define plugins (state_ui()->pl)
#define nplugins (state_ui()->npl)
#define noptions (state_ui()->nop)
#define about (state_ui()->ab)
#define nabout (state_ui()->nab)

static char state_path[512], requests_path[512], active_path[512];
static struct timespec state_mtime;

static uint32_t name_hash(const char *s) {   // fnv-1a, 32 bits
    uint32_t h = 2166136261u;
    while (*s) h = (h ^ (uint8_t)*s++) * 16777619u;
    return h;
}

static void state_parse(FILE *f);

// Cuts s at its tabs into at most max fields (empty ones count). Returns how many.
static int split_tabs(char *s, char **field, int max) {
    int n = 0;
    while (n < max) {
        field[n++] = s;
        char *tab = strchr(s, '\t');
        if (!tab) break;
        *tab = 0;
        s = tab + 1;
    }
    return n;
}

static char *field_or(char **field, int n, int i, const char *otherwise) {
    return strdup(i < n && field[i][0] ? field[i] : otherwise);
}

static const struct state_table *state_load(void) {
    long long now = nf_now_ms();
    if (now >= __atomic_load_n(&state_next_look, __ATOMIC_RELAXED) &&
        !__atomic_test_and_set(&state_reloading, __ATOMIC_ACQUIRE)) {
        __atomic_store_n(&state_next_look, now + NF_RECHECK_MS, __ATOMIC_RELAXED);
        int missing;
        FILE *f = nf_reopen(state_path, &state_mtime, &missing);
        if (f) state_parse(f);
        __atomic_clear(&state_reloading, __ATOMIC_RELEASE);
    }
    return state_now();
}

static void load_state(void) { state_mine = state_load(); }

static void state_parse(FILE *f) {
    struct plugin *list = NULL, *opts = NULL;
    size_t n = 0, cap = 0, no = 0, ocap = 0;
    char *line = NULL;
    size_t len = 0;
    char **ab = NULL;
    size_t na = 0;
    struct setting *set = NULL;
    size_t ns = 0, scap = 0;
    struct plugin *info = NULL;
    size_t ni = 0, icap = 0;
    const struct state_table *old = state_now();
    while (getline(&line, &len, f) > 0) {
        line[strcspn(line, "\n")] = 0;
        if (line[0] == '#') {
            ab = realloc(ab, (na + 1) * sizeof *ab);
            ab[na++] = strdup(line + 1);
            continue;
        }
        char *field[8];
        if (line[0] == '%') {   // a plugin setting: plugin, key, type, value, label, description, choices
            int k = split_tabs(line + 1, field, 8);
            if (k < 4) continue;
            if (!strcmp(field[1], "*")) {
                if (ni == icap) info = realloc(info, (icap = icap ? icap * 2 : 64) * sizeof *info);
                if (info) info[ni++] = (struct plugin){.name = strdup(field[0]), .label = strdup(field[3]), .category = field_or(field, k, 4, ""), .restart = k > 5 && field[5][0] == '1'};
                continue;
            }
            if (ns == scap) set = realloc(set, (scap = scap ? scap * 2 : 16) * sizeof *set);
            if (set)
                set[ns++] = (struct setting){strdup(field[0]), strdup(field[1]), strdup(field[2]), strdup(field[3]),
                    field_or(field, k, 4, field[1]), field_or(field, k, 5, ""),
                    field_or(field, k, 6, "")};
            continue;
        }
        // "@key, on, label, description", or a plugin's "name, on, description"
        int option = line[0] == '@';
        int k = split_tabs(line + option, field, option ? 4 : 3);
        if (k < 2 || !field[0][0]) continue;
        const char *name = field[0];
        struct plugin p = {.name = strdup(name), .desc = field_or(field, k, option ? 3 : 2, ""), .label = field_or(field, k, option ? 2 : 0, name), .category = (char *)"", .on = field[1][0] == '1', .hash = name_hash(name)};
        p.was_on = p.on;
        const struct plugin *was = option ? old->op : old->pl;   // keeps was_on across reloads
        for (size_t i = 0, nw = option ? old->nop : old->npl; i < nw; i++)
            if (was[i].hash == p.hash && !strcmp(was[i].name, name)) p.was_on = was[i].was_on;
        if (asprintf(&p.id, option ? "oncord-option-%s" : "oncord-plugin-%s", name) < 0) p.id = p.name;
        if (option) {
            if (no == ocap) opts = realloc(opts, (ocap = ocap ? ocap * 2 : 8) * sizeof *opts);
            opts[no++] = p;
        } else {
            if (n == cap) list = realloc(list, (cap = cap ? cap * 2 : 32) * sizeof *list);
            list[n++] = p;
        }
    }
    free(line);
    fclose(f);
    for (size_t i = 0; i < ni; i++) {
        uint32_t h = name_hash(info[i].name);
        for (size_t j = 0; j < n; j++)
            if (list[j].hash == h && !strcmp(list[j].name, info[i].name)) {
                list[j].restart = info[i].restart;
                if (info[i].label[0]) list[j].label = info[i].label;
                list[j].category = info[i].category;
            }
    }
    free(info);
    struct state_table *t = calloc(1, sizeof *t);
    if (!t) return;
    *t = (struct state_table){list, opts, n, no, ab, na, set, set ? ns : 0};
    __atomic_store_n(&state_cur, t, __ATOMIC_RELEASE);
    LOG("%zu plugins\n", n);
}

// How many switches were flipped since start on plugins that need a restart.
static size_t restart_pending(void) {
    const struct state_table *t = state_ui();
    size_t n = 0;
    for (size_t i = 0; i < t->npl; i++) n += t->pl[i].restart && t->pl[i].on != t->pl[i].was_on;
    return n;
}

static int plugin_on(const char *name) {
    const struct state_table *t = state_load();
    uint32_t h = name_hash(name);
    for (size_t i = 0; i < t->npl; i++)
        if (t->pl[i].hash == h && !strcmp(t->pl[i].name, name)) return t->pl[i].on;
    return 0;
}

static const char *native_setting(const char *plugin, const char *key, const char *type) {
    const struct state_table *t = state_load();
    for (size_t i = t->nset; i-- > 0;) {   // the last line for a setting wins
        const struct setting *s = &t->set[i];
        if (s->plugin && s->key && s->type && s->value && !strcmp(s->plugin, plugin) && !strcmp(s->key, key) && (!type || !strcmp(s->type, type)))
            return s->value;
    }
    return NULL;
}

__attribute__((unused)) static int native_setting_int(const char *plugin, const char *key, int def, int lo, int hi) {
    int n = def;
    const char *p = native_setting(plugin, key, "number");
    if (p) {
        int v = 0, digits = 0;
        while (*p >= '0' && *p <= '9' && v < 1000000) {
            v = v * 10 + (*p++ - '0');
            digits++;
        }
        if (digits) n = v;
    }
    return n < lo ? lo : n > hi ? hi
                                : n;
}

// Click handler

#define OPTION 0x10000
static void on_toggle(size_t *index, uint32_t checked, void *window, void *app) {
    (void)window;
    (void)app;
    int option = *index >= OPTION;
    size_t i = *index - (option ? OPTION : 0);
    const struct state_table *t = state_ui();
    if (i >= (option ? t->nop : t->npl)) return;
    struct plugin *p = option ? &t->op[i] : &t->pl[i];
    p->on = checked & 1;   // show the new state right away; the proxy confirms it
    FILE *f = fopen(requests_path, "a");
    if (f) {
        fprintf(f, "%s%s\t%d\n", option ? "@" : "", p->name, p->on);
        fclose(f);
    }
    LOG("%s -> %s\n", p->name, p->on ? "on" : "off");
}

// A setting changed on the page: shown right away, the proxy confirms it.
static void set_setting(size_t i, const char *value) {
    const struct state_table *t = state_ui();
    if (i >= t->nset) return;
    struct setting *s = &t->set[i];
    s->value = strdup(value);
    FILE *f = fopen(requests_path, "a");
    if (f) {
        fprintf(f, "%%%s\t%s\t%s\n", s->plugin, s->key, value);
        fclose(f);
    }
    LOG("%s %s -> %s\n", s->plugin, s->key, value);
}
