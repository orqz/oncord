#define _GNU_SOURCE
#include <link.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>


enum {
    SECTION,
    DIV_NEW,         // div(out, &Location) -> Div (0x88 bytes)
    DIV_CHILD_TEXT,
    DIV_CHILD_DIV,
    DIV_INTO_ANY,    // Div::into_any_element(out, div) -> AnyElement (32 bytes)
    TRANSLATE,       // t!(out, key, key_len, key_hash, &fallback) -> SharedString (24 bytes)
    SWITCH_NEW,
    SWITCH_LABEL,
    SWITCH_DESC,
    SWITCH_WRAP,
    RUST_ALLOC,      // __rust_alloc(size, align) -> ptr: Rust frees what we give it, so Rust allocates it
    PAGE_SELECTED,   // selected(page: u8) -> u8: which sidebar row is lit for a page
    NFN,
    ROW_RENDER = NFN,
    MESSAGE_BODY,
    TEXTBLOCK_NEW,
    DIV_CHILD_TEXTBLOCK,
    NCHAT,
    // the oncord category in the Settings sidebar
    SIDEBAR_ROW = NCHAT, // row(out, id, id_len, &label, icon: u16, selected, danger, &closure) -> entry (Log Out's)
    SIDEBAR_LOGOUT,  // the sidebar render's Log Out step: its stack layout (Vec of 0xa8-byte entries) is relied on
    VEC_GROW,        // grow the sidebar's Vec<Entry> by at least one
    NMENU,
    NAME_RENDER = NMENU, // DisplayName::render(out: AnyElement, self, window, cx): every display name
    ICON_RENDER,     // mana Icon::render(out: AnyElement, &Icon, &style, cx)
    THEME,           // cx -> theme state (where an icon's style comes from)
    NAME_VIEW,       // the element around a DisplayName: request_layout(out, self, .., window, ..)
    CHILDREN_PUSH,   // the push onto a Div's children (div + 0x40, &AnyElement)
    DIV_FLEX,        // Div::flex(out, div) -> Div: display flex
    DIV_FLEX_COL,    // Div::flex_col(out, div) -> Div: children top to bottom
    // the oncord page where settings pages are views made of nodes (2.0.101989 on)
    PHX_RENDER,      // PhoenixPage::render(&page, &cx) -> node: oncord's page shows in its place
    SIDEBAR_RENDER,  // the sidebar's render: its frame (settings state, Log Out's entry) is relied on
    NODE_NEW,        // () -> node (Rc<RefCell<NodeData>>): an empty div
    NODE_ADD,        // (parent, child) -> parent
    NODE_FLEX,       // (node) -> node: display flex
    NODE_COL,        // (node) -> node: children top to bottom
    NODE_GAP,        // (node, gap: f32) -> node
    REM,             // (n: u8) -> f32: n spacing units, in pixels
    TITLE_TEXT,      // (&SharedString, style) -> node: a page title
    DESC_TEXT,       // (&SharedString, style) -> node: a page description
    SWITCH_ROW,      // the System page's switch row: (id, id_len, &label, &desc, checked, disabled, style) -> node
    SETTING_WRAP,    // (key, key_len, row) -> node: a row as a "setting"
    GROUP,           // (&Vec<node>) -> node: rows in a card, lines between them
    MSG_RC,          // Rc::new(SystemMsg): the switch row's click message
    PHX_MSG,         // PhoenixPage's message handler: (&page, &Rc<dyn Any>, cx, window)
    PHX_MSG2,        // the same, by value
    SVG_RENDER,
    STR_OF,          // SharedString -> &str (ptr, len)
    NALL
};

struct fn { uintptr_t addr; size_t len; uint64_t fnv; };
struct build {
    const char *version;
    struct fn fn[NALL];
    uintptr_t div_location;   // the `Location` (file, line, column) Discord's switch row passes to div()
    uintptr_t icon_list;      // -> {ptr, count}: Phoenix's icons (see find_icons)
    uint32_t state_page;      // settings state: which page is open (one byte)
    uint32_t switch_handler;
    long logout_entries;      // the sidebar's Vec, from Log Out's entry, in the sidebar render's frame
    uintptr_t msg_vtable;     // SystemMsg's dyn Any vtable (the switch row's click message)
    long logout_state;        // -> settings state, from Log Out's entry, in the sidebar render's frame
};

static const struct build BUILDS[] = {
    {"2.0.101652", {
        [SECTION]        = {0xa5f56f1,  0x40,  0x90b773bb3cfbfbf4},
        [DIV_NEW]        = {0x1515c0f0, 0x170, 0x3803c18bd534d767},
        [DIV_CHILD_TEXT] = {0x1501b470, 0x70,  0x5793fdea7c4378ba},
        [DIV_CHILD_DIV]  = {0x1501b400, 0x70,  0xbd744d2607ceac2c},
        [DIV_INTO_ANY]   = {0x14f58730, 0x1d0, 0x0a8657984897b6a2},
        [TRANSLATE]      = {0x140dd3e0, 0x740, 0x2768cc3d64c18748},
        [SWITCH_NEW]     = {0x11394f42, 0x186, 0x8b12185745c10105},
        [SWITCH_LABEL]   = {0x1334f810, 0xf0,  0x2b386286d621accb},
        [SWITCH_DESC]    = {0x11350275, 0xd5,  0x3003ef1744fdc5be},
        [SWITCH_WRAP]    = {0xa6290fa,  0xe8,  0x97a586864a8afed0},
        [RUST_ALLOC]     = {0xff6ea27,  0x5c,  0x262ecd937aace4ce},
        [PAGE_SELECTED]  = {0x12b459d3, 0xf,   0x768b7bc6c5200803},
        [ROW_RENDER]     = {0xfae0a64,  0x40,  0x17057247b904995b},  // its start only
        [MESSAGE_BODY]   = {0xf842507,  0x40,  0xd4ad9a03f221caec},  // its start only
        [TEXTBLOCK_NEW]  = {0x1059d53a, 0x73,  0x8ef5c69cf254e99a},
        [DIV_CHILD_TEXTBLOCK] = {0x105a14a3, 0x76, 0x19dcf7a4b71aad13},
        [SIDEBAR_ROW]    = {0xa615ca2,  0x40,  0x01166bf37c20346c},  // its start only
        [SIDEBAR_LOGOUT] = {0xa7221f5,  0xeb,  0x152f259963e4eb2d},
        [VEC_GROW]       = {0xa708750,  0x30,  0xa8ed324645a9ca0d},
        [NAME_RENDER]    = {0x1333a5c6, 0x40,  0xb56e338321db852d},  // its start only
        [ICON_RENDER]    = {0x1400f770, 0x40,  0x2b5c38d780b70ff8},  // its start only
        [THEME]          = {0x14091f10, 0x40,  0x2b71f846c615f7b1},  // its start only
        [NAME_VIEW]      = {0x1333f94c, 0x40,  0x59411e6da22fe647},  // its start only
        [CHILDREN_PUSH]  = {0x150166d0, 0x200, 0x558b0b1fba9c5c21},
        [DIV_FLEX]       = {0x151a0ee0, 0x80,  0xa84827a6519f4066},
        [DIV_FLEX_COL]   = {0x151a1200, 0x80,  0x36ae4d7de64f67c5},
    }, 0x193ed380, 0x19dddb38, 0x614, 0x240, 0x18 - 0xa70, 0, 0},
    {"2.0.101989", {
        [TRANSLATE]      = {0x155fd5a0, 0x760, 0xe0370be90b16cc3d},
        [RUST_ALLOC]     = {0xfde4146,  0x5f,  0x3bc8d49888e4cbb0},
        [PAGE_SELECTED]  = {0x140027a6, 0xf,   0x768b7bc6c5200803},
        [SIDEBAR_ROW]    = {0xaff8cf4,  0x40,  0x972ed824f29d0b19},  // its start only
        [SIDEBAR_LOGOUT] = {0xb0c9cae,  0xeb,  0x36244999001aa040},
        [VEC_GROW]       = {0xb0ab280,  0x30,  0x483bb05c3795ba85},
        [PHX_RENDER]     = {0x10bd4cf6, 0x40,  0x98808ba711d24532},  // its start only
        [SIDEBAR_RENDER] = {0xb0c60d0,  0x40,  0xe9b002a1d4546251},  // its start only
        [NODE_NEW]       = {0x14fedf60, 0x40,  0xa73426692cefa81d},  // its start only
        [NODE_ADD]       = {0x10946cc5, 0x40,  0x6580787bf9793818},  // (these: their start only)
        [NODE_FLEX]      = {0x10c0bc96, 0x40,  0xd2d2ba5b87412466},
        [NODE_COL]       = {0x10c0c0d9, 0x40,  0x1e0b2c14c2533d9c},
        [NODE_GAP]       = {0x10a5c59c, 0x40,  0x9a5cf9e41bcb1ba2},
        [REM]            = {0x1627e77f, 0x2b,  0xddd3282bdb002c98},
        [TITLE_TEXT]     = {0x109f929b, 0x40,  0x6088ef05c7bbf75e},
        [DESC_TEXT]      = {0x109f922d, 0x40,  0xa933c82b1eeab9b3},
        [SWITCH_ROW]     = {0x109fb98c, 0x40,  0x0e717ebb2df2340a},
        [SETTING_WRAP]   = {0x10b6e3ca, 0x40,  0x53336da9c96105e0},
        [GROUP]          = {0x109f916b, 0x40,  0x1a1f5cae237758ae},
        [MSG_RC]         = {0x10aff2cc, 0x40,  0xfad2a5ac73e5454f},
        [PHX_MSG]        = {0x10a70278, 0x40,  0x550b123f0c4f8f06},
        [PHX_MSG2]       = {0x10ab7ff5, 0x40,  0xf65ad880d24afa6a},
        [SVG_RENDER]     = {0x165ef510, 0x40,  0x828cf6288fe244e4},
        [STR_OF]         = {0x16763ee0, 0x40,  0x0d18841d0bb31dab},
        [DIV_NEW]        = {0x1671b3a0, 0x170, 0x691d678e61e5d84a},
        [DIV_INTO_ANY]   = {0x164f8c70, 0x1d0, 0x64b80954ed59d38c},
        [NAME_RENDER]    = {0x1498cdec, 0x40,  0x446d04cb65ad96f5},  // its start only
        [ICON_RENDER]    = {0x1551af30, 0x40,  0xaaae78584ec9b43a},  // its start only
        [THEME]          = {0x155a4600, 0x40,  0x8fc9f4295fcd0ee7},  // its start only
        [NAME_VIEW]      = {0x14992442, 0x40,  0x59411e6da22fe647},  // its start only
        [CHILDREN_PUSH]  = {0x165bbc20, 0x200, 0xc739c205be01718d},
        [DIV_FLEX]       = {0x16760120, 0x80,  0x6281c94b4c347326},
        [DIV_FLEX_COL]   = {0x16760440, 0x80,  0xe170e055f42753a5},
    }, 0x1ab2c0e8, 0x1b567a68, 0x3e8, 0x248, 0x38 - 0xcc0, 0x1aea0e38, 0x18 - 0xcc0},
};
#define NBUILDS (sizeof BUILDS / sizeof *BUILDS)
static const struct build *B;
#define FN (B->fn)

// Settings page numbers (Phoenix's order; tools/re/phx.py can list them).
#define PAGE_CONNECTED_APPS 19   // its sidebar row's click is the one oncord's rows borrow
#define PAGE_PHOENIX        16

typedef void *(*section_fn)(void *out, uint32_t span, void **args);
typedef void *(*div_new_fn)(void *out, const void *location);
typedef void *(*div_child_fn)(void *out, void *div, void *child);
typedef void *(*into_any_fn)(void *out, void *div);
typedef void *(*translate_fn)(void *out, const char *key, size_t key_len, uint64_t hash, const void *fallback);
typedef void *(*switch_new_fn)(void *out, const char *id, size_t id_len, uint32_t checked);
typedef void *(*switch_set_fn)(void *out, void *sw, void *text);
typedef void *(*wrap_fn)(void *out, void *sw);
typedef void *(*alloc_fn)(size_t size, size_t align);

static uintptr_t base;                 // where Phoenix is loaded
static section_fn orig_section;
static int log_on, our_page = PAGE_PHOENIX;
enum { TAB_ONCORD, TAB_PLUGINS, TAB_UPDATER };   // oncord's tabs, as its sidebar rows
static int oncord_tab = TAB_PLUGINS;   // which tab its page shows
static int last_page = -1;       // the settings page on screen
#define at(f) ((void *)(base + FN[f].addr))
#define LOG(...) do { if (log_on) fprintf(stderr, "[oncord] native: " __VA_ARGS__); } while (0)


struct plugin { char *name, *desc, *id, *label; int on; };
static struct plugin *plugins, *options;
static size_t nplugins, noptions;
static char **about;      // the About tab's lines ("#" lines: version, update status)
static size_t nabout;
static char state_path[512], requests_path[512], active_path[512];
static struct timespec state_mtime;

static void load_state(void) {
    struct stat st;
    if (stat(state_path, &st) != 0) return;
    if (st.st_mtim.tv_sec == state_mtime.tv_sec && st.st_mtim.tv_nsec == state_mtime.tv_nsec) return;
    FILE *f = fopen(state_path, "r");
    if (!f) return;
    state_mtime = st.st_mtim;
    struct plugin *list = NULL, *opts = NULL;
    size_t n = 0, cap = 0, no = 0, ocap = 0;
    char *line = NULL;
    size_t len = 0;
    char **ab = NULL;
    size_t na = 0;
    while (getline(&line, &len, f) > 0) {
        line[strcspn(line, "\n")] = 0;
        if (line[0] == '#') {
            ab = realloc(ab, (na + 1) * sizeof *ab);
            ab[na++] = strdup(line + 1);
            continue;
        }
        if (line[0] == '%') continue;
        int option = line[0] == '@';
        char *name = strtok(line + option, "\t"), *on = strtok(NULL, "\t");
        char *label = option ? strtok(NULL, "\t") : NULL, *desc = strtok(NULL, "");
        if (!name || !on) continue;
        struct plugin p = {strdup(name), strdup(desc ? desc : ""), NULL, strdup(label ? label : name), on[0] == '1'};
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
    plugins = list;
    nplugins = n;
    options = opts;
    noptions = no;
    about = ab;
    nabout = na;
    LOG("%zu plugins\n", n);
}


struct rc_box { size_t strong, weak; size_t index; };

#define OPTION 0x10000
static void on_toggle(size_t *index, uint32_t checked, void *window, void *app) {
    (void)window; (void)app;
    int option = *index >= OPTION;
    size_t i = *index - (option ? OPTION : 0);
    if (i >= (option ? noptions : nplugins)) return;
    struct plugin *p = option ? &options[i] : &plugins[i];
    p->on = checked & 1;   // show the new state right away; the proxy confirms it
    FILE *f = fopen(requests_path, "a");
    if (f) { fprintf(f, "%s%s\t%d\n", option ? "@" : "", p->name, p->on); fclose(f); }
    LOG("%s -> %s\n", p->name, p->on ? "on" : "off");
}

static const struct { void *drop; size_t size, align; void *call_once, *call_mut, *call; } TOGGLE_VTABLE = {
    NULL, sizeof(size_t), _Alignof(size_t), (void *)on_toggle, (void *)on_toggle, (void *)on_toggle,
};


static int option_tab(const struct plugin *o) {
    return !strcmp(o->name, "auto_update") ? TAB_UPDATER : TAB_ONCORD;
}

static void text(void *out, const char *s) {
    struct { const char *p; size_t n; size_t one, zero; } fallback = {s, strlen(s), 1, 0};
    ((translate_fn)at(TRANSLATE))(out, "ONCORD", 6, 0x6f6e636f72640001ull, &fallback);
}

typedef uint8_t buf[0x300] __attribute__((aligned(16)));

static void add_text(buf *page, const char *s) {
    buf t, next;
    text(t, s);
    ((div_child_fn)at(DIV_CHILD_TEXT))(next, page, t);
    memcpy(page, next, sizeof next);
}

static void add_switch(buf *page, struct plugin *p, size_t index) {
    buf a, b, t, row, next;
    ((switch_new_fn)at(SWITCH_NEW))(a, p->id, strlen(p->id), p->on);
    text(t, p->label);
    ((switch_set_fn)at(SWITCH_LABEL))(b, a, t);
    text(t, p->desc);
    ((switch_set_fn)at(SWITCH_DESC))(a, b, t);
    void **handler = (void **)(a + B->switch_handler);
    if (!handler[0]) {
        struct rc_box *rc = ((alloc_fn)at(RUST_ALLOC))(sizeof *rc, _Alignof(struct rc_box));
        if (rc) {
            *rc = (struct rc_box){1, 1, index};
            handler[0] = rc;
            handler[1] = (void *)&TOGGLE_VTABLE;
        }
    }
    ((wrap_fn)at(SWITCH_WRAP))(row, a);
    ((div_child_fn)at(DIV_CHILD_DIV))(next, page, row);
    memcpy(page, next, sizeof next);
}

static void build_page(void *out) {
    load_state();
    buf page;
    static char line[256];
    ((div_new_fn)at(DIV_NEW))(page, (void *)(base + B->div_location));
    size_t on = 0;
    for (size_t i = 0; i < nplugins; i++) on += plugins[i].on;
    if (oncord_tab == TAB_PLUGINS) {
        snprintf(line, sizeof line, "%zu plugins, %zu on. Each switch turns a plugin on or off right away.", nplugins, on);
        add_text(&page, line);
        if (!nplugins) add_text(&page, "No plugins found. Is the oncord proxy running?");
        for (size_t i = 0; i < nplugins; i++) add_switch(&page, &plugins[i], i);
        ((into_any_fn)at(DIV_INTO_ANY))(out, page);
        return;
    }
    if (oncord_tab == TAB_UPDATER) {
        for (size_t i = 0; i < nabout; i++) add_text(&page, about[i]);
        if (!nabout) add_text(&page, "No version information. Is the oncord proxy running?");
    } else {
        snprintf(line, sizeof line, "%s. A client mod for Discord Phoenix, the native Discord app. %zu plugins, %zu on.",
                 nabout ? about[0] : "oncord", nplugins, on);
        add_text(&page, line);
        add_text(&page, "Plugins run in oncord's proxy, between Phoenix and Discord. This menu is drawn "
                        "inside Phoenix with Discord's own parts.");
        add_text(&page, "Settings are in ~/.config/oncord/settings.json. Logs: ~/.local/share/oncord/.");
        add_text(&page, "Source: github.com/orqz/oncord");
    }
    for (size_t i = 0; i < noptions; i++)
        if (option_tab(&options[i]) == oncord_tab) add_switch(&page, &options[i], OPTION + i);
    ((into_any_fn)at(DIV_INTO_ANY))(out, page);
}


#define MESSAGE_ID 0x1e8

typedef void *(*row_render_fn)(void *out, uint32_t flag, void *args);
typedef void *(*body_fn)(void *a, void *msg, void *c, void *d, void *e, void *f,
                         void *s0, void *s1, void *s2, void *s3);
static row_render_fn orig_row_render;
static body_fn orig_body;
static __thread uint64_t rendering_id;

static void *body_hook(void *a, void *msg, void *c, void *d, void *e, void *f,
                       void *s0, void *s1, void *s2, void *s3) {
    if (msg && !rendering_id) rendering_id = *(uint64_t *)((uint8_t *)msg + MESSAGE_ID);
    return orig_body(a, msg, c, d, e, f, s0, s1, s2, s3);
}

struct decoration { uint64_t id; char *text; };
static struct decoration *decorations;
static size_t ndecorations;
static char decorations_path[512], platforms_path[512];
static struct timespec decorations_mtime;
static int chat_test;

static void load_decorations(void) {
    struct stat st;
    if (stat(decorations_path, &st) != 0) { ndecorations = 0; return; }
    if (st.st_mtim.tv_sec == decorations_mtime.tv_sec && st.st_mtim.tv_nsec == decorations_mtime.tv_nsec) return;
    FILE *f = fopen(decorations_path, "r");
    if (!f) return;
    decorations_mtime = st.st_mtim;
    struct decoration *list = NULL;
    size_t n = 0, cap = 0;
    char line[2048];
    while (fgets(line, sizeof line, f)) {
        char *tab = strchr(line, '\t');
        if (!tab) continue;
        *tab = 0;
        tab[strcspn(tab + 1, "\n") + 1] = 0;
        if (n == cap && !(list = realloc(list, (cap = cap ? cap * 2 : 64) * sizeof *list))) break;
        list[n++] = (struct decoration){strtoull(line, NULL, 10), strdup(tab + 1)};
    }
    fclose(f);
    decorations = list;
    ndecorations = n;
}

static const char *decoration_for(uint64_t id) {
    if (chat_test) return "oncord: this line is drawn by oncord";
    for (size_t i = ndecorations; i-- > 0;)
        if (decorations[i].id == id) return decorations[i].text;
    return NULL;
}

typedef void (*push_fn)(void *children, void *element);
typedef void *(*textblock_new_fn)(void *out, uint32_t style, void *text);
static uint32_t text_style = 2;

static void *row_render_hook(void *out, uint32_t flag, void *args) {
    uint64_t outer = rendering_id;
    rendering_id = 0;
    void *r = orig_row_render(out, flag, args);
    uint64_t id = rendering_id;
    rendering_id = outer;
    static int logged;
    if (logged < 200) { logged++; LOG("chat: row %lu\n", (unsigned long)id); }
    if (!id) return r;
    load_decorations();
    const char *label = decoration_for(id);
    if (!label) return r;
    static int mode = -1;
    if (mode < 0) { mode = getenv("ONCORD_CHAT_MODE") ? atoi(getenv("ONCORD_CHAT_MODE")) : 3; LOG("chat: mode %d label '%s'\n", mode, label); }
    buf box, t, next, block;
    ((div_new_fn)at(DIV_NEW))(box, (void *)(base + B->div_location));
    if (mode & 1) {
        ((into_any_fn)at(DIV_FLEX))(next, box);
        ((into_any_fn)at(DIV_FLEX_COL))(box, next);
    }
    if (!(mode & 8)) {
        ((push_fn)at(CHILDREN_PUSH))(box + 0x40, out);
    }
    if (!(mode & 4)) {
        text(t, label);
        if (mode & 2) {
            ((textblock_new_fn)at(TEXTBLOCK_NEW))(block, text_style, t);
            ((div_child_fn)at(DIV_CHILD_TEXTBLOCK))(next, box, block);
        } else {
            ((div_child_fn)at(DIV_CHILD_TEXT))(next, box, t);
        }
        memcpy(box, next, sizeof next);
    }
    ((into_any_fn)at(DIV_INTO_ANY))(out, box);
    return r;
}


typedef void *(*name_render_fn)(void *out, void *self, void *window, void *cx);
typedef void *(*icon_render_fn)(void *out, void *icon, void *style, void *cx);
typedef uint8_t *(*theme_fn)(void *cx);
static name_render_fn orig_name_render;

#define NAME_ID 0x88   // DisplayName: its element id's number
enum { DESKTOP, MOBILE, WEB, EMBEDDED, NDEVICES };
static const char *const DEVICE_NAME[NDEVICES] = {"desktop", "mobile", "web", "embedded"};
static const char *const DEVICE_ICON[NDEVICES] = {"Screen", "MobilePhone", "GlobeEarth", "GameController"};
static int device_icon[NDEVICES] = {0x220, 0x19d, 0x141, 0x13e};
static int icons_checked;

static uint16_t icon_named(const char *want, uint16_t fallback) {
    const uint64_t *list = *(const uint64_t **)(base + B->icon_list);
    if (!list || !list[0]) return fallback;
    for (uint64_t i = 0; i < list[1] && i < 0xffff; i++) {
        const uint8_t *e = (const uint8_t *)list[0] + i * 0x50;
        if (*(const size_t *)(e + 8) == strlen(want) && !memcmp(*(const char **)e, want, strlen(want))) return (uint16_t)i;
    }
    return fallback;
}

static int find_icons(void) {
    if (icons_checked) return icons_checked > 0;
    const uint64_t *list = *(const uint64_t **)(base + B->icon_list);
    if (!list || !list[0]) return 1;   // not made yet: this build's numbers
    int found[NDEVICES] = {-1, -1, -1, -1};
    const char *dump = getenv("ONCORD_ICON_DUMP");   // RE: every icon's number and name, to this file
    FILE *df = dump ? fopen(dump, "w") : NULL;
    for (uint64_t i = 0; i < list[1] && i < 0xffff; i++) {
        const uint8_t *e = (const uint8_t *)list[0] + i * 0x50;
        const char *name = *(const char **)e;
        size_t n = *(const size_t *)(e + 8);
        if (df) fprintf(df, "%#lx %.*s\n", (unsigned long)i, (int)n, name);
        for (int k = 0; k < NDEVICES; k++)
            if (n == strlen(DEVICE_ICON[k]) && !memcmp(name, DEVICE_ICON[k], n)) found[k] = (int)i;
    }
    if (df) fclose(df);
    for (int k = 0; k < NDEVICES; k++)
        if (found[k] < 0) { LOG("platforms: no %s icon\n", DEVICE_ICON[k]); icons_checked = -1; return 0; }
    memcpy(device_icon, found, sizeof found);
    icons_checked = 1;
    LOG("platforms: icons %#x %#x %#x %#x\n", device_icon[0], device_icon[1], device_icon[2], device_icon[3]);
    return 1;
}
struct devices { uint64_t id; uint32_t rgba[NDEVICES]; };   // 0: not on that device
static struct devices *dev_table;
static size_t dev_mask;
static struct timespec platforms_mtime;

static uint32_t status_colour(const char *s) {   // Discord's status colours, RGBA
    if (!strcmp(s, "online")) return 0x23a55aff;
    if (!strcmp(s, "idle")) return 0xf0b232ff;
    if (!strcmp(s, "dnd")) return 0xf23f43ff;
    return 0x80848eff;
}

static void load_platforms(void) {
    struct stat st;
    if (stat(platforms_path, &st) != 0) return;
    if (st.st_mtim.tv_sec == platforms_mtime.tv_sec && st.st_mtim.tv_nsec == platforms_mtime.tv_nsec) return;
    FILE *f = fopen(platforms_path, "r");
    if (!f) return;
    platforms_mtime = st.st_mtim;
    size_t lines = 0;
    int c;
    while ((c = fgetc(f)) != EOF) lines += c == '\n';
    rewind(f);
    size_t slots = 64;
    while (slots < lines * 2) slots *= 2;
    struct devices *t = calloc(slots, sizeof *t);
    if (!t) { fclose(f); return; }
    char *line = NULL;
    size_t len = 0;
    while (getline(&line, &len, f) > 0) {
        char *rest;
        uint64_t id = strtoull(line, &rest, 10);
        if (!id || *rest != '\t') continue;
        struct devices d = {id, {0}};
        for (char *w = strtok(rest + 1, " \n"); w; w = strtok(NULL, " \n")) {
            char *colon = strchr(w, ':');
            if (!colon) continue;
            *colon = 0;
            for (int k = 0; k < NDEVICES; k++)
                if (!strcmp(w, DEVICE_NAME[k])) d.rgba[k] = status_colour(colon + 1);
        }
        size_t i = (id * 0x9e3779b97f4a7c15ull) & (slots - 1);
        while (t[i].id && t[i].id != id) i = (i + 1) & (slots - 1);
        t[i] = d;
    }
    free(line);
    fclose(f);
    free(dev_table);
    dev_table = t;
    dev_mask = slots - 1;
}

static const struct devices *devices_for(uint64_t id) {
    if (!dev_table || !id) return NULL;
    for (size_t i = (id * 0x9e3779b97f4a7c15ull) & dev_mask; dev_table[i].id; i = (i + 1) & dev_mask)
        if (dev_table[i].id == id) return &dev_table[i];
    return NULL;
}

static int platforms_on(void) {
    load_state();
    for (size_t i = 0; i < nplugins; i++)
        if (!strcmp(plugins[i].name, "PlatformIndicators")) return plugins[i].on;
    return 0;
}

// A mana Icon, laid out as Phoenix's own code builds one (0x78 bytes).
static void make_icon(uint8_t icon[0x78], uint16_t name, uint32_t rgba, uint32_t size) {
    memset(icon, 0, 0x78);
    *(int64_t *)icon = -1;                 // no fixed image
    *(uint32_t *)(icon + 0x20) = 1;        // Some(colour)
    *(uint32_t *)(icon + 0x24) = rgba;
    *(uint32_t *)(icon + 0x40) = size;     // 0 tiny .. 2 about the name's text height
    icon[0x48] = 0xff;
    *(float *)(icon + 0x68) = 1.0f;        // scale
    *(uint16_t *)(icon + 0x70) = name;
}

static void *name_render_hook(void *out, uint8_t *self, void *window, void *cx) {
    uint64_t id = *(uint64_t *)(self + NAME_ID);
    void *r = orig_name_render(out, self, window, cx);
    load_platforms();
    const struct devices *d = devices_for(id);
    if (!d || !platforms_on() || !find_icons()) return r;
    uint8_t *theme = ((theme_fn)at(THEME))(cx);
    uint64_t kind = *(uint64_t *)(theme + 0x10);
    uint8_t *style = *(uint8_t **)(theme + 0x18);
    if (kind) style += kind == 2 ? 0x10 : 0x70;
    buf box, next;
    ((div_new_fn)at(DIV_NEW))(box, (void *)(base + B->div_location));
    ((into_any_fn)at(DIV_FLEX))(next, box);           // a row
    memcpy(box, next, sizeof next);
    ((push_fn)at(CHILDREN_PUSH))(box + 0x40, out);    // the name, moved in
    for (int k = 0; k < NDEVICES; k++) {
        if (!d->rgba[k]) continue;
        static uint8_t icon[0x200] __attribute__((aligned(16)));
        buf any;
        memset(icon, 0, sizeof icon);
        memset(any, 0, sizeof any);
        make_icon(icon, (uint16_t)device_icon[k], d->rgba[k], 2);
        ((icon_render_fn)at(ICON_RENDER))(any, icon, style, cx);
        ((push_fn)at(CHILDREN_PUSH))(box + 0x40, any);
    }
    ((into_any_fn)at(DIV_INTO_ANY))(out, box);
    return r;
}

typedef void *(*name_view_fn)(void *out, uint8_t *self, void *a, void *b, void *window, void *c);
static name_view_fn orig_name_view;
static void *name_view_hook(void *out, uint8_t *self, void *a, void *b, void *window, void *c) {
    if (dev_table && platforms_on()) *(uint32_t *)(self + 0x450) = 0;
    return orig_name_view(out, self, a, b, window, c);
}


typedef void *(*row_fn)(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
                        uint32_t selected, uint32_t danger, void *closure);
typedef void (*grow_fn)(void *entries);
typedef void (*click_fn)(void *self, void *event, void *window, void *app);
static row_fn orig_row;

#define ENTRY_SIZE 0xa8
#define ENTRY_ID 0x08
#define ENTRY_CLICK 0x50
enum { ROW = 0, HEADING = 2, UNTITLED = 3, SEPARATOR = 7 };
struct entries { size_t cap; uint8_t *ptr; size_t len; };
struct dyn_vtable { void *drop; size_t size, align; void *call_once, *call_mut, *call; };

static struct { const char *id, *label, *icon; uint16_t number; } TABS[] = {
    {"oncord-general", "oncord",  "Settings",    0x22a},
    {"oncord-plugins", "Plugins", "PuzzlePiece", 0x201},   // or PLUG_ICON, see install_plug_icon
    {"oncord-updater", "Updater", "Download",    0xa6},
};
#define NTABS (sizeof TABS / sizeof *TABS)

static uint8_t page_click[0x100];
static click_fn page_click_call;
static struct dyn_vtable menu_vtable;   // Log Out's closure layout, our call, no drop
volatile uintptr_t oncord_page_byte;

static void on_menu_click(uint64_t *tab, void *event, void *window, void *app) {
    if (!page_click_call || !oncord_page_byte || *tab >= NTABS) return;
    page_click_call(page_click, event, window, app);
    volatile uint8_t *page = (volatile uint8_t *)oncord_page_byte;
    LOG("menu: tab %d, page %d\n", (int)*tab, *page);
    if (*page != PAGE_CONNECTED_APPS) return;
    oncord_tab = (int)*tab;
    *page = (uint8_t)our_page;
}

static int entry_id_is(const uint8_t *e, const char *id) {
    size_t n = strlen(id);
    return *(const uint32_t *)e == ROW && e[ENTRY_ID] == n && !memcmp(e + ENTRY_ID + 1, id, n);
}

static void add_entries(struct entries *v) {
    static int dumped;
    if (log_on && !dumped++)
        for (size_t i = 0; i < v->len; i++) {
            const uint8_t *e = v->ptr + i * ENTRY_SIZE;
            LOG("sidebar %zu: kind %u id %.*s\n", i, *(const uint32_t *)e, e[ENTRY_ID] < 24 ? e[ENTRY_ID] : 0, e + ENTRY_ID + 1);
        }
    // the Connected Apps row's click, to borrow
    page_click_call = NULL;
    for (size_t i = 0; i < v->len; i++) {
        uint8_t *e = v->ptr + i * ENTRY_SIZE;
        if (!entry_id_is(e, "us-Connected Apps")) continue;
        struct dyn_vtable *vt = *(struct dyn_vtable **)(e + ENTRY_CLICK + 8);
        void *data = *(void **)(e + ENTRY_CLICK);
        if (vt && data && vt->size <= sizeof page_click) {
            memcpy(page_click, data, vt->size);
            page_click_call = vt->call;
        }
    }
    if (!page_click_call) return;

    size_t at = v->len;
    for (size_t i = 0; i < v->len; i++)
        if (*(uint32_t *)(v->ptr + i * ENTRY_SIZE) == HEADING) { at = i; break; }

    uint8_t add[2 + NTABS][ENTRY_SIZE] __attribute__((aligned(16)));
    memset(add, 0, sizeof add);
    static const char title[] = "oncord Settings";
    *(uint32_t *)add[0] = HEADING;
    add[0][0x08] = sizeof title - 1;
    memcpy(add[0] + 0x09, title, sizeof title - 1);
    *(uint32_t *)add[1 + NTABS] = SEPARATOR;   // then the line above Billing
    static int named;
    if (!named && *(void **)(base + B->icon_list) && (named = 1))
        for (size_t t = 0; t < NTABS; t++) TABS[t].number = icon_named(TABS[t].icon, TABS[t].number);
    for (size_t t = 0; t < NTABS; t++) {
        buf label;
        uint64_t closure[4] = {t, 0, 0, 0};
        text(label, TABS[t].label);
        orig_row(add[1 + t], TABS[t].id, strlen(TABS[t].id), label, TABS[t].number,
                 last_page == our_page && oncord_tab == (int)t, 0, closure);
        struct dyn_vtable **vt = (struct dyn_vtable **)(add[1 + t] + ENTRY_CLICK + 8);
        if (!menu_vtable.call) {   // Log Out's layout, so Discord frees the box right
            menu_vtable = (struct dyn_vtable){NULL, (*vt)->size, (*vt)->align,
                                              (void *)on_menu_click, (void *)on_menu_click, (void *)on_menu_click};
        }
        *vt = &menu_vtable;
    }

    size_t n = sizeof add / ENTRY_SIZE;
    while (v->cap < v->len + n) ((grow_fn)at(VEC_GROW))(v);
    memmove(v->ptr + (at + n) * ENTRY_SIZE, v->ptr + at * ENTRY_SIZE, (v->len - at) * ENTRY_SIZE);
    memcpy(v->ptr + at * ENTRY_SIZE, add, sizeof add);
    v->len += n;
}

static void *row_hook(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
                      uint32_t selected, uint32_t danger, void *closure) {
    if (id_len == 9 && !memcmp(id, "us-logout", 9)) {
        if (B->logout_state) {
            uint8_t *state = *(uint8_t **)((uint8_t *)out + B->logout_state);
            oncord_page_byte = (uintptr_t)(state + B->state_page);
            int page = *(volatile uint8_t *)oncord_page_byte;
            if (page != last_page) { LOG("settings page %d\n", page); last_page = page; }
        }
        add_entries((struct entries *)((uint8_t *)out + B->logout_entries));
    }
    return orig_row(out, id, id_len, label, icon, selected, danger, closure);
}


typedef void *(*node0_fn)(void);
typedef void *(*node1_fn)(void *node);
typedef void *(*node2_fn)(void *parent, void *child);
typedef void *(*gap_fn)(void *node, float gap);
typedef float (*rem_fn)(uint8_t n);
typedef void *(*node_text_fn)(void *text, void *style);
typedef void *(*switch_row_fn)(const char *id, size_t id_len, void *label, void *desc,
                               uint32_t checked, uint32_t disabled, void *style);
typedef void *(*wrap_node_fn)(const char *key, size_t key_len, void *row);
typedef void *(*group_fn)(void *rows);
typedef void *(*msg_rc_fn)(uint64_t *msg);
typedef void (*phx_msg_fn)(void *page, void **msg, void *cx, void *window);
#define VIEW_MSG 0x4f4e0000u   // well past SystemMsg's own variants

static void *(*orig_phx_render)(void *page, void **cx);
static msg_rc_fn orig_msg_rc;
static phx_msg_fn orig_phx_msg, orig_phx_msg2;
static long building = -1;   // the switch being built (MSG_RC hook), or -1

static void *msg_rc_hook(uint64_t *msg) {
    if (building >= 0 && msg[0] == 4) msg[0] = VIEW_MSG + (uint64_t)building;
    return orig_msg_rc(msg);
}

static uint64_t *our_msg(void **msg) {
    size_t *vt = msg[1];
    if (!msg[0] || (uintptr_t)vt != base + B->msg_vtable) return NULL;
    size_t align = vt[2] > 16 ? vt[2] : 16;
    uint64_t *m = (uint64_t *)((uint8_t *)msg[0] + align);
    return (m[0] & 0xffff0000u) == VIEW_MSG ? m : NULL;
}

static void take_msg(uint64_t *m) {
    size_t index = m[0] - VIEW_MSG;
    on_toggle(&index, ((uint8_t *)m)[8], NULL, NULL);
}

static void phx_msg_hook(void *page, void **msg, void *cx, void *window) {
    uint64_t *m = our_msg(msg);
    if (m) { take_msg(m); return; }
    orig_phx_msg(page, msg, cx, window);
}

static void phx_msg2_hook(void *page, void **msg, void *cx, void *window) {
    uint64_t *m = our_msg(msg);
    if (m) LOG("message by value: not handled\n");
    orig_phx_msg2(page, msg, cx, window);
}

static void *view_text(node_text_fn f, const char *s, void *style) {
    buf t;
    text(t, s);
    return f(t, style);
}

static void *view_switch(struct plugin *p, size_t index, void *style) {
    buf label, desc;
    text(label, p->label);
    text(desc, p->desc);
    building = (long)index;
    void *row = ((switch_row_fn)at(SWITCH_ROW))(p->id, strlen(p->id), label, desc, p->on, 0, style);
    building = -1;
    return ((wrap_node_fn)at(SETTING_WRAP))(p->id, strlen(p->id), row);
}

static void *view_group(void **rows, size_t n) {
    struct { size_t cap; void **ptr; size_t len; } v = {n, ((alloc_fn)at(RUST_ALLOC))(n * sizeof *rows, 8), n};
    if (!v.ptr) return NULL;
    memcpy(v.ptr, rows, n * sizeof *rows);
    return ((group_fn)at(GROUP))(&v);
}

static void *view_page(void *cx) {
    load_state();
    uint8_t *theme = ((theme_fn)at(THEME))(cx);
    uint64_t kind = *(uint64_t *)(theme + 0x10);
    uint8_t *style = *(uint8_t **)(theme + 0x18);
    style += kind == 2 ? 0x10 : kind ? 0x70 : 0;
    node1_fn flex = (node1_fn)at(NODE_FLEX), col = (node1_fn)at(NODE_COL);
    node2_fn add = (node2_fn)at(NODE_ADD);
    gap_fn gap = (gap_fn)at(NODE_GAP);
    rem_fn rem = (rem_fn)at(REM);
    static char line[512];   // text is kept by pointer and painted later: not on our stack

    void *head = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(2));
    static const char *TITLES[] = {"oncord", "Plugins", "Updater"};
    head = add(head, view_text((node_text_fn)at(TITLE_TEXT), TITLES[oncord_tab], style));
    size_t on = 0;
    for (size_t i = 0; i < nplugins; i++) on += plugins[i].on;
    if (oncord_tab == TAB_PLUGINS) {
        snprintf(line, sizeof line, "%zu plugins, %zu on. Each switch turns a plugin on or off right away.", nplugins, on);
        head = add(head, view_text((node_text_fn)at(DESC_TEXT), line, style));
        if (!nplugins)
            head = add(head, view_text((node_text_fn)at(DESC_TEXT), "No plugins found. Is the oncord proxy running?", style));
    } else if (oncord_tab == TAB_UPDATER) {
        for (size_t i = 0; i < nabout; i++) head = add(head, view_text((node_text_fn)at(DESC_TEXT), about[i], style));
        if (!nabout)
            head = add(head, view_text((node_text_fn)at(DESC_TEXT), "No version information. Is the oncord proxy running?", style));
    } else {
        snprintf(line, sizeof line, "%s. A client mod for Discord Phoenix, the native Discord app. %zu plugins, %zu on.",
                 nabout ? about[0] : "oncord", nplugins, on);
        head = add(head, view_text((node_text_fn)at(DESC_TEXT), line, style));
        head = add(head, view_text((node_text_fn)at(DESC_TEXT),
            "Plugins run in oncord's proxy, between Phoenix and Discord; this menu is drawn inside Phoenix with "
            "Discord's own parts. Settings: ~/.config/oncord/settings.json. Logs: ~/.local/share/oncord/. "
            "Source: github.com/orqz/oncord", style));
    }

    void *page = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(8));
    page = add(page, head);
    size_t cap = oncord_tab == TAB_PLUGINS ? nplugins : noptions, n = 0;
    void **rows = cap ? malloc(cap * sizeof *rows) : NULL;
    if (oncord_tab == TAB_PLUGINS)
        for (size_t i = 0; i < nplugins; i++) rows[n++] = view_switch(&plugins[i], i, style);
    else
        for (size_t i = 0; i < noptions; i++)
            if (option_tab(&options[i]) == oncord_tab) rows[n++] = view_switch(&options[i], OPTION + i, style);
    if (n) {
        void *group = view_group(rows, n);
        if (group) page = add(page, group);
    }
    free(rows);
    return page;
}

static void *phx_render_hook(void *page, void **cx) {
    if (oncord_page_byte && oncord_tab >= 0 && *(volatile uint8_t *)oncord_page_byte == our_page)
        return view_page(*cx);
    return orig_phx_render(page, cx);
}


static void *section_hook(void *out, uint32_t span, void **args) {
    int page = *((uint8_t *)args[0] + B->state_page);
    if (!oncord_page_byte) {
        oncord_page_byte = (uintptr_t)args[0] + B->state_page;
        LOG("page byte at %#lx (Phoenix at %#lx)\n", (unsigned long)oncord_page_byte, (unsigned long)base);
        if (getenv("ONCORD_NATIVE_TRAP")) raise(SIGTRAP);
    }
    if (page != last_page) { LOG("settings page %d\n", page); last_page = page; }
    if (page == our_page) {
        build_page(out);
        return out;
    }
    return orig_section(out, span, args);
}

static uint32_t page_selected(uint32_t page) {
    uint8_t p = page & 0xff;
    if (p == our_page) return 0xff;
    return (p & 0x1c) == 4 ? 1 : p;
}

// jmp qword ptr [rip+0]; .quad target   (14 bytes, reaches anywhere)
static void write_jump(uint8_t *at_, void *target) {
    at_[0] = 0xff; at_[1] = 0x25;
    memset(at_ + 2, 0, 4);
    memcpy(at_ + 6, &target, 8);
}

static int make_writable(void *at_, size_t n, int on) {
    long ps = sysconf(_SC_PAGESIZE);
    uintptr_t s = (uintptr_t)at_ & ~(ps - 1), e = ((uintptr_t)at_ + n + ps - 1) & ~(ps - 1);
    return mprotect((void *)s, e - s, PROT_READ | PROT_EXEC | (on ? PROT_WRITE : 0));
}

static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour) {
    if (n < 14 || memcmp(fn, expect, n)) return NULL;
    static uint8_t *tramps;
    static size_t used;
    if (!tramps) {
        tramps = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (tramps == MAP_FAILED) { tramps = NULL; return NULL; }
    } else if (mprotect(tramps, 4096, PROT_READ | PROT_WRITE)) return NULL;
    uint8_t *t = tramps + used;
    memcpy(t, fn, n);
    write_jump(t + n, fn + n);
    used += (n + 14 + 15) & ~15ul;
    if (mprotect(tramps, 4096, PROT_READ | PROT_EXEC)) return NULL;
    if (make_writable(fn, n, 1)) return NULL;
    write_jump(fn, detour);
    memset(fn + 14, 0xcc, n - 14);   // int3: never reached
    make_writable(fn, n, 0);
    __builtin___clear_cache((char *)fn, (char *)fn + n);
    return t;
}

// Replace a whole function (at least 14 bytes long) with a jump to ours.
static int replace(uint8_t *fn, size_t len, void *with) {
    if (len < 14 || make_writable(fn, len, 1)) return -1;
    write_jump(fn, with);
    memset(fn + 14, 0xcc, len - 14);
    make_writable(fn, len, 0);
    __builtin___clear_cache((char *)fn, (char *)fn + len);
    return 0;
}

static const uint8_t SECTION_START[17] = {
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x48, 0x02, 0x00, 0x00,
};

static uint64_t fnv1a(const uint8_t *p, size_t n);
static int fits(const struct build *b, int i);
static const uint8_t ROW_RENDER_START[15] = {
    0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x81, 0xec, 0xb0, 0x01, 0x00, 0x00, 0x49, 0x89, 0xd6,
};
static const uint8_t BODY_START[17] = {
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xc8, 0x0f, 0x00, 0x00,
};

static void install_chat(void) {
    const char *on = getenv("ONCORD_CHAT");
    if (!on || strcmp(on, "1")) return;
    static const int need[] = {ROW_RENDER, MESSAGE_BODY, TEXTBLOCK_NEW, DIV_CHILD_TEXTBLOCK, DIV_NEW, DIV_CHILD_TEXT,
                               DIV_INTO_ANY, TRANSLATE, CHILDREN_PUSH, DIV_FLEX, DIV_FLEX_COL};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) {
            fprintf(stderr, "[oncord] chat: this Phoenix build differs (function %d), chat decorations off\n", need[i]);
            return;
        }
    orig_body = hook(at(MESSAGE_BODY), BODY_START, sizeof BODY_START, (void *)body_hook);
    if (orig_body)
        orig_row_render = hook(at(ROW_RENDER), ROW_RENDER_START, sizeof ROW_RENDER_START, (void *)row_render_hook);
    LOG("chat: %s\n", orig_row_render ? "hooked message rows" : "couldn't hook message rows");
}

static const uint8_t ROW_START[15] = {   // push rbp, r15, r14, r12, rbx; sub rsp, 0x70; mov ebp, r9d
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x70, 0x44, 0x89, 0xcd,
};

static void install_menu(void) {
    for (int i = NCHAT; i < NMENU; i++)
        if (!fits(B, i)) {
            fprintf(stderr, "[oncord] menu: this Phoenix build differs (function %d), no oncord category\n", i);
            return;
        }
    orig_row = hook(at(SIDEBAR_ROW), ROW_START, sizeof ROW_START, (void *)row_hook);
    LOG("menu: %s\n", orig_row ? "hooked the sidebar" : "couldn't hook the sidebar");
}

static const uint8_t NAME_START[17] = {   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00,
};

static const uint8_t NAME_VIEW_START[14] = {   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x78
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78,
};

static void install_platforms(void) {
    static const int need[] = {NAME_RENDER, NAME_VIEW, ICON_RENDER, THEME, DIV_NEW, DIV_FLEX, CHILDREN_PUSH, DIV_INTO_ANY};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) {
            fprintf(stderr, "[oncord] platforms: this Phoenix build differs (function %d), no device icons\n", need[i]);
            return;
        }
    orig_name_render = hook(at(NAME_RENDER), NAME_START, sizeof NAME_START, (void *)name_render_hook);
    LOG("platforms: %s\n", orig_name_render ? "hooked display names" : "couldn't hook display names");
    if (orig_name_render) orig_name_view = hook(at(NAME_VIEW), NAME_VIEW_START, sizeof NAME_VIEW_START, (void *)name_view_hook);
}

static const uint8_t PHX_RENDER_START[17] = {   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x7e8
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0xe8, 0x07, 0x00, 0x00,
};
static const uint8_t PHX_MSG_START[14] = {      // push r15, r14, r12, rbx; sub rsp, 0x18; mov rbx, rcx
    0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xcb,
};
static const uint8_t PHX_MSG2_START[15] = {     // push r15, r14, rbx; sub rsp, 0x20; mov r14, rcx; mov r15, rdx
    0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x20, 0x49, 0x89, 0xce, 0x49, 0x89, 0xd7,
};
static const uint8_t MSG_RC_START[16] = {       // push r14, rbx; sub rsp, 0x48; mov eax, 1; mov [rsp], rax
    0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x48, 0xb8, 0x01, 0x00, 0x00, 0x00, 0x48, 0x89, 0x04, 0x24,
};

#define PLUG_ICON "ExperimentalPineappleHouse"
static const char PLUG_SVG[] =
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\">"
    "<path fill=\"#000\" d=\"M8 2a1 1 0 0 1 1 1v4h6V3a1 1 0 1 1 2 0v4h1.5A1.5 1.5 0 0 1 20 8.5V11a7 7 0 0 1-6 6.93"
    "V20a2 2 0 0 1-2 2h-1a1 1 0 1 1 0-2h1v-2.07A7 7 0 0 1 4 11V8.5A1.5 1.5 0 0 1 5.5 7H7V3a1 1 0 0 1 1-1z\"/></svg>";
struct str { const char *p; size_t n; };
typedef struct str (*str_of_fn)(const void *shared);
typedef void *(*svg_render_fn)(void *out, void **args);
static svg_render_fn orig_svg_render;

static void *svg_render_hook(void *out, void **args) {
    static const char want[] = "icons/" PLUG_ICON ".svg";
    struct str path = ((str_of_fn)at(STR_OF))(args[1]);
    if (path.n != sizeof want - 1 || memcmp(path.p, want, path.n)) return orig_svg_render(out, args);
    static const struct str bytes = {PLUG_SVG, sizeof PLUG_SVG - 1};
    void *saved = args[2];
    args[2] = (void *)&bytes;   // Some(&[u8]): render these, load nothing
    void *r = orig_svg_render(out, args);
    args[2] = saved;
    return r;
}

static const uint8_t SVG_RENDER_START[16] = {   // push r15, r14, r13, r12, rbx; sub rsp, 0x50; mov rbx, rdi
    0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x50, 0x48, 0x89, 0xfb,
};

static int install_view_page(void) {
    static const int need[] = {TRANSLATE, RUST_ALLOC, PAGE_SELECTED, THEME};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return -1;
    for (int i = PHX_RENDER; i < NALL; i++)
        if (!fits(B, i)) return -1;
    orig_msg_rc = hook(at(MSG_RC), MSG_RC_START, sizeof MSG_RC_START, (void *)msg_rc_hook);
    orig_phx_msg = hook(at(PHX_MSG), PHX_MSG_START, sizeof PHX_MSG_START, (void *)phx_msg_hook);
    orig_phx_msg2 = hook(at(PHX_MSG2), PHX_MSG2_START, sizeof PHX_MSG2_START, (void *)phx_msg2_hook);
    if (!orig_msg_rc || !orig_phx_msg || !orig_phx_msg2) return -1;
    orig_phx_render = hook(at(PHX_RENDER), PHX_RENDER_START, sizeof PHX_RENDER_START, (void *)phx_render_hook);
    if (!orig_phx_render) return -1;
    orig_svg_render = hook(at(SVG_RENDER), SVG_RENDER_START, sizeof SVG_RENDER_START, (void *)svg_render_hook);
    if (orig_svg_render) TABS[TAB_PLUGINS].icon = PLUG_ICON;
    return replace(at(PAGE_SELECTED), FN[PAGE_SELECTED].len, (void *)page_selected);
}

static int install_hooks(void) {
    orig_section = hook(at(SECTION), SECTION_START, sizeof SECTION_START, (void *)section_hook);
    if (!orig_section) return -1;
    return replace(at(PAGE_SELECTED), FN[PAGE_SELECTED].len, (void *)page_selected);
}


static uint64_t fnv1a(const uint8_t *p, size_t n) {
    uint64_t h = 0xcbf29ce484222325ull;
    while (n--) h = (h ^ *p++) * 0x100000001b3ull;
    return h;
}

static uintptr_t code_start, code_end;   // Phoenix's code, as its own addresses

static int find_base(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size; (void)data;
    base = info->dlpi_addr;   // the first object is the program itself
    for (int i = 0; i < info->dlpi_phnum; i++) {
        const ElfW(Phdr) *p = &info->dlpi_phdr[i];
        if (p->p_type == PT_LOAD && (p->p_flags & PF_X)) {
            code_start = p->p_vaddr;
            code_end = p->p_vaddr + p->p_memsz;
        }
    }
    return 1;
}

static int fits(const struct build *b, int i) {
    const struct fn *f = &b->fn[i];
    if (!f->addr || f->addr < code_start || f->addr + f->len > code_end) return 0;
    return fnv1a((const uint8_t *)(base + f->addr), f->len) == f->fnv;
}

static int misfit(const struct build *b) {
    for (int i = 0; i < NALL; i++)
        if (b->fn[i].addr && !fits(b, i)) return i;
    return -1;
}

static int has(const struct build *b, int from, int to) {
    for (int i = from; i < to; i++)
        if (!b->fn[i].addr) return 0;
    return 1;
}

__attribute__((constructor)) static void oncord_native_init(void) {
    char exe[256] = {0};
    // Phoenix itself, not its helpers (which live in lib/discord-phoenix/)
    if (readlink("/proc/self/exe", exe, sizeof exe - 1) < 0) return;
    const char *name = strrchr(exe, '/');
    if (strcmp(name ? name + 1 : exe, "discord-phoenix")) return;
    char parent[256] = {0}, ppath[64];
    snprintf(ppath, sizeof ppath, "/proc/%d/exe", (int)getppid());
    if (readlink(ppath, parent, sizeof parent - 1) > 0 && !strcmp(parent, exe)) return;
    const char *off = getenv("ONCORD_NATIVE");
    if (off && !strcmp(off, "0")) return;
    log_on = getenv("ONCORD_DEBUG") != NULL;
    const char *page = getenv("ONCORD_NATIVE_PAGE");
    if (page) our_page = atoi(page);
    chat_test = getenv("ONCORD_CHAT_TEST") != NULL;
    if (getenv("ONCORD_CHAT_STYLE")) text_style = atoi(getenv("ONCORD_CHAT_STYLE"));

    dl_iterate_phdr(find_base, NULL);
    for (size_t k = 0; k < NBUILDS && !B; k++)
        if (misfit(&BUILDS[k]) < 0) B = &BUILDS[k];
    if (!B) {
        fprintf(stderr, "[oncord] native: no Phoenix build oncord knows (");
        for (size_t k = 0; k < NBUILDS; k++)   // where each known build differs
            fprintf(stderr, "%s%s: function %d", k ? ", " : "", BUILDS[k].version, misfit(&BUILDS[k]));
        fprintf(stderr, "), native features off\n");
        return;
    }
    const char *cfg = getenv("XDG_CONFIG_HOME"), *home = getenv("HOME");
    if (cfg && *cfg) {
        snprintf(state_path, sizeof state_path, "%s/oncord/native-state.txt", cfg);
        snprintf(requests_path, sizeof requests_path, "%s/oncord/native-requests.txt", cfg);
        snprintf(active_path, sizeof active_path, "%s/oncord/native-active", cfg);
        snprintf(decorations_path, sizeof decorations_path, "%s/oncord/native-decorations.txt", cfg);
        snprintf(platforms_path, sizeof platforms_path, "%s/oncord/native-platforms.txt", cfg);
    } else {
        snprintf(state_path, sizeof state_path, "%s/.config/oncord/native-state.txt", home ? home : "");
        snprintf(requests_path, sizeof requests_path, "%s/.config/oncord/native-requests.txt", home ? home : "");
        snprintf(active_path, sizeof active_path, "%s/.config/oncord/native-active", home ? home : "");
        snprintf(decorations_path, sizeof decorations_path, "%s/.config/oncord/native-decorations.txt", home ? home : "");
        snprintf(platforms_path, sizeof platforms_path, "%s/.config/oncord/native-platforms.txt", home ? home : "");
    }
    LOG("Phoenix %s\n", B->version);
    install_platforms();
    install_chat();
    int views = has(B, PHX_RENDER, NALL);
    if (!views && !has(B, 0, NFN)) {
        fprintf(stderr, "[oncord] native page: not ported to Phoenix %s yet, page off\n", B->version);
        return;
    }
    if ((views ? install_view_page() : install_hooks()) != 0) {
        fprintf(stderr, "[oncord] native page: couldn't hook settings, page off\n");
        return;
    }
    FILE *f = fopen(active_path, "w");
    if (f) { fprintf(f, "%d\n", (int)getpid()); fclose(f); }
    LOG("hooked settings (oncord page = %d)\n", our_page);
    install_menu();
}
