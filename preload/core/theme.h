// SPDX-License-Identifier: GPL-3.0-or-later

#pragma once
#include <stddef.h>
#include <stdint.h>

#define THEME_COLOURS 0x10   // theme (what THEME returns): the reference to its colours, a tag and a pointer
#define THEME_BASE 0x20      //   and to those they were worked out from, tag -1 for none

static uint32_t *theme_colours(const uint8_t *ref) {
    static const uint8_t in[] = {0, 0x70, 0x10};   // how far into what it points at
    uint64_t tag = *(const uint64_t *)ref;
    uint8_t *p = *(uint8_t *const *)(ref + 8);
    return tag < sizeof in && p ? (uint32_t *)(p + in[tag]) : NULL;
}
