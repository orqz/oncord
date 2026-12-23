// SPDX-License-Identifier: GPL-3.0-or-later
// x86-64 inline hooks. The arm64 ones are in macos/native_mac.c.

static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour);
static int replace(uint8_t *fn, size_t len, void *with);

#ifndef __APPLE__   // arm64: macos/native_mac.c
// jmp qword ptr [rip+0]; .quad target   (14 bytes, reaches anywhere)
static void write_jump(uint8_t *at_, void *target) {
    at_[0] = 0xff;
    at_[1] = 0x25;
    memset(at_ + 2, 0, 4);
    memcpy(at_ + 6, &target, 8);
}

static int make_writable(void *at_, size_t n, int on) {
    long ps = sysconf(_SC_PAGESIZE);
    uintptr_t s = (uintptr_t)at_ & ~(ps - 1), e = ((uintptr_t)at_ + n + ps - 1) & ~(ps - 1);
    return mprotect((void *)s, e - s, PROT_READ | PROT_EXEC | (on ? PROT_WRITE : 0));
}

// Moves fn's first n bytes to a trampoline, which it returns, and jumps to detour instead. The
// bytes must be `expect` and must not depend on where they run.
static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour) {
    if (n < 14 || memcmp(fn, expect, n)) return NULL;
    static uint8_t *tramps;
    static size_t used;
    size_t need = (n + 14 + 15) & ~15ul;
    if (need > 4096) return NULL;
    if (!tramps || used + need > 4096) {         // full: start a new page
        uint8_t *page = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (page == MAP_FAILED) return NULL;
        tramps = page;
        used = 0;
    } else if (mprotect(tramps, 4096, PROT_READ | PROT_WRITE)) return NULL;
    uint8_t *t = tramps + used;
    memcpy(t, fn, n);
    write_jump(t + n, fn + n);
    used += need;
    if (mprotect(tramps, 4096, PROT_READ | PROT_EXEC)) return NULL;
    if (make_writable(fn, n, 1)) return NULL;
    write_jump(fn, detour);
    memset(fn + 14, 0xcc, n - 14);   // int3: never reached
    make_writable(fn, n, 0);
    __builtin___clear_cache((char *)fn, (char *)fn + n);
    return t;
}

// Replace a whole function (at least 14 bytes long) with a jump to ours.
static int replace(uint8_t *fn, size_t len, void *with) {
    if (len < 14 || make_writable(fn, len, 1)) return -1;
    write_jump(fn, with);
    memset(fn + 14, 0xcc, len - 14);
    make_writable(fn, len, 0);
    __builtin___clear_cache((char *)fn, (char *)fn + len);
    return 0;
}
#endif


#ifdef HAVE_THEME_START   // (the build tables say where THEME starts)
// hook() for a function whose first bytes end before a relative call: the trampoline makes that
// call again. It is direct (e8 rel32: Windows) or through a GOT slot (ff 15 rel32: Linux). rax is
// free at a call. macOS doesn't need it.
#ifndef __APPLE__
static void *hook_call(uint8_t *fn, const uint8_t *expect, size_t n, void *detour) {
    if (memcmp(fn, expect, n)) return NULL;
    size_t len;                                 // the call's length
    uint8_t *target;                            // callee (e8) or its GOT slot (ff 15)
    if (fn[n] == 0xe8) {
        len = 5;
        target = fn + n + 5 + *(int32_t *)(fn + n + 1);
    } else if (fn[n] == 0xff && fn[n + 1] == 0x15) {
        len = 6;
        target = fn + n + 6 + *(int32_t *)(fn + n + 2);
    } else return NULL;
    if (n + len < 14) return NULL;
    uint8_t *t = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (t == MAP_FAILED) return NULL;
    memcpy(t, fn, n);
    t[n] = 0x48;
    t[n + 1] = 0xb8;               // mov rax, target
    memcpy(t + n + 2, &target, 8);
    t[n + 10] = 0xff;
    t[n + 11] = len == 5 ? 0xd0 : 0x10;   // call rax / call qword ptr [rax]
    write_jump(t + n + 12, fn + n + len);       // jmp back, after the call
    if (mprotect(t, 4096, PROT_READ | PROT_EXEC)) return NULL;
    if (make_writable(fn, n + len, 1)) return NULL;
    write_jump(fn, detour);
    memset(fn + 14, 0xcc, n + len - 14);   // int3: never reached
    make_writable(fn, n + len, 0);
    __builtin___clear_cache((char *)fn, (char *)fn + n + len);
    return t;
}

// The same for a function whose first bytes end before a conditional jump (0f 8x rel32). The
// trampoline makes the jump too: over the jump back to fn, to one that goes where Phoenix's went.
__attribute__((unused)) static void *hook_branch(uint8_t *fn, const uint8_t *expect, size_t n, void *detour) {
    if (n < 8 || n > 64 || memcmp(fn, expect, n) || fn[n] != 0x0f || (fn[n + 1] & 0xf0) != 0x80) return NULL;
    uint8_t *next = fn + n + 6;
    uint8_t *t = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (t == MAP_FAILED) return NULL;
    memcpy(t, fn, n + 2);
    int32_t over = 14, to = *(int32_t *)(fn + n + 2);
    memcpy(t + n + 2, &over, 4);
    write_jump(t + n + 6, next);
    write_jump(t + n + 20, next + to);
    if (mprotect(t, 4096, PROT_READ | PROT_EXEC) || make_writable(fn, n + 6, 1)) return NULL;
    write_jump(fn, detour);
    memset(fn + 14, 0xcc, n + 6 - 14);   // int3: never reached
    make_writable(fn, n + 6, 0);
    __builtin___clear_cache((char *)fn, (char *)fn + n + 6);
    return t;
}
#endif
#endif
