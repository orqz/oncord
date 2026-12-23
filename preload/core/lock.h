// SPDX-License-Identifier: GPL-3.0-or-later
// A small lock: a static char, 0 when free. Never call Phoenix while holding one: it may come back
// into a hook that wants it.

#ifdef _WIN32
extern int __attribute__((ms_abi)) SwitchToThread(void);
static void lock_wait(void) { SwitchToThread(); }
#else
#include <unistd.h>
static void lock_wait(void) { usleep(50); }
#endif

static void lock(char *busy) {
    while (__atomic_test_and_set(busy, __ATOMIC_ACQUIRE)) lock_wait();
}
static void unlock(char *busy) { __atomic_clear(busy, __ATOMIC_RELEASE); }
