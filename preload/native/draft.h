// SPDX-License-Identifier: GPL-3.0-or-later
// Reads what is typed in a message box. It changes nothing there.

// The chat pane has its box as an Entity<RichTextState> (composer.h types into it). Its text is a String in
// that state, as it will be sent: mentions and emojis are already in Discord's own form. Phoenix's
// character counter reads it the same way, while the pane is drawn:
//     read(&app's entities, the entity's index, its generation) -> Option<&dyn Any>, in two registers
// Rows a plugin's table needs (copy them from preview_message/native.addr.h):
//   read   fn    that function
//   type   data  the TypeId of RichTextState
//   editor data  composer.h's
// and, so that a build with other offsets is noticed, the counter's loads of the text's pointer and length.

#ifndef ONCORD_DRAFT_H
#define ONCORD_DRAFT_H

#include "composer.h"

#define DR_ENTITIES 0x28        // in the App
#define DR_TEXT_PTR 0x38        // in RichTextState
#define DR_TEXT_LEN 0x40
#define DR_LONGEST (1 << 20)    // more than that isn't a message

struct draft_rows {
    const struct native_build *b;
    int read;                   // fn
    int type, editor;           // data
};

// An entity's value if it has this type, else NULL. `id`: the 8 bytes a handle or an Entity starts with.
// NULL too while Phoenix has it borrowed itself.
static const uint8_t *draft_entity(const struct draft_rows *r, uint8_t *app, const uint8_t *id, const void *type) {
    uint32_t at_[2];
    void *any[2];               // the value, its vtable
    uint8_t is[16];
    memcpy(at_, id, sizeof at_);
#if NATIVE_WINDOWS
    oncord_call2_3(NATIVE_AT(r->b, r->read), app + DR_ENTITIES, at_[0], at_[1], any);
#else
    struct pair {
        void *p[2];
    } got = ((struct pair (*)(void *, uint32_t, uint32_t))NATIVE_AT(r->b, r->read))(app + DR_ENTITIES, at_[0], at_[1]);
    memcpy(any, got.p, sizeof any);
#endif
    if (!any[0]) return NULL;
    cp_type_of(((const uintptr_t *)any[1])[3], is, any[0]);
    return memcmp(is, type, sizeof is) ? NULL : any[0];
}

// What is typed in this pane's box: its text (borrowed, not ended by a 0) and length. NULL if it can't be read.
static const char *draft_text(const struct draft_rows *r, void *app, const uint8_t *pane, size_t *len) {
    const uint8_t *state = draft_entity(r, app, pane + composer_offset(NATIVE_DATA(r->b, r->editor)), NATIVE_DATA(r->b, r->type));
    if (!state) return NULL;
    const char *text;
    memcpy(&text, state + DR_TEXT_PTR, sizeof text);
    memcpy(len, state + DR_TEXT_LEN, sizeof *len);
    return text && *len <= DR_LONGEST ? text : NULL;
}

#endif
