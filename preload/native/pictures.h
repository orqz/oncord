// SPDX-License-Identifier: GPL-3.0-or-later
// Pictures from an address, loaded and kept by Phoenix. After widgets.c.
#ifndef ONCORD_PICTURES_H
#define ONCORD_PICTURES_H

#include "chat_rows.h"

#define PIC_LEAF 0xa8          // the same size on every OS (who_reacted)
typedef void *(*pic_push_fn)(void *node, void *leaf);
#ifndef __APPLE__
typedef void *(*pic_leaf_fn)(void *out, void *url, float side, uint32_t round);
#endif

static int pic_can(void) {
    static const int need[] = {NODE_NEW, NODE_ADD, NODE_IMAGE, NODE_PUSH, FLEX_NONE, NODE_FLEX, NODE_MARGIN_LEFT, ITEMS_CENTER};
    for (size_t i = 0; i < sizeof need / sizeof *need; i++)
        if (!fits(B, need[i])) return 0;
    return 1;
}

// Only if pic_can().
static void *pic_node(const char *url, float side, uint32_t round) {
    static uint8_t leaf[PIC_LEAF + 0x18] __attribute__((aligned(16)));
    uint8_t at_url[24] __attribute__((aligned(8)));
    memset(leaf, 0, sizeof leaf);
    cr_smol(at_url, url);
#ifdef __APPLE__   // the leaf goes where x8 says, which C does for a returned struct
    typedef struct {
        uint8_t b[PIC_LEAF];
    } leaf_t;
    *(leaf_t *)leaf = ((leaf_t (*)(void *, float, uint32_t))at(NODE_IMAGE))(at_url, side, round);
#else
    ((pic_leaf_fn)at(NODE_IMAGE))(leaf, at_url, side, round);
#endif
    return DO(FLEX_NONE, ((pic_push_fn)at(NODE_PUSH))(NEW(), leaf));
}

// Each a bit over the one before. urls: a space between two.
static __attribute__((unused)) void *pic_faces(const char *urls, int max, float side) {
    void *row = DO(FLEX_NONE, DO(ITEMS_CENTER, ROW(NEW())));
    for (int k = 0; k < max && *urls; k++) {
        char one[256];
        size_t n = strcspn(urls, " ");
        if (n < sizeof one) {
            memcpy(one, urls, n);
            one[n] = 0;
            void *face = pic_node(one, side, 1);
            row = ADD_FIXED(row, k ? F(NODE_MARGIN_LEFT, face, -side / 4) : face);
        }
        urls += n + (urls[n] == ' ');
    }
    return row;
}

#endif
