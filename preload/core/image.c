// SPDX-License-Identifier: GPL-3.0-or-later
// Phoenix's image in memory: where it is loaded, which functions have the bytes we expect
// (fits), and safe reads (mem_read).

// Copies n bytes from p; 0 if p isn't readable. write() fails with EFAULT where a read would crash.
#ifdef _WIN32
struct mem_info {
    void *base, *alloc_base;
    uint32_t alloc_protect;
    uint16_t partition;
    size_t size;
    uint32_t state, protect, type;
};
extern size_t __attribute__((ms_abi)) VirtualQuery(const void *, struct mem_info *, size_t);
static int mem_read(void *out, const void *p, size_t n) {
    struct mem_info m;
    for (uintptr_t a = (uintptr_t)p; a < (uintptr_t)p + n; a = (uintptr_t)m.base + m.size) {
        if (VirtualQuery((const void *)a, &m, sizeof m) != sizeof m || m.state != 0x1000 /* MEM_COMMIT */
            || (m.protect & 0x101) /* NOACCESS, GUARD */ || !(m.protect & 0xee) /* some read */)
            return 0;
    }
    memcpy(out, p, n);
    return 1;
}
#else
static int mem_read(void *out, const void *p, size_t n) {
    static int fd[2] = {-1, -1};
    static char busy;        // one at a time, or a thread could read what another wrote
    if (n > 512) return 0;   // what a pipe is sure to hold
    uint8_t copy[512];       // read back also after a partial write, so the pipe stays empty
    ssize_t w = -1, got = -1;
    lock(&busy);
    if (fd[0] >= 0 || !pipe(fd)) w = write(fd[1], p, n);
    if (w > 0) got = read(fd[0], copy, (size_t)w);
    unlock(&busy);
    if (w != (ssize_t)n || got != w) return 0;
    memcpy(out, copy, n);
    return 1;
}
#endif

static uint64_t fnv1a(const uint8_t *p, size_t n) {
    uint64_t h = 0xcbf29ce484222325ull;
    while (n--) h = (h ^ *p++) * 0x100000001b3ull;
    return h;
}

static uintptr_t code_start, code_end;   // Phoenix's code, as its own addresses

#if !defined(__APPLE__) && !defined(_WIN32)   // Windows: find_image (native_win.h)
static int find_base(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size;
    (void)data;
    base = info->dlpi_addr;   // the first object is the program itself
    for (int i = 0; i < info->dlpi_phnum; i++) {
        const ElfW(Phdr) *p = &info->dlpi_phdr[i];
        if (p->p_type == PT_LOAD && (p->p_flags & PF_X)) {
            code_start = p->p_vaddr;
            code_end = p->p_vaddr + p->p_memsz;
        }
    }
    return 1;
}
#endif

// Which of B's functions fit, recorded before oncord hooks anything: a hook changes the bytes a
// later check would read.
static uint8_t b_fits[NALL];
static int b_fits_known;

// Does build b have function i, with the bytes we expect?
static int fits(const struct build *b, int i) {
    if (b == B && b_fits_known) return b_fits[i];
    const struct fn *f = &b->fn[i];
    if (!f->addr || f->addr < code_start || f->addr + f->len > code_end) return 0;
    return fnv1a((const uint8_t *)(base + f->addr), f->len) == f->fnv;
}

// The first function of build b that doesn't fit, or -1 if this is the build.
static int misfit(const struct build *b) {
    int any = 0;
    for (int i = 0; i < NALL; i++) {
        if (b->fn[i].addr && !fits(b, i)) return i;
        any |= b->fn[i].addr != 0;
    }
    return any ? -1 : 0;   // a build with no functions never matches
}

// Does build b have every function in [from, to)?
static int has(const struct build *b, int from, int to) {
    for (int i = from; i < to; i++)
        if (!b->fn[i].addr) return 0;
    return 1;
}
