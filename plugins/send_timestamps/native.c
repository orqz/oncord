// SPDX-License-Identifier: GPL-3.0-or-later
// SendTimestamps' button in the chat bar and its window: a month to pick the day from, a field for the
// time, and how each way to write it looks. Insert types the timestamp into the chat bar; nothing is sent.

#include "../../preload/native/dialog.h"
#include "../../preload/native/chat_rows.h"
#include "native.addr.h"
#include "../../preload/native/composer.h"

#define ST "SendTimestamps"
#define ST_WIDTH 640.0f
#define ST_PAD 24.0f
#define ST_DAY 32.0f
#define ST_MONTH (7 * ST_DAY)
#define ST_COLUMNS_GAP 24.0f
#define ST_FORMATS_WIDTH (ST_WIDTH - 2 * ST_PAD - ST_MONTH - ST_COLUMNS_GAP)
#define ST_WEEKS 6
#define ST_CELLS (7 * ST_WEEKS)
#define ST_MAX_TIME 16
// Its buttons (DL_CLOSE is the X)
enum {
    ST_INSERT_IT,
    ST_COPY,
    ST_BACK,
    ST_AHEAD,
    ST_FORMAT = 0x40,
    ST_CELL = 0x80
};

static struct composer_rows st_rows = {{NULL, ST_UPGRADE, ST_DROP, ST_UPDATE}, ST_INSERT,
    ST_PANE_TYPE, ST_PANE_NAME, ST_EDITOR_NAME, ST_VTABLE, ST_EDITOR};

// The calendar

struct st_time {
    int year, month, day, hour, minute;   // month and day from 1
};

static long st_days(int y, int m, int d) {   // since 1 January 1970. The year starts in March here, so 29 February is its last day
    y -= m < 3;
    m += m < 3 ? 9 : -3;
    long era = y / 400, in_era = y % 400;
    return era * 146097 + in_era * 365 + in_era / 4 - in_era / 100 + (153 * m + 2) / 5 + d - 1 - 719468;
}
static int st_weekday(long days) { return (int)((days + 3) % 7); }   // 0 is Monday
static int st_month_days(int y, int m) { return (int)(st_days(m == 12 ? y + 1 : y, m == 12 ? 1 : m + 1, 1) - st_days(y, m, 1)); }

static void st_add_months(struct st_time *t, int n) {
    int all = t->year * 12 + t->month - 1 + n;
    if (all < 1970 * 12 + 1 || all >= 2100 * 12) return;
    t->year = all / 12, t->month = all % 12 + 1;
}

#if NATIVE_WINDOWS
extern void __attribute__((ms_abi)) GetLocalTime(uint16_t *parts);
extern int __attribute__((ms_abi)) TzSpecificLocalTimeToSystemTime(const void *zone, const uint16_t *local, uint16_t *utc);
#endif

static struct st_time st_now(void) {   // on this PC's clock
#if NATIVE_WINDOWS
    uint16_t p[8] = {0};   // year, month, day of the week, day, hour, minute, ...
    GetLocalTime(p);
    return (struct st_time){p[0], p[1], p[3], p[4], p[5]};
#else
    time_t now = time(NULL);
    struct tm t = {0};
    localtime_r(&now, &t);
    return (struct st_time){t.tm_year + 1900, t.tm_mon + 1, t.tm_mday, t.tm_hour, t.tm_min};
#endif
}

static long long st_unix(const struct st_time *t) {   // -1: this PC can't tell
#if NATIVE_WINDOWS
    uint16_t local[8] = {(uint16_t)t->year, (uint16_t)t->month, 0, (uint16_t)t->day, (uint16_t)t->hour, (uint16_t)t->minute}, p[8] = {0};
    if (!TzSpecificLocalTimeToSystemTime(NULL, local, p)) return -1;
    return st_days(p[0], p[1], p[3]) * 86400ll + p[4] * 3600 + p[5] * 60;
#else
    struct tm tm = {.tm_year = t->year - 1900, .tm_mon = t->month - 1, .tm_mday = t->day, .tm_hour = t->hour, .tm_min = t->minute, .tm_isdst = -1};
    return (long long)mktime(&tm);
#endif
}

// "18:30", "18.30", "1830", "18", "6:30 pm", "6pm". 0 when it's a time.
static int st_read_time(const char *s, int *hour, int *minute) {
    int part[2] = {0, 0}, digits[2] = {0, 0}, n = 0;
    while (*s == ' ') s++;
    for (; (*s >= '0' && *s <= '9') || ((*s == ':' || *s == '.') && !n && digits[0]); s++) {
        if (*s == ':' || *s == '.') {
            n = 1;
            continue;
        }
        if (++digits[n] > 4) return -1;
        part[n] = part[n] * 10 + *s - '0';
    }
    if (!n && digits[0] > 2) part[1] = part[0] % 100, part[0] /= 100;
    else if (!digits[0] || digits[0] > 2 || (n && digits[1] != 2)) return -1;
    while (*s == ' ') s++;
    int half = *s | 0x20;
    if (half == 'a' || half == 'p') {
        if (part[0] > 12) return -1;
        part[0] = part[0] % 12 + (half == 'p' ? 12 : 0);
        s++;
        if ((*s | 0x20) == 'm') s++;
        while (*s == ' ') s++;
    }
    if (*s || part[0] > 23 || part[1] > 59) return -1;
    *hour = part[0], *minute = part[1];
    return 0;
}

static const char ST_LETTERS[] = "tTdDfFsSR";
#define ST_NFORMATS 9
static const char *const ST_MONTHS[] = {"January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December"};
static const char *const ST_WEEKDAYS[] = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"};

static void st_from_now(char *out, size_t n, long long seconds) {
    static const struct {
        long long seconds;
        const char *name;
    } units[] = {{31536000, "year"}, {2592000, "month"}, {86400, "day"}, {3600, "hour"}, {60, "minute"}};
    long long far = seconds < 0 ? -seconds : seconds;
    for (size_t i = 0; i < sizeof units / sizeof *units; i++) {
        long long k = far / units[i].seconds;
        if (!k) continue;
        char many[12] = "a";
        if (k > 1) snprintf(many, sizeof many, "%d", (int)k);
        else if (units[i].seconds == 3600) snprintf(many, sizeof many, "an");
        snprintf(out, n, "%s%s %s%s%s", seconds < 0 ? "" : "in ", many, units[i].name, k == 1 ? "" : "s", seconds < 0 ? " ago" : "");
        return;
    }
    snprintf(out, n, "now");
}

static int st_24, st_american = 1;   // what native-clock.txt says of Discord's times and dates (core/clock.py)
static int st_clock_says(const char *key, int without) {
    char v[8];
    const char *said = cr_read_opt("native-clock.txt", key, v, sizeof v);
    return said ? *said == '1' : without;
}

// How Phoenix writes such a timestamp, in English
static void st_look(char *out, size_t n, char letter, const struct st_time *t, long long in) {
    char clock[24], date[40];
    int h = t->hour % 12 ? t->hour % 12 : 12;
    const char *half = t->hour < 12 ? "AM" : "PM", *month = ST_MONTHS[t->month - 1];
    const char *seconds = letter == 'T' || letter == 'S' ? ":00" : "";
    if (st_24) snprintf(clock, sizeof clock, "%02d:%02d%s", t->hour, t->minute, seconds);
    else snprintf(clock, sizeof clock, "%d:%02d%s %s", h, t->minute, seconds, half);
    if (letter == 'd' || letter == 's' || letter == 'S')
        snprintf(date, sizeof date, "%d/%d/%02d", st_american ? t->month : t->day, st_american ? t->day : t->month, t->year % 100);
    else if (st_american) snprintf(date, sizeof date, "%s %d, %d", month, t->day, t->year);
    else snprintf(date, sizeof date, "%d %s %d", t->day, month, t->year);
    if (letter == 't' || letter == 'T') snprintf(out, n, "%s", clock);
    else if (letter == 'd' || letter == 'D') snprintf(out, n, "%s", date);
    else if (letter == 's' || letter == 'S') snprintf(out, n, "%s, %s", date, clock);
    else if (letter == 'f') snprintf(out, n, "%s at %s", date, clock);
    else if (letter == 'F') snprintf(out, n, "%s, %s at %s", ST_WEEKDAYS[st_weekday(st_days(t->year, t->month, t->day))], date, clock);
    else st_from_now(out, n, in);
}

// The window

static int st_can;                          // it can open
static int st_open;
static struct st_time st_at, st_shown;      // the chosen time, and the month on show
static int st_format = 4;                   // f, as a timestamp without one looks
static const char *st_typed_time;           // the field's text, keep()'s
static int st_bad;                          // it's no time
static uint8_t st_pane[CB_HANDLE] __attribute__((aligned(8)));   // whose button was clicked
static uint64_t st_before, st_field_focus;  // what had the keyboard when it opened, and the field
static void *st_window, *st_app;

static void st_close(void) {
    if (st_open && st_window && st_before) cb_focus(st_window, &st_before, st_app);
    st_open = 0;
    dl_own_window(0);
}

static int st_code(char *out, size_t n) {
    long long at = st_bad ? -1 : st_unix(&st_at);
    if (at < 0) return -1;
    snprintf(out, n, "<t:%lld:%c>", at, ST_LETTERS[st_format]);
    return 0;
}

static void st_insert(void) {
    char code[48], typed[56];
    if (st_code(code, sizeof code)) return;
    snprintf(typed, sizeof typed, "%s ", code);
    void *app = st_app;
    st_close();
    if (!composer_type(&st_rows, app, st_pane, typed)) LOG(ST ": no message box to type into\n");
}

// The day in cell i of the month on show, or 0
static int st_cell_day(int i) {
    int day = i + 1 - st_weekday(st_days(st_shown.year, st_shown.month, 1));
    return day > 0 && day <= st_month_days(st_shown.year, st_shown.month) ? day : 0;
}

static void st_clicked(uint32_t button) {
    uint32_t i = button - DL_MSG;
    if (!st_open) return;
    if (i == DL_CLOSE) {
        st_close();
        return;
    }
    if (i == ST_INSERT_IT) {
        st_insert();
        return;
    }
    if (i == ST_COPY) {
        char line[64] = "copy ";
        if (!st_code(line + 5, sizeof line - 5)) panel_request(ST, line);
    } else if (i == ST_BACK || i == ST_AHEAD) st_add_months(&st_shown, i == ST_BACK ? -1 : 1);
    else if (i >= ST_CELL && i < ST_CELL + ST_CELLS && st_cell_day((int)i - ST_CELL)) {
        st_at.year = st_shown.year, st_at.month = st_shown.month, st_at.day = st_cell_day((int)i - ST_CELL);
    } else if (i >= ST_FORMAT && i < ST_FORMAT + ST_NFORMATS) st_format = (int)i - ST_FORMAT;
    // a clicked button takes the keyboard; the field gets it back
    if (st_field_focus && st_window) cb_focus(st_window, &st_field_focus, st_app);
    rd_redraw(DL_VIEW);
}

// For the part with the field: st_typed knows it by this handler
static volatile int st_field_clicked;
static void st_field(uint32_t button) {
    st_field_clicked = (int)button;
    st_clicked(button);
}

static void st_typed(nh_click_fn handler, void **msg) {
    if (handler != st_field || !st_open || !is_input_msg(msg)) return;
    const uint8_t *rc = msg[0];
    if (*(const uint64_t *)(rc + 0x10)) return;
    char now[ST_MAX_TIME + 1];
    const char *p = *(const char *const *)(rc + 0x20);
    size_t len = *(const size_t *)(rc + 0x28), n = 0;
    for (size_t i = 0; i < len && n < ST_MAX_TIME; i++)
        if ((uint8_t)p[i] >= 0x20 && p[i] != 0x7f) now[n++] = p[i];
    now[n] = 0;
    st_typed_time = keep(whole_chars(now));
    st_bad = st_read_time(st_typed_time, &st_at.hour, &st_at.minute) != 0;
    rd_redraw(DL_VIEW);
}

static int st_fill(struct chat_button *b) {
    b->icon = "Clock";
    b->tip = "Insert a timestamp";
    b->on = st_open;
    return 1;
}

static void st_click(void *app, const uint8_t *pane) {
    st_at = st_now();
    st_at.minute = 0;
    if (++st_at.hour == 24) {   // the next full hour is tomorrow
        st_at.hour = 0;
        if (++st_at.day > st_month_days(st_at.year, st_at.month)) st_at.day = 1, st_add_months(&st_at, 1);
    }
    char text[24];
    if (!st_can) {              // no window in this build: a time in backticks to change
        snprintf(text, sizeof text, "`%02d:00` ", st_at.hour);
        if (!composer_type(&st_rows, app, pane, text)) LOG(ST ": no message box to type into\n");
        return;
    }
    snprintf(text, sizeof text, "%02d:00", st_at.hour);
    st_typed_time = keep(text), st_bad = 0;
    st_shown = st_at;
    memcpy(st_pane, pane, sizeof st_pane);
    st_window = NULL;           // the first draw notes the keyboard
    st_24 = st_clock_says("hours24", 0), st_american = st_clock_says("american", 1);
    st_open = 1;
    dl_own_window(1);
}

// Drawing

static void *st_sized(void *node, float width, float height) {
    uint8_t *s = cr_node_style(&node);
    if (width > 0) cr_put(s, DL_S_SIZE, 0, ZOOMED(width));
    if (height > 0) cr_put(s, DL_S_SIZE + 8, 0, ZOOMED(height));
    return DO(FLEX_NONE, node);
}

static void *st_button(unsigned item, const char *label, int on, float width, void *style) {
    char id[32];
    snprintf(id, sizeof id, "oncord-time-%u", item);
    uint8_t size = width > ST_DAY ? MEDIUM : SMALL;   // a small one leaves room for two digits
    void *b = F(MIN_W, F(PAD, dl_button_sized(size, item, keep(id), label, on ? BLUE : BARE, 0xffff, style), 0), 0);
    return st_sized(b, width, ST_DAY);
}

static void *st_centred(void *node, float width, float height) {
    return st_sized(DO(JUSTIFY_CENTER, DO(ITEMS_CENTER, ADD_FIXED(ROW(NEW()), node))), width, height);
}

static void *st_month(void *style, uint32_t strong, uint32_t faint) {
    char title[40], day[4];
    snprintf(title, sizeof title, "%s %d", ST_MONTHS[st_shown.month - 1], st_shown.year);
    void *head = DO(ITEMS_CENTER, ROW(NEW()));
    head = ADD_FIXED(head, DO(FLEX_NONE, dl_button(ST_BACK, "oncord-time-back", "", BARE, icon_named("ChevronSmallLeft", 0xffff), style)));
    head = ADD_FIXED(head, st_centred(dl_text(title, 40, 3, strong), ST_MONTH - 2 * ST_DAY, ST_DAY));
    head = ADD_FIXED(head, DO(FLEX_NONE, dl_button(ST_AHEAD, "oncord-time-ahead", "", BARE, icon_named("ChevronSmallRight", 0xffff), style)));
    void *names = ROW(NEW()), *all = ADD(COL(NEW()), head);
    for (int k = 0; k < 7; k++) {
        snprintf(day, sizeof day, "%.2s", ST_WEEKDAYS[k]);
        names = ADD_FIXED(names, st_centred(dl_text(day, 4, 12, faint), ST_DAY, 24));
    }
    all = ADD(all, names);
    int same = st_shown.year == st_at.year && st_shown.month == st_at.month;
    for (int w = 0; w < ST_WEEKS; w++) {
        void *row = ROW(NEW());
        for (int k = 0; k < 7; k++) {
            int d = st_cell_day(w * 7 + k);
            snprintf(day, sizeof day, "%d", d);
            row = ADD_FIXED(row, d ? st_button((unsigned)(ST_CELL + w * 7 + k), keep(day), same && d == st_at.day, ST_DAY, style) : st_sized(NEW(), ST_DAY, ST_DAY));
        }
        all = ADD(all, row);
    }
    return st_sized(all, ST_MONTH, 0);
}

static void *st_formats(void *style, uint32_t faint) {
    char look[96];
    long long at = st_unix(&st_at), in = at - rd_wall_ms() / 1000;
    void *all = ADD(GAP(COL(NEW()), ZOOMED(4)), dl_text("Format", 20, 12, faint));
    for (int f = 0; f < ST_NFORMATS; f++) {
        st_look(look, sizeof look, ST_LETTERS[f], &st_at, in);
        all = ADD(all, st_button((unsigned)(ST_FORMAT + f), keep(look), f == st_format, ST_FORMATS_WIDTH, style));
    }
    return st_sized(all, ST_FORMATS_WIDTH, 0);
}

// A part of the box, with `above` and `below` it empty
static void *st_part(void *node, float width, float above, float below) {
    void *col = COL(NEW());
    if (above > 0) col = ADD_FIXED(col, st_sized(NEW(), 0, above));
    col = ADD(col, node);
    if (below > 0) col = ADD_FIXED(col, st_sized(NEW(), 0, below));
    return st_sized(ADD_FIXED(ROW(NEW()), F(NODE_MARGIN_LEFT, st_sized(col, width, 0), ZOOMED(ST_PAD))), width + 2 * ST_PAD, 0);
}

static int st_push(uint8_t *div, const char *id, void *node, nh_click_fn click) {
    buf any;
    if (nh_element(any, id, node, click)) return -1;
    ((push_fn)at(CHILDREN_PUSH))(div + DL_DIV_CHILDREN, any);
    return 0;
}

static int st_box(uint8_t *out, void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    const float inside = ST_WIDTH - 2 * ST_PAD;
    buf div;
    uint8_t *s = dl_div(div);
    if (!s) return -1;
    CALL_OUT((into_any_fn)at(DIV_FLEX_COL), out, div);
    s = *(uint8_t **)(*(uint8_t **)(out + DL_DIV_INTER) + DL_INTER_STYLE);
    s[CR_S_DISPLAY] = 1;
    float bg[4];
    cr_hsla(dl_surface(style), bg);
    memset(s + DL_S_BACKGROUND, 0, 0x48);
    memcpy(s + DL_S_BACKGROUND + 8, bg, sizeof bg);
    for (size_t k = 0; k < 4; k++) cr_put(s, CB_S_RADII + 8 * k, 0, ZOOMED(12));

    void *head = ADD(DO(ITEMS_CENTER, ROW(NEW())), F(MIN_W, DO(FLEX_1, dl_text("Insert a Timestamp", 40, 5, strong)), 0));
    head = ADD_FIXED(head, DO(FLEX_NONE, dl_button(DL_CLOSE, "oncord-time-x", "", BARE, icon_named("XSmall", 0xffff), style)));
    if (st_push(out, "oncord-time-head", st_part(head, inside, ST_PAD, 12), st_clicked)) return -1;

    void *in = view_input("oncord-time-text", st_typed_time, "18:30", style);
    if (!in) return -1;
    void *field = ADD_FIXED(DO(ITEMS_CENTER, ROW(NEW())), st_sized(dl_text("Time", 20, 12, faint), 48, 0));
    field = ADD_FIXED(field, st_sized(in, ST_MONTH - 48, 0));
    void *left = ADD(GAP(COL(NEW()), ZOOMED(16)), st_month(style, strong, faint));
    void *pick = GAP(ROW(NEW()), ZOOMED(ST_COLUMNS_GAP));
    pick = ADD_FIXED(ADD_FIXED(pick, st_sized(ADD(left, field), ST_MONTH, 0)), st_formats(style, faint));
    if (st_push(out, "oncord-time-pick", st_part(pick, inside, 0, 16), st_field)) return -1;

    void *row = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(8)));
    row = ADD_FIXED(row, DO(FLEX_NONE, dl_button(ST_INSERT_IT, "oncord-time-insert", "Insert", BLUE, 0xffff, style)));
    row = ADD_FIXED(row, DO(FLEX_NONE, dl_button(ST_COPY, "oncord-time-copy", "Copy", GREY, 0xffff, style)));
    char code[48];
    int no = st_code(code, sizeof code);
    row = ADD_FIXED(row, F(NODE_MARGIN_LEFT, dl_text(no ? "Write the time like 18:30 or 6:30 PM" : code, 60, 15, no ? 0xf07178ff : faint), ZOOMED(8)));
    return st_push(out, "oncord-time-buttons", st_part(row, inside, 0, ST_PAD), st_clicked);
}

static void st_list(struct ov_vec *v, void *window, void **cx) {
    if (!cx || !st_open || !dl_can_draw()) return;
    uint64_t focus = cb_focused(window);
    if (!st_window) st_before = focus, st_field_focus = 0;
    else if (!st_field_focus && focus && focus != st_before) st_field_focus = focus;   // the field took it when it was drawn
    st_window = window, st_app = cx[0];
    void *style = theme_style(cx[0]);
    buf scrim, box, any;
    uint8_t *s = dl_div(scrim);
    if (!s) return;
    dl_fill(s);
    s[CR_S_DISPLAY] = 1;
    s[CR_S_ALIGN_ITEMS] = 4;   // center
    s[DL_S_JUSTIFY] = 4;
    memset(s + DL_S_BACKGROUND, 0, 0x48);
    cr_put(s, DL_S_BACKGROUND + 16, 0, 0.7f);   // black, 70 %
    if (st_box(box, style)) {
        st_open = dl_own = 0;
        return;
    }
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, box);
    ((push_fn)at(CHILDREN_PUSH))(scrim + DL_DIV_CHILDREN, any);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, scrim);
    if (dl_vec_push(v, any)) st_open = dl_own = 0;
}

// Escape closes it and Enter inserts. Other keys go to the field, and to nothing behind the window.
static int st_event(void *window, uint8_t *event, void *app) {
    (void)app;
    if (!st_open || *(uint32_t *)event != CP_TAG_KEY_DOWN) return 0;
    const char *key = *(const char **)(event + CP_KEY_PTR);
    size_t n = *(size_t *)(event + CP_KEY_LEN);
    if (n == 6 && !memcmp(key, "escape", 6)) st_close();
    else if (n == 5 && !memcmp(key, "enter", 5)) st_insert();
    else {
        uint64_t now = cb_focused(window);
        if (now && now != st_before && !(n == 3 && !memcmp(key, "tab", 3))) return 0;
    }
    return CP_SWALLOW;
}

static void st_tick(void) {
    if (st_open && !native_on(ST)) st_close();
}

static void st_install(const struct native_build *b) {
    st_rows.view.b = b;
    int in = !cb_add(b, ST, st_fill, st_click, -1);
    LOG(ST ": %s\n", in ? "a button in the chat bar" : "no button in the chat bar");
}

static void st_window_install(const struct native_build *b) {
    static const int need[] = {DIV_FLEX_COL, NODE_MARGIN_LEFT, INPUT_NEW, INPUT_RENDER, INPUT_NODE};
    int can = B->input_msg_vtable != 0;
    for (size_t i = 0; i < sizeof need / sizeof *need; i++) can &= fits(B, need[i]);
    if (!can || dl_add(b, ST) || ov_on_list(b, DL_OVERLAYS, st_list) || cp_install(b, st_event)) {
        fprintf(stderr, "[oncord] " ST ": no window, the button types a time\n");
        return;
    }
    nh_on_other(st_typed);
    rd_on_tick(st_tick);
    st_can = 1;
}

NATIVE_PLUGIN(send_timestamps, "SendTimestamps", ST_BUILDS, ST_NFN, ST_NDATA, st_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&send_timestamps)
// The window has its own table, dialog.h's
NATIVE_PLUGIN(send_timestamps_window, "SendTimestamps", DL_BUILDS, DL_NFN, CP_NDATA, st_window_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&send_timestamps_window)
