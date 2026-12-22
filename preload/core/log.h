// SPDX-License-Identifier: GPL-3.0-or-later
// LOG() (only with ONCORD_DEBUG) and a millisecond clock.

static int log_on;
#define LOG(...) \
    do { \
        if (log_on) fprintf(stderr, "[oncord] native: " __VA_ARGS__); \
    } while (0)
#ifndef _WIN32
#include <time.h>
static long long oncord_now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
#endif
