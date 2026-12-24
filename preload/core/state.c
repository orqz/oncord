// SPDX-License-Identifier: GPL-3.0-or-later
// native-state.txt: what the proxy tells the page (plugins, options, the About lines), and
// sending a switch's click back.

// Plugins and options

// A plugin's lines: name, on, description; then "%Name<TAB>*" with label, category, needs a
// restart, partly (still does its main job without its native part), and note (what is wrong with
// one of the user's own). locked: that one can't be switched on.
// hash: of name. was_on: its state when this Phoenix started.
struct plugin {
    const char *name, *desc, *id, *label, *category, *note;
    int on, restart, was_on, partly, locked;
    uint32_t hash;
};
// A plugin setting: "%Plugin<TAB>key<TAB>type<TAB>value<TAB>label<TAB>description<TAB>choices"
struct setting {
    const char *plugin, *key, *type, *value, *label, *desc, *choices;
};

// native-state.txt, parsed: one block with its arrays after it, freed whole (see struct nf_file).
// Its texts are keep()'s, as Phoenix may still draw one.
struct state_table {
    struct nf_data file;
    unsigned gen;             // + 1 with each table
    struct plugin *pl, *op;   // the plugins; oncord's own settings ("@key" lines)
    size_t npl, nop;
    const char **ab;          // the About tab's lines ("#" lines: version, update status)
    size_t nab;
    struct setting *set;
    size_t nset;
};
static const struct state_table state_empty;
static char state_path[512], requests_path[512], active_path[512];
static struct nf_data *state_parse(FILE *f, const struct nf_data *was);
static struct nf_file state_file = {.path = state_path, .parse = state_parse, .keep = 1};

// The table from this thread's last load_state(), so that another thread publishing a new one can't
// change it in the middle of a frame. Only the page calls load_state(); plugins ask plugin_on()
// and native_setting().
THREAD_VAR(const struct state_table *, state_mine)

static void load_state(void);
static const struct state_table *state_ui(void) {
    if (!*state_mine()) load_state();
    return *state_mine();
}
#define plugins (state_ui()->pl)
#define nplugins (state_ui()->npl)
#define noptions (state_ui()->nop)
#define about (state_ui()->ab)
#define nabout (state_ui()->nab)

static uint32_t name_hash(const char *s) {   // fnv-1a, 32 bits
    uint32_t h = 2166136261u;
    while (*s) h = (h ^ (uint8_t)*s++) * 16777619u;
    return h;
}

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

static const char *field_or(char **field, int n, int i, const char *otherwise) {
    return keep(i < n && field[i][0] ? field[i] : otherwise);
}

// The newest table. Between nf_enter and nf_leave. Any thread.
static const struct state_table *state_get(void) {
    const struct nf_data *d = nf_get(&state_file);
    return d ? (const struct state_table *)d : &state_empty;
}

// Takes the newest table as this thread's (state_mine).
static void load_state(void) {
    const struct state_table **mine = state_mine(), *was = *mine;
    nf_enter();
    const struct state_table *t = state_get();
    if (t != was) {
        if (t != &state_empty) nf_pin(&t->file);
        *mine = t;
    }
    nf_leave();
    if (t != was && was && was != &state_empty) nf_unpin(&was->file);
}

// Changes when the file was read again, for what a plugin works out from its settings.
static unsigned state_gen(void) {
    nf_enter();
    unsigned gen = state_get()->gen;
    nf_leave();
    return gen;
}

// Room for one more of n in *list. 0: no memory, and the list stays as it is.
static int state_room(void **list, size_t *cap, size_t n, size_t size) {
    if (n < *cap) return 1;
    size_t more = *cap ? *cap * 2 : 32;
    void *p = realloc(*list, more * size);
    if (!p) return 0;
    *list = p;
    *cap = more;
    return 1;
}
#define ROOM(list, cap, n) state_room((void **)&(list), &(cap), n, sizeof *(list))

static void *state_put(char **at_, const void *from, size_t size) {
    void *to = *at_;
    if (size) memcpy(to, from, size);
    *at_ += size;
    return to;
}

static struct nf_data *state_parse(FILE *f, const struct nf_data *was_) {
    struct plugin *list = NULL, *opts = NULL, *info = NULL;   // info: the "%Name<TAB>*" lines, copied to their plugins at the end
    const char **ab = NULL;
    struct setting *set = NULL;
    size_t n = 0, cap = 0, no = 0, ocap = 0, ni = 0, icap = 0, na = 0, acap = 0, ns = 0, scap = 0;
    const struct state_table *old = was_ ? (const struct state_table *)was_ : &state_empty;
    struct state_table *t = NULL;
    char *line = NULL;
    size_t len = 0;
    while (getline(&line, &len, f) > 0) {
        line[strcspn(line, "\n")] = 0;
        if (line[0] == '#') {
            if (!ROOM(ab, acap, na)) goto out;
            ab[na++] = keep(line + 1);
            continue;
        }
        char *field[8];
        if (line[0] == '%') {   // a plugin setting: plugin, key, type, value, label, description, choices
            int k = split_tabs(line + 1, field, 8);
            if (k < 4) continue;
            // "%Name * plugin|own|locked label category 1|0 1|0 note": how to show a plugin (needs a restart; partly)
            if (!strcmp(field[1], "*")) {
                if (!ROOM(info, icap, ni)) goto out;
                info[ni++] = (struct plugin){.name = keep(field[0]), .label = keep(field[3]), .category = field_or(field, k, 4, ""), .restart = k > 5 && field[5][0] == '1', .partly = k > 6 && field[6][0] == '1', .note = field_or(field, k, 7, ""), .locked = !strcmp(field[2], "locked")};
                continue;
            }
            if (!ROOM(set, scap, ns)) goto out;
            set[ns++] = (struct setting){keep(field[0]), keep(field[1]), keep(field[2]), keep(field[3]),
                field_or(field, k, 4, field[1]), field_or(field, k, 5, ""),
                field_or(field, k, 6, "")};
            continue;
        }
        // "@key, on, label, description", or a plugin's "name, on, description"
        int option = line[0] == '@';
        int k = split_tabs(line + option, field, option ? 4 : 3);
        if (k < 2 || !field[0][0]) continue;
        const char *name = field[0];
        struct plugin p = {.name = keep(name), .desc = field_or(field, k, option ? 3 : 2, ""), .label = field_or(field, k, option ? 2 : 0, name), .category = "", .note = "", .on = field[1][0] == '1', .hash = name_hash(name)};
        p.was_on = p.on;
        const struct plugin *was = option ? old->op : old->pl;   // keeps was_on across reloads
        for (size_t i = 0, nw = option ? old->nop : old->npl; i < nw; i++)
            if (was[i].hash == p.hash && !strcmp(was[i].name, name)) p.was_on = was[i].was_on;
        char *id = NULL;
        p.id = p.name;
        if (asprintf(&id, option ? "oncord-option-%s" : "oncord-plugin-%s", name) >= 0) {
            p.id = keep(id);
            free(id);
        }
        if (option ? !ROOM(opts, ocap, no) : !ROOM(list, cap, n)) goto out;
        if (option) opts[no++] = p;
        else list[n++] = p;
    }
    for (size_t i = 0; i < ni; i++) {
        uint32_t h = name_hash(info[i].name);
        for (size_t j = 0; j < n; j++)
            if (list[j].hash == h && !strcmp(list[j].name, info[i].name)) {
                list[j].restart = info[i].restart;
                list[j].partly = info[i].partly;
                if (info[i].label[0]) list[j].label = info[i].label;
                list[j].category = info[i].category;
                list[j].note = info[i].note;
                list[j].locked = info[i].locked;
            }
    }
    t = malloc(sizeof *t + (n + no) * sizeof *list + ns * sizeof *set + na * sizeof *ab);
    if (!t) goto out;
    char *end = (char *)(t + 1);
    *t = (struct state_table){.gen = old->gen + 1, .npl = n, .nop = no, .nab = na, .nset = ns};
    t->pl = state_put(&end, list, n * sizeof *list);
    t->op = state_put(&end, opts, no * sizeof *opts);
    t->set = state_put(&end, set, ns * sizeof *set);
    t->ab = state_put(&end, ab, na * sizeof *ab);
    LOG("%zu plugins\n", n);
out:   // without memory for all of it: NULL, and the old table stays
    free(line);
    free(list);
    free(opts);
    free(info);
    free(set);
    free(ab);
    return t ? &t->file : NULL;
}

// How many switches were flipped since start on plugins that need a restart.
static size_t restart_pending(void) {
    const struct state_table *t = state_ui();
    size_t n = 0;
    for (size_t i = 0; i < t->npl; i++) n += t->pl[i].restart && t->pl[i].on != t->pl[i].was_on;
    return n;
}

// Is this plugin on? Asked for every name drawn, so hashes are compared first. Any thread.
static int plugin_on(const char *name) {
    uint32_t h = name_hash(name);
    int on = 0;
    nf_enter();
    const struct state_table *t = state_get();
    for (size_t i = 0; i < t->npl; i++)
        if (t->pl[i].hash == h && !strcmp(t->pl[i].name, name)) {
            on = __atomic_load_n(&t->pl[i].on, __ATOMIC_RELAXED);
            break;
        }
    nf_leave();
    return on;
}

// A plugin's setting as the proxy wrote it ("5", "1", "#ff0000"), or NULL. type: as in its "%"
// line, NULL for any. The text stays valid for good. Any thread.
static const char *native_setting(const char *plugin, const char *key, const char *type) {
    const char *value = NULL;
    nf_enter();
    const struct state_table *t = state_get();
    for (size_t i = t->nset; i-- > 0 && !value;) {   // the last line for a setting wins
        const struct setting *s = &t->set[i];
        if (!strcmp(s->plugin, plugin) && !strcmp(s->key, key) && (!type || !strcmp(s->type, type)))
            value = __atomic_load_n(&s->value, __ATOMIC_ACQUIRE);
    }
    nf_leave();
    return value;
}

// A "bool" setting, or def if there is none.
static int native_setting_on(const char *plugin, const char *key, int def) {
    const char *v = native_setting(plugin, key, NULL);
    return v ? v[0] != '0' : def;
}

// A "number" setting's leading digits ("8.0" is 8), or def, kept within lo..hi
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

// A switch's click: (closure, new value, window, app). The closure is the switch's index: plugins
// from 0, options from OPTION.
#define OPTION 0x10000
static void on_toggle(size_t *index, uint32_t checked, void *window, void *app) {
    (void)window;
    (void)app;
    int option = *index >= OPTION;
    size_t i = *index - (option ? OPTION : 0);
    const struct state_table *t = state_ui();
    if (i >= (option ? t->nop : t->npl)) return;
    struct plugin *p = option ? &t->op[i] : &t->pl[i];
    __atomic_store_n(&p->on, (int)(checked & 1), __ATOMIC_RELAXED);   // show the new state right away; the proxy confirms it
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
    __atomic_store_n(&s->value, keep(value), __ATOMIC_RELEASE);
    FILE *f = fopen(requests_path, "a");
    if (f) {
        fprintf(f, "%%%s\t%s\t%s\n", s->plugin, s->key, value);
        fclose(f);
    }
    // nothing private in the output: no value, and no name after the ":" of a key
    LOG("%s %.*s changed\n", s->plugin, (int)strcspn(s->key, ":"), s->key);
}
