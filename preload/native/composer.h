// SPDX-License-Identifier: GPL-3.0-or-later

#ifndef ONCORD_COMPOSER_H
#define ONCORD_COMPOSER_H

#define COMPOSER_NAME_LEN 0x36

struct composer_string {
    size_t cap;
    const char *ptr;
    size_t len;
};   // Rust's String
typedef void (*composer_update_fn)(void *app, void *entity, const char *name, size_t name_len,
    void *closure, const void *vtable);

static int composer_vtable_ok(uintptr_t vt, const void *callback) {
    const uintptr_t *w = (const uintptr_t *)(base + vt);
    return w[1] == 0x18 && w[2] == 8 && RAW((void *)w[4]) == RAW(callback);
}

static size_t composer_offset(const uint8_t *instruction) {
    uint32_t v;
#if NATIVE_MAC
    memcpy(&v, instruction, 4);
    return v >> 5 & 0xffff;
#else
    memcpy(&v, instruction + 3, 4);
    return v;
#endif
}

static int composer_insert(const struct native_build *b, int i_update, int i_insert, int i_name,
    int i_vtable, int i_editor, void *app, uint8_t *pane,
    const char *text, size_t len) {
    if (!app || !pane || !text || !len) return 0;
    uintptr_t vtable = b->data[i_vtable].addr;
    if (!composer_vtable_ok(vtable, NATIVE_AT(b, i_insert))) {
        fprintf(stderr, "[oncord] composer: the insert callback isn't where it was, nothing typed\n");
        return 0;
    }
    struct composer_string s = {0, text, len};
    struct composer_string *some = &s;          // Option<&String>: the callback takes it
    void *entity = pane + composer_offset(NATIVE_DATA(b, i_editor));
    uint8_t done = 0;
    void *closure[3] = {&some, entity, &done};
    ((composer_update_fn)NATIVE_AT(b, i_update))(app, entity, (const char *)NATIVE_DATA(b, i_name),
        COMPOSER_NAME_LEN, closure, (const void *)(base + vtable));
    return done;
}

#endif
