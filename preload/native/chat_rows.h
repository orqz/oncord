// SPDX-License-Identifier: GPL-3.0-or-later
// Adds small things to chat messages (a colour, a text, an icon) for native plugins. How to use it,
// and why it changes Phoenix's own nodes: docs/native-plugins.md.

// A row is painted from a cached copy until the message changes, so what a hook adds must be known
// at its first build. Each hook goes in once; every plugin's callback checks its own switch.
#ifndef ONCORD_CHAT_ROWS_H
#define ONCORD_CHAT_ROWS_H

// Message data files

#define CR_MAX_TABLES 32
#define CR_MAX_OPTS 16

struct cr_entry {
    uint64_t id;
    const char *text;
};
// What a file says (struct nf_file). The texts are keep()'s: a node made of one may stay in
// Phoenix's tree.
struct cr_data {
    struct nf_data file;
    size_t mask, nopts;
    const char *opt_key[CR_MAX_OPTS], *opt_val[CR_MAX_OPTS];
    struct cr_entry slots[];         // open addressing, mask + 1 of them, id 0 = empty
};
struct cr_table {
    char path[512];
    struct nf_file file;
};
static struct cr_table cr_tables[CR_MAX_TABLES];
static size_t cr_ntables;

// Path of oncord's file `file` (path_of in core/paths.c, under the name chat-row plugins use).
static void cr_path(char *out, size_t n, const char *file) {
    path_of(out, n, file);
}

static struct nf_data *cr_parse(FILE *f, const struct nf_data *was);

// The table read from oncord's file `file`, made on first use. NULL when all CR_MAX_TABLES are in
// use.
static struct cr_table *cr_table(const char *file) {
    char path[512];
    cr_path(path, sizeof path, file);
    for (size_t i = 0; i < cr_ntables; i++)
        if (!strcmp(cr_tables[i].path, path)) return &cr_tables[i];
    if (cr_ntables == CR_MAX_TABLES) {
        fprintf(stderr, "[oncord] chat rows: no room for %s, raise CR_MAX_TABLES\n", file);
        return NULL;
    }
    struct cr_table *t = &cr_tables[cr_ntables++];
    memcpy(t->path, path, sizeof path);
    t->file = (struct nf_file){.path = t->path, .parse = cr_parse};
    return t;
}

static size_t cr_slot(uint64_t id, size_t mask) { return (size_t)((id * 0x9e3779b97f4a7c15ull) >> 17) & mask; }

static struct nf_data *cr_parse(FILE *f, const struct nf_data *was) {
    (void)was;
    size_t slots = nf_slots(nf_lines(f)), used = 0;
    struct cr_data *d = calloc(1, sizeof *d + slots * sizeof *d->slots);
    if (!d) return NULL;
    d->mask = slots - 1;
    char *line = NULL;
    size_t cap = 0;
    ssize_t got;
    while ((got = getline(&line, &cap, f)) > 0) {
        while (got && (line[got - 1] == '\n' || line[got - 1] == '\r')) line[--got] = 0;
        char *tab = strchr(line, '\t');
        if (!tab) continue;
        *tab = 0;
        if (line[0] == '@') {
            if (d->nopts < CR_MAX_OPTS) {
                d->opt_key[d->nopts] = keep(line + 1);
                d->opt_val[d->nopts++] = keep(tab + 1);
            }
            continue;
        }
        char *end;
        uint64_t id = strtoull(line, &end, 10);
        if (!id || *end) continue;
        size_t i = cr_slot(id, d->mask);
        while (d->slots[i].id && d->slots[i].id != id) i = (i + 1) & d->mask;
        if (!d->slots[i].id && ++used > slots / 2) break;   // the file grew since its lines were counted
        d->slots[i] = (struct cr_entry){id, keep(tab + 1)};   // a later line for the same id wins
    }
    free(line);
    return &d->file;
}

// Re-reads the table if its file changed, for one that's only asked for options.
static void cr_reload(struct cr_table *t) {
    if (!t) return;
    nf_enter();
    nf_get(&t->file);
    nf_leave();
}

// The text for message `id`, or NULL. The text stays valid for good. Any thread.
static const char *cr_get(struct cr_table *t, uint64_t id) {
    if (!t || !id) return NULL;
    const char *text = NULL;
    nf_enter();
    const struct cr_data *d = (const struct cr_data *)nf_get(&t->file);
    if (d)
        for (size_t i = cr_slot(id, d->mask); d->slots[i].id && !text; i = (i + 1) & d->mask)
            if (d->slots[i].id == id) text = d->slots[i].text;
    nf_leave();
    return text;
}

// An option ("@key<TAB>value" line) as of the last cr_get or cr_reload, or NULL. Any thread.
static const char *cr_opt(struct cr_table *t, const char *key) {
    if (!t) return NULL;
    const char *value = NULL;
    nf_enter();
    const struct cr_data *d = (const struct cr_data *)__atomic_load_n(&t->file.cur, __ATOMIC_SEQ_CST);
    for (size_t i = 0; d && i < d->nopts && !value; i++)
        if (!strcmp(d->opt_key[i], key)) value = d->opt_val[i];
    nf_leave();
    return value;
}

// Reads one option from `file` right now ("@key<TAB>value"), without a table slot, for a plugin
// that looks only at start. NULL if it's missing.
__attribute__((unused)) static const char *cr_read_opt(const char *file, const char *key, char *out, size_t n) {
    char path[512];
    cr_path(path, sizeof path, file);
    FILE *f = fopen(path, "r");
    if (!f) return NULL;
    const char *found = NULL;
    char *line = NULL;
    size_t cap = 0, klen = strlen(key);
    ssize_t got;
    while (!found && (got = getline(&line, &cap, f)) > 0) {
        while (got && (line[got - 1] == '\n' || line[got - 1] == '\r')) line[--got] = 0;
        if (line[0] == '@' && !strncmp(line + 1, key, klen) && line[1 + klen] == '\t') {
            snprintf(out, n, "%s", line + 2 + klen);
            found = out;
        }
    }
    free(line);
    fclose(f);
    return found;
}

// Colours

// "RRGGBB" (or "#RRGGBB") to 0xRRGGBBff. 0 if it isn't one.
static uint32_t cr_rgb(const char *s) {
    if (!s) return 0;
    if (*s == '#') s++;
    uint32_t v = 0;
    for (int i = 0; i < 6; i++) {
        char c = s[i];
        int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10
            : c >= 'A' && c <= 'F'                                    ? c - 'A' + 10
                                                                      : -1;
        if (d < 0) return 0;
        v = v << 4 | (uint32_t)d;
    }
    return v << 8 | 0xff;
}

// gpui's Hsla (h, s, l, a, each 0..1) from 0xRRGGBBAA, as gpui converts it.
static void cr_hsla(uint32_t rgba, float out[4]) {
    float r = (float)(rgba >> 24) / 255.0f, g = (float)(rgba >> 16 & 0xff) / 255.0f;
    float b = (float)(rgba >> 8 & 0xff) / 255.0f, a = (float)(rgba & 0xff) / 255.0f;
    float max = r > g ? (r > b ? r : b) : (g > b ? g : b);
    float min = r < g ? (r < b ? r : b) : (g < b ? g : b);
    float d = max - min, l = (max + min) / 2.0f, s = 0.0f, h = 0.0f;
    if (l > 0.0f && l < 1.0f) s = l < 0.5f ? d / (2.0f * l) : d / (2.0f - 2.0f * l);
    if (d > 0.0f) {
        if (max == r) h = ((g - b) / d + (g < b ? 6.0f : 0.0f)) / 6.0f;
        else if (max == g) h = ((b - r) / d + 2.0f) / 6.0f;
        else h = ((r - g) / d + 4.0f) / 6.0f;
    }
    out[0] = h;
    out[1] = s;
    out[2] = l;
    out[3] = a;
}

// Nodes

// Phoenix's node functions, the same in every plugin's table; the first plugin sets them
typedef void *(*cr_node0_fn)(void);
typedef void *(*cr_node2_fn)(void *node, void *child);
typedef void *(*cr_text_fn)(void *node, void *smol);
typedef void *(*cr_hsla_fn)(void *node, const void *hsla);
static cr_node0_fn cr_node_new;
static cr_node2_fn cr_node_add;
static cr_text_fn cr_text_set;
static cr_hsla_fn cr_text_hsla;

// Indexes into the plugin's build entry: node_new() -> node, child_node(node, child) -> node,
// push_text(node, &SmolStr) -> node, text colour(node, &Hsla) -> node
static void cr_nodes(const struct native_build *b, int i_new, int i_add, int i_text, int i_hsla) {
    if (cr_node_new) return;
    cr_node_add = (cr_node2_fn)NATIVE_AT(b, i_add);
    cr_text_set = (cr_text_fn)NATIVE_AT(b, i_text);
    cr_text_hsla = (cr_hsla_fn)NATIVE_AT(b, i_hsla);
    cr_node_new = (cr_node0_fn)NATIVE_AT(b, i_new);
}

// A SmolStr (24 bytes) that owns nothing: up to 23 bytes inline (the first byte is their length),
// longer text as a &'static str that is kept for good
static void cr_smol(uint8_t out[24], const char *s) {
    size_t n = strlen(s);
    memset(out, 0, 24);
    if (n < 24) {
        out[0] = (uint8_t)n;
        memcpy(out + 1, s, n);
        return;
    }
    smol_static(out, intern(s, n));
}

// A node holding `text` in `rgba` (0: inherited). NULL if the node functions aren't known.
static void *cr_text_node(const char *text, uint32_t rgba) {
    if (!cr_node_new) return NULL;
    void *n = cr_node_new();
    if (!n) return NULL;
    if (rgba) {
        float hsla[4] __attribute__((aligned(16)));
        cr_hsla(rgba, hsla);
        n = cr_text_hsla(n, hsla);
    }
    uint8_t smol[24] __attribute__((aligned(8)));
    cr_smol(smol, text);
    return cr_text_set(n, smol);
}

// Adds child to node and returns the node (Phoenix's handle may change).
static void *cr_add(void *node, void *child) {
    return node && child && cr_node_add ? cr_node_add(node, child) : node;
}

// Labels on the name's line

// line(&metrics, lead, name, &extras) -> node lays out `lead`, the name and the extras
// (Option<node>s, NULL is none) as a run of inline text. The name is as wide as its text whatever
// it holds, so labels go in the first extra, in a row of ours: [icons..., labels..., the extra that
// was there].

// An svg has no baseline, so the row starts with a zero-width space in the labels' font.

// StyleRefinement offsets, the same on every OS:
#define CR_S_GROW 0xf0          // Option<f32>: u32 tag 1, then the f32
#define CR_S_SHRINK 0xf8
#define CR_S_GAP 0x1b8          // column gap: Option<DefiniteLength>, u32 tag 0 = px, then the f32
#define CR_S_MARGIN_RIGHT 0x220 // margins (0x218): Option<Length> top, right, bottom, left; tag 0 = px
#define CR_S_WRAP 0x276         // u8: 0 no wrap
#define CR_S_DISPLAY 0x277      // u8: 1 flex
#define CR_S_DIRECTION 0x278    // u8: 0 row
#define CR_S_ALIGN_ITEMS 0x279  // u8: 5 baseline
#define CR_LABEL_GAP 4.0f

// node_style(&node) -> &mut StyleRefinement, from the first plugin that gives it.
typedef uint8_t *(*cr_style_fn)(void **node);
static cr_style_fn cr_node_style;
static void cr_styles(const struct native_build *b, int i_style) {
    if (!cr_node_style) cr_node_style = (cr_style_fn)NATIVE_AT(b, i_style);
}

static void cr_put(uint8_t *s, size_t at, uint32_t tag, float v) {
    memcpy(s + at, &tag, 4);
    memcpy(s + at + 4, &v, 4);
}

static char cr_line_token;   // what the label callbacks are given (cr_label_fn)
THREAD_VAR(void *, cr_row)   // our row, once a label went in

// Puts label after the name, on its line, and returns the row it went in. `line` is &cr_line_token
// or what this returned before. No label without the style function.
static void *cr_after_name(void *line, void *label) {
    if (!line || !label || !cr_node_style || !cr_node_new) return line;
    if (line != *cr_row()) {
        if (line != (void *)&cr_line_token || *cr_row()) return line;
        void *row = cr_node_new();
        uint8_t *s = row ? cr_node_style(&row) : NULL;
        if (!s) return line;
        s[CR_S_DISPLAY] = 1;
        s[CR_S_DIRECTION] = 0;
        s[CR_S_WRAP] = 0;
        s[CR_S_ALIGN_ITEMS] = 5;
        cr_put(s, CR_S_GROW, 1, 0.0f);
        cr_put(s, CR_S_SHRINK, 1, 0.0f);
        cr_put(s, CR_S_GAP, 0, CR_LABEL_GAP);
        void *strut = cr_text_node("\xe2\x80\x8b", 0);   // U+200B
        uint8_t *z = strut ? cr_node_style(&strut) : NULL;
        if (!z) return line;
        cr_put(z, CR_S_MARGIN_RIGHT, 0, -CR_LABEL_GAP);
        cr_put(z, CR_S_SHRINK, 1, 0.0f);
        *cr_row() = cr_add(row, strut);
        return cr_after_name(*cr_row(), label);
    }
    uint8_t *l = cr_node_style(&label);
    if (l) cr_put(l, CR_S_SHRINK, 1, 0.0f);
    return *cr_row() = cr_add(*cr_row(), label);
}

// Hooks with many arguments

// These functions take more arguments than fit in registers, all words (no floats). The detours
// pass on CR_ARGS words; those past Phoenix's own are its caller's stack, never read. arm64: x0-x7,
// then the stack's words.
#define CR_ARGS 14
#define CR_PARAMS void *a0, void *a1, void *a2, void *a3, void *a4, void *a5, void *a6, void *a7, \
                  void *a8, void *a9, void *a10, void *a11, void *a12, void *a13
#define CR_PASS a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13
typedef void *(*cr_fwd_fn)(CR_PARAMS);

// Names in message headers

// Each display mode's header builder (they load "header-app-tag-{id}") first calls
//     producer(message id, ?, ?, &Option<Hsla>, ...) -> node
// The fourth argument is the name's role colour: a u32 tag, 0 for none, then the Hsla.

// A callback returns 1 and sets *rgba, or 0 to leave the colour. `coloured`: there is a role
// colour.
typedef int (*cr_name_fn)(uint64_t message, int coloured, uint32_t *rgba);
#define CR_MAX_CALLBACKS 16
static cr_name_fn cr_name_cbs[CR_MAX_CALLBACKS];
static size_t cr_nname;
static cr_fwd_fn cr_orig_name;
// EditUsers: the colour you chose for a person, or 0. A choice goes before every other plugin's colour,
// whichever was installed first: cr_chosen_name in chat, cr_chosen_colour(user) where there is no message.
static cr_name_fn cr_chosen_name;
static uint32_t (*cr_chosen_colour)(uint64_t user);

// A header label is a node after the name. The producer's hook notes the message, the line
// builder's runs the callbacks, icons first, with &cr_line_token. A callback returns what
// cr_after_name returned, or the line it was given.
typedef void *(*cr_label_fn)(void *line, uint64_t message);
static cr_label_fn cr_label_cbs[CR_MAX_CALLBACKS];
static size_t cr_nlabel;
// Icons (cr_hook_icons) are labels that go right after the name, before the others.
static cr_label_fn cr_icon_cbs[CR_MAX_CALLBACKS];
static size_t cr_nicon;
// The message whose name was just made, or 0. A header is built on one thread, maybe not always the
// same.
THREAD_VAR(uint64_t, cr_line_message)

static void *cr_name_hook(CR_PARAMS) {
    uint64_t id = (uint64_t)(uintptr_t)a0;
    const uint32_t *client = (const uint32_t *)a3;
    struct {
        uint32_t tag;
        float hsla[4];
    } ours;   // Option<Hsla>: 20 bytes, align 4
    uint32_t rgba = 0;
    if (cr_chosen_name && id) cr_chosen_name(id, client && *client != 0, &rgba);
    for (size_t i = 0; i < cr_nname && id && !rgba; i++)
        if (cr_name_cbs[i](id, client && *client != 0, &rgba) && rgba) break;
    if (rgba) {
        ours.tag = 1;
        cr_hsla(rgba, ours.hsla);
        a3 = &ours;
    }
    void *r = cr_orig_name(CR_PASS);
    *cr_line_message() = r ? id : 0;
    return r;
}

// The line builders' hook. A header builder calls the producer first and its line builder last.
typedef void *(*cr_line_fn)(void *metrics, void *lead, void *name, void **extras);
static cr_line_fn cr_orig_line[2];

static void cr_line_extras(void **extras) {
    uint64_t id = *cr_line_message();
    *cr_line_message() = 0;
    if (!id || !extras) return;
    *cr_row() = NULL;
    void *r = &cr_line_token;
    for (size_t i = 0; i < cr_nicon; i++) r = cr_icon_cbs[i](r, id);
    for (size_t i = 0; i < cr_nlabel; i++) r = cr_label_cbs[i](r, id);
    if (r && r == *cr_row()) extras[0] = extras[0] ? cr_add(r, extras[0]) : r;
    *cr_row() = NULL;
}
static void *cr_line_hook0(void *metrics, void *lead, void *name, void **extras) {
    cr_line_extras(extras);
    return cr_orig_line[0](metrics, lead, name, extras);
}
static void *cr_line_hook1(void *metrics, void *lead, void *name, void **extras) {
    cr_line_extras(extras);
    return cr_orig_line[1](metrics, lead, name, extras);
}

// Hook the name producer (function i_name of the plugin's build) once. 0 when in.
static int cr_hook_producer(const struct native_build *b, int i_name) {
    if (!cr_orig_name) {
        cr_orig_name = (cr_fwd_fn)native_hook(b, i_name, (void *)cr_name_hook);
        LOG("chat rows: %s\n", cr_orig_name ? "hooked header names" : "couldn't hook header names");
    }
    return cr_orig_name ? 0 : -1;
}

// Add the plugin's colour of names. 0 when in.
static int cr_hook_names(const struct native_build *b, int i_name, cr_name_fn f) {
    if (cr_hook_producer(b, i_name) || cr_nname == CR_MAX_CALLBACKS) return -1;
    cr_name_cbs[cr_nname++] = f;
    return 0;
}

// Hook the name producer and both line builders once, and add f to `list`. 0 when in.
static int cr_hook_line(const struct native_build *b, int i_name, int i_line, int i_line2,
    cr_label_fn *list, size_t *n, cr_label_fn f) {
    if (cr_hook_producer(b, i_name)) return -1;
    if (!cr_orig_line[0]) cr_orig_line[0] = (cr_line_fn)native_hook(b, i_line, (void *)cr_line_hook0);
    if (!cr_orig_line[1]) cr_orig_line[1] = (cr_line_fn)native_hook(b, i_line2, (void *)cr_line_hook1);
    LOG("chat rows: header lines %s\n", cr_orig_line[0] && cr_orig_line[1] ? "hooked" : "not all hooked");
    if (!cr_orig_line[0] || !cr_orig_line[1] || *n == CR_MAX_CALLBACKS) return -1;
    list[(*n)++] = f;
    return 0;
}

// A label after the name of each message header. 0 when in.
static int cr_hook_labels(const struct native_build *b, int i_name, int i_line, int i_line2, cr_label_fn f) {
    return cr_hook_line(b, i_name, i_line, i_line2, cr_label_cbs, &cr_nlabel, f);
}

// Icons: labels that go before every other label. 0 when in.
static int cr_hook_icons(const struct native_build *b, int i_name, int i_line, int i_line2, cr_label_fn f) {
    return cr_hook_line(b, i_name, i_line, i_line2, cr_icon_cbs, &cr_nicon, f);
}

// Phoenix's icon at `path` ("icons/Screen.svg") in rgba, about the name's text height, for
// cr_after_name. Needs NODE_NEW, SVG_NEW_STR and SVG_CHILD (fits()).
#define CR_ICON_PX 16.0f
#define CR_SVG_COLOUR 0x8        // Svg: u32 1 when it has a colour, then the colour (0xRRGGBBAA)
#define CR_S_ALIGN_SELF 0x27a    // StyleRefinement: u8, 4 centre
static void *cr_icon(const char *path, uint32_t rgba) {
    _Alignas(16) uint8_t svg[0x80];
    memset(svg, 0, sizeof svg);
    size_t n = strlen(path);
#if NATIVE_MAC   // out in x8, the size in s0 (oncord_sret moves only x registers)
    ((void *(*)(void *, const void *, const char *, size_t, float))oncord_sret)(svg, RAW(at(SVG_NEW_STR)), path, n,
        CR_ICON_PX);
#else
    ((svg_new_fn)at(SVG_NEW_STR))(svg, path, n, CR_ICON_PX);
#endif
    *(uint32_t *)(svg + CR_SVG_COLOUR) = 1;
    *(uint32_t *)(svg + CR_SVG_COLOUR + 4) = rgba;
    void *node = ((svg_child_fn)at(SVG_CHILD))(((node0_fn)at(NODE_NEW))(), svg);
    uint8_t *s = node && cr_node_style ? cr_node_style(&node) : NULL;
    // The labels' row is as tall as the name's line
    if (s) s[CR_S_ALIGN_SELF] = 4;
    return node;
}

// A label plugin's text for a message, after the name, in its "@color" option (none: the name's)
static void *cr_label(void *line, uint64_t message, struct cr_table *t) {
    const char *text = cr_get(t, message);
    if (!text || !*text || !cr_node_style) return line;
    return cr_after_name(line, cr_text_node(text, cr_rgb(cr_opt(t, "color"))));
}

// Reply previews

// The builder of the preview above a reply (it loads "reply-name-{id}"):
//     reply(node, &preview, message id, &cx, ...) -> node
// The id is the reply's own. It returns the preview's row; plugins may add nodes at its end.
typedef void *(*cr_reply_fn)(void *node, uint64_t message);
static cr_reply_fn cr_reply_cbs[CR_MAX_CALLBACKS];
static size_t cr_nreply;
static cr_fwd_fn cr_orig_reply;

static void *cr_reply_hook(CR_PARAMS) {
    uint64_t id = (uint64_t)(uintptr_t)a2;
    void *node = cr_orig_reply(CR_PASS);
    for (size_t i = 0; i < cr_nreply && node && id; i++) node = cr_reply_cbs[i](node, id);
    return node;
}

static int cr_hook_replies(const struct native_build *b, int i_reply, cr_reply_fn f) {
    if (!cr_orig_reply) {
        cr_orig_reply = (cr_fwd_fn)native_hook(b, i_reply, (void *)cr_reply_hook);
        LOG("chat rows: %s\n", cr_orig_reply ? "hooked reply previews" : "couldn't hook reply previews");
        if (!cr_orig_reply) return -1;
    }
    if (cr_nreply == CR_MAX_CALLBACKS) return -1;
    cr_reply_cbs[cr_nreply++] = f;
    return 0;
}

#endif
