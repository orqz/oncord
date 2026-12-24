// SPDX-License-Identifier: GPL-3.0-or-later
// The oncord category in the Settings sidebar: its rows and their clicks.

typedef void *(*row_fn)(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
    uint32_t selected, uint32_t danger, void *closure);
typedef void (*grow_fn)(void *entries);
typedef void (*click_fn)(void *self, void *event, void *window, void *app);
static row_fn orig_row;

// A sidebar row, made by Phoenix's own row function (see row_seen).
static void call_row(void *out, const char *id, size_t id_len, void *label, uint32_t icon,
    uint32_t selected, uint32_t danger, void *closure) {
#ifdef __APPLE__   // arm64: the entry goes where x8 says, which is what C does for a returned struct
    typedef struct {
        uint8_t b[0xa8];
    } entry;
    *(entry *)out = ((entry (*)(const char *, size_t, void *, uint32_t, uint32_t, uint32_t, void *))(void *)orig_row)(
        id, id_len, label, icon, selected, danger, closure);
#else
    orig_row(out, id, id_len, label, icon, selected, danger, closure);
#endif
}

// The sidebar is a Vec of 0xa8-byte entries, top to bottom. The first dword is the kind: 0 a row, 1 a row with
// a "New" badge, 2 a category heading, 3 a heading with no title, 7 a separator. A row has its id at +0x08 and its
// name at +0x20 (small strings, in Discord's language: never look for one) and its click, a Box<dyn Fn>, at +0x50
// (data) and +0x58 (vtable).
#define ENTRY_SIZE 0xa8
#define ENTRY_ID 0x08
#define ENTRY_NAME 0x20
#define ENTRY_CLICK 0x50
enum {
    ROW = 0,
    BADGE_ROW = 1,
    HEADING = 2,
    UNTITLED = 3,
    SEPARATOR = 7
};
struct entries {
    size_t cap;
    uint8_t *ptr;
    size_t len;
};
struct dyn_vtable {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
};

// oncord's rows. Icons go by name (the number: where it was in the builds we know). Phoenix has no
// plug, so Plugins takes a rarely used icon and the svg hook draws the plug (ui/svg.c).
static struct {
    const char *id, *label, *icon;
    uint16_t number;
} TABS[NTABS] = {
    {"oncord-general", "General", "Settings", 0x22a},
    {"oncord-plugins", "Plugins", "PuzzlePiece", 0x201},   // or PLUG_ICON, see install_plug_icon
    {"oncord-themes", "Themes", "PaintPalette", 0xffff},
    {"oncord-updater", "Updater", "Download", 0xa6},
    {"oncord-backup", "Backup & Restore", "Refresh", 0xffff},
};

// Our click has no handles to call the page setter with. So each render we copy the Connected Apps
// row's click, and ours runs that: Phoenix changes to page 19, then we turn the open page into
// oncord's. The copy is only used while the frame it came from is on screen.
static uint8_t page_click[0x100];
static int page_click_opens = PAGE_CONNECTED_APPS;   // or another page's, where Discord doesn't list that one
static click_fn page_click_call;
static struct dyn_vtable menu_vtable;   // Log Out's closure layout, our call, no drop
// The settings state's page byte, found from the sidebar's render (oncord_row_seen)
volatile uintptr_t oncord_page_byte;

// Page 16 is oncord's or Discord's own: the title above it goes with it (Phoenix drops the space).
static void name_page(int ours) {
    page_is_ours = ours;
    if (page_name) memcpy(page_name, ours ? "oncord " : "Phoenix", 7);
}

static void page_reset(void);   // page.c
static void page_left(void);
static void on_menu_click(uint64_t *tab, void *event, void *window, void *app) {
    if (!page_click_call || !oncord_page_byte || *tab >= NTABS) return;
    page_click_call(page_click, event, window, app);
    volatile uint8_t *page = (volatile uint8_t *)oncord_page_byte;
    LOG("menu: tab %d, page %d\n", (int)*tab, *page);
    if (*page != page_click_opens) return;   // that click did something else: leave it
    oncord_tab = (int)*tab;
    page_reset();
    name_page(1);
    *page = (uint8_t)our_page;
}

// Discord's own "Phoenix" row, which some accounts have. From oncord's page the open page wouldn't change, so
// it goes through another.
static struct dyn_vtable own_vtable;
static click_fn own_click;
static void on_own_click(void *self, void *event, void *window, void *app) {
    volatile uint8_t *page = (volatile uint8_t *)oncord_page_byte;
    if (page && page_is_ours && *page == our_page) *page = PAGE_CONNECTED_APPS;
    page_left();
    own_click(self, event, window, app);
}

// That row keeps its name and id while oncord's page is open. Phoenix makes both from page_name.
static void own_row(uint8_t *e) {
    struct dyn_vtable **vt = (struct dyn_vtable **)(e + ENTRY_CLICK + 8);
    if (!*vt) return;
    if (*vt != &own_vtable) {
        own_click = (click_fn)CODE((*vt)->call);
        own_vtable = **vt;
        own_vtable.call = RAW(on_own_click);
        *vt = &own_vtable;
    }
    // small strings: the length, then the text
    static const char ours[] = "\x09us-oncord", theirs[] = "\x0aus-Phoenix", name[] = "\x07Phoenix";
    if (!memcmp(e + ENTRY_ID, ours, sizeof ours - 1)) memcpy(e + ENTRY_ID, theirs, sizeof theirs - 1);
    if (!memcmp(e + ENTRY_NAME, "\x06oncord", 7)) memcpy(e + ENTRY_NAME, name, sizeof name - 1);
}

// Which page a row opens. Texts and ids change with Discord's language, so it's read from the row's click: the
// rows of all pages share one closure type, and in it only the page's number differs from row to row.
#define MIN_PAGE_ROWS 6
static const struct dyn_vtable *pages_click;   // those clicks' vtable, once found
static size_t page_at;                         // and the number's place in their data

static const struct dyn_vtable *row_click(const uint8_t *e, const uint8_t **data) {
    if (*(const uint32_t *)e != ROW && *(const uint32_t *)e != BADGE_ROW) return NULL;
    *data = *(const uint8_t *const *)(e + ENTRY_CLICK);
    const struct dyn_vtable *vt = *(const struct dyn_vtable *const *)(e + ENTRY_CLICK + 8);
    return *data && vt && vt->size && vt->size <= sizeof page_click ? vt : NULL;
}

// Is there a number at this place of every such click, each time another one? How many rows have it, or 0.
static size_t pages_at(const struct entries *v, const struct dyn_vtable *click, size_t place) {
    uint64_t seen = 0;
    size_t rows = 0;
    const uint8_t *data;
    for (size_t i = 0; i < v->len; i++) {
        if (row_click(v->ptr + i * ENTRY_SIZE, &data) != click) continue;
        if (data[place] >= 64 || seen >> data[place] & 1) return 0;
        seen |= 1ull << data[place];
        rows++;
    }
    return rows;
}

static void find_pages(const struct entries *v) {
    const uint8_t *data;
    for (size_t i = 0; i < v->len; i++) {
        const struct dyn_vtable *click = row_click(v->ptr + i * ENTRY_SIZE, &data);
        size_t places = 0, place = 0;
        for (size_t k = 0; click && k < click->size; k++)
            if (pages_at(v, click, k) >= MIN_PAGE_ROWS) places++, place = k;
        if (places != 1) continue;   // another row's click, or not what we know
        pages_click = click;
        page_at = place;
        LOG("menu: a row's page is at %zu of %zu\n", place, click->size);
        return;
    }
}

static int row_page(const uint8_t *e) {
    const uint8_t *data;
    return pages_click && row_click(e, &data) == pages_click ? data[page_at] : -1;
}

// The row whose click oncord's rows borrow: Connected Apps, or if Discord doesn't list it any more, the last of
// the others. A search leaves rows out too, and oncord's go with Connected Apps then. NULL: none.
static const uint8_t *row_to_borrow(const struct entries *v) {
    static size_t most;   // rows in the whole list (the open page's may be another kind: it unfolds)
    size_t rows = 0;
    const uint8_t *other = NULL;
    for (size_t i = 0; i < v->len; i++) {
        const uint8_t *e = v->ptr + i * ENTRY_SIZE;
        int page = row_page(e);
        if (page == PAGE_CONNECTED_APPS) return e;
        if (page < 0) continue;
        rows++;
        if (page != our_page) other = e;
    }
    if (rows > most) most = rows;
    return rows + 1 >= most ? other : NULL;
}

static unsigned rows_added, sidebars_ended;   // times oncord's rows went in, and times Log Out's row came by

static void add_entries(struct entries *v) {
    sidebars_ended++;
    if (!pages_click) find_pages(v);
    static int dumped;
    if (log_on && !dumped++)
        for (size_t i = 0; i < v->len; i++) {
            const uint8_t *e = v->ptr + i * ENTRY_SIZE;
            const char *id = "";
            size_t n = *(const uint32_t *)e <= BADGE_ROW ? smol_get(e + ENTRY_ID, &id) : 0;
            LOG("sidebar %zu: kind %u page %d id %.*s\n", i, *(const uint32_t *)e, row_page(e), (int)n, id);
        }
    const uint8_t *from = row_to_borrow(v), *data;
    page_click_call = NULL;
    if (from) {
        const struct dyn_vtable *vt = row_click(from, &data);
        memcpy(page_click, data, vt->size);
        page_click_opens = row_page(from);
        page_click_call = (click_fn)CODE(vt->call);
    }
    for (size_t i = 0; i < v->len; i++)
        if (row_page(v->ptr + i * ENTRY_SIZE) == our_page) own_row(v->ptr + i * ENTRY_SIZE);
    if (!page_click_call) return;   // no way to open our page: add no rows

    // above Billing: before the first titled heading, after the separator that ends the account
    // group
    size_t at = v->len;
    for (size_t i = 0; i < v->len; i++)
        if (*(uint32_t *)(v->ptr + i * ENTRY_SIZE) == HEADING) {
            at = i;
            break;
        }

    uint8_t add[2 + NTABS][ENTRY_SIZE] __attribute__((aligned(16)));
    memset(add, 0, sizeof add);
    // a small string at +0x08: up to 23 bytes inline after a length byte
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
            last_page == our_page && page_is_ours && oncord_tab == (int)t, 0, closure);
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
    rows_added++;
}

// After each draw of the sidebar: if oncord's rows never went in, Settings has no way to its page. Then the proxy
// hears it (core/phoenix_fit.py), and its switches on Connections come back. A search has no rows of ours either,
// but the first draws are never one.
#define DRAWS_WITHOUT_ROWS 2
static void check_rows(void) {
    static unsigned draws;
    static int missing;
    if (rows_added) {
        if (missing) fit_write(1);
        missing = 0;
        return;
    }
    if (missing || ++draws < DRAWS_WITHOUT_ROWS) return;
    missing = 1;
    const char *why = sidebars_ended ? "no_page_rows" : "no_last_row";
    fprintf(stderr, "[oncord] menu: Settings is open without oncord's rows (%s)\n", why);
    fit_write(0);
    FILE *f = fopen(requests_path, "a");
    if (!f) return;
    fprintf(f, "*%s\n", why);
    fclose(f);
}

// Log Out is the sidebar's last row: when it's built, the rest is in the Vec. Runs before Phoenix's
// row function; `out`, where that row will go, is in the sidebar render's frame.
__attribute__((used, visibility("hidden"))) void oncord_row_seen(void *out, const char *id, size_t id_len) {
    if (id_len == 9 && !memcmp(id, "us-logout", 9)) {
        if (B->logout_state) {   // the state can be a new one each time
            uint8_t *state = *(uint8_t **)((uint8_t *)out + B->logout_state);
            int reopened = oncord_page_byte != (uintptr_t)(state + B->state_page);
            oncord_page_byte = (uintptr_t)(state + B->state_page);
            int page = *(volatile uint8_t *)oncord_page_byte;
            if (page_is_ours && (page != our_page || reopened)) page_left();
            if (page != last_page) {
                LOG("settings page %d\n", page);
                last_page = page;
            }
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

#ifndef __APPLE__   // macOS: in macos/native_builds.h, with what replaces row_hook
#ifndef _WIN32      // Windows: in native_builds.h, with its addresses
static const uint8_t ROW_START[15] = {
    // push rbp, r15, r14, r12, rbx; sub rsp, 0x70; mov ebp, r9d
    0x55,
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x54,
    0x53,
    0x48,
    0x83,
    0xec,
    0x70,
    0x44,
    0x89,
    0xcd,
};
#endif
#define ROW_DETOUR row_hook
#endif

// 0 when the rows are in.
static int install_menu(void) {
    for (int i = SIDEBAR_ROW; i < NMENU; i++)
        if (!fits(B, i)) {
            fprintf(stderr, "[oncord] menu: this Phoenix build differs (function %d), no oncord category\n", i);
            return -1;
        }
    orig_row = hook(at(SIDEBAR_ROW), ROW_START, sizeof ROW_START, (void *)ROW_DETOUR);
#ifdef __APPLE__
    oncord_row_tramp = (uintptr_t)RAW(orig_row);   // where the arm64 stub goes on to
#endif
    LOG("menu: %s\n", orig_row ? "hooked the sidebar" : "couldn't hook the sidebar");
    return orig_row ? 0 : -1;
}
