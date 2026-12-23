// SPDX-License-Identifier: GPL-3.0-or-later
// AnonymiseFileNames' button on each file above the chat bar: a random name for this one or not. Same
// idea as Vencord's anonymiseFileNames. The Python half renames it.

#include "native.addr.h"

// Phoenix puts a file's buttons in its bar one by one: (out: bar, bar, &button) -> the bar with it.
// Ours goes in just before "Remove Attachment", made the same way.
#define AFN_BUTTON 0x58
#define AFN_B_ID 0x0            // ElementId: 5 is a number (at 8, the file's) with a name (SharedString at 0x10)
#define AFN_B_TIP 0x28          // SharedString
#define AFN_B_CLICK 0x40        // Option<Rc<dyn Fn(&ClickEvent, &mut Window, &mut App)>>
#define AFN_B_ICON 0x50         // u16
#define AFN_BAR 0x2c8
#define AFN_BEFORE "tile-remove"

typedef void *(*afn_append_fn)(void *out, void *bar, void *button);
static afn_append_fn afn_append_orig;

// What was clicked, per file: its click handler (an Rc that is never freed) and the choice
#define AFN_FILES 128
static struct afn_file {
    uint64_t strong, weak, id;
    int choice;                 // 0 none, 1 keeps its name, 2 gets a new one
} afn_files[AFN_FILES];
static int afn_next, afn_said_hello;
static void *afn_vtable[6];     // drop (none), size, align, call_once, call_mut, call

static struct afn_file *afn_file(uint64_t id) {
    for (int i = 0; i < AFN_FILES; i++)
        if (afn_files[i].strong && afn_files[i].id == id) return &afn_files[i];
    struct afn_file *f = &afn_files[afn_next++ % AFN_FILES];
    *f = (struct afn_file){1ull << 32, 1, id, 0};
    return f;
}
static int afn_renamed(const struct afn_file *f) {
    return f->choice ? f->choice - 1 : native_setting_on("AnonymiseFileNames", "anonymiseByDefault", 1);
}
static void afn_clicked(uint64_t *id, void *event, void *window, void *app) {
    (void)event;
    (void)window;
    (void)app;
    char command[40];
    struct afn_file *f = afn_file(*id);
    int on = !afn_renamed(f);
    f->choice = 1 + on;
    snprintf(command, sizeof command, "%s %llu", on ? "rename" : "keep", (unsigned long long)*id);
    panel_request("AnonymiseFileNames", command);
    cb_redraw();
}

static int afn_is_remove(const uint8_t *button) {
    const char *name;
    uint64_t len;
    memcpy(&name, button + AFN_B_ID + 0x18, 8);
    memcpy(&len, button + AFN_B_ID + 0x20, 8);
    return button[AFN_B_ID] == 5 && button[AFN_B_ID + 0x10] == 24 && len == sizeof AFN_BEFORE - 1 && !memcmp(name, AFN_BEFORE, len);
}

static void *afn_append(void *out, void *bar, uint8_t *button) {
    if (!native_on("AnonymiseFileNames") || !afn_is_remove(button)) return CALL_OUT(afn_append_orig, out, bar, button);
    if (!afn_said_hello) {      // Phoenix counts its files from 1 each time it starts
        afn_said_hello = 1;
        panel_request("AnonymiseFileNames", "start");
    }
    uint8_t ours[AFN_BUTTON] __attribute__((aligned(16))) = {0}, with[AFN_BAR] __attribute__((aligned(16)));
    uint64_t id;
    memcpy(&id, button + AFN_B_ID + 8, 8);
    struct afn_file *f = afn_file(id);
    int on = afn_renamed(f);
    uint16_t icon = icon_named(on ? "EmojiDisguisedFace" : "IdCard", 0);
    void *click[2] = {&f->strong, afn_vtable};
    f->strong++;
    ours[AFN_B_ID] = 5;
    memcpy(ours + AFN_B_ID + 8, &id, 8);
    cb_str(ours + AFN_B_ID + 0x10, "oncord-tile-name");
    cb_str(ours + AFN_B_TIP, on ? "Keep This File's Name" : "Give It a Random Name");
    memcpy(ours + AFN_B_CLICK, click, sizeof click);
    memcpy(ours + AFN_B_ICON, &icon, 2);
    CALL_OUT(afn_append_orig, with, bar, ours);
    return CALL_OUT(afn_append_orig, out, with, button);
}

#if NATIVE_MAC
// arm64: `out` comes in x8; the stub makes it the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_afn_append_thunk\n"
    "_oncord_afn_append_thunk:\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_afn_append\n");
void oncord_afn_append_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_afn_append(void *out, void *bar, uint8_t *button) {
    return afn_append(out, bar, button);
}
#define AFN_DETOUR ((void *)oncord_afn_append_thunk)
#else
#define AFN_DETOUR ((void *)afn_append)
#endif

static void afn_install(const struct native_build *b) {
    afn_vtable[1] = afn_vtable[2] = (void *)8;
    afn_vtable[3] = afn_vtable[4] = afn_vtable[5] = RAW(afn_clicked);
    afn_append_orig = (afn_append_fn)native_hook(b, AFN_APPEND, AFN_DETOUR);
    LOG("AnonymiseFileNames: %s\n", afn_append_orig ? "a button on each file" : "no button on the files");
}

NATIVE_PLUGIN(anonymise_file_names, "AnonymiseFileNames", AFN_BUILDS, AFN_NFN, 0, afn_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&anonymise_file_names)
