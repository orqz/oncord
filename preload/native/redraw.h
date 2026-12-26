// SPDX-License-Identifier: GPL-3.0-or-later
// Makes Phoenix draw a view again, regularly or right away: docs/native-plugins.md, "Redraw".

// The tick runs on the UI thread (the one of the render hooks), with no App borrowed:
//   Windows  a thread timer, SetTimer(NULL, ...)
//   macOS    dispatch_after_f on the main queue, armed again each tick
//   Linux    a hook on Poller::wait, where Phoenix's event loop sleeps (raw epoll syscalls, so
//            preloading epoll_wait doesn't help). On the UI thread it waits no longer than the next
//            tick; other threads use it too and are left alone.
// App::notify outside an update only marks the window dirty; Phoenix's next frame draws it.
#ifndef ONCORD_REDRAW_H
#define ONCORD_REDRAW_H

#define RD_TICK_MS 500
#define RD_MAX_TICKS 32
#define RD_MAX_VIEWS 32
#define RD_MAX_AFTER 8

typedef void (*rd_tick_fn)(void);
typedef void (*rd_notify_fn)(void *app, uint32_t id_lo, uint32_t id_hi);

static rd_tick_fn rd_ticks[RD_MAX_TICKS];
static size_t rd_nticks;
static rd_notify_fn rd_notify;
static struct {
    void *app;
    uint32_t lo, hi;
} rd_views[RD_MAX_VIEWS];
static int rd_started;
// Pending rd_after calls, `at` as oncord_now_ms(). fn NULL: a free slot
static struct {
    rd_tick_fn fn;
    long long at;
} rd_later[RD_MAX_AFTER];

// Unix time, as the proxy writes
#if NATIVE_WINDOWS
extern void __attribute__((ms_abi)) GetSystemTimeAsFileTime(uint64_t *filetime);
static long long rd_wall_ms(void) {
    uint64_t t = 0;
    GetSystemTimeAsFileTime(&t);
    return (long long)((t - 116444736000000000ull) / 10000);
}
#else
static long long rd_wall_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
#endif

// App::notify(app, entity id low, high), the same in every plugin's table
static void rd_set_notify(void *fn) {
    if (!rd_notify) rd_notify = (rd_notify_fn)fn;
}

// Runs fn about every RD_TICK_MS on the UI thread. 0 when added.
static int rd_on_tick(rd_tick_fn fn) {
    for (size_t i = 0; i < rd_nticks; i++)
        if (rd_ticks[i] == fn) return 0;
    if (rd_nticks == RD_MAX_TICKS) return -1;
    rd_ticks[rd_nticks++] = fn;
    return 0;
}

// Remembers the view a render hook is drawing: cx is its gpui Context (&mut App at +0, the entity
// id as two u32 at +8). slot: the caller's number, below RD_MAX_VIEWS (panel.h uses 0).
static void rd_view(int slot, void **cx) {
    if (slot < 0 || slot >= RD_MAX_VIEWS || !cx) return;
    rd_views[slot].app = cx[0];
    rd_views[slot].lo = ((uint32_t *)cx)[2];
    rd_views[slot].hi = ((uint32_t *)cx)[3];
}

// In px at 100 %; 0 if it can't be told. The plugin's table needs a row for the code that writes
// it, as GAT_BOUNDS in game_activity_toggle/native.addr.h.
#define RD_BOUNDS_AT NUMBER(0x2c08, 0x3d48)   // window: its x, y, width and height (panel.h's PN_BOUNDS_AT)
__attribute__((unused)) static float rd_width(const uint8_t *window) {
    float at_[4], zoom = ((rem_fn)at(REM))(1);
    if (!window || !(zoom > 0) || !mem_read(at_, window + RD_BOUNDS_AT, sizeof at_)) return 0;
    float width = at_[2] / zoom;
    return width > 200 && width < 20000 ? width : 0;
}

static void rd_redraw(int slot) {
    if (slot < 0 || slot >= RD_MAX_VIEWS || !rd_views[slot].app || !rd_notify) return;
    rd_notify(rd_views[slot].app, rd_views[slot].lo, rd_views[slot].hi);
}

static __attribute__((unused)) void rd_run(void) {
    for (size_t i = 0; i < rd_nticks; i++) rd_ticks[i]();
}

// A slot is freed before its call, so a call may ask again. Returns when the next one is due, or 0.
static __attribute__((unused)) long long rd_run_later(long long now) {
    long long next = 0;
    for (int i = 0; i < RD_MAX_AFTER; i++)
        if (rd_later[i].fn && now >= rd_later[i].at) {
            rd_tick_fn fn = rd_later[i].fn;
            rd_later[i].fn = NULL;
            fn();
        }
    for (int i = 0; i < RD_MAX_AFTER; i++)
        if (rd_later[i].fn && (!next || rd_later[i].at < next)) next = rd_later[i].at;
    return next;
}

// If fn is already noted, the sooner time stays. -1 when full.
static __attribute__((unused)) int rd_note_later(int ms, rd_tick_fn fn) {
    long long at = oncord_now_ms() + ms;
    int free_slot = -1;
    for (int i = 0; i < RD_MAX_AFTER; i++) {
        if (rd_later[i].fn == fn) {
            if (at < rd_later[i].at) rd_later[i].at = at;
            return 0;
        }
        if (!rd_later[i].fn && free_slot < 0) free_slot = i;
    }
    if (free_slot < 0) return -1;
    rd_later[free_slot].fn = fn, rd_later[free_slot].at = at;
    return 0;
}

#if NATIVE_WINDOWS
static void __attribute__((ms_abi)) rd_win_tick(HWND_ h, uint32_t msg, uintptr_t id, uint32_t ms) {
    (void)h;
    (void)msg;
    (void)id;
    (void)ms;
    rd_run();
}
static int rd_begin(void) {
    return SetTimer(NULL, 0, RD_TICK_MS, rd_win_tick) != 0;
}
static void __attribute__((ms_abi)) rd_win_later(HWND_ h, uint32_t msg, uintptr_t id, uint32_t ms) {
    (void)h;
    (void)msg;
    (void)ms;
    KillTimer(NULL, id);
    rd_run_later(oncord_now_ms());
}
static __attribute__((unused)) int rd_after(int ms, rd_tick_fn fn) {
    if (rd_note_later(ms, fn)) return -1;
    return SetTimer(NULL, 0, ms > 0 ? (uint32_t)ms : 1, rd_win_later) ? 0 : -1;
}

#elif NATIVE_MAC
// part of libSystem; declared here to avoid its header
struct dispatch_queue_s;
extern struct dispatch_queue_s _dispatch_main_q;
extern uint64_t dispatch_time(uint64_t when, int64_t delta_ns);
extern void dispatch_after_f(uint64_t when, struct dispatch_queue_s *queue, void *context, void (*work)(void *));
static void rd_mac_tick(void *unused) {
    (void)unused;
    rd_run();
    dispatch_after_f(dispatch_time(0, (int64_t)RD_TICK_MS * 1000000), &_dispatch_main_q, NULL, rd_mac_tick);
}
static int rd_begin(void) {
    dispatch_after_f(dispatch_time(0, (int64_t)RD_TICK_MS * 1000000), &_dispatch_main_q, NULL, rd_mac_tick);
    return 1;
}

#elif NATIVE_LINUX
#include <errno.h>
#include <pthread.h>
static pthread_t rd_ui;
static int rd_ui_known;              // set last: other threads come through the wait hook too
static long long rd_next;            // oncord_now_ms() of the next tick (CLOCK_MONOTONIC, as Rust's Instant)
static int rd_waiting;
static int rd_begin(void) {
    rd_ui = pthread_self();
    rd_next = oncord_now_ms() + RD_TICK_MS;
    __atomic_store_n(&rd_ui_known, 1, __ATOMIC_RELEASE);
    return rd_waiting;
}

// polling::Poller::wait(&self, &mut Events, timeout: Option<Duration>) -> io::Result<usize>. The
// timeout is two words, seconds and nanoseconds (0xffffffff: None). The result is in rax:rdx.
#define RD_NO_TIMEOUT 0xffffffffu
struct rd_result {
    uint64_t tag, value;
};
typedef struct rd_result (*rd_wait_fn)(void *poller, void *events, uint64_t secs, uint32_t nanos);
static rd_wait_fn rd_orig_wait;

// to at most `left` ms
static void rd_clamp(uint64_t *secs, uint32_t *nanos, long long left) {
    if (left < 0) left = 0;
    if (*nanos != RD_NO_TIMEOUT && (*secs < (uint64_t)left / 1000 || (*secs == (uint64_t)left / 1000 && *nanos <= (uint32_t)(left % 1000) * 1000000u)))
        return;
    *secs = (uint64_t)left / 1000;
    *nanos = (uint32_t)(left % 1000) * 1000000u;
}

static long long rd_next_later;

static struct rd_result rd_wait_hook(void *poller, void *events, uint64_t secs, uint32_t nanos) {
    if (!__atomic_load_n(&rd_ui_known, __ATOMIC_ACQUIRE) || !pthread_equal(pthread_self(), rd_ui)) return rd_orig_wait(poller, events, secs, nanos);
    long long wake = rd_next_later && rd_next_later < rd_next ? rd_next_later : rd_next;
    rd_clamp(&secs, &nanos, wake - oncord_now_ms());
    struct rd_result r = rd_orig_wait(poller, events, secs, nanos);
    long long now = oncord_now_ms();
    int saved = errno;
    if (rd_next_later && now >= rd_next_later) rd_next_later = rd_run_later(now);
    if (now >= rd_next) {
        rd_next = now + RD_TICK_MS;
        rd_run();
    }
    errno = saved;
    return r;
}

// The wait above wakes for it. UI thread only.
static __attribute__((unused)) int rd_after(int ms, rd_tick_fn fn) {
    if (!rd_waiting || rd_note_later(ms, fn)) return -1;
    long long at = oncord_now_ms() + ms;
    if (!rd_next_later || at < rd_next_later) rd_next_later = at;
    return 0;
}

static void rd_set_wait(const struct native_build *b, int i) {
    if (rd_orig_wait) return;
    rd_orig_wait = (rd_wait_fn)native_hook(b, i, (void *)rd_wait_hook);
    rd_waiting = rd_orig_wait != NULL;
}

#else
static int rd_begin(void) { return 0; }
#endif
#if NATIVE_MAC
static void rd_mac_later(void *unused) {
    (void)unused;
    rd_run_later(oncord_now_ms());
}
static __attribute__((unused)) int rd_after(int ms, rd_tick_fn fn) {
    if (rd_note_later(ms, fn)) return -1;
    dispatch_after_f(dispatch_time(0, (int64_t)ms * 1000000), &_dispatch_main_q, NULL, rd_mac_later);
    return 0;
}
#elif !NATIVE_WINDOWS && !NATIVE_LINUX
static __attribute__((unused)) int rd_after(int ms, rd_tick_fn fn) {
    (void)ms;
    (void)fn;
    return -1;
}
#endif

// Call from a render hook, on Phoenix's UI thread.
static void rd_start(void) {
    if (rd_started) return;
    rd_started = 1;
    if (rd_begin()) LOG("redraw: ticking every %d ms\n", RD_TICK_MS);
    else fprintf(stderr, "[oncord] redraw: no timer on this OS, native plugins redraw only when Phoenix does\n");
}

#endif
