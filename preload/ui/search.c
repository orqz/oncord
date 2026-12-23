// SPDX-License-Identifier: GPL-3.0-or-later
// How the Plugins search matches (tests/test_native_page_state.py).

// Does text contain want? Ignores case, spaces, '-' and '_': "who reacted" finds WhoReacted.
static int matches(const char *text, const char *want) {
#define SKIP(c) ((c) == ' ' || (c) == '-' || (c) == '_')
    while (SKIP(*want)) want++;
    if (!*want) return 1;
    for (; text && *text; text++) {
        const char *t = text, *w = want;
        while (*t && *w) {
            if (SKIP(*w)) {
                w++;
                continue;
            }
            if (SKIP(*t) && t != text) {
                t++;
                continue;
            }
            if ((*t | 0x20) != (*w | 0x20)) break;
            t++, w++;
        }
        while (SKIP(*w)) w++;
        if (!*w) return 1;
    }
    return 0;
#undef SKIP
}
