#ifdef _WIN32
#include "../windows/native_libc.h"
#define __thread
#else
#ifndef __APPLE__
#define _GNU_SOURCE
#include <link.h>
#endif
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

#ifdef __APPLE__
#define st_mtim st_mtimespec
#endif

#if defined(__APPLE__) && defined(__arm64e__)
#include <ptrauth.h>
#define CODE(p) ptrauth_sign_unauthenticated((void *)(p), ptrauth_key_function_pointer, 0)
#define RAW(p) ptrauth_strip((void *)(p), ptrauth_key_function_pointer)
#else
#define CODE(p) ((void *)(p))
#define RAW(p) ((void *)(p))
#endif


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
    NVIEW,
    LOGIN_FORM = NVIEW, // the sign-in form: (&view, ?, style) -> node
    LOGIN_MSG,       // the sign-in view's message handler: (&view, &Rc<dyn Any>, cx, window)
    NODE_FULL,       // (node) -> node: full width and height of its parent
    QR_COLUMN,       // the sign-in screen's QR code side: (...) -> node
    NSHOW,
    TEXT_STYLE = NSHOW, // (node, style: u16) -> node: one of the theme's text styles (DESC_TEXT's is 15)
    TEXT_COLOR,      // (node, rgba: u32) -> node: text colour
    TEXT_SET,        // (node, &SharedString) -> node: the node's text
    DIVIDER,         // (style) -> node: the line Discord draws between a page's sections
    // cards and buttons (with the four above: all or none)
    BG,              // (node, rgba) -> node: background
    BORDER_1,        // (node) -> node: a 1px border
    BORDER_COLOR,    // (node, rgba) -> node
    ROUNDED,         // (node, px) -> node: corner radius
    PAD,             // (node, px) -> node: padding
    SIZE,            // (node, px) -> node: width and height
    FLEX_WRAP,       // (node) -> node
    ITEMS_CENTER,    // (node) -> node
    ITEMS_START,     // (node) -> node
    FLEX_1,          // (node) -> node: grow and shrink, from 0
    FLEX_NONE,       // (node) -> node: its own size
    BUTTON_NEW,      // (out, id, id_len, &label) -> Button (0x260 bytes)
    BUTTON_CLICK,    // (out, &button, &SystemMsg) -> Button: Rc's the message for its click
    BUTTON_RENDER,   // (&button, style) -> node
    NODE_ID,         // (node, id, id_len) -> node
    MIN_W,           // (node, px) -> node: min width (0: may shrink below its text)
    OVERFLOW_HIDDEN, // (node) -> node
    JUSTIFY_CENTER,  // (node) -> node
    SVG_NEW_STR,     // (out, path, path_len, size px) -> Svg (0x38 bytes)
    FLEX_ROW,        // (node) -> node: children left to right
    SVG_CHILD,       // (node, &Svg) -> node: draws the svg (by path) as a mask in its colour
    APP_NOTIFY,      // (app, id lo, id hi): gpui App::notify, redraws a view (not part of the looks)
    // the Plugins search box: the sign-in form's email field, a text input node
    INPUT_NEW,       // (out[0x478], id, id_len, &String value) -> the input's settings
    INPUT_RENDER,    // (out[0x470], &settings) -> the input, built
    INPUT_NODE,      // (&{built, style}) -> node
    REACTION_SLOT,   // a reaction pill's slot: (out: Div, &{Rc<dyn Fn> pill closure, ..}, window, &cx)
    PILL_CONTENTS,   // a pill's emoji + count row: (row: node, &parts) -> node
    NODE_IMAGE,      // an image leaf: (out, &url: small string, side: f32, round: bool)
    NODE_PUSH,       // a node's child: (node, &leaf) -> node, takes the leaf
    NODE_MARGIN_LEFT,// (node, px: f32) -> node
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
    uintptr_t input_msg_vtable; // the text input's "text changed" message, its dyn Any vtable
};

#ifdef __APPLE__
#include "../macos/native_builds.h"
#else
#ifdef _WIN32
#include "../windows/native_builds.h"
#else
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
    }, 0x193ed380, 0x19dddb38, 0x614, 0x240, 0x18 - 0xa70, 0, 0, 0},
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
        [LOGIN_FORM]     = {0x119e424a, 0x40,  0xc35dd3caa749bd7e},  // (these: their start only)
        [LOGIN_MSG]      = {0x119a5358, 0x40,  0x5b1a4a42290aaa0c},
        [NODE_FULL]      = {0x11a601ae, 0x5a,  0x517e093927cc2637},
        [QR_COLUMN]      = {0x119e683d, 0x40,  0xe5cfc3ebe6abb8e8},  // its start only
        [TEXT_STYLE]     = {0x10c0c2ff, 0x40,  0xa77a689bb8f44452},  // (these: their start only)
        [TEXT_COLOR]     = {0x10c0c26f, 0x40,  0x0f237b56acb447a3},
        [TEXT_SET]       = {0x1094708a, 0x40,  0x3f97a8198c2b950d},
        [DIVIDER]        = {0x109f86ef, 0x40,  0xe3f4056b29450bf9},
        [BG]             = {0x10c0c562, 0x40,  0xb4b1c662afa3ed31},
        [BORDER_1]       = {0x10c0c087, 0x40,  0x1d7404cb046bd568},
        [BORDER_COLOR]   = {0x10c0c2b7, 0x40,  0xc1232c7e0b1bfb1a},
        [ROUNDED]        = {0x10a5c934, 0x40,  0x6e3285e40275a9f9},
        [PAD]            = {0x10a5c0e5, 0x40,  0x31e7e9b3325d77d0},
        [SIZE]           = {0x10a5c6ab, 0x40,  0xdfa0552c0c5c42a0},
        [FLEX_WRAP]      = {0x10c0c1d6, 0x40,  0x1589843d168144d6},
        [ITEMS_CENTER]   = {0x10c0b971, 0x40,  0xa6e8013ea93cc271},
        [ITEMS_START]    = {0x10c0b8e9, 0x40,  0x4614a31b2f9fb7be},
        [FLEX_1]         = {0x10c0bcda, 0x40,  0xe8cb6c3d8c077cae},
        [FLEX_NONE]      = {0x10c0c161, 0x40,  0x7656deba2e6412f9},
        [BUTTON_NEW]     = {0x1093678d, 0x40,  0xbde13e005a02bcc4},
        [BUTTON_CLICK]   = {0x10ad860f, 0x40,  0x91115e9e2aaa6776},
        [BUTTON_RENDER]  = {0x14f2ff60, 0x40,  0x4beda793358eba92},
        [NODE_ID]        = {0x1094541f, 0x40,  0xc1a3084e85686bce},
        [MIN_W]          = {0x10a5cc58, 0x40,  0x829bdc0430f45e93},
        [OVERFLOW_HIDDEN]= {0x10c0bbfc, 0x40,  0x4412834feccdf08b},
        [JUSTIFY_CENTER] = {0x10c0bb74, 0x40,  0x14dae84067de4f1d},
        [SVG_NEW_STR]    = {0x14b37900, 0x40,  0xe7bcb03af681c331},
        [FLEX_ROW]       = {0x10c0c8fa, 0x40,  0x8113ed7e569a23b0},
        [SVG_CHILD]      = {0x149b1af0, 0x40,  0x0ee2f1128b4b96ee},
        [APP_NOTIFY]     = {0x166a2580, 0x40,  0xcdcc3d5dd8ee6ac9},
        [INPUT_NEW]      = {0x119173f3, 0x40,  0xbb9215152cba9b07},
        [INPUT_RENDER]   = {0x119f4b23, 0x40,  0x2c88ef533c13c765},
        [INPUT_NODE]     = {0x119738b9, 0x40,  0x44c2437735977612},
    }, 0x1ab2c0e8, 0x1b567a68, 0x3e8, 0x248, 0x38 - 0xcc0, 0x1aea0e38, 0x18 - 0xcc0, 0x1af01cb0},
};
#endif
#endif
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
#define at(f) CODE(base + FN[f].addr)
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
#ifdef __APPLE__
    typedef struct { uint8_t b[24]; } shared_string;
    *(shared_string *)out = ((shared_string (*)(const char *, size_t, uint64_t, const void *))at(TRANSLATE))(
        "ONCORD", 6, 0x6f6e636f72640001ull, &fallback);
#else
    ((translate_fn)at(TRANSLATE))(out, "ONCORD", 6, 0x6f6e636f72640001ull, &fallback);
#endif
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
        snprintf(line, sizeof line, "A client mod for Discord Phoenix, the native Discord app. %zu plugins, %zu on.",
                 nplugins, on);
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
static char decorations_path[512], platforms_path[512], reactors_path[512];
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

static const uint64_t *icon_list(void) {
#ifdef __APPLE__   // the list itself is at icon_list
    return (const uint64_t *)(base + B->icon_list);
#else              // a pointer to it is
    return *(const uint64_t **)(base + B->icon_list);
#endif
}

// An icon's number by its name, or `fallback` if the list isn't made yet.
static uint16_t icon_named(const char *want, uint16_t fallback) {
    const uint64_t *list = icon_list();
    if (!list || !list[0]) return fallback;
    for (uint64_t i = 0; i < list[1] && i < 0xffff; i++) {
        const uint8_t *e = (const uint8_t *)list[0] + i * 0x50;
        if (*(const size_t *)(e + 8) == strlen(want) && !memcmp(*(const char **)e, want, strlen(want))) return (uint16_t)i;
    }
    return fallback;
}

static int find_icons(void) {
    if (icons_checked) return icons_checked > 0;
    const uint64_t *list = icon_list();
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

#ifndef CALL_OUT
#define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
#endif

static void *name_render_hook(void *out, uint8_t *self, void *window, void *cx) {
    uint64_t id = *(uint64_t *)(self + NAME_ID);
    void *r = CALL_OUT(orig_name_render, out, self, window, cx);
    load_platforms();
    const struct devices *d = devices_for(id);
    if (!d || !platforms_on() || !find_icons()) return r;
    uint8_t *theme = ((theme_fn)at(THEME))(cx);
    uint64_t kind = *(uint64_t *)(theme + 0x10);
    uint8_t *style = *(uint8_t **)(theme + 0x18);
    if (kind) style += kind == 2 ? 0x10 : 0x70;
    buf box, next;
    CALL_OUT((div_new_fn)at(DIV_NEW), box, (void *)(base + B->div_location));
    CALL_OUT((into_any_fn)at(DIV_FLEX), next, box);   // a row
    memcpy(box, next, sizeof next);
    ((push_fn)at(CHILDREN_PUSH))(box + 0x40, out);    // the name, moved in
    for (int k = 0; k < NDEVICES; k++) {
        if (!d->rgba[k]) continue;
        static uint8_t icon[0x200] __attribute__((aligned(16)));
        buf any;
        memset(icon, 0, sizeof icon);
        memset(any, 0, sizeof any);
        make_icon(icon, (uint16_t)device_icon[k], d->rgba[k], 2);
        CALL_OUT((icon_render_fn)at(ICON_RENDER), any, icon, style, cx);
        ((push_fn)at(CHILDREN_PUSH))(box + 0x40, any);
    }
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), out, box);
    return r;
}

typedef void *(*name_view_fn)(void *out, uint8_t *self, void *a, void *b, void *window, void *c);
static name_view_fn orig_name_view;
__attribute__((used, visibility("hidden"))) void oncord_name_view_seen(uint8_t *self) {
    if (dev_table && platforms_on()) *(uint32_t *)(self + 0x450) = 0;
}
#ifndef __APPLE__   // macOS: an arm64 stub calls oncord_name_view_seen (macos/native_mac.c)
static void *name_view_hook(void *out, uint8_t *self, void *a, void *b, void *window, void *c) {
    oncord_name_view_seen(self);
    return orig_name_view(out, self, a, b, window, c);
}
#define NAME_DETOUR name_render_hook
#define NAME_VIEW_DETOUR name_view_hook
#endif

// ---------------------------------------------------------------- WhoReacted

#define MAX_REACTORS 5
struct rstr { const char *p; size_t n; };
struct reactors {
    uint64_t mid;
    struct rstr key, id, url[MAX_REACTORS], name[MAX_REACTORS];
    int n;
};
static struct reactors *rx_table;
static size_t rx_mask;
static struct timespec rx_mtime;

static uint64_t fnv1a(const uint8_t *p, size_t n);
static int fits(const struct build *b, int i);
static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour);

static struct rstr intern(const char *s, size_t n) {
    static struct rstr *set;
    static size_t cap, used;
    if ((used + 1) * 2 > cap) {
        size_t ncap = cap ? cap * 2 : 1024;
        struct rstr *t = calloc(ncap, sizeof *t);
        if (!t) return (struct rstr){"", 0};
        for (size_t i = 0; i < cap; i++) {
            if (!set[i].p) continue;
            size_t j = fnv1a((const uint8_t *)set[i].p, set[i].n) & (ncap - 1);
            while (t[j].p) j = (j + 1) & (ncap - 1);
            t[j] = set[i];
        }
        free(set);
        set = t;
        cap = ncap;
    }
    size_t i = fnv1a((const uint8_t *)s, n) & (cap - 1);
    for (; set[i].p; i = (i + 1) & (cap - 1))
        if (set[i].n == n && !memcmp(set[i].p, s, n)) return set[i];
    char *c = malloc(n + 1);
    if (!c) return (struct rstr){"", 0};
    memcpy(c, s, n);
    c[n] = 0;
    set[i] = (struct rstr){c, n};
    used++;
    return set[i];
}

static uint64_t rx_hash(uint64_t mid, const char *key, size_t n) {
    return (mid * 0x9e3779b97f4a7c15ull) ^ fnv1a((const uint8_t *)key, n);
}

static void load_reactors(void) {
    struct stat st;
    if (stat(reactors_path, &st) != 0) return;
    if (st.st_mtim.tv_sec == rx_mtime.tv_sec && st.st_mtim.tv_nsec == rx_mtime.tv_nsec) return;
    FILE *f = fopen(reactors_path, "r");
    if (!f) return;
    rx_mtime = st.st_mtim;
    size_t lines = 0;
    int c;
    while ((c = fgetc(f)) != EOF) lines += c == '\n';
    rewind(f);
    size_t slots = 64;
    while (slots < lines * 2) slots *= 2;
    struct reactors *t = calloc(slots, sizeof *t);
    if (!t) { fclose(f); return; }
    char *line = NULL;
    size_t len = 0;
    ssize_t got;
    while ((got = getline(&line, &len, f)) > 0) {
        while (got && (line[got - 1] == '\n' || line[got - 1] == '\r')) line[--got] = 0;
        char *field[2 + 2 * MAX_REACTORS];
        int nf = 0;
        for (char *p = line; nf < (int)(sizeof field / sizeof *field); ) {
            field[nf++] = p;
            char *tab = strchr(p, '\t');
            if (!tab) break;
            *tab = 0;
            p = tab + 1;
        }
        if (nf < 4) continue;
        char *end;
        uint64_t mid = strtoull(field[0], &end, 10);
        if (!mid || *end) continue;
        struct reactors r = {mid};
        r.key = intern(field[1], strlen(field[1]));
        for (int k = 2; k + 1 < nf && r.n < MAX_REACTORS; k += 2) {
            r.url[r.n] = intern(field[k], strlen(field[k]));
            r.name[r.n] = intern(field[k + 1], strlen(field[k + 1]));
            r.n++;
        }
        char id[96];
        int idn = snprintf(id, sizeof id, "whoreacted-%s-%s", field[0], field[1]);
        r.id = intern(id, idn < (int)sizeof id ? (size_t)idn : sizeof id - 1);
        size_t i = rx_hash(mid, r.key.p, r.key.n) & (slots - 1);
        while (t[i].mid) i = (i + 1) & (slots - 1);
        t[i] = r;
    }
    free(line);
    fclose(f);
    free(rx_table);
    rx_table = t;
    rx_mask = slots - 1;
}

static const struct reactors *reactors_for(uint64_t mid, const char *key, size_t n) {
    if (!rx_table || !mid) return NULL;
    for (size_t i = rx_hash(mid, key, n) & rx_mask; rx_table[i].mid; i = (i + 1) & rx_mask)
        if (rx_table[i].mid == mid && rx_table[i].key.n == n && !memcmp(rx_table[i].key.p, key, n))
            return &rx_table[i];
    return NULL;
}

static int whoreacted_on(void) {
    load_state();
    for (size_t i = 0; i < nplugins; i++)
        if (!strcmp(plugins[i].name, "WhoReacted")) return plugins[i].on;
    return 0;
}

static size_t smol_get(const uint8_t *s, const char **p) {
    if (s[0] < 24) { *p = (const char *)s + 1; return s[0]; }
    const char *q = *(const char *const *)(s + 8);
    *p = s[0] == 24 ? q : q + 16;
    return *(const size_t *)(s + 16);
}

static void smol_static(uint8_t *s, struct rstr t) {
    memset(s, 0, 24);
    s[0] = 24;
    memcpy(s + 8, &t.p, 8);
    memcpy(s + 16, &t.n, 8);
}

#define PILL_MESSAGE 0x308
#define PILL_EMOJI 0x2b8

#define LEAF_SIZE 0xa8
#define AVATAR_SIDE 16.0f
#define AVATAR_GAP 4.0f
#define AVATAR_OVERLAP -4.0f

#ifdef HAVE_REACTION_SLOT_START
typedef void *(*slot_fn)(void *out, void **arg, void *window, void **cx);
typedef void *(*contents_fn)(void *row, void *parts);
typedef void *(*leaf_fn)(void *out, void *url, float side, uint32_t round);
typedef void *(*node_push_fn)(void *node, void *leaf);
typedef void *(*node_new_fn)(void);
typedef void *(*node_margin_fn)(void *node, float px);
typedef void *(*node_add_fn)(void *node, void *child);
static slot_fn orig_slot;
static contents_fn orig_contents;
static const struct reactors *pill_reactors;   // the pill being built, if it has any

static void *slot_hook(void *out, void **arg, void *window, void **cx) {
    uint8_t *rc = arg ? *(uint8_t **)arg : NULL;
    uint8_t *box_ = rc ? *(uint8_t **)(rc + 0x18) : NULL;
    uintptr_t *vt = rc ? *(uintptr_t **)(rc + 0x20) : NULL;
    pill_reactors = NULL;
    if (box_ && vt && (uintptr_t)vt == base + PILL_CLOSURE_VTABLE && whoreacted_on()) {
        // Rust's Rc<dyn>: the value after the two counts, aligned as the vtable says
        uint8_t *self = box_ + (((vt[2] ? vt[2] : 1) - 1) & ~(uintptr_t)15) + 16;
        const char *kp;
        size_t kn = smol_get(self + PILL_EMOJI, &kp);
        load_reactors();
        const struct reactors *e = reactors_for(*(uint64_t *)(self + PILL_MESSAGE), kp, kn);
        if (e && e->n) pill_reactors = e;
    }
    void *r = CALL_OUT(orig_slot, out, arg, window, cx);
    pill_reactors = NULL;
    return r;
}

static void *contents_hook(void *row, void *parts) {
    const struct reactors *e = pill_reactors;
    pill_reactors = NULL;                       // only this pill's own row
    void *node = orig_contents(row, parts);
    if (!e || !node) return node;
    for (int k = 0; k < e->n; k++) {
        static uint8_t leaf[LEAF_SIZE + 0x18] __attribute__((aligned(16)));
        uint8_t url[24] __attribute__((aligned(8)));
        memset(leaf, 0, sizeof leaf);
        smol_static(url, e->url[k]);
        ((leaf_fn)at(NODE_IMAGE))(leaf, url, AVATAR_SIDE, 1);
        void *one = ((node_new_fn)at(NODE_NEW))();
        if (!one) break;
        one = ((node_margin_fn)at(NODE_MARGIN_LEFT))(one, k ? AVATAR_OVERLAP : AVATAR_GAP);
        one = ((node_push_fn)at(NODE_PUSH))(one, leaf);
        node = ((node_add_fn)at(NODE_ADD))(node, one);
        if (!node) break;
    }
    return node;
}
#endif

static void install_reactors(void) {
#ifdef HAVE_REACTION_SLOT_START
    static const int need[] = {REACTION_SLOT, PILL_CONTENTS, NODE_IMAGE, NODE_PUSH, NODE_NEW, NODE_MARGIN_LEFT, NODE_ADD};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) {
            LOG("whoreacted: not ported to this Phoenix build (function %d)\n", need[i]);
            return;
        }
    orig_contents = hook(at(PILL_CONTENTS), PILL_CONTENTS_START, sizeof PILL_CONTENTS_START, (void *)contents_hook);
    if (orig_contents)
        orig_slot = hook(at(REACTION_SLOT), REACTION_SLOT_START, sizeof REACTION_SLOT_START, (void *)slot_hook);
    LOG("whoreacted: %s\n", orig_slot ? "hooked reactions" : "couldn't hook reactions");
#else
    LOG("whoreacted: not ported to this Phoenix build\n");
#endif
}


typedef void *(*row_fn)(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
                        uint32_t selected, uint32_t danger, void *closure);
typedef void (*grow_fn)(void *entries);
typedef void (*click_fn)(void *self, void *event, void *window, void *app);
static row_fn orig_row;

// A sidebar row, made by Phoenix's own row function (see row_seen).
static void call_row(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
                     uint32_t selected, uint32_t danger, void *closure) {
#ifdef __APPLE__
    typedef struct { uint8_t b[0xa8]; } entry;
    *(entry *)out = ((entry (*)(const char *, size_t, void *, uint32_t, uint32_t, uint32_t, void *))(void *)orig_row)(
        id, id_len, label, icon, selected, danger, closure);
#else
    orig_row(out, id, id_len, label, icon, selected, danger, closure);
#endif
}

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
            page_click_call = (click_fn)CODE(vt->call);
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
    if (!named && icon_list() && icon_list()[0] && (named = 1))
        for (size_t t = 0; t < NTABS; t++) TABS[t].number = icon_named(TABS[t].icon, TABS[t].number);
    for (size_t t = 0; t < NTABS; t++) {
        buf label;
        uint64_t closure[4] = {t, 0, 0, 0};
        text(label, TABS[t].label);
        call_row(add[1 + t], TABS[t].id, strlen(TABS[t].id), label, TABS[t].number,
                 last_page == our_page && oncord_tab == (int)t, 0, closure);
        struct dyn_vtable **vt = (struct dyn_vtable **)(add[1 + t] + ENTRY_CLICK + 8);
        if (!menu_vtable.call) {   // Log Out's layout, so Discord frees the box right
            menu_vtable = (struct dyn_vtable){NULL, (*vt)->size, (*vt)->align,
                                              RAW(on_menu_click), RAW(on_menu_click), RAW(on_menu_click)};
        }
        *vt = &menu_vtable;
    }

    size_t n = sizeof add / ENTRY_SIZE;
    while (v->cap < v->len + n) ((grow_fn)at(VEC_GROW))(v);
    memmove(v->ptr + (at + n) * ENTRY_SIZE, v->ptr + at * ENTRY_SIZE, (v->len - at) * ENTRY_SIZE);
    memcpy(v->ptr + at * ENTRY_SIZE, add, sizeof add);
    v->len += n;
}

__attribute__((used, visibility("hidden"))) void oncord_row_seen(void *out, const char *id, size_t id_len) {
    if (id_len == 9 && !memcmp(id, "us-logout", 9)) {
        if (B->logout_state) {
            uint8_t *state = *(uint8_t **)((uint8_t *)out + B->logout_state);
            oncord_page_byte = (uintptr_t)(state + B->state_page);
            int page = *(volatile uint8_t *)oncord_page_byte;
            if (page != last_page) { LOG("settings page %d\n", page); last_page = page; }
        }
        add_entries((struct entries *)((uint8_t *)out + B->logout_entries));
    }
}

#ifndef __APPLE__   // macOS: an arm64 stub calls oncord_row_seen (macos/native_mac.c)
static void *row_hook(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
                      uint32_t selected, uint32_t danger, void *closure) {
    oncord_row_seen(out, id, id_len);
    return orig_row(out, id, id_len, label, icon, selected, danger, closure);
}
#endif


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
typedef void *(*text_style_fn)(void *node, uint16_t text_style);
typedef void *(*text_color_fn)(void *node, uint32_t rgba);
typedef void *(*text_set_fn)(void *node, void *text);
typedef void *(*divider_fn)(void *style);
typedef void *(*node_f_fn)(void *node, float px);
typedef void *(*node_u_fn)(void *node, uint32_t rgba);
typedef void *(*button_new_fn)(void *out, const char *id, size_t id_len, void *label);
typedef void *(*button_click_fn)(void *out, void *button, void *msg);
typedef void *(*button_render_fn)(void *button, void *style);
typedef void *(*node_id_fn)(void *node, const char *id, size_t id_len);
typedef void *(*svg_new_fn)(void *out, const char *path, size_t len, float size);
typedef void *(*svg_child_fn)(void *node, void *svg);
struct rc_dyn { void *box, *vtable; };   // Rc<dyn Any>: returned in two registers
typedef struct rc_dyn (*msg_rc_fn)(uint64_t *msg);
typedef void (*phx_msg_fn)(void *page, void **msg, void *cx, void *window);
#define VIEW_MSG 0x4f4e0000u   // well past SystemMsg's own variants

static void *(*orig_phx_render)(void *page, void **cx);
static msg_rc_fn orig_msg_rc;
static phx_msg_fn orig_phx_msg, orig_phx_msg2;
static long building = -1;   // the switch being built (MSG_RC hook), or -1
static size_t max_rows = (size_t)-1;

static void msg_rc_retag(uint64_t *msg) {
    // the tag is a u32 (variant 4: a System switch); the word after it is padding
    if (building >= 0 && (uint32_t)msg[0] == 4) *(uint32_t *)msg = VIEW_MSG + (uint32_t)building;
}

#ifndef _WIN32
static struct rc_dyn msg_rc_hook(uint64_t *msg) {
    msg_rc_retag(msg);
    return orig_msg_rc(msg);
}
#endif

static uint64_t *our_msg(void **msg) {
    size_t *vt = msg[1];
    if (!msg[0] || (uintptr_t)vt != base + B->msg_vtable) return NULL;
    size_t align = vt[2] > 16 ? vt[2] : 16;
    uint64_t *m = (uint64_t *)((uint8_t *)msg[0] + align);
    return (uint32_t)m[0] - VIEW_MSG < 0x20000u ? m : NULL;
}

#define BUTTON_MSG 0x8000
static const char *const ACTIONS[] = {"open_settings", "open_logs", "open_source", "check_updates", "apply_update"};
enum { ACT_SETTINGS, ACT_LOGS, ACT_SOURCE, ACT_CHECK, ACT_APPLY };

#ifndef _WIN32
#include <time.h>
static long long oncord_now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
#endif
static long long checking_since;
static int checking_apply;
static struct timespec checking_mtime;
static const char *update_status(void) {
    if (checking_since) {
        if (state_mtime.tv_sec != checking_mtime.tv_sec || state_mtime.tv_nsec != checking_mtime.tv_nsec)
            checking_since = 0;
        else if (oncord_now_ms() - checking_since < (checking_apply ? 120000 : 20000))
            return checking_apply ? "Updating, then restarting Discord..." : "Checking for updates...";
        else
            return "No answer from oncord. Restart Discord through oncord and try again.";
    }
    return nabout > 1 ? about[1] : "No version information. Is the oncord proxy running?";
}

static void take_msg(uint64_t *m) {
    size_t index = (uint32_t)m[0] - VIEW_MSG;
    if (index >= BUTTON_MSG && index < BUTTON_MSG + sizeof ACTIONS / sizeof *ACTIONS) {
        FILE *f = fopen(requests_path, "a");   // the proxy does it (core/oncord.py PAGE_ACTIONS)
        if (f) { fprintf(f, "*%s\n", ACTIONS[index - BUTTON_MSG]); fclose(f); }
        LOG("button: %s\n", ACTIONS[index - BUTTON_MSG]);
        if (index - BUTTON_MSG == ACT_CHECK || index - BUTTON_MSG == ACT_APPLY) {
            checking_since = oncord_now_ms();
            checking_apply = index - BUTTON_MSG == ACT_APPLY;
            checking_mtime = state_mtime;
        }
        return;
    }
    on_toggle(&index, ((uint8_t *)m)[8], NULL, NULL);
}

static int fits(const struct build *b, int i);
static void redraw_page(void *page, void *app) {
    if (app && fits(B, APP_NOTIFY))
        ((void (*)(void *, uint32_t, uint32_t))at(APP_NOTIFY))(app, ((uint32_t *)page)[0], ((uint32_t *)page)[1]);
}

static const char *search = "";   // the Plugins search box's text

static int search_msg(void *page, void **msg, void *window) {
    if (!B->input_msg_vtable || (uintptr_t)msg[1] != base + B->input_msg_vtable) return 0;
    uint8_t *rc = msg[0];
    if (*(uint64_t *)(rc + 0x10) == 0) {
        size_t n = *(size_t *)(rc + 0x28);
        char *copy = malloc(n + 1);
        if (copy) {
            memcpy(copy, *(char **)(rc + 0x20), n);
            copy[n] = 0;
            search = copy;
        }
        redraw_page(page, window);
    }
    return 1;
}

static void phx_msg_hook(void *page, void **msg, void *cx, void *window) {
    if (search_msg(page, msg, window)) return;
    uint64_t *m = our_msg(msg);
    if (m) { take_msg(m); redraw_page(page, window); return; }
    orig_phx_msg(page, msg, cx, window);
}

static void phx_msg2_hook(void *page, void **msg, void *cx, void *window) {
    if (B->input_msg_vtable && (uintptr_t)msg[1] == base + B->input_msg_vtable) LOG("search text by value: not handled\n");
    uint64_t *m = our_msg(msg);
    if (m) LOG("message by value: not handled\n");
    orig_phx_msg2(page, msg, cx, window);
}

static const char *showcase_fit(const char *s) {
    enum { MAX = 60 };
    static struct { char *from, *to; } kept[48];
    if (max_rows == (size_t)-1 || strlen(s) <= MAX) return s;
    size_t i = 0;
    for (; i < sizeof kept / sizeof *kept && kept[i].from; i++)
        if (!strcmp(kept[i].from, s)) return kept[i].to;
    if (i == sizeof kept / sizeof *kept) return s;
    size_t n = MAX;
    while (n > MAX / 2 && s[n] != ' ') n--;
    char *to = malloc(n + 4), *from = malloc(strlen(s) + 1);
    if (!to || !from) { free(to); free(from); return s; }
    memcpy(to, s, n);
    memcpy(to + n, "\xe2\x80\xa6", 4);
    memcpy(from, s, strlen(s) + 1);
    kept[i].from = from;
    kept[i].to = to;
    return to;
}

static const char *kept(const char *s) {
    static char *texts[64];
    size_t i = 0;
    for (; i < sizeof texts / sizeof *texts && texts[i]; i++)
        if (!strcmp(texts[i], s)) return texts[i];
    if (i == sizeof texts / sizeof *texts) i = 0;
    char *c = malloc(strlen(s) + 1);
    if (!c) return "";
    memcpy(c, s, strlen(s) + 1);
    texts[i] = c;
    return c;
}

static void *view_text(node_text_fn f, const char *s, void *style) {
    buf t;
    text(t, f == (node_text_fn)at(DESC_TEXT) ? showcase_fit(s) : s);
    return f(t, style);
}

static void *view_switch(struct plugin *p, size_t index, void *style) {
    buf label, desc;
    text(label, p->label);
    text(desc, showcase_fit(p->desc));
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

static int fits(const struct build *b, int i);
#define LOGO_PATH "oncord/logo.svg"   // made up: the svg hook serves LOGO_SVG for it
static int svg_hooked;                // that hook is in

static int looks = -1;
static int have_looks(void) {
    if (looks < 0) {
        looks = 1;
        for (int i = TEXT_STYLE; i < APP_NOTIFY; i++) looks &= fits(B, i);
    }
    return looks;
}

enum { HEADING_STYLE = 7 };
static void *view_heading_as(const char *s, int text_style, void *style) {
    if (!have_looks()) return view_text((node_text_fn)at(TITLE_TEXT), s, style);
    buf t;
    text(t, s);
    void *n = ((text_style_fn)at(TEXT_STYLE))(((node0_fn)at(NODE_NEW))(), (uint16_t)text_style);
    n = ((text_color_fn)at(TEXT_COLOR))(n, *(uint32_t *)((uint8_t *)style + 0xaec));
    return ((text_set_fn)at(TEXT_SET))(n, t);
}
static void *view_heading(const char *s, void *style) { return view_heading_as(s, HEADING_STYLE, style); }

// The line between sections, or NULL.
static void *view_divider(void *style) {
    return have_looks() ? ((divider_fn)at(DIVIDER))(style) : NULL;
}

// Updater: "What's new in v…" ("*" line) and its changes ("-" lines).
static void *view_whats_new(void *style) {
    node1_fn flex = (node1_fn)at(NODE_FLEX), col = (node1_fn)at(NODE_COL);
    node2_fn add = (node2_fn)at(NODE_ADD);
    void *box = NULL;
    char item[300];
    for (size_t i = 0; i < nabout; i++) {
        if (about[i][0] == '*') {
            box = ((gap_fn)at(NODE_GAP))(col(flex(((node0_fn)at(NODE_NEW))())), ((rem_fn)at(REM))(2));
            box = add(box, view_heading_as(about[i] + 1, have_looks() ? 3 : 7, style));
        } else if (about[i][0] == '-' && box) {
            snprintf(item, sizeof item, "\xe2\x80\xa2  %s", about[i] + 1);   // "•  change"
            box = add(box, view_text((node_text_fn)at(DESC_TEXT), kept(item), style));
        }
    }
    return box;
}

static void *view_page_plain(void *style) {
    load_state();
    node1_fn flex = (node1_fn)at(NODE_FLEX), col = (node1_fn)at(NODE_COL);
    node2_fn add = (node2_fn)at(NODE_ADD);
    gap_fn gap = (gap_fn)at(NODE_GAP);
    rem_fn rem = (rem_fn)at(REM);
    static char line[512];   // text is kept by pointer and painted later: not on our stack

    void *head = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(2));
    static const char *TITLES[] = {"oncord", "Plugins", "Updater"};
    // Updater's title is the version itself ("oncord v0.1.2")
    const char *title = oncord_tab == TAB_UPDATER && nabout ? about[0] : TITLES[oncord_tab];
    head = add(head, view_text((node_text_fn)at(TITLE_TEXT), title, style));
    size_t on = 0;
    for (size_t i = 0; i < nplugins; i++) on += plugins[i].on;
    if (oncord_tab == TAB_PLUGINS) {
        snprintf(line, sizeof line, "%zu plugins, %zu on. Each switch turns a plugin on or off right away.", nplugins, on);
        head = add(head, view_text((node_text_fn)at(DESC_TEXT), kept(line), style));
        if (!nplugins)
            head = add(head, view_text((node_text_fn)at(DESC_TEXT), "No plugins found. Is the oncord proxy running?", style));
    } else if (oncord_tab == TAB_UPDATER) {
        char build[64];
        snprintf(build, sizeof build, "Phoenix %s", B->version);
        if (nabout > 1) head = add(head, view_text((node_text_fn)at(DESC_TEXT), about[1], style));
        if (nabout) head = add(head, view_text((node_text_fn)at(DESC_TEXT), kept(build), style));
        if (!nabout)
            head = add(head, view_text((node_text_fn)at(DESC_TEXT), "No version information. Is the oncord proxy running?", style));
    } else {
        snprintf(line, sizeof line, "A client mod for Discord Phoenix, the native Discord app. %zu plugins, %zu on.",
                 nplugins, on);
        head = add(head, view_text((node_text_fn)at(DESC_TEXT), kept(line), style));
    }

    // the page: the head, then its sections, a line between each
    void *page = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(4));
    page = add(page, head);
#define SECTION(node) do { void *d_ = view_divider(style); if (d_) page = add(page, d_); page = add(page, (node)); } while (0)
    size_t cap = oncord_tab == TAB_PLUGINS ? nplugins : noptions, n = 0;
    void **rows = cap ? malloc(cap * sizeof *rows) : NULL;
    if (oncord_tab == TAB_PLUGINS)
        for (size_t i = 0; i < nplugins && n < max_rows; i++) rows[n++] = view_switch(&plugins[i], i, style);
    else
        for (size_t i = 0; i < noptions && n < max_rows; i++)
            if (option_tab(&options[i]) == oncord_tab) rows[n++] = view_switch(&options[i], OPTION + i, style);
    void *group = n ? view_group(rows, n) : NULL;
    free(rows);
    if (group) {
        if (oncord_tab == TAB_PLUGINS) SECTION(group);   // the head says what they are
        else {
            void *sec = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(3));
            sec = add(sec, view_heading("Settings", style));
            SECTION(add(sec, group));
        }
    }
    if (oncord_tab == TAB_UPDATER) {
        void *news = view_whats_new(style);
        if (news) SECTION(news);
    }
    if (oncord_tab == TAB_ONCORD) {
        void *sec = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(2));
        sec = add(sec, view_heading("About", style));
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT),
            "Plugins run in oncord's proxy, between Phoenix and Discord; this menu is drawn inside Phoenix with "
            "Discord's own parts.", style));
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), "Settings: ~/.config/oncord/settings.json", style));
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), "Logs: ~/.local/share/oncord/", style));
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), "Source: github.com/orqz/oncord", style));
        SECTION(sec);
    }
#undef SECTION
    return page;
}


#define NEW() (((node0_fn)at(NODE_NEW))())
#define ADD(a, b) (((node2_fn)at(NODE_ADD))((a), (b)))
#define COL(n) (((node1_fn)at(NODE_COL))(((node1_fn)at(NODE_FLEX))(n)))
#define ROW(n) (((node1_fn)at(NODE_FLEX))(n))
#define GAP(n, px) (((gap_fn)at(NODE_GAP))((n), (px)))
#define F(fn, n, px) (((node_f_fn)at(fn))((n), (px)))
#define U(fn, n, v) (((node_u_fn)at(fn))((n), (v)))
#define DO(fn, n) (((node1_fn)at(fn))(n))
#define DESC(s) view_text((node_text_fn)at(DESC_TEXT), (s), style)

enum { SUBHEADING_STYLE = 3 };   // Vencord's "Quick Actions", "Settings": a switch label's size, semibold
enum { CARD = 0xffffff06, ACCENT_BG = 0x5865f22e, ACCENT_EDGE = 0x5865f266, INFO_BG = 0x5865f212, INFO_EDGE = 0x5865f2b0 };

static void *view_card(uint32_t bg, uint32_t edge, void *style) {
    if (!edge) edge = *(uint32_t *)((uint8_t *)style + 0x1b4);
    void *c = GAP(COL(NEW()), ((rem_fn)at(REM))(2));
    c = F(PAD, F(ROUNDED, U(BORDER_COLOR, DO(BORDER_1, U(BG, c, bg)), edge), 8), 16);
    return c;
}

static void *view_section(const char *title, const char *hint, void *content, void *style) {
    void *s = GAP(COL(NEW()), ((rem_fn)at(REM))(2));
    s = ADD(s, view_heading_as(title, SUBHEADING_STYLE, style));
    if (hint) s = ADD(s, DESC(hint));
    return content ? ADD(s, content) : s;
}

static void *view_button(const char *id, const char *label, int variant, const char *icon, int action, void *style) {
    buf t, b, c;
    text(t, label);
    ((button_new_fn)at(BUTTON_NEW))(b, id, strlen(id), t);
    b[0x25d] = (uint8_t)variant;
    *(uint16_t *)(b + 0x23a) = icon ? icon_named(icon, 0xffff) : 0xffff;
    uint64_t msg[7] = {VIEW_MSG + BUTTON_MSG + (uint64_t)action};   // a SystemMsg's 0x38 bytes
    ((button_click_fn)at(BUTTON_CLICK))(c, b, msg);
    void *n = ((button_render_fn)at(BUTTON_RENDER))(c, style);
    return ((node_id_fn)at(NODE_ID))(n, id, strlen(id));
}

static void *view_grid(void **cells, size_t n, size_t per) {
    void *g = GAP(COL(NEW()), 8);
    for (size_t i = 0; i < n; i += per) {
        void *r = GAP(ROW(NEW()), 8);
        for (size_t k = 0; k < per; k++)
            r = ADD(r, DO(OVERFLOW_HIDDEN, F(MIN_W, DO(FLEX_1, i + k < n ? cells[i + k] : NEW()), 0)));
        g = ADD(g, r);
    }
    return g;
}

static void *view_logo(void *style) {
    (void)style;
    if (!svg_hooked) return NULL;
    buf svg;
    ((svg_new_fn)at(SVG_NEW_STR))(svg, LOGO_PATH, sizeof LOGO_PATH - 1, 40);
    *(uint32_t *)(svg + 8) = 1;             // has a colour:
    *(uint32_t *)(svg + 0xc) = 0xffffffff;  // white
    void *tile = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ROW(NEW())));
    tile = DO(FLEX_NONE, F(ROUNDED, U(BG, F(SIZE, tile, 64), 0x5865f2ff), 16));
    return ((svg_child_fn)at(SVG_CHILD))(tile, svg);
}

static void *view_tab_oncord(void *style, size_t on) {
    static char line[160];
    void *page = GAP(COL(NEW()), 24);
    void *banner = DO(ITEMS_CENTER, GAP(DO(FLEX_ROW, view_card(ACCENT_BG, ACCENT_EDGE, style)), 16));
    void *logo = view_logo(style);
    if (logo) banner = ADD(banner, logo);
    void *words = GAP(COL(NEW()), 4);
    words = ADD(words, view_text((node_text_fn)at(TITLE_TEXT), nabout ? about[0] : "oncord", style));
    words = ADD(words, DESC("A client mod for Discord Phoenix, the native Discord app."));
    snprintf(line, sizeof line, "%zu plugins, %zu on", nplugins, on);
    words = ADD(words, DESC(kept(line)));
    page = ADD(page, ADD(banner, words));
    void *acts[] = {
        view_button("oncord-open-settings", "Open Settings Folder", 1, "Folder", ACT_SETTINGS, style),
        view_button("oncord-open-logs", "Open Logs Folder", 1, "File", ACT_LOGS, style),
        view_button("oncord-open-source", "View Source Code", 1, "LinkExternalMedium", ACT_SOURCE, style),
        view_button("oncord-check-updates", "Check for Updates", 1, "Refresh", ACT_CHECK, style),
    };
    page = ADD(page, view_section("Quick Actions", NULL,
        view_grid(acts, 4, 2), style));
    void *rows[16];
    size_t n = 0;
    for (size_t i = 0; i < noptions && n < 16; i++)
        if (option_tab(&options[i]) == TAB_ONCORD) rows[n++] = view_switch(&options[i], OPTION + i, style);
    if (n) page = ADD(page, view_section("Settings", NULL, view_group(rows, n), style));
    return page;
}

static void *view_search(void *style) {
    if (!fits(B, INPUT_NEW) || !fits(B, INPUT_RENDER) || !fits(B, INPUT_NODE) || !B->input_msg_vtable) return NULL;
    static uint8_t in[0x480] __attribute__((aligned(16))), r[0x480] __attribute__((aligned(16))),
                   c[0x480] __attribute__((aligned(16)));
    struct { size_t cap; const char *p; size_t n; } value = {0, search, strlen(search)};   // cap 0: never freed
    ((void (*)(void *, const char *, size_t, void *))at(INPUT_NEW))(in, "oncord-plugin-search", 20, &value);
    text(in + 0x150, "Search for a plugin...");
    in[0x266] = in[0x267] = in[0x268] = in[0x269] = in[0x271] = 1;    // as the sign-in form sets them
    in[0x27b] = 0;
    in[0x279] = 2;
    *(uint64_t *)(in + 0x280) = 2;
    memset(in + 0x288, 0, 0x18);
    ((void (*)(void *, void *))at(INPUT_RENDER))(r, in);
    memcpy(c, r, 0x280);
    memcpy(c + 0x280, r + 0x298, 0x1d8);
    memcpy(c + 0x458, r + 0x280, 0x18);                                // its id
    *(void **)(c + 0x470) = style;
    return ((void *(*)(void *))at(INPUT_NODE))(c);
}

static int has_word(const char *text, const char *want) {
    if (!text) return 0;
    size_t n = strlen(want);
    for (; *text; text++) {
        size_t i = 0;
        while (i < n && text[i] && (text[i] | 0x20) == (want[i] | 0x20)) i++;
        if (i == n) return 1;
    }
    return 0;
}

static void *view_tab_plugins(void *style, size_t on) {
    static char line[200];
    void *page = GAP(COL(NEW()), 24);
    void *info = view_card(CARD, 0, style);
    info = ADD(info, view_heading_as("Plugin Management", SUBHEADING_STYLE, style));
    size_t n = nplugins < max_rows ? nplugins : max_rows;
    void **cards = n ? malloc(n * sizeof *cards) : NULL;
    size_t shown = 0;
    for (size_t i = 0; cards && i < n; i++)
        if (!search[0] || has_word(plugins[i].label, search) || has_word(plugins[i].desc, search))
            cards[shown++] = ADD(F(PAD, view_card(CARD, 0, style), 12), view_switch(&plugins[i], i, style));
    if (search[0])
        snprintf(line, sizeof line, "%zu of %zu plugins match.", shown, nplugins);
    else
        snprintf(line, sizeof line, "%zu plugins, %zu on. Each switch turns a plugin on or off right away.", nplugins, on);
    info = ADD(info, DESC(nplugins ? kept(line) : "No plugins found. Is the oncord proxy running?"));
    void *box = nplugins ? view_search(style) : NULL;
    if (box) info = ADD(info, box);
    page = ADD(page, info);
    if (shown) page = ADD(page, view_section("Plugins", NULL, view_grid(cards, shown, 2), style));
    free(cards);
    return page;
}

static void *view_tab_updater(void *style) {
    static char where[200], item[24][300];
    void *page = GAP(COL(NEW()), 24);
    void *card = DO(ITEMS_CENTER, GAP(DO(FLEX_ROW, view_card(CARD, 0, style)), 16));
    void *logo = view_logo(style);
    if (logo) card = ADD(card, logo);
    void *words = DO(OVERFLOW_HIDDEN, F(MIN_W, DO(FLEX_1, GAP(COL(NEW()), 4)), 0));
    words = ADD(words, view_text((node_text_fn)at(TITLE_TEXT), nabout ? about[0] : "oncord", style));
    words = ADD(words, DESC(update_status()));
    snprintf(where, sizeof where, "From orqz/oncord. Phoenix %s is updated by Discord.", B->version);
    words = ADD(words, DESC(kept(where)));
    card = ADD(card, words);
    int can_apply = 0;
    for (size_t i = 0; i < nabout; i++) can_apply |= !strcmp(about[i], "!apply");
    void *buttons = GAP(ROW(NEW()), 8);
    if (can_apply) buttons = ADD(buttons, view_button("oncord-apply-update", "Apply Update", 0, "Download", ACT_APPLY, style));
    buttons = ADD(buttons, view_button("oncord-check-now", "Check for Updates", can_apply ? 1 : 0, "Refresh", ACT_CHECK, style));
    card = ADD(card, DO(FLEX_NONE, buttons));
    page = ADD(page, card);
    void *rows[4];
    size_t n = 0;
    for (size_t i = 0; i < noptions && n < 4; i++)
        if (option_tab(&options[i]) == TAB_UPDATER) rows[n++] = view_switch(&options[i], OPTION + i, style);
    if (n) page = ADD(page, view_section("Settings", NULL, view_group(rows, n), style));
    const char *title = NULL;
    void *list = NULL;
    size_t k = 0;
    for (size_t i = 0; i < nabout && k < 24; i++) {
        if (about[i][0] == '*') {
            if (title) break;
            title = about[i] + 1;
            list = GAP(view_card(CARD, 0, style), 8);
        } else if (about[i][0] == '-' && list) {
            snprintf(item[k], sizeof item[k], "\xe2\x80\xa2  %s", about[i] + 1);   // "•  change"
            list = ADD(list, DESC(item[k++]));
        }
    }
    if (title && k) page = ADD(page, view_section(title, NULL, list, style));
    return page;
}

static void *view_page_styled(void *style) {
    if (!have_looks()) return view_page_plain(style);
    load_state();
    size_t on = 0;
    for (size_t i = 0; i < nplugins; i++) on += plugins[i].on;
    return oncord_tab == TAB_PLUGINS ? view_tab_plugins(style, on)
         : oncord_tab == TAB_UPDATER ? view_tab_updater(style)
         : view_tab_oncord(style, on);
}

static void *view_page(void *cx) {
    uint8_t *theme = ((theme_fn)at(THEME))(cx);
    uint64_t kind = *(uint64_t *)(theme + 0x10);
    uint8_t *style = *(uint8_t **)(theme + 0x18);
    return view_page_styled(style + (kind == 2 ? 0x10 : kind ? 0x70 : 0));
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
#ifndef _WIN32
        if (getenv("ONCORD_NATIVE_TRAP")) raise(SIGTRAP);
#endif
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

static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour);
static int replace(uint8_t *fn, size_t len, void *with);

#ifndef __APPLE__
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
#endif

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

#ifndef __APPLE__   // macOS: in macos/native_builds.h, with what replaces row_hook
#ifndef _WIN32      // Windows: in native_builds.h, with its addresses
static const uint8_t ROW_START[15] = {   // push rbp, r15, r14, r12, rbx; sub rsp, 0x70; mov ebp, r9d
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x70, 0x44, 0x89, 0xcd,
};
#endif
#define ROW_DETOUR row_hook
#endif

static void install_menu(void) {
    for (int i = NCHAT; i < NMENU; i++)
        if (!fits(B, i)) {
            fprintf(stderr, "[oncord] menu: this Phoenix build differs (function %d), no oncord category\n", i);
            return;
        }
    orig_row = hook(at(SIDEBAR_ROW), ROW_START, sizeof ROW_START, (void *)ROW_DETOUR);
#ifdef __APPLE__
    oncord_row_tramp = (uintptr_t)RAW(orig_row);   // where the arm64 stub goes on to
#endif
    LOG("menu: %s\n", orig_row ? "hooked the sidebar" : "couldn't hook the sidebar");
}

#if !defined(__APPLE__) && !defined(_WIN32)   // macOS, Windows: in their native_builds.h
static const uint8_t NAME_START[17] = {   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00,
};

static const uint8_t NAME_VIEW_START[14] = {   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x78
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x78,
};
#endif

static void install_platforms(void) {
    if (!B->fn[NAME_RENDER].addr) { LOG("platforms: not ported to this build\n"); return; }
    static const int need[] = {NAME_RENDER, NAME_VIEW, ICON_RENDER, THEME, DIV_NEW, DIV_FLEX, CHILDREN_PUSH, DIV_INTO_ANY};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!B->fn[need[i]].addr) {
            LOG("platforms: device icons aren't ported to this Phoenix build yet\n");
            return;
        }
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) {
            fprintf(stderr, "[oncord] platforms: this Phoenix build differs (function %d), no device icons\n", need[i]);
            return;
        }
    orig_name_render = hook(at(NAME_RENDER), NAME_START, sizeof NAME_START, (void *)NAME_DETOUR);
    LOG("platforms: %s\n", orig_name_render ? "hooked display names" : "couldn't hook display names");
    if (orig_name_render) orig_name_view = hook(at(NAME_VIEW), NAME_VIEW_START, sizeof NAME_VIEW_START, (void *)NAME_VIEW_DETOUR);
#ifdef __APPLE__
    oncord_name_view_tramp = (uintptr_t)RAW(orig_name_view);
#endif
}

#if !defined(__APPLE__) && !defined(_WIN32)   // macOS, Windows: in their native_builds.h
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
#endif

#define PLUG_ICON "ExperimentalPineappleHouse"
static const char PLUG_SVG[] =
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"24\" height=\"24\" viewBox=\"0 0 24 24\">"
    "<path fill=\"#000\" d=\"M8 2a1 1 0 0 1 1 1v4h6V3a1 1 0 1 1 2 0v4h1.5A1.5 1.5 0 0 1 20 8.5V11a7 7 0 0 1-6 6.93"
    "V20a2 2 0 0 1-2 2h-1a1 1 0 1 1 0-2h1v-2.07A7 7 0 0 1 4 11V8.5A1.5 1.5 0 0 1 5.5 7H7V3a1 1 0 0 1 1-1z\"/></svg>";
static const char LOGO_SVG[] =
    "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"48\" height=\"48\" viewBox=\"88 88 336 336\">"
    "<rect x=\"190\" y=\"96\" width=\"34\" height=\"96\" rx=\"17\" fill=\"#fff\"/>"
    "<rect x=\"288\" y=\"96\" width=\"34\" height=\"96\" rx=\"17\" fill=\"#fff\"/>"
    "<path fill=\"#fff\" fill-rule=\"evenodd\" d=\"M168 172H344A48 48 0 0 1 392 220V300A116 116 0 0 1 276 416H236"
    "A116 116 0 0 1 120 300V220A48 48 0 0 1 168 172Z"
    "M182 280a26 32 0 1 0 52 0a26 32 0 1 0-52 0Z M278 280a26 32 0 1 0 52 0a26 32 0 1 0-52 0Z"
    "M220 345Q256 378 292 345L282 335Q256 356 230 335Z\"/></svg>";
struct str { const char *p; size_t n; };

static const struct str *our_svg(const char *p, size_t n) {
    static const char plug[] = "icons/" PLUG_ICON ".svg";
    static const struct str PLUG = {PLUG_SVG, sizeof PLUG_SVG - 1}, LOGO = {LOGO_SVG, sizeof LOGO_SVG - 1};
    if (n == sizeof plug - 1 && !memcmp(p, plug, n)) return &PLUG;
    if (n == sizeof LOGO_PATH - 1 && !memcmp(p, LOGO_PATH, n)) return &LOGO;
    return NULL;
}
#ifdef _WIN32
#include "../windows/native_win.h"   // its own svg hook (gpui's arguments differ there)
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

static const uint8_t SVG_RENDER_START[16] = {   // push r15, r14, r13, r12, rbx; sub rsp, 0x50; mov rbx, rdi
    0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x50, 0x48, 0x89, 0xfb,
};
#define SVG_DETOUR svg_render_hook
#endif
#endif

static int install_view_page(void) {
    static const int need[] = {TRANSLATE, RUST_ALLOC, PAGE_SELECTED, THEME};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return -1;
    for (int i = PHX_RENDER; i < NVIEW; i++)
        if (!fits(B, i)) return -1;
#ifdef _WIN32
    orig_msg_rc = hook(at(MSG_RC), MSG_RC_START, sizeof MSG_RC_START, (void *)oncord_msg_rc_hook);
    oncord_orig_msg_rc = (void *)orig_msg_rc;
#else
    orig_msg_rc = hook(at(MSG_RC), MSG_RC_START, sizeof MSG_RC_START, (void *)msg_rc_hook);
#endif
    orig_phx_msg = hook(at(PHX_MSG), PHX_MSG_START, sizeof PHX_MSG_START, (void *)phx_msg_hook);
    orig_phx_msg2 = hook(at(PHX_MSG2), PHX_MSG2_START, sizeof PHX_MSG2_START, (void *)phx_msg2_hook);
    if (!orig_msg_rc || !orig_phx_msg || !orig_phx_msg2) return -1;
    orig_phx_render = hook(at(PHX_RENDER), PHX_RENDER_START, sizeof PHX_RENDER_START, (void *)phx_render_hook);
    if (!orig_phx_render) return -1;
    orig_svg_render = hook(at(SVG_RENDER), SVG_RENDER_START, sizeof SVG_RENDER_START, (void *)SVG_DETOUR);
    svg_hooked = orig_svg_render != NULL;
#ifdef __APPLE__
    oncord_svg_tramp = (uintptr_t)RAW(orig_svg_render);
#endif
    if (orig_svg_render) TABS[TAB_PLUGINS].icon = PLUG_ICON;
    return replace(at(PAGE_SELECTED), FN[PAGE_SELECTED].len, (void *)page_selected);
}

#if !defined(_WIN32) && !defined(__APPLE__)   // Windows, macOS: in their native_builds.h
static const uint8_t LOGIN_FORM_START[17] = {   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x788
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x88, 0x07, 0x00, 0x00,
};
static const uint8_t LOGIN_MSG_START[14] = {    // push r15, r14, r12, rbx; sub rsp, 0x58; mov rbx, rcx
    0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x58, 0x48, 0x89, 0xcb,
};
static const uint8_t QR_COLUMN_START[17] = {    // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x668
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x68, 0x06, 0x00, 0x00,
};
#endif
static void *(*orig_login_form)(void *view, void *a, void *style);
static phx_msg_fn orig_login_msg;

static void *login_form_hook(void *view, void *a, void *style) {
    (void)view; (void)a;
    if (orig_name_render && !icons_checked) find_icons();
    return ((node1_fn)at(NODE_FULL))(view_page_styled(style));   // as wide as the form
}

static void *qr_column_hook(void) {
    return ((node0_fn)at(NODE_NEW))();
}

static void login_msg_hook(void *view, void **msg, void *cx, void *window) {
    uint64_t *m = our_msg(msg);
    if (m) { take_msg(m); return; }
    orig_login_msg(view, msg, cx, window);
}

static void install_showcase(void) {
    const char *tab = getenv("ONCORD_NATIVE_SHOWCASE");
    if (!tab || !*tab) return;
    for (int i = NVIEW; i < NSHOW; i++)
        if (!fits(B, i)) {
            fprintf(stderr, "[oncord] showcase: not in this Phoenix build\n");
            return;
        }
    oncord_tab = atoi(tab) % 3;
    max_rows = 4;
    orig_login_msg = hook(at(LOGIN_MSG), LOGIN_MSG_START, sizeof LOGIN_MSG_START, (void *)login_msg_hook);
    if (orig_login_msg)
        orig_login_form = hook(at(LOGIN_FORM), LOGIN_FORM_START, sizeof LOGIN_FORM_START, (void *)login_form_hook);
    if (orig_login_form) hook(at(QR_COLUMN), QR_COLUMN_START, sizeof QR_COLUMN_START, (void *)qr_column_hook);
    fprintf(stderr, "[oncord] showcase: %s (tab %d)\n", orig_login_form ? "oncord's page in the sign-in form's place"
                                                        : "couldn't hook the sign-in screen", oncord_tab);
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

#if !defined(__APPLE__) && !defined(_WIN32)   // Windows: find_image (native_win.h)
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
#endif

static int fits(const struct build *b, int i) {
    const struct fn *f = &b->fn[i];
    if (!f->addr || f->addr < code_start || f->addr + f->len > code_end) return 0;
    return fnv1a((const uint8_t *)(base + f->addr), f->len) == f->fnv;
}

static int misfit(const struct build *b) {
    int any = 0;
    for (int i = 0; i < NALL; i++) {
        if (b->fn[i].addr && !fits(b, i)) return i;
        any |= b->fn[i].addr != 0;
    }
    return any ? -1 : 0;
}

static int has(const struct build *b, int from, int to) {
    for (int i = from; i < to; i++)
        if (!b->fn[i].addr) return 0;
    return 1;
}

static int oncord_native_start(void);

#ifdef _WIN32
// called by oncord.dll's DllMain, in Phoenix only (oncord-inject.exe starts it)
void oncord_native_init(void) {
    find_image();
    oncord_native_start();
}
#elif !defined(__APPLE__)   // macOS: macos/native_mac.c finds Phoenix there
__attribute__((constructor)) static void oncord_native_init(void) {
    char exe[256] = {0};
    // Phoenix itself, not its helpers (which live in lib/discord-phoenix/)
    if (readlink("/proc/self/exe", exe, sizeof exe - 1) < 0) return;
    const char *name = strrchr(exe, '/');
    if (strcmp(name ? name + 1 : exe, "discord-phoenix")) return;
    char parent[256] = {0}, ppath[64];
    snprintf(ppath, sizeof ppath, "/proc/%d/exe", (int)getppid());
    if (readlink(ppath, parent, sizeof parent - 1) > 0 && !strcmp(parent, exe)) return;
    dl_iterate_phdr(find_base, NULL);
    oncord_native_start();
}
#else
#include "../macos/native_mac.c"
#endif

static int oncord_native_start(void) {
    const char *off = getenv("ONCORD_NATIVE");
    if (off && !strcmp(off, "0")) return 0;
    log_on = getenv("ONCORD_DEBUG") != NULL;
    const char *page = getenv("ONCORD_NATIVE_PAGE");
    if (page) our_page = atoi(page);
    chat_test = getenv("ONCORD_CHAT_TEST") != NULL;
    if (getenv("ONCORD_CHAT_STYLE")) text_style = atoi(getenv("ONCORD_CHAT_STYLE"));

    for (size_t k = 0; k < NBUILDS && !B; k++)
        if (misfit(&BUILDS[k]) < 0) B = &BUILDS[k];
    if (!B) {
        fprintf(stderr, "[oncord] native: no Phoenix build oncord knows (");
        for (size_t k = 0; k < NBUILDS; k++)   // where each known build differs
            fprintf(stderr, "%s%s: function %d", k ? ", " : "", BUILDS[k].version, misfit(&BUILDS[k]));
        fprintf(stderr, "), native features off\n");
        return 0;
    }
#ifdef _WIN32
    const char *dir = config_dir();
    snprintf(state_path, sizeof state_path, "%s\\native-state.txt", dir);
    snprintf(requests_path, sizeof requests_path, "%s\\native-requests.txt", dir);
    snprintf(active_path, sizeof active_path, "%s\\native-active", dir);
    snprintf(decorations_path, sizeof decorations_path, "%s\\native-decorations.txt", dir);
    snprintf(platforms_path, sizeof platforms_path, "%s\\native-platforms.txt", dir);
    snprintf(reactors_path, sizeof reactors_path, "%s\\native-reactors.txt", dir);
#else
    const char *cfg = getenv("XDG_CONFIG_HOME"), *home = getenv("HOME");
    if (cfg && *cfg) {
        snprintf(state_path, sizeof state_path, "%s/oncord/native-state.txt", cfg);
        snprintf(requests_path, sizeof requests_path, "%s/oncord/native-requests.txt", cfg);
        snprintf(active_path, sizeof active_path, "%s/oncord/native-active", cfg);
        snprintf(decorations_path, sizeof decorations_path, "%s/oncord/native-decorations.txt", cfg);
        snprintf(platforms_path, sizeof platforms_path, "%s/oncord/native-platforms.txt", cfg);
        snprintf(reactors_path, sizeof reactors_path, "%s/oncord/native-reactors.txt", cfg);
    } else {
        snprintf(state_path, sizeof state_path, "%s/.config/oncord/native-state.txt", home ? home : "");
        snprintf(requests_path, sizeof requests_path, "%s/.config/oncord/native-requests.txt", home ? home : "");
        snprintf(active_path, sizeof active_path, "%s/.config/oncord/native-active", home ? home : "");
        snprintf(decorations_path, sizeof decorations_path, "%s/.config/oncord/native-decorations.txt", home ? home : "");
        snprintf(platforms_path, sizeof platforms_path, "%s/.config/oncord/native-platforms.txt", home ? home : "");
        snprintf(reactors_path, sizeof reactors_path, "%s/.config/oncord/native-reactors.txt", home ? home : "");
    }
#endif
    LOG("Phoenix %s\n", B->version);
    install_platforms();
    install_reactors();
    install_chat();
    int views = has(B, PHX_RENDER, NVIEW);
    if (!views && !has(B, 0, NFN)) {
        fprintf(stderr, "[oncord] native page: not ported to Phoenix %s yet, page off\n", B->version);
        return 0;
    }
    if ((views ? install_view_page() : install_hooks()) != 0) {
        fprintf(stderr, "[oncord] native page: couldn't hook settings, page off\n");
        return 0;
    }
    FILE *f = fopen(active_path, "w");
    if (f) { fprintf(f, "%d\n", (int)getpid()); fclose(f); }
    LOG("hooked settings (oncord page = %d)\n", our_page);
#ifdef _WIN32
    rename_page();
#endif
    install_menu();
    if (views) install_showcase();
    return 1;
}
