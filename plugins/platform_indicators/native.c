// SPDX-License-Identifier: GPL-3.0-or-later
// An icon per device after each name, in that device's status colour. Names in chat: native.chat.c.

// DisplayName draws every other name; what it returns goes in a row with the icons after it.
// native-platforms.txt has "id<TAB>desktop:online mobile:idle"; the id is the number in the
// DisplayName's element id: the user's, or in the DM list the DM's channel's.

static char platforms_path[512];

typedef void *(*name_render_fn)(void *out, void *self, void *window, void *cx);
typedef void *(*icon_render_fn)(void *out, void *icon, void *style, void *cx);
static name_render_fn orig_name_render;

// RoleColorEverywhere's, as the hooks go in once: does this name get a colour (an Hsla)?
static int (*name_colour)(const uint8_t *self, const uint8_t *window, void *app, float hsla[4]);
static int (*name_colour_on)(void);

#define NAME_ID 0x88   // DisplayName: its element id's number
enum {
    DESKTOP,
    MOBILE,
    WEB,
    EMBEDDED,
    NDEVICES
};
static const char *const DEVICE_NAME[NDEVICES] = {"desktop", "mobile", "web", "embedded"};
static const char *const DEVICE_ICON[NDEVICES] = {"Screen", "MobilePhone", "GlobeEarth", "GameController"};
// In 2.0.101989, until Phoenix makes the list (when it first draws an icon)
static int device_icon[NDEVICES] = {0x220, 0x19d, 0x141, 0x13e};
static int icons_checked;

static int find_icons(void) {
    if (icons_checked) return icons_checked > 0;
    const uint64_t *list = icon_list();
    if (!list || !list[0]) return 1;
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
        if (found[k] < 0) {
            LOG("platforms: no %s icon\n", DEVICE_ICON[k]);
            icons_checked = -1;
            return 0;
        }
    memcpy(device_icon, found, sizeof found);
    icons_checked = 1;
    LOG("platforms: icons %#x %#x %#x %#x\n", device_icon[0], device_icon[1], device_icon[2], device_icon[3]);
    return 1;
}
struct devices {
    uint64_t id;
    uint32_t rgba[NDEVICES];
};
// Any thread: chat may be drawn on another one (struct nf_file).
struct platforms {
    struct nf_data file;
    size_t mask;
    struct devices slots[];
};

static uint32_t status_colour(const char *s) {
    if (!strcmp(s, "online")) return 0x23a55aff;
    if (!strcmp(s, "idle")) return 0xf0b232ff;
    if (!strcmp(s, "dnd")) return 0xf23f43ff;
    return 0x80848eff;
}

static struct nf_data *platforms_parse(FILE *f, const struct nf_data *was) {
    (void)was;
    size_t slots = nf_slots(nf_lines(f)), used = 0;
    struct platforms *p = calloc(1, sizeof *p + slots * sizeof *p->slots);
    if (!p) return NULL;
    p->mask = slots - 1;
    char *line = NULL;
    size_t len = 0;
    while (getline(&line, &len, f) > 0) {
        char *rest;
        uint64_t id = strtoull(line, &rest, 10);
        if (!id || *rest != '\t') continue;
        struct devices d = {id, {0}};
        for (char *w = rest + 1, *next; *w; w = next) {
            next = w + strcspn(w, " \n");
            if (*next) *next++ = 0;
            char *colon = strchr(w, ':');
            if (!colon) continue;
            *colon = 0;
            for (int k = 0; k < NDEVICES; k++)
                if (!strcmp(w, DEVICE_NAME[k])) d.rgba[k] = status_colour(colon + 1);
        }
        size_t i = NF_HASH(id) & p->mask;
        while (p->slots[i].id && p->slots[i].id != id) i = (i + 1) & p->mask;
        if (!p->slots[i].id && ++used > slots / 2) break;
        p->slots[i] = d;
    }
    free(line);
    return &p->file;
}
static struct nf_file platforms_file = {.path = platforms_path, .parse = platforms_parse, .keep = 1};

// All 0 if the file doesn't have the user. Phoenix keeps a name's drawing until that user changes,
// so the first draw after the proxy's update has to see it. Any thread.
static struct devices devices_for(uint64_t id) {
    struct devices d = {0};
    nf_enter();
    const struct platforms *p = (const struct platforms *)nf_get(&platforms_file);
    if (p && id)
        for (size_t i = NF_HASH(id) & p->mask; p->slots[i].id && !d.id; i = (i + 1) & p->mask)
            if (p->slots[i].id == id) d = p->slots[i];
    nf_leave();
    return d;
}

static int platforms_on(void) { return plugin_on("PlatformIndicators"); }

// A mana Icon, laid out as Phoenix's own code builds one (0x78 bytes).
#define ICON_LEN 0x78
#define ICON_IMAGE 0x0      // -1: no fixed image
#define ICON_TINTED 0x20    // 1: in the colour that follows
#define ICON_COLOUR 0x24
#define ICON_SIZE 0x40      // 0 tiny .. 2 about the name's text height
#define ICON_KIND 0x48
#define ICON_SCALE 0x68
#define ICON_NAME 0x70
static void make_icon(uint8_t icon[ICON_LEN], uint16_t name, uint32_t rgba, uint32_t size) {
    memset(icon, 0, ICON_LEN);
    *(int64_t *)(icon + ICON_IMAGE) = -1;
    *(uint32_t *)(icon + ICON_TINTED) = 1;
    *(uint32_t *)(icon + ICON_COLOUR) = rgba;
    *(uint32_t *)(icon + ICON_SIZE) = size;
    icon[ICON_KIND] = 0xff;
    *(float *)(icon + ICON_SCALE) = 1.0f;
    *(uint16_t *)(icon + ICON_NAME) = name;
}

// Where a name is drawn, by its element id's name (same layout on every OS). Its text is inline
// (the kind byte is the length, up to 23), static (0x18: address, length) or shared (0x19: a
// pointer 16 bytes before the text, length).
#define NAME_ID_KIND 0x80   // 5: a name with a number
#define NAME_ID_TEXT 0x90   // the name's kind byte; address at +8, length at +0x10
enum {
    PLACE_LIST,
    PLACE_BADGES,
    PLACE_MESSAGES,
    NPLACES
};
static int name_place(const uint8_t *self) {
    if (self[NAME_ID_KIND] != 5) return PLACE_LIST;
    const uint8_t *s = self + NAME_ID_TEXT;
    const char *text;
    size_t n;
    if (*s < 0x18) text = (const char *)s + 1, n = *s;
    else if (*s == 0x18) text = *(const char *const *)(s + 8), n = *(const size_t *)(s + 0x10);
    else if (*s == 0x19) text = *(const char *const *)(s + 8) + 16, n = *(const size_t *)(s + 0x10);
    else return PLACE_LIST;
    if (log_on && text) {   // each new name once, to correct the lists below from a running Phoenix
        static const char *seen[64];
        static size_t nseen;
        size_t i = 0;
        while (i < nseen && seen[i] != text) i++;
        if (i == nseen && nseen < 64) {
            seen[nseen++] = text;
            LOG("platforms: a name at \"%.*s\"\n", (int)(n < 64 ? n : 64), text);
        }
    }
    // the four names that aren't the list have four different lengths
    switch (n) {
        case 12: return memcmp(text, "profile-name", 12) ? PLACE_LIST : PLACE_BADGES;
        case 17: return memcmp(text, "reply-styled-name", 17) ? PLACE_LIST : PLACE_MESSAGES;
        case 18: return memcmp(text, "thread-styled-name", 18) ? PLACE_LIST : PLACE_MESSAGES;
        case 19: return memcmp(text, "message-styled-name", 19) ? PLACE_LIST : PLACE_MESSAGES;
    }
    return PLACE_LIST;
}
static int place_on(int place) {
    static uint64_t cache = UINT64_MAX;   // the state's number, then a bit per switch: one word, as any thread asks
    unsigned gen = state_gen();
    uint64_t on = __atomic_load_n(&cache, __ATOMIC_RELAXED);
    if (on >> NPLACES != gen) {
        on = (uint64_t)gen << NPLACES;
        static const char *const KEY[NPLACES] = {"list", "badges", "messages"};
        for (int k = 0; k < NPLACES; k++) {
            const char *v = native_setting("PlatformIndicators", KEY[k], "bool");
            if (!v || v[0] != '0') on |= 1u << k;
        }
        __atomic_store_n(&cache, on, __ATOMIC_RELAXED);
    }
    return on >> place & 1;
}
// The gap Phoenix leaves before its own badges, as an empty Div. A Div's boxed Interactivity is at
// +8, its StyleRefinement at +0x448 there, the width (u32 tag, 0 pixels; f32) at +0x1e8, on every
// OS.
#define NAME_GAP_PX 4.0f
static void push_name_gap(uint8_t *box) {
    buf gap, any;
    CALL_OUT((div_new_fn)at(DIV_NEW), gap, (void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(gap + 0x8);
    uint8_t *style = inter ? *(uint8_t **)(inter + 0x448) : NULL;
    if (style) {   // always there: Phoenix's own setters don't check
        float px = NAME_GAP_PX;
        uint32_t tag = 0;
        memcpy(style + 0x1e8, &tag, 4);
        memcpy(style + 0x1e8 + 4, &px, 4);
    }
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), any, gap);
    ((push_fn)at(CHILDREN_PUSH))(box + 0x40, any);
}

// The Friends row makes a DisplayName ("friend-name") only when the display name and the username
// differ, else plain text without icons. That branch is patched out while the plugin and its "list"
// switch are on. The patch is right after the compare.
struct friend_patch {
    const char *version;   // as BUILDS has it; {0} ends the list
    uintptr_t addr;
    uint8_t n;
    uint8_t from[8], to[8];
};
#if defined(__APPLE__) && defined(__aarch64__)
// add x10, x10, #0x810; cbz w0, (the text) -> nop
static const struct friend_patch FRIEND_PATCHES[] = {
    {"2.0.101989", 0x101e9952c, 8, {0x4a, 0x41, 0x20, 0x91, 0x80, 0x02, 0x00, 0x34}, {0x4a, 0x41, 0x20, 0x91, 0x1f, 0x20, 0x03, 0xd5}},
    {"2.0.102170", 0x101e9952c, 8, {0x4a, 0x81, 0x10, 0x91, 0x80, 0x02, 0x00, 0x34}, {0x4a, 0x81, 0x10, 0x91, 0x1f, 0x20, 0x03, 0xd5}},
    {0},
};
static int write_code(void *at_, const void *bytes, size_t n);   // macos/native_mac.c
static int friend_write(uint8_t *at_, const uint8_t *bytes, size_t n) { return write_code(at_, bytes, n); }
#elif defined(__APPLE__)
static const struct friend_patch FRIEND_PATCHES[] = {{0}};   // Intel Macs: nothing native runs
static int friend_write(uint8_t *at_, const uint8_t *bytes, size_t n) {
    (void)at_;
    (void)bytes;
    (void)n;
    return -1;
}
#else
#if defined(_WIN32)
// test al, al; je rel32 (the text) -> 6-byte nop
static const struct friend_patch FRIEND_PATCHES[] = {
    {"2.0.101989", 0x2a7c26e, 8, {0x84, 0xc0, 0x0f, 0x84, 0x99, 0x00, 0x00, 0x00}, {0x84, 0xc0, 0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00}},
    {"2.0.102170", 0x2a7c26e, 8, {0x84, 0xc0, 0x0f, 0x84, 0x99, 0x00, 0x00, 0x00}, {0x84, 0xc0, 0x66, 0x0f, 0x1f, 0x44, 0x00, 0x00}},
    {0},
};
#else
// test al, al; je rel8 (the text) -> 2-byte nop
static const struct friend_patch FRIEND_PATCHES[] = {
    {"2.0.101989", 0xcdefd6c, 4, {0x84, 0xc0, 0x74, 0x5d}, {0x84, 0xc0, 0x66, 0x90}},
    {"2.0.102170", 0xcdf00ac, 4, {0x84, 0xc0, 0x74, 0x5d}, {0x84, 0xc0, 0x66, 0x90}},
    {"2.0.102204", 0xcdf206c, 4, {0x84, 0xc0, 0x74, 0x5d}, {0x84, 0xc0, 0x66, 0x90}},
    {0},
};
#endif
static int friend_write(uint8_t *at_, const uint8_t *bytes, size_t n) {
    if (make_writable(at_, n, 1)) return -1;
    memcpy(at_, bytes, n);
    make_writable(at_, n, 0);
    __builtin___clear_cache((char *)at_, (char *)at_ + n);
    return 0;
}
#endif
static int friend_patched;   // 1: in, 0: Phoenix's bytes, -1: left alone (not this build, or it failed)

// Only where the bytes are what we expect.
static void friend_rows_sync(int want) {
    static struct friend_patch here_;
    const struct friend_patch *p = &here_;
    if (friend_patched < 0 || want == friend_patched) return;
    if (!p->version) {
        const struct friend_patch *f = FRIEND_PATCHES;
        while (f->version && strcmp(table_version(), f->version)) f++;
        here_ = *f;
        if (p->version && !patch_here(&here_.addr, here_.from, here_.to, p->n)) here_.version = NULL;
    }
    if (!p->version || p->addr < code_start || p->addr + p->n > code_end) {
        friend_patched = -1;
        return;
    }
    uint8_t *at_ = (uint8_t *)(base + p->addr);
    const uint8_t *now = want ? p->from : p->to, *next = want ? p->to : p->from;
    if (memcmp(at_, now, p->n) || friend_write(at_, next, p->n)) {
        LOG("platforms: couldn't %s the Friends rows' name check\n", want ? "patch" : "restore");
        friend_patched = -1;
        return;
    }
    friend_patched = want;
    LOG("platforms: Friends rows %s\n", want ? "always draw a DisplayName" : "back to Phoenix's own");
}

// Puts a drawn name in a Div whose text has the colour. Styles keep it at +0x88 (u32 tag, an Hsla).
static void colour_name(void *out, const float hsla[4]) {
    buf box;
    CALL_OUT((div_new_fn)at(DIV_NEW), box, (void *)(base + B->div_location));
    uint8_t *inter = *(uint8_t **)(box + 0x8);
    uint8_t *style = inter ? *(uint8_t **)(inter + 0x448) : NULL;
    if (style) {
        uint32_t some = 1;
        memcpy(style + 0x88, &some, 4);
        memcpy(style + 0x8c, hsla, 4 * sizeof *hsla);
    }
    ((push_fn)at(CHILDREN_PUSH))(box + 0x40, out);
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), out, box);
}

// DisplayName: how its style shows (0 not at all, 1 still, 2 moving, as in profiles), the effect (0: one
// colour) and the font (0: Discord's own). Same layout on every OS.
#define NAME_MOTION 0x107
#define NAME_EFFECT 0x108
#define NAME_FONT 0x109
// Nothing moves in a name of one colour, but Phoenix would draw the window 60 times a second for
// it, as long as the profile is open.
static void keep_plain_still(uint8_t *self) {
    if (self[NAME_MOTION] == 2 && !self[NAME_EFFECT] && !self[NAME_FONT]) self[NAME_MOTION] = 1;
}

static void *name_render_hook(void *out, uint8_t *self, void *window, void *cx) {
    friend_rows_sync(platforms_on() && place_on(PLACE_LIST));
    uint64_t id = *(uint64_t *)(self + NAME_ID);   // read these now: render takes self
    int place = name_place(self);
    keep_plain_still(self);
    float hsla[4];
    int colour = name_colour && name_colour(self, window, cx, hsla);
    void *r = CALL_OUT(orig_name_render, out, self, window, cx);
    if (colour) colour_name(out, hsla);
    if (!place_on(place)) return r;
    struct devices d = devices_for(id);
    int icons = 0;
    for (int k = 0; k < NDEVICES; k++) icons += d.rgba[k] != 0;
    if (!icons || !platforms_on() || !find_icons()) return r;
    uint8_t *style = theme_style(cx);
    buf box, next;
    CALL_OUT((div_new_fn)at(DIV_NEW), box, (void *)(base + B->div_location));
    CALL_OUT((into_any_fn)at(DIV_FLEX), next, box);
    memcpy(box, next, sizeof next);
    ((push_fn)at(CHILDREN_PUSH))(box + 0x40, out);
    push_name_gap(box);
    for (int k = 0; k < NDEVICES; k++) {
        if (!d.rgba[k]) continue;
        // bigger than the 0x78 / 0x20 bytes we know of, and zeroed: garbage past the end showed
        static uint8_t icon[0x200] __attribute__((aligned(16)));
        buf any;
        memset(icon, 0, sizeof icon);
        memset(any, 0, sizeof any);
        make_icon(icon, (uint16_t)device_icon[k], d.rgba[k], 2);
        CALL_OUT((icon_render_fn)at(ICON_RENDER), any, icon, style, cx);
        ((push_fn)at(CHILDREN_PUSH))(box + 0x40, any);
    }
    CALL_OUT((into_any_fn)at(DIV_INTO_ANY), out, box);
    return r;
}

// NAME_VIEW is the view element around DisplayName. At +0x450 it has its entity's id (two u32s, 0:
// none), at +0x3a0 an optional cached style (tag 2: none). With an entity, Phoenix keeps the last
// drawing and misses a change in our file, so while the plugin is on the id is cleared.
typedef void *(*name_view_fn)(void *out, uint8_t *self, void *a, void *b, void *window, void *c);
static name_view_fn orig_name_view;
__attribute__((used, visibility("hidden"))) void oncord_name_view_seen(uint8_t *self) {
    int icons = __atomic_load_n(&platforms_file.cur, __ATOMIC_ACQUIRE) && platforms_on();
    if (icons || (name_colour_on && name_colour_on())) *(uint32_t *)(self + 0x450) = 0;
}
#ifndef __APPLE__   // macOS: an arm64 stub calls oncord_name_view_seen (macos/native_mac.c)
static void *name_view_hook(void *out, uint8_t *self, void *a, void *b, void *window, void *c) {
    oncord_name_view_seen(self);
    return orig_name_view(out, self, a, b, window, c);
}
#define NAME_DETOUR name_render_hook
#define NAME_VIEW_DETOUR name_view_hook
#endif

#if !defined(__APPLE__) && !defined(_WIN32)   // macOS, Windows: in their native_builds.h
static const uint8_t NAME_START[17] = {
    // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x1000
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
    0x00,
    0x10,
    0x00,
    0x00,
};

static const uint8_t NAME_VIEW_START[14] = {
    // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x78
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
    0x83,
    0xec,
    0x78,
};
#endif

static void pic_install(void);

static void install_platforms(void) {
    if (!B->fn[NAME_RENDER].addr) {
        LOG("platforms: not ported to this build\n");
        return;
    }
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
    orig_name_render = hook_at(NAME_RENDER, NAME_START, (void *)NAME_DETOUR);
    LOG("platforms: %s\n", orig_name_render ? "hooked display names" : "couldn't hook display names");
    if (orig_name_render) orig_name_view = hook_at(NAME_VIEW, NAME_VIEW_START, (void *)NAME_VIEW_DETOUR);
#ifdef __APPLE__
    oncord_name_view_tramp = (uintptr_t)RAW(orig_name_view);
#endif
    pic_install();
}
