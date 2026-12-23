// SPDX-License-Identifier: GPL-3.0-or-later

// The page's view of native-state.txt (core/state.c: this thread's table).
#define ui_options (state_ui()->op)
#define ui_settings (state_ui()->set)
#define ui_nsettings (state_ui()->nset)

// The tab an oncord option ("@key" line) shows on: updates on Updater, the rest on General.
static int option_tab(const struct plugin *o) {
    return !strcmp(o->name, "auto_update") || !strcmp(o->name, "test_versions") ? TAB_UPDATER : TAB_ONCORD;
}

struct rc_dyn {
    void *box, *vtable;
};   // Rc<dyn Any>: returned in two registers
typedef struct rc_dyn (*msg_rc_fn)(uint64_t *msg);
typedef void (*phx_msg_fn)(void *page, void **msg, void *cx, void *window);

static void *(*orig_phx_render)(void *page, void **cx);
static msg_rc_fn orig_msg_rc;
static phx_msg_fn orig_phx_msg, orig_phx_msg2;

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

// The message, if it's one of ours. Rc<dyn Any> is (box, vtable); the value sits
// after the box's two counters (rounded up to its alignment).
static uint64_t *our_msg(void **msg) {
    size_t *vt = msg[1];
    if (!msg[0] || (uintptr_t)vt != base + B->msg_vtable) return NULL;
    size_t align = vt[2] > 16 ? vt[2] : 16;
    uint64_t *m = (uint64_t *)((uint8_t *)msg[0] + align);
    return (uint32_t)m[0] - VIEW_MSG < 0x20000u ? m : NULL;
}

static const char *const ACTIONS[] = {"open_settings", "open_logs", "open_source", "check_updates", "apply_update",
    "restart", "open_css", "open_themes", "export_settings",
    "import_settings"};
enum {
    ACT_SETTINGS,
    ACT_LOGS,
    ACT_SOURCE,
    ACT_CHECK,
    ACT_APPLY,
    ACT_RESTART,
    ACT_CSS,
    ACT_THEMES,
    ACT_EXPORT,
    ACT_IMPORT,
    NACTIONS
};
#define NO_PROXY "oncord's proxy isn't running. Start Discord through oncord."
static long open_plugin = -1;   // the plugin whose settings show, or -1: the list
static size_t shown_plugins = SHOW_ALL;
static long editing = -1;       // the setting whose field is being typed in, or -1
static const char *edit_text = "";
static const char *open_name, *edit_plugin, *edit_key;

static void page_load(void) {
    load_state();
    const struct state_table *t = state_ui();
    if (open_plugin >= 0 && ((size_t)open_plugin >= t->npl || strcmp(t->pl[open_plugin].name, open_name))) {
        open_plugin = -1;
        for (size_t i = 0; i < t->npl; i++)
            if (!strcmp(t->pl[i].name, open_name)) open_plugin = (long)i;
    }
    if (editing >= 0 && ((size_t)editing >= t->nset || strcmp(t->set[editing].plugin, edit_plugin) || strcmp(t->set[editing].key, edit_key))) {
        editing = -1;
        for (size_t i = 0; i < t->nset; i++)
            if (!strcmp(t->set[i].plugin, edit_plugin) && !strcmp(t->set[i].key, edit_key)) editing = (long)i;
    }
}

static long long checking_since;
static int checking_apply;
static unsigned checking_gen;   // the state table's at the click
static const char *update_status(void) {
    if (checking_since) {
        if (state_ui()->gen != checking_gen)
            checking_since = 0;
        else if (oncord_now_ms() - checking_since < (checking_apply ? 120000 : 20000)) {
            if (checking_apply) return "Updating, then restarting Discord\xe2\x80\xa6";
        }
        else
            return "No answer from oncord. Restart Discord through oncord and try again.";
    }
    return nabout > 1 ? about[1] : NO_PROXY;
}

// Reads the next of a setting's choices ("value=Label|value=Label"); 0 at the end.
static int next_choice(const char **p, char *value, size_t vn, char *label, size_t ln) {
    if (!**p) return 0;
    size_t n = strcspn(*p, "|"), eq = strcspn(*p, "=");
    if (eq > n) eq = n;   // no "=": the value is its label too
    snprintf(value, vn, "%.*s", (int)eq, *p);
    whole_chars(value);
    snprintf(label, ln, "%.*s", (int)(eq < n ? n - eq - 1 : eq), *p + (eq < n ? eq + 1 : 0));
    whole_chars(label);
    *p += n + ((*p)[n] == '|');
    return 1;
}

static void take_msg(uint64_t *m) {
    size_t index = (uint32_t)m[0] - VIEW_MSG;
    size_t act = index - BUTTON_MSG;
    if (index >= BUTTON_MSG + ACT_BACK && index < BUTTON_MSG + ACT_END) {
        if (act == ACT_BACK) open_plugin = -1, editing = -1;
        else if (act >= ACT_SHOW && act < ACT_SHOW + NSHOWN) shown_plugins = act - ACT_SHOW;
        else if (act >= ACT_OPEN && act < ACT_EDIT && act - ACT_OPEN < nplugins) {
            open_plugin = (long)(act - ACT_OPEN);
            open_name = plugins[open_plugin].name;
            editing = -1;
        } else if (act >= ACT_EDIT && act < ACT_SAVE && act - ACT_EDIT < ui_nsettings) {
            const struct setting *s = &ui_settings[act - ACT_EDIT];
            int colour = !strcmp(s->type, "color"), close = colour && editing == (long)(act - ACT_EDIT);
            editing = close ? -1 : (long)(act - ACT_EDIT);
            edit_plugin = s->plugin;
            edit_key = s->key;
            edit_text = s->value;
            if (colour) colour_open();
        } else if (act >= ACT_COLOUR) {
            if (editing >= 0) colour_click((size_t)editing, act);
        } else if (act >= ACT_RESET) {
            if (act - ACT_RESET < ui_nsettings) colour_reset(act - ACT_RESET);
        } else if (act >= ACT_SAVE && act - ACT_SAVE < ui_nsettings) {
            if (editing == (long)(act - ACT_SAVE)) set_setting((size_t)editing, edit_text);
            editing = -1;
        } else if (act >= ACT_CHOICE && act < ACT_OPEN) {   // a choice: its value from the setting's choices
            size_t si = (act - ACT_CHOICE) / 16, ci = (act - ACT_CHOICE) % 16;
            const char *c = si < ui_nsettings ? ui_settings[si].choices : "";
            char value[128], label[128];
            for (size_t k = 0; next_choice(&c, value, sizeof value, label, sizeof label); k++)
                if (k == ci) {
                    if (!strcmp(ui_settings[si].plugin, COLOURS_PART)) colour_follow();   // an open picker shows the set's
                    set_setting(si, value);
                    break;
                }
        }
        return;
    }
    if (index >= SETTING && index - SETTING < ui_nsettings) {
        colour_follow();
        set_setting(index - SETTING, ((uint8_t *)m)[8] & 1 ? "1" : "0");
        return;
    }
    if (index >= BUTTON_MSG && index < BUTTON_MSG + NACTIONS) {
        FILE *f = fopen(requests_path, "a");   // the proxy does it (core/oncord.py PAGE_ACTIONS)
        if (f) {
            fprintf(f, "*%s\n", ACTIONS[index - BUTTON_MSG]);
            fclose(f);
        }
        LOG("button: %s\n", ACTIONS[index - BUTTON_MSG]);
        if (index - BUTTON_MSG == ACT_CHECK || index - BUTTON_MSG == ACT_APPLY) {
            checking_since = oncord_now_ms();
            checking_apply = index - BUTTON_MSG == ACT_APPLY;
            checking_gen = state_ui()->gen;
        }
        return;
    }
    on_toggle(&index, ((uint8_t *)m)[8], NULL, NULL);
}

static void redraw_page(void *page, void *app) {
    if (app && fits(B, APP_NOTIFY))
        ((void (*)(void *, uint32_t, uint32_t))at(APP_NOTIFY))(app, ((uint32_t *)page)[0], ((uint32_t *)page)[1]);
}

static const char *search = "";   // the Plugins search box's text

static int is_input_msg(void **msg) {
#ifdef INPUT_MSG_VTABLE_TWIN   // macOS: the type's vtable twice (see macos/native_builds.h)
    if ((uintptr_t)msg[1] == base + INPUT_MSG_VTABLE_TWIN) return 1;
#endif
    return B->input_msg_vtable && (uintptr_t)msg[1] == base + B->input_msg_vtable;
}
static long typing_in(void) {
    if (editing < 0) return -1;
    int colours = !strcmp(ui_settings[editing].plugin, COLOURS_PART);
    return (colours ? oncord_tab == TAB_THEMES : oncord_tab == TAB_PLUGINS && open_plugin >= 0) ? editing : -1;
}
static int search_msg(void **msg) {
    if (!is_input_msg(msg)) return 0;
    uint8_t *rc = msg[0];
    if (*(uint64_t *)(rc + 0x10) == 0) {
        size_t n = *(size_t *)(rc + 0x28);
        // goes to the field being edited, else the search (one field at a time takes typing)
        const char *t = intern(*(char **)(rc + 0x20), n).p;
        long i = typing_in();
        if (i < 0) search = t;
        else if (!strcmp(ui_settings[i].type, "color")) colour_typed((size_t)i, t);
        else edit_text = t;
    }
    return 1;
}

static void phx_msg_hook(void *page, void **msg, void *cx, void *window) {
    if (search_msg(msg)) {
        redraw_page(page, window);
        return;
    }
    uint64_t *m = our_msg(msg);
    if (m) {
        take_msg(m);
        redraw_page(page, window);
        return;
    }
    orig_phx_msg(page, msg, cx, window);
}

static void phx_msg2_hook(void *page, void **msg, void *cx, void *window) {
    if (is_input_msg(msg)) LOG("search text by value: not handled\n");
    uint64_t *m = our_msg(msg);
    if (m) LOG("message by value: not handled\n");   // which of the two handlers runs: see the log
    orig_phx_msg2(page, msg, cx, window);
}

// Updater: "What's new in v…" ("*" line) and its changes ("-" lines).
static void *view_whats_new(void *style) {
    node1_fn flex = (node1_fn)at(NODE_FLEX), col = (node1_fn)at(NODE_COL);
    node2_fn add = (node2_fn)at(NODE_ADD);
    void *box = NULL;
    char item[300];   // room for any line the proxy writes; a longer one is cut
    for (size_t i = 0; i < nabout; i++) {
        if (about[i][0] == '*') {
            box = ((gap_fn)at(NODE_GAP))(col(flex(((node0_fn)at(NODE_NEW))())), ((rem_fn)at(REM))(2));
            box = add(box, view_heading_as(about[i] + 1, have_looks() ? 3 : 7, style));
        } else if (about[i][0] == '-' && box) {
            snprintf(item, sizeof item, "\xe2\x80\xa2  %s", about[i] + 1);   // "•  change"
            box = add(box, view_text((node_text_fn)at(DESC_TEXT), kept(whole_chars(item)), style));
        }
    }
    return box;
}

// The plain page, a list, for a Phoenix without the card and button parts.
static void *view_page_plain(void *style) {
    page_load();
    node1_fn flex = (node1_fn)at(NODE_FLEX), col = (node1_fn)at(NODE_COL);
    node2_fn add = (node2_fn)at(NODE_ADD);
    gap_fn gap = (gap_fn)at(NODE_GAP);
    rem_fn rem = (rem_fn)at(REM);
    static char line[512];   // text is kept by pointer and painted later: not on our stack

    void *head = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(2));
    static const char *TITLES[] = {"oncord", "Plugins", "Themes", "Updater", "Backup & Restore"};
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
#define SECTION(node) \
    do { \
        void *d_ = view_divider(style); \
        if (d_) page = add(page, d_); \
        page = add(page, (node)); \
    } while (0)
    size_t cap = oncord_tab == TAB_PLUGINS ? nplugins : noptions, n = 0;
    void **rows = cap ? malloc(cap * sizeof *rows) : NULL;
    if (!rows) cap = 0;
    if (oncord_tab == TAB_PLUGINS)
        for (size_t i = 0; i < cap && n < max_rows; i++) {
            struct plugin p = plugins[i];
            if (fit_note(&p)) p.desc = fit_note(&p);
            rows[n++] = view_switch(&p, i, style);
        }
    else
        for (size_t i = 0; i < cap && n < max_rows; i++)
            if (option_tab(&ui_options[i]) == oncord_tab) rows[n++] = view_switch(&ui_options[i], OPTION + i, style);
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
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), "Plugins run in oncord's proxy, between Phoenix and Discord; this menu is drawn inside Phoenix with "
                                                              "Discord's own parts.",
                           style));
        snprintf(line, sizeof line, "Settings: %ssettings.json", oncord_dir);
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), kept(whole_chars(line)), style));
        snprintf(line, sizeof line, "Logs: %s", logs_dir);
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), kept(whole_chars(line)), style));
        sec = add(sec, view_text((node_text_fn)at(DESC_TEXT), "Source: github.com/orqz/oncord", style));
        SECTION(sec);
    }
#undef SECTION
    return page;
}

// The tabs, in Discord's own parts

// A row of buttons, left to right.
static void *view_buttons(void **b, size_t n) {
    void *r = GAP(DO(FLEX_WRAP, ROW(NEW())), 8);
    for (size_t i = 0; i < n; i++)
        if (b[i]) r = ADD(r, b[i]);
    return r;
}

// A list with a hanging indent: "•" and the text beside it, so wrapped lines line up.
static void *view_bullet(const char *s, void *style) {
    void *r = GAP(DO(ITEMS_START, ROW(NEW())), 8);
    r = ADD(r, DO(FLEX_NONE, DESC("\xe2\x80\xa2")));
    return ADD(r, F(MIN_W, DO(FLEX_1, DESC(s)), 0));
}

// One tab's oncord switches, in Discord's group.
static void *view_options(int tab, void *style) {
    void *rows[16];
    size_t n = 0;
    for (size_t i = 0; i < noptions && n < 16; i++)
        if (option_tab(&ui_options[i]) == tab) rows[n++] = view_switch(&ui_options[i], OPTION + i, style);
    return n ? view_group(rows, n) : NULL;
}

static void *view_check_button(const char *id, int variant, void *style) {
    int busy = checking_since && !checking_apply && oncord_now_ms() - checking_since < 20000;
    return view_button(id, busy ? "Checking\xe2\x80\xa6" : "Check for Updates", variant, "Refresh", ACT_CHECK, style);
}

#define BANNER_HEIGHT 128.0f
#define BUNNY_EMPTY 74.0f   // nothing is drawn in the left of its picture
#define BANNER_CLOUDS 16    // tiles: wider than the page gets, with the drift
#define CLOUDS_TURN 600.0f   // px until the clouds turn around

static float clouds_drift(void) {
    static long long last;
    static float px;
    long long now = oncord_now_ms(), ms = now - last;
    last = now;
    if (ms > 0 && ms <= 100) px += (float)ms * 0.01f;
    if (px >= 2 * CLOUDS_TURN) px -= 2 * CLOUDS_TURN;
    return px < CLOUDS_TURN ? px : 2 * CLOUDS_TURN - px;
}

static void *view_banner(const char *count, void *style) {
    static const char *const clouds[] = {CLOUD_PICTURES}, *const big_bunny[] = {BUNNY_PICTURES};
    const char *name = nabout ? about[0] : "oncord", *what = "A client mod for Discord Phoenix, the native Discord app";
    void *intro = GAP(COL(NEW()), 4);
    // no bigger than at 100 %, to leave zoomed text its room
    float zoom = ZOOMED(1), side = zoom > 1 ? 96 / zoom : 96;
    void *logo = have_looks() && fits(B, NODE_MARGIN_LEFT) ? view_picture(LOGO_PICTURE, side, 1) : NULL;
    if (!logo) {
        void *card = DO(ITEMS_CENTER, GAP(DO(FLEX_ROW, view_card(ACCENT_BG, ACCENT_EDGE, style)), 16));
        logo = view_logo();
        if (logo) card = ADD(card, logo);
        intro = ADD(DO(FLEX_1, intro), view_text((node_text_fn)at(TITLE_TEXT), name, style));
        return ADD(card, ADD(ADD(intro, DESC(what)), DESC(count)));
    }
    void *word = DO(FLEX_NONE, ROW(NEW())), *title = GAP(DO(FLEX_WRAP, DO(ITEMS_CENTER, ROW(NEW()))), 10);
    word = ADD(word, DO(FLEX_NONE, view_coloured(TITLE_TEXT, "on", MOONLIT, style)));
    title = ADD(title, ADD(word, DO(FLEX_NONE, view_coloured(TITLE_TEXT, "cord", BLURPLE, style))));
    if (!strncmp(name, "oncord ", 7)) title = ADD(title, DO(FLEX_NONE, view_coloured(TITLE_TEXT, name + 7, MOONLIT_FAINT, style)));
    intro = ADD(intro, title);
    intro = ADD(intro, view_coloured(DESC_TEXT, what, MOONLIT_FAINT, style));
    intro = ADD(intro, view_coloured(DESC_TEXT, count, MOONLIT_FAINT, style));

    void *sky = DO(FLEX_NONE, ROW(NEW())), *bunny = DO(FLEX_NONE, ROW(NEW()));
    for (int i = 0; i < BANNER_CLOUDS; i++) sky = ADD(sky, view_picture(clouds[i % 4], BANNER_HEIGHT, 0));
    for (int i = 0; i < 2; i++) bunny = ADD(bunny, view_picture(big_bunny[i], BANNER_HEIGHT, 0));
    void *room = DO(OVERFLOW_HIDDEN, DO(FLEX_WRAP, DO(FLEX_1, F(SIZE, ROW(NEW()), ZOOMED(BANNER_HEIGHT)))));
    room = ADD(ADD(room, DO(FLEX_1, NEW())), bunny);
    void *right = ADD(DO(FLEX_1, ROW(NEW())), F(NODE_MARGIN_LEFT, room, -ZOOMED(BUNNY_EMPTY)));
    void *front = DO(ITEMS_CENTER, DO(FLEX_1, ROW(NEW())));
    front = ADD(front, DO(FLEX_NONE, F(NODE_MARGIN_LEFT, F(PAD, ADD(NEW(), logo), 8), 8)));
    front = ADD(ADD(front, F(NODE_MARGIN_LEFT, intro, 12)), right);
    void *card = DO(OVERFLOW_HIDDEN, F(ROUNDED, U(BG, ROW(NEW()), NIGHT), 8));
    float drift = ZOOMED(clouds_drift());
    void *back = DO(FLEX_NONE, ADD(ADD(COL(NEW()), DO(FLEX_1, NEW())), F(NODE_MARGIN_LEFT, sky, -drift)));
    return ADD(ADD(card, back), F(NODE_MARGIN_LEFT, front, drift - ZOOMED(BANNER_CLOUDS * BANNER_HEIGHT)));
}

static void *view_tab_oncord(void *style, size_t on) {
    void *page = GAP(COL(NEW()), 24);
    char line[96];
    snprintf(line, sizeof line, "%zu plugins, %zu on", nplugins, on);
    page = ADD(page, view_banner(ui_str(nplugins ? line : NO_PROXY), style));
    void *acts[] = {
        view_button("oncord-open-css", "Edit CSS File", GREY, "PaintPalette", ACT_CSS, style),
        view_button("oncord-restart", "Restart Discord", GREY, "Refresh", ACT_RESTART, style),
        view_button("oncord-open-source", "View on GitHub", GREY, "LinkExternalMedium", ACT_SOURCE, style),
        view_button("oncord-open-settings", "Settings Folder", GREY, "Folder", ACT_SETTINGS, style),
        view_button("oncord-open-logs", "Logs Folder", GREY, "File", ACT_LOGS, style),
    };
    void *box = ADD(F(PAD, view_card(CARD, 0, style), 8), view_buttons(acts, 5));
    page = ADD(page, view_section("Quick Actions", NULL, box, style));
    void *opts = view_options(TAB_ONCORD, style);
    return opts ? view_next(page, view_section("Settings", NULL, opts, style), style) : page;
}

static void *view_input_raw(const char *id, const char *value, const char *placeholder, void *style);
static void *view_input(const char *id, const char *value, const char *placeholder, void *style) {
    void *in = view_input_raw(id, value, placeholder, style);
    return in ? ADD(DO(OVERFLOW_HIDDEN, ROW(NEW())), DO(FLEX_1, in)) : NULL;
}
static void *view_input_raw(const char *id, const char *value, const char *placeholder, void *style) {
    if (!fits(B, INPUT_NEW) || !fits(B, INPUT_RENDER) || !fits(B, INPUT_NODE) || !B->input_msg_vtable) return NULL;
    static uint8_t in[0x480] __attribute__((aligned(16))), r[0x480] __attribute__((aligned(16))),
        c[0x480] __attribute__((aligned(16)));
    struct {
        size_t cap;
        const char *p;
        size_t n;
    } v = {0, value, strlen(value)};   // cap 0: never freed
    CALL_OUT((void (*)(void *, const char *, size_t, void *))at(INPUT_NEW), in, id, strlen(id), &v);
    text(in + INPUT_PLACEHOLDER, placeholder);
    in[INPUT_FLAGS] = in[INPUT_FLAGS + 1] = in[INPUT_FLAGS + 2] = in[INPUT_FLAGS + 3] = in[INPUT_FLAG5] = 1;   // as the sign-in form sets them
    in[INPUT_MODE2] = 0;
    in[INPUT_MODE] = 2;
    *(uint64_t *)(in + INPUT_KIND) = 2;
    memset(in + INPUT_KIND + 8, 0, 0x18);
    CALL_OUT((void (*)(void *, void *))at(INPUT_RENDER), r, in);
    memcpy(c, r, INPUT_RENDERED);
    memcpy(c + INPUT_RENDERED, r + INPUT_ID + 0x18, 0x1d8);
    memcpy(c + INPUT_NODE_ID, r + INPUT_ID, 0x18);                     // its id
    *(void **)(c + INPUT_NODE_STYLE) = style;
    return ((void *(*)(void *))at(INPUT_NODE))(c);
}

static int plugin_matches(const struct plugin *p) {
    if (shown_plugins != SHOW_ALL && p->on != (shown_plugins == SHOW_ON)) return 0;
    return !search[0] || matches(p->label, search) || matches(p->name, search) || matches(p->desc, search) ||
        matches(p->category, search);
}

static int has_settings(const struct plugin *p) {
    for (size_t i = 0; i < ui_nsettings; i++)
        if (!strcmp(ui_settings[i].plugin, p->name)) return 1;
    return 0;
}

enum {
    CARD_LABEL_STYLE = 3,
    SWITCH_W = 24 + 48,
    SWITCH_H = 24,
    SWITCH_TOP = 8
};
static void *view_bare_switch(struct plugin p, const char *id, size_t index, void *style) {
    p.label = p.desc = "";
    p.id = ui_str(id);
    void *in = ADD(DO(ITEMS_START, ROW(NEW())), view_switch(&p, index, style));
    in = F(MIN_W, DO(FLEX_NONE, F(SIZE, in, SWITCH_H + 2 * SWITCH_TOP)), SWITCH_W);
    void *out = ((node2_fn)at(NODE_ADD))(DO(ITEMS_CENTER, ROW(NEW())), in);   // not ADD, which would let it shrink
    return F(MIN_W, DO(FLEX_NONE, F(SIZE, out, SWITCH_H)), SWITCH_W);
}

static void *view_switch_card(const char *name, const char *desc, void *button, void *sw, void *style) {
    void *top = DO(ITEMS_CENTER, ROW(NEW()));
    top = ADD(top, F(MIN_W, DO(FLEX_1, view_heading_as(name, CARD_LABEL_STYLE, style)), 0));
    if (button) top = ADD(top, DO(FLEX_NONE, button));
    if (sw) top = ((node2_fn)at(NODE_ADD))(top, sw);
    void *card = ADD(F(PAD, view_card(CARD, 0, style), 16), top);
    return desc[0] ? ADD(card, DESC(desc)) : card;
}

static void *view_plugin_card(size_t i, void *style) {
    struct plugin *p = &plugins[i];
    void *cog = NULL;
    char id[96];
    const char *note = fit_note(p);
    if (has_settings(p) && !is_off(p)) {
        snprintf(id, sizeof id, "oncord-settings-%s", p->name);
        cog = view_button_sized(SMALL, ui_str(id), "", BARE, "Settings", ACT_OPEN + (int)i, style);
    }
    snprintf(id, sizeof id, "oncord-switch-%s", p->name);
    void *sw = is_off(p) ? NULL : view_bare_switch(*p, id, i, style);
    void *card = view_switch_card(p->label, p->desc, cog, sw, style);
    return note ? ADD(card, view_coloured(DESC_TEXT, note, WARN_EDGE | 0xff, style)) : card;
}

static void *view_bar(const char *line, void *button, void *style) {
    void *r = GAP(DO(ITEMS_CENTER, ROW(NEW())), 16);
    r = ADD(r, F(MIN_W, DO(FLEX_1, DESC(ui_str(line))), 0));
    return ADD(F(PAD, view_card(ACCENT_BG, ACCENT_EDGE, style), 12), ADD(r, DO(FLEX_NONE, button)));
}

static void *view_restart_bar(void *style) {
    size_t n = restart_pending();
    if (!n) return NULL;
    char line[96];
    snprintf(line, sizeof line, n == 1 ? "Restart Discord to apply %zu change" : "Restart Discord to apply %zu changes", n);
    return view_bar(line, view_button("oncord-restart-now", "Restart", BLUE, NULL, ACT_RESTART, style), style);
}

static void *view_plugin_settings(size_t pi, void *style) {
    struct plugin *p = &plugins[pi];
    void *page = GAP(COL(NEW()), 24);
    void *back = view_button("oncord-back", "Back to Plugins", 1, "ArrowSmallLeft", ACT_BACK, style);
    page = ADD(page, ADD(DO(ITEMS_START, COL(NEW())), back));   // the button its own width
    void *bar = view_restart_bar(style);
    if (bar) page = ADD(page, bar);
    void *rows[24];
    size_t n = 0;
    struct plugin self = *p;   // its own switch, under its name: "Enabled" and what it does
    self.label = "Enabled";
    rows[n++] = view_switch(&self, pi, style);
    for (size_t i = 0; i < ui_nsettings && n < 24; i++) {
        struct setting *s = &ui_settings[i];
        if (strcmp(s->plugin, p->name)) continue;
        if (!strcmp(s->type, "bool")) {
            struct plugin as = {.name = s->key, .desc = s->desc, .label = s->label, .category = "", .on = s->value[0] == '1'};
            char id[128];
            snprintf(id, sizeof id, "oncord-setting-%s-%s", s->plugin, s->key);
            as.id = ui_str(id);
            rows[n++] = view_switch(&as, SETTING + i, style);
            continue;
        }
        if (!strcmp(s->type, "color")) {
            rows[n++] = view_colour_setting(i, style);
            continue;
        }
        void *r = ADD(GAP(COL(NEW()), 8), NEW());   // the empty node: a step down from the row above
        void *words = GAP(COL(NEW()), 2);
        words = ADD(words, view_heading_as(s->label, SUBHEADING_STYLE, style));
        if (s->desc[0]) words = ADD(words, DESC(s->desc));
        r = ADD(r, words);
        if (!strcmp(s->type, "select") && s->choices[0] && i < (ACT_OPEN - ACT_CHOICE) / 16) {
            void *b[12];
            size_t nb = 0;
            const char *c = s->choices;
            char value[128], label[128];
            while (nb < 12 && next_choice(&c, value, sizeof value, label, sizeof label)) {
                char id[160];
                snprintf(id, sizeof id, "oncord-choice-%zu-%zu", i, nb);
                b[nb] = view_button(ui_str(id), ui_str(label), !strcmp(value, s->value) ? 0 : 1, NULL,
                    ACT_CHOICE + (int)(i * 16 + nb), style);
                nb++;
            }
            r = ADD(r, view_buttons(b, nb));
        } else {
            char id[128];
            snprintf(id, sizeof id, "oncord-field-%s-%s", s->plugin, s->key);
            // the value as text, and Edit; while editing, a field (the one that takes typing) and Save
            int mine = editing == (long)i;
            void *field = mine ? view_input(ui_str(id), edit_text, "", style) : NULL;
            void *line = GAP(DO(ITEMS_CENTER, ROW(NEW())), 8);
            line = ADD(line, F(MIN_W, DO(FLEX_1, field ? field : DESC(s->value[0] ? s->value : "Not set")), 0));
            snprintf(id, sizeof id, "oncord-field-button-%s-%s", s->plugin, s->key);
            if (mine && !field) editing = -1;   // no text field in this build: Edit does nothing
            else line = ADD(line, DO(FLEX_NONE, view_button(ui_str(id), mine ? "Save" : "Edit", mine ? 0 : 1, NULL, (mine ? ACT_SAVE : ACT_EDIT) + (int)i, style)));
            r = ADD(r, line);
        }
        rows[n++] = r;
    }
    return ADD(page, view_section(p->label, NULL, view_group(rows, n), style));
}

static void *view_tab_plugins(void *style, size_t on) {
    if (open_plugin >= 0 && (size_t)open_plugin < nplugins) return view_plugin_settings((size_t)open_plugin, style);
    void *page = GAP(COL(NEW()), 24);
    if (!nplugins) return ADD(page, DESC(NO_PROXY));
    void *bar = view_restart_bar(style);
    if (bar) page = ADD(page, bar);
    char line[160];
    snprintf(line, sizeof line, "%zu of %zu plugins are on", on, nplugins);
    page = ADD(page, view_note(CARD, 0, "Plugin Management", (const char *const[]){"Switch on what you like. A cog opens a plugin's own settings.", ui_str(line), NULL}, style));
    void *head = GAP(COL(NEW()), 8);
    void *box = view_input("oncord-plugin-search", search, "Search plugins", style);
    if (box) head = ADD(head, box);
    static const char *const SHOWN[NSHOWN] = {"All", "On", "Off"};
    static const char *const SHOWN_ID[NSHOWN] = {"oncord-show-all", "oncord-show-on", "oncord-show-off"};
    void *pick[NSHOWN];
    for (size_t k = 0; k < NSHOWN; k++)
        pick[k] = view_button_sized(MEDIUM, SHOWN_ID[k], SHOWN[k], k == shown_plugins ? BLUE : GREY, NULL,
            ACT_SHOW + (int)k, style);
    head = ADD(head, view_grid(pick, NSHOWN, NSHOWN, 8));
    size_t n = nplugins < max_rows ? nplugins : max_rows, shown = 0;
    for (size_t i = 0; i < nplugins; i++) shown += plugin_matches(&plugins[i]);
    if (!shown) head = ADD(head, DESC(search[0] ? "No plugins match your search" : "No plugins here"));
    page = ADD(page, view_section("Filters", NULL, head, style));
    void **rows = malloc(n * sizeof *rows);
    if (!rows) return page;
    static const char *const ORDER[] = {"Chat", "Appearance", "Privacy", "Voice", "Servers & Members",
        "Profiles", "Utility", "Developer"};
    const char *cats[40];
    size_t ncats = 0;
    for (size_t k = 0; k < sizeof ORDER / sizeof *ORDER; k++) cats[ncats++] = ORDER[k];
    for (size_t i = 0; i < n && ncats < 39; i++) {
        int seen = !plugins[i].category[0];
        for (size_t k = 0; k < ncats && !seen; k++) seen = !strcmp(cats[k], plugins[i].category);
        if (!seen) cats[ncats++] = plugins[i].category;
    }
    cats[ncats++] = "";
    int grouped = 0;
    for (size_t i = 0; i < n && !grouped; i++) grouped = plugins[i].category[0] != 0;
    for (size_t c = 0; c < ncats; c++) {
        size_t m = 0;
        for (size_t i = 0; i < n; i++)
            if (!strcmp(plugins[i].category, cats[c]) && plugin_matches(&plugins[i])) rows[m++] = view_plugin_card(i, style);
        if (!m) continue;
        void *group = view_grid(rows, m, 2, 12);
        page = ADD(page, grouped ? view_section(cats[c][0] ? cats[c] : "Other", NULL, group, style) : group);
    }
    free(rows);
    return page;
}

static const char *page_value(const char *part, const char *key) {
    for (size_t i = 0; i < ui_nsettings; i++)
        if (!strcmp(ui_settings[i].plugin, part) && !strcmp(ui_settings[i].key, key)) return ui_settings[i].value;
    return "";
}

static void *view_tab_themes(void *style) {
    void *page = GAP(COL(NEW()), 24);
    if (!nplugins) return ADD(page, DESC(NO_PROXY));
    if (is_unfit("QuickCSS"))
        page = ADD(page, view_note(WARN_BG, WARN_EDGE, "Colours and themes are off with this Discord version", (const char *const[]){"They come back with an oncord update.", NULL}, style));
    void *colours = view_colours(style);
    if (colours) page = ADD(page, colours);
    page = ADD(page, view_note(CARD, 0, "How themes work", (const char *const[]){"Put .css theme files in the themes folder and switch them on here.", "Discord's new app only takes a theme's colours. Its fonts, pictures and layout are left out.", NULL}, style));
    void *acts[] = {
        view_button("oncord-open-themes", "Themes Folder", GREY, "Folder", ACT_THEMES, style),
        view_button("oncord-themes-css", "Edit CSS File", GREY, "PaintPalette", ACT_CSS, style),
    };
    page = ADD(page, ADD(F(PAD, view_card(CARD, 0, style), 8), view_buttons(acts, 2)));
    void *cards[64];
    size_t n = 0;
    for (size_t i = 0; i < ui_nsettings && n < 64; i++) {
        struct setting *s = &ui_settings[i];
        if (strcmp(s->plugin, "~themes") || strcmp(s->type, "bool")) continue;
        char id[256];   // (a file name is at most 200 bytes, core/themes.py)
        snprintf(id, sizeof id, "oncord-theme-%s", s->key);
        struct plugin sw = {.name = s->key, .category = "", .on = s->value[0] == '1'};
        cards[n++] = view_switch_card(s->label, s->desc, NULL, view_bare_switch(sw, id, SETTING + i, style), style);
    }
    void *list = n ? view_grid(cards, n, 2, 12) : DESC("No themes yet");
    return view_next(page, view_section("Your Themes", NULL, list, style), style);
}

static void *view_tab_updater(void *style) {
    void *page = GAP(COL(NEW()), 24);
    char build[64];
    snprintf(build, sizeof build, "Running in Discord Phoenix %s", B->version);
    page = ADD(page, view_note(ACCENT_BG, ACCENT_EDGE, nabout ? about[0] : "oncord", (const char *const[]){update_status(), ui_str(build), NULL}, style));
    int can_apply = 0;
    for (size_t i = 0; i < nabout; i++) can_apply |= !strcmp(about[i], "!apply");
    void *b[2] = {NULL, NULL};
    if (can_apply) b[0] = view_button("oncord-apply-update", "Restart to Update", BLUE, "Download", ACT_APPLY, style);
    b[1] = view_check_button("oncord-check-now", can_apply ? GREY : BLUE, style);
    page = ADD(page, view_buttons(b, 2));
    void *opts = view_options(TAB_UPDATER, style);
    if (opts) page = view_next(page, view_section("Settings", NULL, opts, style), style);
    const char *title = NULL;
    void *list = NULL;
    size_t k = 0;
    for (size_t i = 0; i < nabout && k < 24; i++) {
        if (about[i][0] == '*') {
            if (title) break;
            title = about[i] + 1;
            list = GAP(COL(NEW()), 6);
        } else if (about[i][0] == '-' && title) {
            list = ADD(list, view_bullet(about[i] + 1, style));
            k++;
        }
    }
    return list ? view_next(page, view_section(title, NULL, list, style), style) : page;
}

// Backup & Restore: saves your settings to a file, and restores them from one.
static void *view_tab_backup(void *style) {
    void *page = GAP(COL(NEW()), 24);
    if (!nplugins) return ADD(page, DESC(NO_PROXY));
    page = ADD(page, view_note(WARN_BG, WARN_EDGE, "Restoring replaces your settings", (const char *const[]){"A copy of what you have now is kept in the settings folder first.", NULL}, style));
    void *in = GAP(COL(NEW()), 6);
    in = ADD(in, view_bullet("Which plugins are on, and their settings", style));
    in = ADD(in, view_bullet("Your colours and CSS file", style));
    in = ADD(in, view_bullet("Your themes", style));
    const char *left_out = page_value("~backup", "left_out");
    if (left_out[0]) in = ADD(in, DESC(left_out));
    page = ADD(page, view_section("What a backup holds", NULL, in, style));
    void *b[] = {
        view_button("oncord-export", "Save a Backup", BLUE, "Download", ACT_EXPORT, style),
        view_button("oncord-import", "Restore a Backup", GREY, "Refresh", ACT_IMPORT, style),
    };
    page = ADD(page, view_buttons(b, 2));
    const char *said = page_value("~backup", "status");   // how the last one went
    return said[0] ? ADD(page, DESC(said)) : page;
}

static void *view_page_styled(void *style) {
    if (!have_looks()) return view_page_plain(style);
    page_load();
    size_t on = 0;
    for (size_t i = 0; i < nplugins; i++) on += plugins[i].on;
    void *page = oncord_tab == TAB_PLUGINS ? view_tab_plugins(style, on)
        : oncord_tab == TAB_THEMES         ? view_tab_themes(style)
        : oncord_tab == TAB_UPDATER        ? view_tab_updater(style)
        : oncord_tab == TAB_BACKUP         ? view_tab_backup(style)
                                           : view_tab_oncord(style, on);
    return F(MIN_W, page, 0);   // as wide as where it's put, never as wide as its widest part
}

static void *view_page(void *cx) {
    return view_page_styled(theme_style(cx));
}

static void keep_drifting(void **cx);   // ui/drift.c

static int oncord_is_open(void) {
    return oncord_page_byte && oncord_tab >= 0 && *(volatile uint8_t *)oncord_page_byte == our_page;
}

static void *phx_render_hook(void *page, void **cx) {
    if (oncord_is_open()) {
        if (oncord_tab == TAB_ONCORD || colours_settling()) keep_drifting(cx);
        return view_page(*cx);
    }
    return orig_phx_render(page, cx);
}

typedef void *(*page_scroll_fn)(const char *id, size_t id_len, void *node, uint32_t bar);
static page_scroll_fn orig_page_scroll;

static void *page_scroll_hook(const char *id, size_t id_len, void *node, uint32_t bar) {
    if (oncord_is_open()) {
        id = oncord_tab == TAB_PLUGINS && open_plugin >= 0 ? "oncord-plugin" : TABS[oncord_tab].id;
        id_len = strlen(id);
    }
    return orig_page_scroll(id, id_len, node, bar);
}

static void install_page_scroll(void) {
    if (fits(B, PAGE_SCROLL))
        orig_page_scroll = (page_scroll_fn)hook(at(PAGE_SCROLL), PAGE_SCROLL_START, sizeof PAGE_SCROLL_START, (void *)page_scroll_hook);
    if (!orig_page_scroll) LOG("native page: its tabs don't open at the top\n");
}

static uint32_t page_selected(uint32_t page) {
    uint8_t p = page & 0xff;
    if (p == our_page) return 0xff;
    return (p & 0x1c) == 4 ? 1 : p;
}

#if !defined(__APPLE__) && !defined(_WIN32)   // macOS, Windows: in their native_builds.h
static const uint8_t PHX_RENDER_START[17] = {
    // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x7e8
    0x55,
    0x41,
    0x57,
    0x41,
    0x56,
    0x41,
    0x55,
    0x41,
    0x54,
    0x53,
    0x48,
    0x81,
    0xec,
    0xe8,
    0x07,
    0x00,
    0x00,
};
static const uint8_t PHX_MSG_START[14] = {
    // push r15, r14, r12, rbx; sub rsp, 0x18; mov rbx, rcx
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
    0x18,
    0x48,
    0x89,
    0xcb,
};
static const uint8_t PHX_MSG2_START[15] = {
    // push r15, r14, rbx; sub rsp, 0x20; mov r14, rcx; mov r15, rdx
    0x41,
    0x57,
    0x41,
    0x56,
    0x53,
    0x48,
    0x83,
    0xec,
    0x20,
    0x49,
    0x89,
    0xce,
    0x49,
    0x89,
    0xd7,
};
static const uint8_t MSG_RC_START[16] = {
    // push r14, rbx; sub rsp, 0x48; mov eax, 1; mov [rsp], rax
    0x41,
    0x56,
    0x53,
    0x48,
    0x83,
    0xec,
    0x48,
    0xb8,
    0x01,
    0x00,
    0x00,
    0x00,
    0x48,
    0x89,
    0x04,
    0x24,
};
#endif

// Hooks for the page where settings pages are views (2.0.101989 on).
static int install_view_page(void) {
    static const int need[] = {TRANSLATE, RUST_ALLOC, PAGE_SELECTED, THEME};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return -1;
    for (int i = PHX_RENDER; i < NVIEW; i++)
        if (!fits(B, i)) return -1;
    // All or nothing: also look at what is hooked later, the sidebar's rows too (install_menu).
    for (int i = SIDEBAR_ROW; i < NMENU; i++)
        if (!fits(B, i)) return -1;
    static const struct {
        int fn;
        const uint8_t *start;
        size_t n;
    } hooked[] = {
        {MSG_RC, MSG_RC_START, sizeof MSG_RC_START},
        {PHX_MSG, PHX_MSG_START, sizeof PHX_MSG_START},
        {PHX_MSG2, PHX_MSG2_START, sizeof PHX_MSG2_START},
        {PHX_RENDER, PHX_RENDER_START, sizeof PHX_RENDER_START},
        {SIDEBAR_ROW, ROW_START, sizeof ROW_START},
    };
    for (size_t i = 0; i < sizeof hooked / sizeof *hooked; i++)
        if (memcmp((const uint8_t *)(base + FN[hooked[i].fn].addr), hooked[i].start, hooked[i].n)) return -1;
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
