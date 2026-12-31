// SPDX-License-Identifier: GPL-3.0-or-later

#define ui_options (state_ui()->op)
#define ui_settings (state_ui()->set)
#define ui_nsettings (state_ui()->nset)

static int option_tab(const struct plugin *o) {
    return !strcmp(o->name, "auto_update") || !strcmp(o->name, "test_versions") ? TAB_UPDATER : TAB_ONCORD;
}

// The page takes the number of the Phoenix page, which has no sidebar row: PhoenixPage::render
// returns our nodes. A switch is the System page's, whose click is a SystemMsg (variant 4, the new
// value). The MSG_RC hook gives ours variant VIEW_MSG + index, and the hook on PhoenixPage's
// handler takes those before it sees them.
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

// Rc<dyn Any> is (box, vtable); the value sits after the box's two counters (rounded up to its
// alignment).
static uint64_t *our_msg(void **msg) {
    size_t *vt = msg[1];
    if (!msg[0] || (uintptr_t)vt != base + B->msg_vtable) return NULL;
    size_t align = vt[2] > 16 ? vt[2] : 16;
    uint64_t *m = (uint64_t *)((uint8_t *)msg[0] + align);
    // a u32; the word after it is padding and can be anything
    return (uint32_t)m[0] - VIEW_MSG < 0x20000u ? m : NULL;
}

static const char *const ACTIONS[] = {"open_settings", "open_logs", "open_source", "check_updates", "apply_update",
    "restart", "open_css", "open_themes", "export_settings",
    "import_settings", "try_again", "open_releases", "open_chat", "open_plugins", "open_guide", "allow_plugins",
    "copy_plugins", "copy_theme", "paste_theme", "undo_theme"};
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
    ACT_AGAIN,
    ACT_RELEASES,
    ACT_CHAT,
    ACT_PLUGINS,
    ACT_GUIDE,
    ACT_ALLOW,
    ACT_COPY,
    ACT_COPY_THEME,
    ACT_PASTE_THEME,
    ACT_UNDO_THEME,
    NACTIONS
};
#define NO_PROXY "oncord's proxy isn't running. Start Discord through oncord."
static long open_plugin = -1;   // the plugin whose settings show, or -1: the list
static size_t shown_plugins = SHOW_ALL;
#define MAX_TYPES 40
static const char *types[MAX_TYPES];
static size_t ntypes;
static const char *shown_type = "";   // "": all
#define OWN_TYPE "Your plugins"       // the type of the user's own (core/own_plugins.py)
static long editing = -1;       // the setting whose field is being typed in, or -1
static long pick_open = -1;     // the picker setting whose bot list is open, or -1
static const char *edit_text = "";
// What those two numbers stand for: the proxy may write a table with other plugins while a field is
// open, and Save must not go to another one.
static const char *open_name, *edit_plugin, *edit_key;
static int all_news;

static const char *search = "";
static const char *asking = "";   // the risky plugin whose question shows; it stays off meanwhile
static int asks_plainly;          // drawn by view_page_plain, which has no buttons: a second click is the yes

// The plugin's "%~risk" line, whose label is the risk and whose value is 1 once somebody said yes;
// or -1.
static long risk_line(const char *name) {
    for (size_t i = 0; i < ui_nsettings; i++)
        if (!strcmp(ui_settings[i].plugin, "~risk") && !strcmp(ui_settings[i].key, name)) return (long)i;
    return -1;
}

static void risk_answer(int yes) {
    const char *name = asking;
    asking = "";
    long risk = risk_line(name);
    for (size_t i = 0; yes && risk >= 0 && i < nplugins; i++)
        if (!strcmp(plugins[i].name, name)) {
            set_setting((size_t)risk, "1");
            on_toggle(&i, 1, NULL, NULL);
            return;
        }
}

// 1: the switch stays off for now.
static int risk_asks(size_t index, int on) {
    if (index >= nplugins) return 0;
    const char *name = plugins[index].name;
    long i = risk_line(name);
    if (!on || i < 0 || ui_settings[i].value[0] == '1') return 0;
    if (asks_plainly && !strcmp(asking, name)) risk_answer(1);
    else asking = name;
    return 1;
}

static void page_reset(void) {
    open_plugin = -1;
    asking = "";
    editing = -1;
    pick_open = -1;
    edit_text = "";
    all_news = 0;
    if (colour_part_first < 2) colour_part_first = 0;
    else if (oncord_tab == TAB_THEMES) colour_part_first = 1;
    sky_wake();
}

static void page_left(void) {
    name_page(0);
    search = shown_type = asking = "";
    pick_open = -1;
}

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

// From the click until the state file changes; a download has longer.
static long long checking_since;
static int checking_apply;
static unsigned checking_gen;
enum {
    UPDATE_IDLE,
    UPDATE_CHECKS,
    UPDATE_INSTALLS,
    UPDATE_SILENT
};
static int update_wait(void) {
    if (!checking_since) return UPDATE_IDLE;
    if (state_ui()->gen != checking_gen) {
        checking_since = 0;
        return UPDATE_IDLE;
    }
    if (oncord_now_ms() - checking_since >= (checking_apply ? 120000 : 20000)) return UPDATE_SILENT;
    return checking_apply ? UPDATE_INSTALLS : UPDATE_CHECKS;
}

static int next_choice(const char **p, char *value, size_t vn, char *label, size_t ln) {
    if (!**p) return 0;
    size_t n = strcspn(*p, "|"), eq = strcspn(*p, "=");
    if (eq > n) eq = n;
    snprintf(value, vn, "%.*s", (int)eq, *p);
    whole_chars(value);
    snprintf(label, ln, "%.*s", (int)(eq < n ? n - eq - 1 : eq), *p + (eq < n ? eq + 1 : 0));
    whole_chars(label);
    *p += n + ((*p)[n] == '|');
    return 1;
}

#define PICK_STRIDE 64

static int next_pick(const char **p, char *value, size_t vn, char *label, size_t ln, char *icon, size_t in) {
    if (!**p) return 0;
    const char *s = *p;
    size_t n = strcspn(s, "|");
    const char *end = s + n, *eq = NULL;
    for (const char *q = s; q < end; q++)
        if (*q == '=') {
            eq = q;
            break;
        }
    size_t vlen = eq ? (size_t)(eq - s) : n;
    snprintf(value, vn, "%.*s", (int)vlen, s);
    whole_chars(value);
    const char *ls = eq ? eq + 1 : end, *mid = NULL;
    for (const char *q = ls; q < end; q++)
        if (*q == '=') {
            mid = q;
            break;
        }
    size_t llen = mid ? (size_t)(mid - ls) : (size_t)(end - ls);
    snprintf(label, ln, "%.*s", (int)llen, ls);
    whole_chars(label);
    size_t ilen = mid ? (size_t)(end - mid - 1) : 0;
    snprintf(icon, in, "%.*s", (int)ilen, mid ? mid + 1 : end);
    whole_chars(icon);
    *p = s + n + (s[n] == '|');
    return 1;
}

static int pick_next_token(const char **p, char *out, size_t n) {
    const char *s = *p;
    while (*s == ' ' || *s == ',' || *s == '\t') s++;
    if (!*s) {
        *p = s;
        return 0;
    }
    const char *b = s;
    while (*s && *s != ' ' && *s != ',' && *s != '\t') s++;
    snprintf(out, n, "%.*s", (int)(s - b), b);
    whole_chars(out);
    *p = s;
    return 1;
}

static int pick_has(const char *list, const char *id) {
    const char *p = list ? list : "";
    char tok[128];
    while (pick_next_token(&p, tok, sizeof tok))
        if (!strcmp(tok, id)) return 1;
    return 0;
}

static int pick_find_choice(const struct setting *s, const char *id, char *label, size_t ln, char *icon, size_t in) {
    const char *p = s->choices;
    char value[128], l[256], ico[512];
    while (next_pick(&p, value, sizeof value, l, sizeof l, ico, sizeof ico))
        if (!strcmp(value, id)) {
            snprintf(label, ln, "%s", l);
            snprintf(icon, in, "%s", ico);
            return 1;
        }
    return 0;
}

static int pick_filtered_choice(const struct setting *s, size_t want, const char *query, char *out, size_t on) {
    const char *p = s->choices;
    char value[128], label[256], icon[512];
    size_t k = 0;
    while (next_pick(&p, value, sizeof value, label, sizeof label, icon, sizeof icon)) {
        if (query[0] && !matches(label, query) && !matches(value, query)) continue;
        if (k++ == want) {
            snprintf(out, on, "%s", value);
            return 1;
        }
    }
    return 0;
}

static void pick_append(char *out, size_t *len, size_t cap, const char *tok) {
    size_t n = strlen(tok);
    size_t need = (*len ? 1 : 0) + n;
    if (*len + need + 1 > cap) return;
    if (*len) out[(*len)++] = ',';
    memcpy(out + *len, tok, n);
    *len += n;
    out[*len] = 0;
}

static void pick_add(size_t si, const char *id) {
    const struct setting *s = &ui_settings[si];
    if (pick_has(s->value, id)) return;
    size_t cap = (s->value ? strlen(s->value) : 0) + strlen(id) + 2;
    char *out = malloc(cap);
    if (!out) return;
    size_t len = 0;
    out[0] = 0;
    const char *p = s->value ? s->value : "";
    char tok[128];
    while (pick_next_token(&p, tok, sizeof tok)) pick_append(out, &len, cap, tok);
    pick_append(out, &len, cap, id);
    set_setting(si, out);
    free(out);
}

static void pick_remove(size_t si, size_t want) {
    const struct setting *s = &ui_settings[si];
    size_t cap = (s->value ? strlen(s->value) : 0) + 1;
    char *out = malloc(cap);
    if (!out) return;
    size_t len = 0, k = 0;
    int changed = 0;
    out[0] = 0;
    const char *p = s->value ? s->value : "";
    char tok[128];
    while (pick_next_token(&p, tok, sizeof tok)) {
        if (k++ == want) {
            changed = 1;
            continue;
        }
        pick_append(out, &len, cap, tok);
    }
    if (changed) set_setting(si, out);
    free(out);
}

static void pick_remove_id(size_t si, const char *id) {
    const struct setting *s = &ui_settings[si];
    size_t cap = (s->value ? strlen(s->value) : 0) + 1;
    char *out = malloc(cap);
    if (!out) return;
    size_t len = 0;
    int changed = 0;
    out[0] = 0;
    const char *p = s->value ? s->value : "";
    char tok[128];
    while (pick_next_token(&p, tok, sizeof tok)) {
        if (!strcmp(tok, id)) {
            changed = 1;
            continue;
        }
        pick_append(out, &len, cap, tok);
    }
    if (changed) set_setting(si, out);
    free(out);
}

static size_t pick_local(size_t si) {
    const char *plugin = ui_settings[si].plugin;
    size_t n = 0;
    for (size_t i = 0; i < si && i < ui_nsettings; i++)
        if (!strcmp(ui_settings[i].plugin, plugin)) n++;
    return n;
}

static size_t pick_setting(size_t local) {
    const char *plugin = open_plugin >= 0 && (size_t)open_plugin < nplugins ? plugins[open_plugin].name : "";
    size_t n = 0;
    for (size_t i = 0; i < ui_nsettings; i++)
        if (!strcmp(ui_settings[i].plugin, plugin)) {
            if (n == local) return i;
            n++;
        }
    return ui_nsettings;
}

#define NEWS_MS 3000
#define SETTINGS_NEWS_MS 8000
static long long clicked_at = -NEWS_MS;

static void take_msg(uint64_t *m) {
    sky_wake();
    clicked_at = oncord_now_ms();
    size_t index = (uint32_t)m[0] - VIEW_MSG;
    size_t act = index - BUTTON_MSG;
    if (pick_open >= 0 && act != ACT_PICK_CLOSE && !(act >= ACT_PICK_OPEN && act < ACT_END)) pick_open = -1;
    if (index >= BUTTON_MSG + ACT_BACK && index < BUTTON_MSG + ACT_END) {
        if (act == ACT_BACK) open_plugin = -1, editing = -1, pick_open = -1, asking = "", edit_text = "";
        else if (act == ACT_NEWS) all_news = !all_news;
        else if (act == ACT_RISK_YES || act == ACT_RISK_NO) risk_answer(act == ACT_RISK_YES);
        else if (act >= ACT_SHOW && act < ACT_SHOW + NSHOWN) shown_plugins = act - ACT_SHOW;
        else if (act == ACT_TYPE) shown_type = "";
        else if (act > ACT_TYPE && act <= ACT_TYPE + ntypes) shown_type = types[act - ACT_TYPE - 1];
        else if (act >= ACT_OPEN && act < ACT_EDIT && act - ACT_OPEN < nplugins) {
            open_plugin = (long)(act - ACT_OPEN);
            open_name = plugins[open_plugin].name;
            editing = -1;
            pick_open = -1;
            edit_text = "";
        } else if (act >= ACT_EDIT && act < ACT_SAVE && act - ACT_EDIT < ui_nsettings) {
            const struct setting *s = &ui_settings[act - ACT_EDIT];
            int picker = !strcmp(s->type, "picker");
            if (picker) {
                editing = editing == (long)(act - ACT_EDIT) ? -1 : (long)(act - ACT_EDIT);
                edit_plugin = s->plugin;
                edit_key = s->key;
                edit_text = "";
                pick_open = -1;
            } else {
                int colour = !strcmp(s->type, "color"), close = colour && editing == (long)(act - ACT_EDIT);
                editing = close ? -1 : (long)(act - ACT_EDIT);
                edit_plugin = s->plugin;
                edit_key = s->key;
                edit_text = s->value;
                pick_open = -1;
                if (colour) colour_open();
            }
        } else if (act == ACT_EDITING) {
            if (EDIT_CAN) EDIT_START();
        } else if (act == ACT_PICK_CLOSE) {
            pick_open = -1;
            edit_text = "";
        } else if (act >= ACT_PICK_OPEN && act < ACT_PICK_RM) {
            size_t si = pick_setting(act - ACT_PICK_OPEN);
            if (si < ui_nsettings && !strcmp(ui_settings[si].type, "picker")) {
                pick_open = pick_open == (long)si ? -1 : (long)si;
                edit_text = "";
                if (pick_open >= 0) {
                    editing = (long)si;
                    edit_plugin = ui_settings[si].plugin;
                    edit_key = ui_settings[si].key;
                }
            }
        } else if (act >= ACT_PICK_ADD) {
            size_t off = act - ACT_PICK_ADD, local = off / PICK_STRIDE, ci = off % PICK_STRIDE;
            size_t si = pick_setting(local);
            if (si < ui_nsettings && !strcmp(ui_settings[si].type, "picker")) {
                char value[128];
                if (pick_filtered_choice(&ui_settings[si], ci, edit_text, value, sizeof value)) {
                    if (pick_has(ui_settings[si].value, value)) pick_remove_id(si, value);
                    else pick_add(si, value);
                }
            }
        } else if (act >= ACT_PICK_RM) {
            size_t off = act - ACT_PICK_RM, local = off / PICK_STRIDE, ci = off % PICK_STRIDE;
            size_t si = pick_setting(local);
            if (si < ui_nsettings && !strcmp(ui_settings[si].type, "picker")) pick_remove(si, ci);
        } else if (act >= ACT_PART) {
            colour_part_open(act - ACT_PART);
        } else if (act >= ACT_COLOUR) {
            if (editing >= 0) colour_click((size_t)editing, act);
        } else if (act >= ACT_RESET) {
            if (act - ACT_RESET < ui_nsettings) colour_reset(act - ACT_RESET);
        } else if (act >= ACT_SAVE && act - ACT_SAVE < ui_nsettings) {
            if (editing == (long)(act - ACT_SAVE)) set_setting((size_t)editing, edit_text);
            editing = -1;
            pick_open = -1;
        } else if (act >= ACT_CHOICE && act < ACT_OPEN) {
            size_t si = (act - ACT_CHOICE) / 16, ci = (act - ACT_CHOICE) % 16;
            const char *c = si < ui_nsettings ? ui_settings[si].choices : "";
            char value[128], label[128];
            for (size_t k = 0; next_choice(&c, value, sizeof value, label, sizeof label); k++)
                if (k == ci) {
                    if (!strcmp(ui_settings[si].plugin, COLOURS_PART)) colour_follow();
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
#ifdef _WIN32
        extern int __attribute__((ms_abi)) AllowSetForegroundWindow(uint32_t);
        AllowSetForegroundWindow(0xffffffff);   // ASFW_ANY
#endif
        FILE *f = requests_open();   // the proxy does it (core/oncord.py PAGE_ACTIONS)
        if (f) {
            fprintf(f, "*%s\n", ACTIONS[index - BUTTON_MSG]);
            fclose(f);
        }
        LOG("button: %s\n", ACTIONS[index - BUTTON_MSG]);
        if (act == ACT_CHECK || act == ACT_APPLY || act == ACT_AGAIN) {
            checking_since = oncord_now_ms();
            checking_apply = act == ACT_APPLY;
            checking_gen = state_ui()->gen;
        }
        return;
    }
    if (!risk_asks(index, ((uint8_t *)m)[8] & 1)) on_toggle(&index, ((uint8_t *)m)[8], NULL, NULL);
}

// `window` here is really the App. PhoenixPage starts with a WeakEntity of itself, its id the two
// u32s at +0. Without the notify, a switch flips only at the next unrelated redraw.
static void redraw_page(void *page, void *app) {
    if (app && fits(B, APP_NOTIFY))
        ((void (*)(void *, uint32_t, uint32_t))at(APP_NOTIFY))(app, ((uint32_t *)page)[0], ((uint32_t *)page)[1]);
}

// In the Rc, after its counts, variant 0 = String {cap, ptr, len}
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
        const char *t = intern(*(char **)(rc + 0x20), n).p;
        long i = typing_in();
        if (i < 0) search = t;
        else if (!strcmp(ui_settings[i].type, "color")) colour_typed((size_t)i, t);
        else if (!strcmp(ui_settings[i].type, "picker")) {
            edit_text = t;
            pick_open = i;
        } else edit_text = t;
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
    if (m) LOG("message by value: not handled\n");
    orig_phx_msg2(page, msg, cx, window);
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
            box = add(box, view_heading(about[i] + 1, style));
        } else if (about[i][0] == '-' && box) {
            snprintf(item, sizeof item, "\xe2\x80\xa2  %s", about[i] + 1);
            box = add(box, view_text((node_text_fn)at(DESC_TEXT), kept(whole_chars(item)), style));
        }
    }
    return box;
}

static const char *card_note(const struct plugin *p) {
    return p->note[0] ? p->note : fit_note(p);
}

static void *view_page_plain(void *style) {
    asks_plainly = 1;
    page_load();
    node1_fn flex = (node1_fn)at(NODE_FLEX), col = (node1_fn)at(NODE_COL);
    node2_fn add = (node2_fn)at(NODE_ADD);
    gap_fn gap = (gap_fn)at(NODE_GAP);
    rem_fn rem = (rem_fn)at(REM);
    static char line[512];   // text is kept by pointer and painted later: not on our stack

    void *head = gap(col(flex(((node0_fn)at(NODE_NEW))())), rem(2));
    static const char *TITLES[] = {"oncord", "Plugins", "Themes", "Updater", "Backup & Restore"};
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
        // one line each: joined, Phoenix drew the parts on top of each other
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
            long risk = risk_line(p.name);
            if (risk >= 0) {
                snprintf(line, sizeof line, "RISKY: %s. %s", ui_settings[risk].label,
                    !strcmp(asking, p.name) ? "It is still off. Switch it on again if you want it." : p.desc);
                p.desc = kept(whole_chars(line));
            }
            if (card_note(&p)) p.desc = card_note(&p);
            rows[n++] = view_switch(&p, i, style);
        }
    else
        for (size_t i = 0; i < cap && n < max_rows; i++)
            if (option_tab(&ui_options[i]) == oncord_tab) rows[n++] = view_switch(&ui_options[i], OPTION + i, style);
    void *group = n ? view_group(rows, n) : NULL;
    free(rows);
    if (group) {
        if (oncord_tab == TAB_PLUGINS) SECTION(group);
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

static void *view_buttons(void **b, size_t n) {
    void *r = GAP(DO(FLEX_WRAP, ROW(NEW())), 8);
    for (size_t i = 0; i < n; i++)
        if (b[i]) r = ADD(r, b[i]);
    return r;
}

// "•" and the text beside it, so wrapped lines line up
static void *view_bullet(const char *s, void *style) {
    void *r = GAP(DO(ITEMS_START, ROW(NEW())), 8);
    r = ADD(r, DO(FLEX_NONE, DESC("\xe2\x80\xa2")));
    return ADD(r, F(MIN_W, DO(FLEX_1, DESC(s)), 0));
}

static void *view_options(int tab, void *style) {
    void *rows[16];
    size_t n = 0;
    for (size_t i = 0; i < noptions && n < 16; i++)
        if (option_tab(&ui_options[i]) == tab) rows[n++] = view_switch(&ui_options[i], OPTION + i, style);
    return n ? view_group(rows, n) : NULL;
}

#define BUNNY_EMPTY 74.0f
#define BANNER_WORDS 100
#define LINE_LETTER 8.0f   // about, and rather too much
static void *view_banner(const char *line, void *style) {
    static const char *const big_bunny[] = {BUNNY_PICTURES};
    void *intro = GAP(COL(NEW()), 4);
    // no bigger than at 100 %, to leave zoomed text its room
    float zoom = ZOOMED(1), side = zoom > 1 ? 96 / zoom : 96;
    void *logo = have_looks() && fits(B, NODE_MARGIN_LEFT) ? view_picture(LOGO_PICTURE, side, sky_left() > 0) : NULL;
    if (!logo) {
        void *card = DO(ITEMS_CENTER, GAP(DO(FLEX_ROW, view_card(ACCENT_BG, ACCENT_EDGE, style)), 16));
        logo = view_logo();
        if (logo) card = ADD(card, logo);
        intro = ADD(DO(FLEX_1, intro), view_text((node_text_fn)at(TITLE_TEXT), "oncord", style));
        return ADD(card, ADD(intro, DESC(line)));
    }
    void *title = ADD(ROW(NEW()), DO(FLEX_NONE, view_styled("on", STRIP_TITLE, WHITE)));
    title = ADD(title, DO(FLEX_NONE, view_styled("cord", STRIP_TITLE, CORD_BLUE)));
    intro = ADD(ADD(intro, title), view_styled(line, STRIP_LINE, WHITE));

    void *bunny = DO(FLEX_NONE, ROW(NEW()));
    for (int i = 0; i < 2; i++) bunny = ADD(bunny, view_picture(big_bunny[i], BANNER_HEIGHT, 0));
    // Without enough room the bunny wraps to a second line, which is cut off.
    void *tall = F(MIN_W, DO(FLEX_1, F(SIZE, NEW(), ZOOMED(BANNER_HEIGHT))), 0);
    void *room = DO(OVERFLOW_HIDDEN, DO(FLEX_WRAP, DO(FLEX_1, F(SIZE, ROW(NEW()), ZOOMED(BANNER_HEIGHT)))));
    room = ADD(ADD(room, tall), bunny);
    void *right = ADD(DO(FLEX_1, ROW(NEW())), F(NODE_MARGIN_LEFT, room, -ZOOMED(BUNNY_EMPTY) - 8));
    // As in view_strip, the words go below the logo when there's no room beside it.
    void *left = DO(FLEX_WRAP, DO(ITEMS_CENTER, ROW(NEW())));
    left = ADD_FIXED(left, DO(FLEX_NONE, F(NODE_MARGIN_LEFT, F(PAD, ADD(NEW(), logo), 8), 8)));
    left = ADD_FIXED(left, view_share(F(NODE_MARGIN_LEFT, F(PAD, intro, 8), 4), ZOOMED(BANNER_WORDS)));
    float words = LINE_LETTER * (float)strlen(line);
    void *front = ADD_FIXED(ROW(NEW()), view_wide(left, side + 28 + ZOOMED(words > BANNER_WORDS ? words : BANNER_WORDS) + 16, 0));
    front = ADD(front, right);
    return view_sky(front, BANNER_HEIGHT);
}

static const char *restart_text(void) {
    size_t n = restart_pending();
    char line[96];
    snprintf(line, sizeof line, "Restart Discord to apply %zu change%s", n, n == 1 ? "" : "s");
    return n ? ui_str(line) : NULL;
}

static void *view_restart(void *page, void *style) {
    const char *line = restart_text();
    if (!line) return page;
    return ADD(page, view_action("Restart needed", line, view_button("oncord-restart-now", "Restart Discord", BLUE, NULL, ACT_RESTART, style), style));
}

static void *view_tab_oncord(void *style, size_t on) {
    void *page = GAP(COL(NEW()), 24);
    char line[96];
    const char *version = nabout && !strncmp(about[0], "oncord ", 7) ? about[0] + 7 : "";
    snprintf(line, sizeof line, "%s%s%zu of %zu plugins on", version, version[0] ? ", " : "", on, nplugins);
    page = ADD(page, view_banner(nplugins ? ui_str(line) : NO_PROXY, style));
    page = view_restart(page, style);
    void *acts[] = {
        view_button("oncord-restart", "Restart Discord", GREY, "Refresh", ACT_RESTART, style),
        view_button("oncord-open-css", "Edit CSS File", GREY, "PaintPalette", ACT_CSS, style),
        view_button("oncord-open-settings", "Settings Folder", GREY, "Folder", ACT_SETTINGS, style),
        view_button("oncord-open-logs", "Logs Folder", GREY, "File", ACT_LOGS, style),
        view_button("oncord-open-source", "View on GitHub", GREY, "LinkExternalMedium", ACT_SOURCE, style),
        view_button("oncord-open-chat", "Join the Discord", GREY, "LinkExternalMedium", ACT_CHAT, style),
    };
    page = ADD(page, view_section("Quick Actions", NULL, view_tiles(acts, 6), style));
    void *opts = view_options(TAB_ONCORD, style);
    return opts ? view_next(page, view_section("Settings", NULL, opts, style), style) : page;
}

// The sign-in form's email field. It's controlled: we hand it the text on every render, and it
// sends the whole new text when you type (phx_msg_hook).
static void *view_input_raw(const char *id, const char *value, const char *placeholder, void *style);
static void *view_input(const char *id, const char *value, const char *placeholder, void *style) {
    void *in = view_input_raw(id, value, placeholder, style);
    return in ? ADD(DO(OVERFLOW_HIDDEN, ROW(NEW())), DO(FLEX_1, in)) : NULL;
}
static void *view_input_raw(const char *id, const char *value, const char *placeholder, void *style) {
    if (!fits(B, INPUT_NEW) || !fits(B, INPUT_RENDER) || !fits(B, INPUT_NODE) || !B->input_msg_vtable) return NULL;
    static uint8_t in[0x500] __attribute__((aligned(16))), r[0x500] __attribute__((aligned(16))),
        c[0x500] __attribute__((aligned(16)));
    struct {
        size_t cap;
        const char *p;
        size_t n;
    } v = {0, value, strlen(value)};   // cap 0: never freed
    CALL_OUT((void (*)(void *, const char *, size_t, void *))at(INPUT_NEW), in, id, strlen(id), &v);
    text(in + INPUT_PLACEHOLDER, placeholder);
    for (int i = 0; i < 5; i++) in[INPUT_FLAGS[i]] = 1;
    in[INPUT_MODE2] = 0;
    in[INPUT_MODE] = 2;
    *(uint64_t *)(in + INPUT_KIND) = 2;
    memset(in + INPUT_KIND + 8, 0, 0x18);
    CALL_OUT((void (*)(void *, void *))at(INPUT_RENDER), r, in);
    memcpy(c, r, INPUT_RENDERED);
    memcpy(c + INPUT_RENDERED, r + INPUT_ID + 0x18, 0x1d8);
    memcpy(c + INPUT_NODE_ID, r + INPUT_ID, 0x18);
    *(void **)(c + INPUT_NODE_STYLE) = style;
    return ((void *(*)(void *))at(INPUT_NODE))(c);
}

static uint32_t pick_colour(const char *token, uint32_t fallback, void *style) {
    return (uint32_t)colour_of_token(token, (long)fallback, style) << 8 | 0xff;
}

static void *view_svg_path(const char *path, float side, uint32_t rgba) {
    if (!svg_hooked || !fits(B, SVG_NEW_STR) || !fits(B, SVG_CHILD)) return NULL;
    buf svg;
#ifdef __APPLE__
    typedef struct {
        uint8_t b[0x38];
    } made;
    *(made *)svg = ((made (*)(const char *, size_t, float))at(SVG_NEW_STR))(path, strlen(path), side);
#else
    CALL_OUT((svg_new_fn)at(SVG_NEW_STR), svg, path, strlen(path), side);
#endif
    *(uint32_t *)(svg + 8) = 1;
    *(uint32_t *)(svg + 0xc) = rgba;
    void *tile = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ROW(NEW())));
    tile = DO(FLEX_NONE, F(SIZE, tile, side));
    return ((svg_child_fn)at(SVG_CHILD))(tile, svg);
}

static void *pick_face(const char *url, float side) {
    if (!url[0]) return NULL;
    void *pic = view_picture(ui_str(url), side, 0);
    if (!pic) return NULL;
    if (have_looks()) pic = F(SIZE, pic, side);
    if (have_looks() && fits(B, ROUNDED)) pic = F(ROUNDED, pic, side / 2);
    return DO(FLEX_NONE, DO(OVERFLOW_HIDDEN, pic));
}

static void *pick_bot_row(const char *label, const char *id, const char *icon, void *right, void *style) {
    void *row = GAP(DO(ITEMS_CENTER, ROW(NEW())), ZOOMED(12));
    void *face = pick_face(icon, ZOOMED(36));
    row = ADD_FIXED(row, face ? face : DO(FLEX_NONE, F(SIZE, NEW(), ZOOMED(36))));
    void *words = GAP(COL(NEW()), ZOOMED(1));
    words = ADD(words, view_heading_as(ui_str(label), SUBHEADING_STYLE, style));
    words = ADD(words, DESC(ui_str(id)));
    row = ADD(row, F(MIN_W, DO(FLEX_1, words), 0));
    if (right) row = ADD_FIXED(row, DO(FLEX_NONE, right));
    if (have_looks()) row = F(PAD, row, ZOOMED(4));
    return row;
}

static uint8_t *pick_node_style(void *node) {
    if (!fits(B, NODE_STYLE)) return NULL;
    return ((uint8_t *(*)(void **))at(NODE_STYLE))(&node);
}

static void pick_px(uint8_t *s, size_t offset, float px) {
    uint32_t tag = 0;
    memcpy(s + offset, &tag, 4);
    memcpy(s + offset + 4, &px, 4);
}

static int pick_place_over(void *node, float top, float height) {
    uint8_t *s = pick_node_style(node);
    if (!s) return 0;
    s[0x275] = 1;
    pick_px(s, 0x1c8, top);
    pick_px(s, 0x1c8 + 8, 0);
    pick_px(s, 0x1c8 + 24, 0);
    pick_px(s, 0x1e8 + 8, height);
    s[0x270 + 1] = 3;
    return 1;
}

static int pick_place_box(void *node, float top, float right, float width, float height) {
    uint8_t *s = pick_node_style(node);
    if (!s) return 0;
    s[0x275] = 1;
    pick_px(s, 0x1c8, top);
    pick_px(s, 0x1c8 + 8, right);
    pick_px(s, 0x1e8, width);
    pick_px(s, 0x1e8 + 8, height);
    return 1;
}

static int pick_place_right(void *node, float top, float right, float side) {
    return pick_place_box(node, top, right, side, side);
}

static int pick_fill_row(void *node) {
    uint8_t *s = pick_node_style(node);
    if (!s) return 0;
    s[0x275] = 1;
    pick_px(s, 0x1c8, 0);
    pick_px(s, 0x1c8 + 8, 0);
    pick_px(s, 0x1c8 + 16, 0);
    pick_px(s, 0x1c8 + 24, 0);
    return 1;
}

static void pick_spacer(void *node, float height) {
    uint8_t *s = pick_node_style(node);
    if (s) pick_px(s, 0x1f0, height);
}

static void *pick_panel(void *content, void *style) {
    if (!have_looks()) return content;
    content = F(PAD, content, ZOOMED(8));
    content = F(ROUNDED, content, ZOOMED(10));
    content = U(BORDER_COLOR, DO(BORDER_1, content), pick_colour("border-subtle", 0x1c1c20, style));
    return U(BG, content, pick_colour("background-surface-high", 0x28282d, style));
}

static void *pick_click_layer(void *row, const char *id, int action, const char *fallback, void *style) {
    void *button = view_button_sized(MEDIUM, id, " ", BARE, NULL, action, style);
    if (pick_fill_row(button)) {
        void *wrap = COL(NEW());
        wrap = ADD_FIXED(wrap, row);
        wrap = ADD_FIXED(wrap, button);
        return wrap;
    }
    void *visible = view_button_sized(SMALL, id, fallback, GREY, NULL, action, style);
    return ADD_FIXED(row, DO(FLEX_NONE, visible));
}

static void *pick_x_button(const char *id, int action, void *style) {
    void *box = DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ROW(NEW())));
    if (have_looks()) {
        box = DO(FLEX_NONE, F(SIZE, box, ZOOMED(28)));
        box = F(ROUNDED, U(BG, box, 0x2e2e33ff), ZOOMED(6));
    }
    uint32_t ink = pick_colour("interactive-icon-default", 0xb5bac1, style);
    void *x = view_svg_path(X_PATH, ZOOMED(16), ink);
    if (!x) x = view_heading_as("x", SUBHEADING_STYLE, style);
    box = ADD_FIXED(box, DO(FLEX_NONE, x));
    void *hit = view_button_sized(SMALL, id, " ", BARE, NULL, action, style);
    if (!pick_fill_row(hit)) return view_button_sized(SMALL, id, "", GREY, "XSmall", action, style);
    void *wrap = COL(NEW());
    wrap = ADD_FIXED(wrap, box);
    wrap = ADD_FIXED(wrap, hit);
    return wrap;
}

static void *view_picker_setting(size_t i, void *style) {
    const struct setting *s = &ui_settings[i];
    void *words = GAP(COL(NEW()), 2);
    words = ADD(words, view_heading_as(s->label, SUBHEADING_STYLE, style));
    if (s->desc[0]) words = ADD(words, DESC(s->desc));
    int open = editing == (long)i;
    int dropped = open && pick_open == (long)i;
    void *head = GAP(DO(FLEX_WRAP, DO(ITEMS_CENTER, ROW(NEW()))), ZOOMED(12));
    head = ADD_FIXED(head, F(MIN_W, DO(FLEX_1, words), ZOOMED(160)));
    if (s->choices[0]) {
        char bid[160];
        snprintf(bid, sizeof bid, "oncord-pick-toggle-%zu", i);
        void *btn = view_button(ui_str(bid), open ? "Done" : "Edit", open ? 0 : 1, NULL, ACT_EDIT + (int)i, style);
        head = ADD_FIXED(head, DO(FLEX_NONE, btn));
    }
    void *r = GAP(COL(NEW()), ZOOMED(8));
    r = ADD(r, head);
    if (!s->choices[0]) {
        r = ADD(r, DESC("Open the slash command menu once so oncord can see your authorized bots"));
        return r;
    }
    if (!open) return r;

    size_t local = pick_local(i);
    void *stack = GAP(COL(NEW()), ZOOMED(8));
    char iid[160];
    snprintf(iid, sizeof iid, "oncord-pick-search-%zu", i);
    void *field = view_input(ui_str(iid), edit_text, dropped ? "Search bots" : "Select a bot", style);
    void *combo = COL(NEW());
    combo = ADD(combo, field ? field : NEW());
    uint32_t ink = pick_colour("interactive-icon-default", 0xb5bac1, style);
    void *arrow = view_svg_path(dropped ? CHEVRON_UP_PATH : CHEVRON_PATH, ZOOMED(20), ink);
    if (!arrow) arrow = DO(ITEMS_CENTER, view_heading_as(dropped ? "^" : "v", SUBHEADING_STYLE, style));
    if (pick_place_right(arrow, ZOOMED(12), ZOOMED(12), ZOOMED(20))) combo = ADD_FIXED(combo, arrow);
    if (!dropped) {
        snprintf(iid, sizeof iid, "oncord-pick-open-%zu", i);
        void *hit = view_button_sized(MEDIUM, ui_str(iid), " ", BARE, NULL, ACT_PICK_OPEN + (int)local, style);
        if (pick_fill_row(hit)) combo = ADD_FIXED(combo, hit);
    } else {
        snprintf(iid, sizeof iid, "oncord-pick-close-%zu", i);
        void *hit = view_button_sized(MEDIUM, ui_str(iid), " ", BARE, NULL, ACT_PICK_OPEN + (int)local, style);
        if (pick_place_box(hit, 0, 0, ZOOMED(40), ZOOMED(44))) combo = ADD_FIXED(combo, hit);
    }
    stack = ADD(stack, combo);

    void *selected = GAP(COL(NEW()), ZOOMED(8));
    const char *sp = s->value ? s->value : "";
    char tok[128];
    size_t k = 0, shown_sel = 0;
    while (pick_next_token(&sp, tok, sizeof tok)) {
        char label[256] = "", icon[512] = "";
        if (!pick_find_choice(s, tok, label, sizeof label, icon, sizeof icon)) snprintf(label, sizeof label, "App %s", tok);
        void *remove = NULL;
        if (k < PICK_STRIDE) {
            char xid[160];
            snprintf(xid, sizeof xid, "oncord-pick-rm-%zu-%zu", i, k);
            remove = pick_x_button(ui_str(xid), ACT_PICK_RM + (int)(local * PICK_STRIDE + k), style);
        }
        selected = ADD(selected, pick_bot_row(label, tok, icon, remove, style));
        shown_sel++;
        k++;
    }
    if (shown_sel) stack = ADD(stack, selected);

    if (dropped) {
        void *drop = GAP(COL(NEW()), ZOOMED(8));
        size_t shown = 0, choice_i = 0;
        const char *cp = s->choices;
        char value[128], label[256], icon[512];
        while (next_pick(&cp, value, sizeof value, label, sizeof label, icon, sizeof icon)) {
            size_t this_choice = choice_i++;
            if (edit_text[0] && !matches(label, edit_text) && !matches(value, edit_text)) continue;
            if (shown >= PICK_STRIDE) break;
            int selected_here = pick_has(s->value, value);
            char aid[160];
            snprintf(aid, sizeof aid, "oncord-pick-add-%zu-%zu", i, this_choice);
            int action = ACT_PICK_ADD + (int)(local * PICK_STRIDE + shown);
            void *check = NULL;
            if (selected_here) {
                char cid[160];
                snprintf(cid, sizeof cid, "oncord-pick-check-%zu-%zu", i, this_choice);
                check = view_button_sized(MEDIUM, ui_str(cid), "", BARE, "CheckmarkLarge", action, style);
            }
            void *row = pick_bot_row(label, value, icon, check, style);
            drop = ADD(drop, pick_click_layer(row, ui_str(aid), action, selected_here ? "Remove" : "Add", style));
            shown++;
        }
        if (!shown) drop = ADD(drop, DESC(edit_text[0] ? "No authorized bots match" : "No bots available"));
        size_t rows = shown ? shown : 1;
        if (rows > 10) rows = 10;
        float row_h = ZOOMED(52), panel_h = rows * row_h + ZOOMED(16) - ZOOMED(8);
        if (!shown) panel_h = ZOOMED(44);
        drop = pick_panel(drop, style);
        if (pick_place_over(drop, ZOOMED(46), panel_h)) {
            float used = shown_sel ? shown_sel * ZOOMED(52) : 0;
            float extra = panel_h + ZOOMED(8) - used;
            if (extra > 0) {
                void *space = NEW();
                pick_spacer(space, extra);
                stack = ADD(stack, space);
            }
            stack = ADD(stack, drop);
        } else {
            stack = ADD(stack, drop);
        }
    }
    r = ADD(r, stack);
    return r;
}

// The user's own plugins, the proxy's order (core/plugin_info.py), then any other. A chosen one
// that is gone shows all again.
static void find_types(void) {
    static const char *const ORDER[] = {"Chat", "Appearance", "Privacy", "Voice", "Servers & Members",
        "Profiles", "Utility", "Developer"};
    size_t known = sizeof ORDER / sizeof *ORDER;
    ntypes = 0;
    for (size_t i = 0; i < nplugins && !ntypes; i++)
        if (!strcmp(plugins[i].category, OWN_TYPE)) types[ntypes++] = OWN_TYPE;
    for (size_t k = 0; k < known + nplugins && ntypes < MAX_TYPES; k++) {
        const char *type = k < known ? ORDER[k] : plugins[k - known].category;
        int there = 0, seen = !type[0];
        for (size_t i = 0; i < ntypes && !seen; i++) seen = !strcmp(types[i], type);
        for (size_t i = 0; i < nplugins && !seen && !there; i++) there = !strcmp(plugins[i].category, type);
        if (there) types[ntypes++] = type;
    }
    for (size_t i = 0; i < ntypes; i++)
        if (!strcmp(types[i], shown_type)) return;
    shown_type = "";
}

static int plugin_matches(const struct plugin *p) {
    if (shown_type[0] && strcmp(p->category, shown_type)) return 0;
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
// Discord's row has a 24 px gap before the 48 px switch, 8 px over it and the words' empty lines
// under it. So it starts at the top of a box 8 px bigger on both sides, centred on one of the
// switch's height. All of it grows with Discord's zoom.
static void *view_bare_switch(struct plugin p, const char *id, size_t index, void *style) {
    p.label = p.desc = "";
    p.id = ui_str(id);
    void *in = ADD(DO(ITEMS_START, ROW(NEW())), view_switch(&p, index, style));
    in = F(MIN_W, DO(FLEX_NONE, F(SIZE, in, ZOOMED(SWITCH_H + 2 * SWITCH_TOP))), ZOOMED(SWITCH_W));
    void *out = ((node2_fn)at(NODE_ADD))(DO(ITEMS_CENTER, ROW(NEW())), in);   // not ADD, which would let it shrink
    return F(MIN_W, DO(FLEX_NONE, F(SIZE, out, ZOOMED(SWITCH_H))), ZOOMED(SWITCH_W));
}

// Without room for the longest words of a name, button and switch go below it.
static void *view_switch_card(const char *name, const char *desc, void *button, void *sw, void *style) {
    void *top = DO(FLEX_WRAP, DO(ITEMS_CENTER, ROW(NEW()))), *right = DO(FLEX_NONE, DO(ITEMS_CENTER, ROW(NEW())));
    top = ADD_FIXED(top, F(MIN_W, DO(FLEX_1, view_heading_as(name, CARD_LABEL_STYLE, style)), ZOOMED(100)));
    if (button) right = ADD(right, DO(FLEX_NONE, button));
    if (sw) right = ADD_FIXED(right, sw);
    if (button || sw) top = ADD_FIXED(top, right);
    void *card = ADD(F(PAD, view_card(CARD, 0, style), 16), top);
    return desc[0] ? ADD(card, DESC(desc)) : card;
}

// What makes the plugin risky, or the question before it goes on. NULL without a risk.
static void *view_risk(const struct plugin *p, void *style) {
    long i = risk_line(p->name);
    if (i < 0) return NULL;
    int asks = !strcmp(asking, p->name);
    char line[256];
    snprintf(line, sizeof line, "RISKY%s%s%s", asks ? ": Switch on " : "", asks ? p->label : "", asks ? "?" : "");
    void *box = view_card(RISK_BG, RISK_EDGE, style), *words = GAP(COL(NEW()), 2);
    words = ADD(words, ((text_color_fn)at(TEXT_COLOR))(view_heading_as(ui_str(whole_chars(line)), CARD_LABEL_STYLE, style), RISK_TEXT));
    snprintf(line, sizeof line, "%s.", ui_settings[i].label);
    words = ADD(words, view_heading_as(ui_str(whole_chars(line)), CARD_LABEL_STYLE, style));
    if (!asks) return ADD(box, words);
    void *b[] = {
        view_button_sized(MEDIUM, "oncord-risk-no", "Leave It Off", BLUE, NULL, ACT_RISK_NO, style),
        view_button_sized(MEDIUM, "oncord-risk-yes", "Switch It On", RED, NULL, ACT_RISK_YES, style),
    };
    words = ADD(ADD(GAP(COL(NEW()), 12), words), view_buttons(b, 2));
    return ADD(box, ADD(words, DESC("Client mods are against Discord's rules, and this plugin has a risk of its own. We don't know of anyone who got "
                                    "banned for a client mod, but it could happen.")));
}

static void *view_plugin_card(size_t i, void *style) {
    struct plugin *p = &plugins[i];
    void *cog = NULL;
    char id[96];
    const char *note = card_note(p);
    int off = p->locked || is_off(p);
    if (has_settings(p) && !off) {
        snprintf(id, sizeof id, "oncord-settings-%s", p->name);
        cog = view_button_sized(SMALL, ui_str(id), "", BARE, "Settings", ACT_OPEN + (int)i, style);
    }
    snprintf(id, sizeof id, "oncord-switch-%s", p->name);
    void *sw = off ? NULL : view_bare_switch(*p, id, i, style);
    void *risk = view_risk(p, style), *card = view_switch_card(p->label, risk ? "" : p->desc, cog, sw, style);
    if (risk) card = ADD(card, ADD(ADD(ADD(GAP(COL(NEW()), 8), NEW()), risk), DESC(p->desc)));
    return note ? ADD(card, view_coloured(DESC_TEXT, note, WARN_EDGE | 0xff, style)) : card;
}

static void *view_plugin_settings(size_t pi, void *style) {
    struct plugin *p = &plugins[pi];
    void *page = GAP(COL(NEW()), 24);
    void *back = view_button("oncord-back", ZOOMED(1) > 1.9f ? "Back" : "Back to Plugins", 1, "ArrowSmallLeft", ACT_BACK, style);
    page = ADD(page, ADD(DO(ITEMS_START, COL(NEW())), back));
    page = view_restart(page, style);
    void *risk = view_risk(p, style);
    if (risk) page = ADD(page, risk);
    void *rows[128];
    size_t n = 0;
    struct plugin self = *p;
    self.label = "Enabled";
    rows[n++] = view_switch(&self, pi, style);
    for (size_t i = 0; i < ui_nsettings && n < sizeof rows / sizeof *rows; i++) {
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
        if (!strcmp(s->type, "picker")) {
            rows[n++] = view_picker_setting(i, style);
            continue;
        }
        void *r = ADD(GAP(COL(NEW()), 8), NEW());   // the empty node: a step down from the row above
        void *words = GAP(COL(NEW()), 2);
        words = ADD(words, view_heading_as(s->label, SUBHEADING_STYLE, style));
        if (s->desc[0]) words = ADD(words, DESC(s->desc));
        r = ADD(r, words);
        if (!strcmp(s->type, "info")) {
            rows[n++] = r;
            continue;
        }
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
            int mine = editing == (long)i, adds = !strcmp(s->type, "add");
            void *field = mine ? view_input(ui_str(id), edit_text, "", style) : NULL;
            void *line = GAP(DO(ITEMS_CENTER, ROW(NEW())), 8);
            line = ADD(line, F(MIN_W, DO(FLEX_1, field ? field : adds ? NEW()
                                                                      : DESC(s->value[0] ? s->value : "Not set")),
                                 0));
            snprintf(id, sizeof id, "oncord-field-button-%s-%s", s->plugin, s->key);
            if (mine && !field) editing = -1;
            else line = ADD(line, DO(FLEX_NONE, view_button(ui_str(id), mine ? "Save" : adds ? "Add"
                                                                                             : "Edit",
                                                    mine ? 0 : 1, NULL, (mine ? ACT_SAVE : ACT_EDIT) + (int)i, style)));
            const char *c = i < (ACT_OPEN - ACT_CHOICE) / 16 ? s->choices : "";
            char value[128], label[128];
            for (int k = 0; !mine && k < 4 && next_choice(&c, value, sizeof value, label, sizeof label); k++) {
                snprintf(id, sizeof id, "oncord-choice-%zu-%d", i, k);
                line = ADD(line, DO(FLEX_NONE, view_button(ui_str(id), ui_str(label), GREY, NULL, ACT_CHOICE + (int)(i * 16) + k, style)));
            }
            r = ADD(r, line);
        }
        rows[n++] = r;
    }
    if (pick_open >= 0) {
        void *hit = view_button_sized(MEDIUM, "oncord-pick-backdrop", " ", BARE, NULL, ACT_PICK_CLOSE, style);
        if (pick_fill_row(hit)) page = ADD_FIXED(page, hit);
    }
    return ADD(page, view_section(p->label, NULL, view_group(rows, n), style));
}

static void *view_types(void *style) {
    void *b[MAX_TYPES + 1];
    b[0] = view_button_sized(SMALL, "oncord-type-all", "All types", shown_type[0] ? GREY : BLUE, NULL, ACT_TYPE, style);
    for (size_t i = 0; i < ntypes; i++) {
        char id[96];
        snprintf(id, sizeof id, "oncord-type-%s", types[i]);
        b[i + 1] = view_button_sized(SMALL, ui_str(whole_chars(id)), types[i], !strcmp(types[i], shown_type) ? BLUE : GREY, NULL,
            ACT_TYPE + 1 + (int)i, style);
    }
    return view_buttons(b, ntypes + 1);
}

static const char *page_value(const char *part, const char *key);

// What to know before the first one runs, then the way to the log and the guide.
static void *view_own_plugins(void *cards, void *style) {
    void *b[] = {
        view_button_sized(MEDIUM, "oncord-own-logs", "Logs Folder", GREY, "File", ACT_LOGS, style),
        view_button_sized(MEDIUM, "oncord-own-guide", "How to Write One", GREY, "LinkExternalMedium", ACT_GUIDE, style),
    };
    void *in = GAP(COL(NEW()), 12);
    int allowed = page_value("~own", "agreed")[0] == '1';
    if (!allowed) {
        void *card = view_card(WARN_BG, WARN_EDGE, style);
        card = ADD(card, view_heading_as("Read this before you switch one on", CARD_LABEL_STYLE, style));
        card = ADD(card, DESC("A plugin is a program. It can do everything you can do on this PC and with your Discord account: "
                              "read your files and messages, write in your name, or send your login to someone."));
        card = ADD(card, DESC("oncord doesn't check the plugins in your folder. Only switch on what you wrote yourself or have read and understood. "
                              "If someone you don't know sent it to you, delete it."));
        in = ADD(in, ADD(card, ADD(DO(ITEMS_START, COL(NEW())), view_button_sized(MEDIUM, "oncord-own-allow", "I Understand", BLUE, NULL, ACT_ALLOW, style))));
    }
    in = ADD(ADD(in, view_buttons(b, 2)), cards);
    return view_section(OWN_TYPE, allowed ? "When you save a plugin that is on, it loads again by itself. The log has the full errors." : NULL, in, style);
}

static void *view_tab_plugins(void *style, size_t on) {
    if (open_plugin >= 0 && (size_t)open_plugin < nplugins) return view_plugin_settings((size_t)open_plugin, style);
    void *page = GAP(COL(NEW()), 24);
    char count[64];
    snprintf(count, sizeof count, "%zu of %zu on", on, nplugins);
    const char *restart = restart_text();
    if (!nplugins) return ADD(page, view_strip("sleep", "oncord isn't running", "Start Discord through oncord", NULL, style));
    void *button = view_strip_button("oncord-copy-plugins", "Copy Plugins List", ACT_COPY, style);
    if (restart)
        button = ADD_FIXED(ADD_FIXED(GAP(DO(FLEX_WRAP, ROW(NEW())), 8), view_strip_button("oncord-restart-now", "Restart Discord", ACT_RESTART, style)), button);
    const char *line = page_value("~list", "status");
    if (!line[0]) line = restart ? restart : ui_str(count);
    page = ADD(page, view_strip("cool", "Plugins", line, button, style));
    void *head = GAP(DO(FLEX_WRAP, ROW(NEW())), 8);
    void *box = view_input("oncord-plugin-search", search, "Search plugins", style);
    if (box) head = ADD_FIXED(head, view_share(box, ZOOMED(180)));
    static const char *const SHOWN[NSHOWN] = {"All", "On", "Off"};
    static const char *const SHOWN_ID[NSHOWN] = {"oncord-show-all", "oncord-show-on", "oncord-show-off"};
    void *pick = GAP(DO(FLEX_WRAP, ROW(NEW())), 8);
    for (size_t k = 0; k < NSHOWN; k++)
        pick = ADD(pick, view_button(SHOWN_ID[k], SHOWN[k], k == shown_plugins ? BLUE : GREY, NULL, ACT_SHOW + (int)k, style));
    head = ADD(head, pick);
    head = ADD(head, DO(FLEX_NONE, view_button("oncord-open-plugins", "Open Plugins Folder", GREY, "Folder", ACT_PLUGINS, style)));
    find_types();
    if (ntypes) head = ADD(ADD(GAP(COL(NEW()), 12), head), view_types(style));
    page = ADD(page, head);
    size_t n = nplugins < max_rows ? nplugins : max_rows, shown = 0;
    for (size_t i = 0; i < nplugins; i++) shown += plugin_matches(&plugins[i]);
    if (!shown) page = ADD(page, DESC(search[0] ? "No plugins match your search" : "No plugins here"));
    void **rows = malloc(n * sizeof *rows);
    if (!rows) return page;
    for (size_t c = 0; c <= ntypes; c++) {
        const char *type = c < ntypes ? types[c] : "";
        size_t m = 0;
        for (size_t i = 0; i < n; i++)
            if (!strcmp(plugins[i].category, type) && plugin_matches(&plugins[i])) rows[m++] = view_plugin_card(i, style);
        if (!m) continue;
        void *group = view_grid(rows, m, 2, 12);
        if (!strcmp(type, OWN_TYPE)) group = view_own_plugins(group, style);
        else if (ntypes) group = view_section(type[0] ? type : "Other", NULL, group, style);
        page = ADD(page, group);
    }
    free(rows);
    return page;
}

// Page parts that aren't plugins arrive as settings of a made-up plugin ("%~themes", "%~backup";
// core/settings_page.py). Returns that value, or "".
static const char *page_value(const char *part, const char *key) {
    for (size_t i = 0; i < ui_nsettings; i++)
        if (!strcmp(ui_settings[i].plugin, part) && !strcmp(ui_settings[i].key, key)) return ui_settings[i].value;
    return "";
}

// An older proxy doesn't send them.
static void *view_share_theme(void *page, void *style) {
    const char *undo = page_value("~share", "undo"), *said = page_value("~share", "status");
    if (!undo[0]) return page;
    void *b[] = {
        view_button("oncord-copy-theme", "Copy Theme", GREY, "Copy", ACT_COPY_THEME, style),
        view_button("oncord-paste-theme", "Paste Theme", GREY, NULL, ACT_PASTE_THEME, style),
        undo[0] == '1' ? view_button("oncord-undo-theme", "Undo", BLUE, "Refresh", ACT_UNDO_THEME, style) : NULL,   // its text always shows
    };
    void *in = ADD(GAP(COL(NEW()), 8), view_buttons(b, 3));
    if (said[0]) in = ADD(in, view_coloured(DESC_TEXT, said, *(uint32_t *)((uint8_t *)style + STYLE_TITLE), style));
    return view_next(page, view_section("Share your theme", "Copy your colours and gradients as one line of text and send it to a friend. To use someone else's, copy theirs and click Paste Theme.", in, style), style);
}

static void *view_tab_themes(void *style) {
    void *page = GAP(COL(NEW()), 24);
    if (!nplugins) return ADD(page, view_strip("sleep", "oncord isn't running", "Start Discord through oncord", NULL, style));
    page = ADD(page, view_strip("love", "Themes", "Change Discord's colours", NULL, style));
    if (is_unfit("QuickCSS")) {
        void *off = view_coloured(DESC_TEXT, "Colours and themes are off with this Discord version. They come back with an oncord update.", WARN_EDGE | 0xff, style);
        page = ADD(page, off);
    }
    page = view_colours(page, style);
    void *cards[64];
    size_t n = 0;
    for (size_t i = 0; i < ui_nsettings && n < 64; i++) {
        struct setting *s = &ui_settings[i];
        if (strcmp(s->plugin, "~themes") || strcmp(s->type, "bool")) continue;
        char id[256];
        snprintf(id, sizeof id, "oncord-theme-%s", s->key);
        struct plugin sw = {.name = s->key, .category = "", .on = s->value[0] == '1'};
        cards[n++] = view_switch_card(s->label, s->desc, NULL, view_bare_switch(sw, id, SETTING + i, style), style);
    }
    void *files = GAP(COL(NEW()), 12);
    void *folder = view_button("oncord-open-themes", "Themes Folder", GREY, "Folder", ACT_THEMES, style);
    files = ADD(files, view_action("Theme files", "Put .css themes in this folder and switch them on here. Only their colours count.", folder, style));
    if (n) files = ADD(files, view_grid(cards, n, 2, 12));
    page = view_next(page, files, style);
    void *css = view_button("oncord-themes-css", "Edit CSS File", GREY, "PaintPalette", ACT_CSS, style);
    return view_next(page, view_action("QuickCSS", "Your own colours as CSS. Discord shows them as soon as you save.", css, style), style);
}

// The rest of an About line "!key ...", or "" (core/updater.py about_lines)
static const char *update_said(const char *key) {
    size_t n = strlen(key);
    for (size_t i = 0; i < nabout; i++)
        if (about[i][0] == '!' && !strncmp(about[i] + 1, key, n) && about[i][n + 1] == ' ') return about[i] + n + 2;
    return "";
}

static int is_beta(void) {
    for (size_t i = 0; i < nabout; i++)
        if (!strcmp(about[i], "!beta")) return 1;
    return 0;
}

static int update_busy(void) {
    int wait = update_wait();
    const char *bunny = update_said("bunny");
    return wait == UPDATE_CHECKS || wait == UPDATE_INSTALLS || !strcmp(bunny, "think") || !strcmp(bunny, "nom");
}

static void *view_update_strip(void *style) {
    int wait = update_wait();
    const char *bunny = update_said("bunny"), *title = update_said("title"), *hint = update_said("line"),
               *act = update_said("do"), *label = update_said("button");
    if (!nabout) bunny = "sleep", title = "oncord isn't running", hint = "Start Discord through oncord";
    else if (!title[0] && nabout > 1) title = about[1];
    if (update_busy()) sky_wake();
    if (wait == UPDATE_CHECKS) bunny = "think", title = "Looking for updates\xe2\x80\xa6", hint = act = "";
    if (wait == UPDATE_INSTALLS) bunny = "nom", title = "Updating\xe2\x80\xa6", hint = "Discord restarts when it's done", act = "";
    if (wait == UPDATE_SILENT)
        bunny = "confused", title = "oncord doesn't answer", hint = "Restart Discord through oncord", act = "check_updates", label = "Try Again";
    void *button = NULL;
    for (int i = 0; i < NACTIONS; i++)
        if (!strcmp(act, ACTIONS[i])) button = view_strip_button("oncord-update", label, i, style);
    char line[256];
    if (!hint[0] || !strncmp(hint, "checked", 7))
        snprintf(line, sizeof line, "%s%s%s%s", nabout ? about[0] : "", is_beta() ? ", a beta version" : "", hint[0] ? ", " : "", hint);
    else snprintf(line, sizeof line, "%s", hint);
    return view_strip(bunny, title, ui_str(whole_chars(line)), button, style);
}

#define FEW_NEWS 8
static void *view_news(void *style) {
    void *box = NULL, *list = NULL;
    size_t k = 0, versions = 0;
    for (size_t i = 0; i < nabout && (all_news || k < FEW_NEWS); i++) {
        if (about[i][0] == '*') {
            if (versions++ && !all_news) break;
            list = GAP(COL(NEW()), 8);
            void *part = view_section(about[i] + 1, NULL, NULL, style);
            for (size_t j = i + 1; j < nabout && about[j][0] == '-' && (all_news || k < FEW_NEWS); j++, k++)
                list = ADD(list, view_bullet(about[j] + 1, style));
            box = ADD(box ? box : GAP(COL(NEW()), 24), ADD(part, list));
        }
    }
    size_t all = 0;
    for (size_t i = 0; i < nabout; i++) all += about[i][0] == '-';
    void *b[3] = {NULL, NULL, NULL};
    if (all > FEW_NEWS) b[0] = view_button_sized(MEDIUM, "oncord-news", all_news ? "Show Less" : "Show More", GREY, NULL, ACT_NEWS, style);
    b[1] = view_button_sized(MEDIUM, "oncord-releases", "All Releases", GREY, "LinkExternalMedium", ACT_RELEASES, style);
    if (!strcmp(update_said("do"), "apply_update"))
        b[2] = view_button_sized(MEDIUM, "oncord-check", "Check for Updates", GREY, NULL, ACT_CHECK, style);
    return ADD(box ? box : GAP(COL(NEW()), 24), view_buttons(b, 3));
}

static void *view_tab_updater(void *style) {
    void *page = GAP(COL(NEW()), 24);
    page = ADD(page, view_update_strip(style));
    page = ADD(page, view_news(style));
    void *opts = view_options(TAB_UPDATER, style);
    if (opts) page = view_next(page, view_section("Settings", NULL, opts, style), style);
    char line[160];
    snprintf(line, sizeof line, "%s%s, Discord Phoenix %s", nabout ? about[0] : "oncord", is_beta() ? ", a beta version" : "", B->version);
    return ADD(page, DESC(ui_str(whole_chars(line))));
}

static void *view_tab_backup(void *style) {
    void *page = GAP(COL(NEW()), 24);
    if (!nplugins) return ADD(page, view_strip("sleep", "oncord isn't running", "Start Discord through oncord", NULL, style));
    const char *said = page_value("~backup", "status");
    page = ADD(page, view_strip("salute", "Backup & Restore", said[0] ? said : "Save your settings, or load them again", NULL, style));
    void *save = view_button("oncord-export", "Save a Backup", BLUE, "Download", ACT_EXPORT, style);
    void *restore = view_button("oncord-import", "Restore a Backup", GREY, "Refresh", ACT_IMPORT, style);
    page = ADD(page, view_action("Save", "Puts your oncord settings in a file.", save, style));
    page = ADD(page, view_action("Restore", "Replaces your settings. A copy of them is kept in the settings folder first.", restore, style));
    void *in = GAP(COL(NEW()), 8);
    in = ADD(in, view_bullet("Which plugins are on, and their settings", style));
    in = ADD(in, view_bullet("Your colours and CSS file", style));
    in = ADD(in, view_bullet("Your themes", style));
    const char *left_out = page_value("~backup", "left_out");
    if (left_out[0]) in = ADD(in, DESC(left_out));
    return view_next(page, view_section("What a backup contains", NULL, in, style), style);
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
    return F(MIN_W, page, 0);
}

static void *view_page(void *cx) {
    return view_page_styled(theme_style(cx));
}

static void keep_drifting(void **cx);
static void watch_news(void **cx);

// While Settings are drawn: as the sidebar or a click on its rows left it. It stays so when they close
static int oncord_is_open(void) { return page_is_ours && last_page == our_page; }

static int has_sky(void) { return oncord_tab != TAB_PLUGINS || open_plugin < 0; }

// Could the proxy have news for the page soon? If the sky doesn't move, the page is drawn a few more
// times to show it.
static int news_due(void) {
    if (oncord_now_ms() - clicked_at < (has_sky() ? NEWS_MS : SETTINGS_NEWS_MS)) return 1;
    return oncord_tab == TAB_UPDATER && update_busy();
}

static void *phx_render_hook(void *page, void **cx) {
    if (oncord_is_open()) {
        if ((has_sky() && sky_left()) || colours_settling() || ((sky_still() || !has_sky()) && news_due())) keep_drifting(cx);
        void *drawn = view_page(*cx);
        watch_news(cx);
        return drawn;
    }
    return orig_phx_render(page, cx);
}

// Settings pages scroll in one box, which keeps its place while its id stays the same. So each of
// oncord's pages has its own id.
typedef void *(*page_scroll_fn)(const char *id, size_t id_len, void *node, uint32_t bar);
static page_scroll_fn orig_page_scroll;
// InAppNotices, as Settings cover the rest of the window. page_over adds its banners to oncord's page,
// settings_seen hears of each draw of Settings and whether that page is open.
static void *(*page_over)(void *box);
static void (*settings_seen)(int ours);

static void *page_scroll_hook(const char *id, size_t id_len, void *node, uint32_t bar) {
    int ours = id_len > 3 && !memcmp(id, "us-", 3) && oncord_is_open();   // User Settings: other windows scroll in one, too
    if (ours) {
        id = oncord_tab == TAB_PLUGINS && open_plugin >= 0 ? "oncord-plugin" : TABS[oncord_tab].id;
        id_len = strlen(id);
    }
    void *box = orig_page_scroll(id, id_len, node, bar);
    return ours && page_over ? page_over(box) : box;
}

static void install_page_scroll(void) {
    if (fits(B, PAGE_SCROLL))
        orig_page_scroll = (page_scroll_fn)hook_at(PAGE_SCROLL, PAGE_SCROLL_START, (void *)page_scroll_hook);
    if (!orig_page_scroll) LOG("native page: its tabs don't open at the top\n");
}

// Phoenix's own, rewritten: Account's sub-pages (4 to 7) light up Account's row (1), and on
// oncord's page no Phoenix row is lit (add_entries lights ours).
static uint32_t page_selected(uint32_t page) {
    uint8_t p = page & 0xff;
    if (p == our_page && page_is_ours) return 0xff;
    return (p & 0x1c) == 4 ? 1 : p;
}

#if !defined(__APPLE__) && !defined(_WIN32)   // macOS, Windows: in their native_builds.h
static const uint8_t PHX_RENDER_START[17] = {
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

// 2.0.101989 on
static int install_view_page(void) {
    static const int need[] = {TRANSLATE, RUST_ALLOC, PAGE_SELECTED, THEME};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return -1;
    for (int i = PHX_RENDER; i < NVIEW; i++)
        if (!fits(B, i)) return -1;
    // All or nothing: also look at what is hooked later (install_menu).
    for (int i = SIDEBAR_ROW; i < NMENU; i++)
        if (!fits(B, i)) return -1;
    const struct {
        int fn;
        struct start start;
    } hooked[] = {
        {MSG_RC, START_OF(MSG_RC, MSG_RC_START)},
        {PHX_MSG, START_OF(PHX_MSG, PHX_MSG_START)},
        {PHX_MSG2, START_OF(PHX_MSG2, PHX_MSG2_START)},
        {PHX_RENDER, START_OF(PHX_RENDER, PHX_RENDER_START)},
        {SIDEBAR_ROW, START_OF(SIDEBAR_ROW, ROW_START)},
    };
    for (size_t i = 0; i < sizeof hooked / sizeof *hooked; i++)
        if (memcmp((const uint8_t *)(base + FN[hooked[i].fn].addr), hooked[i].start.is, hooked[i].start.n)) return -1;
#ifdef _WIN32
    orig_msg_rc = hook_at(MSG_RC, MSG_RC_START, (void *)oncord_msg_rc_hook);
    oncord_orig_msg_rc = (void *)orig_msg_rc;
#else
    orig_msg_rc = hook_at(MSG_RC, MSG_RC_START, (void *)msg_rc_hook);
#endif
    orig_phx_msg = hook_at(PHX_MSG, PHX_MSG_START, (void *)phx_msg_hook);
    orig_phx_msg2 = hook_at(PHX_MSG2, PHX_MSG2_START, (void *)phx_msg2_hook);
    if (!orig_msg_rc || !orig_phx_msg || !orig_phx_msg2) return -1;
    orig_phx_render = hook_at(PHX_RENDER, PHX_RENDER_START, (void *)phx_render_hook);
    if (!orig_phx_render) return -1;
    orig_svg_render = hook_at(SVG_RENDER, SVG_RENDER_START, (void *)SVG_DETOUR);
    svg_hooked = orig_svg_render != NULL;
#ifdef __APPLE__
    oncord_svg_tramp = (uintptr_t)RAW(orig_svg_render);
#endif
    if (orig_svg_render) TABS[TAB_PLUGINS].icon = PLUG_ICON;
    return replace(at(PAGE_SELECTED), FN[PAGE_SELECTED].len, (void *)page_selected);
}
