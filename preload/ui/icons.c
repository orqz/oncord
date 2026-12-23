// SPDX-License-Identifier: GPL-3.0-or-later
// Phoenix's icons, by name.

// Phoenix's icons are numbered by their place in a list it builds at start (0x50 bytes each, the
// name first): {entries, count}, or NULL before that
static const uint64_t *icon_list(void) {
    if (!B->icon_list) return NULL;   // not known in this build
#ifdef __APPLE__   // the list itself is at icon_list
    return (const uint64_t *)(base + B->icon_list);
#else              // a pointer to it is
    return *(const uint64_t **)(base + B->icon_list);
#endif
}

// An icon's number by its name, or `fallback` if the list isn't made yet.
static uint16_t icon_named(const char *want, uint16_t fallback) {
    const uint64_t *list = icon_list();
    if (!list || !list[0]) return fallback;
    for (uint64_t i = 0; i < list[1] && i < 0xffff; i++) {
        const uint8_t *e = (const uint8_t *)list[0] + i * 0x50;
        if (*(const size_t *)(e + 8) == strlen(want) && !memcmp(*(const char **)e, want, strlen(want))) return (uint16_t)i;
    }
    return fallback;
}
