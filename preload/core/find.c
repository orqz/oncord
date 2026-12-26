// SPDX-License-Identifier: GPL-3.0-or-later
// Finds what oncord uses in a Phoenix it has no tables for, by the prints from tools/re/prints.py.
// An address counts only if exactly one place fits and nothing speaks against it. Also built for
// tools/re/find_main.c, so read_ahead(p, n) comes from the including file.

struct print {
    uint32_t at, size;         // where it was, from FIND_LOW
    uint32_t fields, nfields;  // FIELDS: the steps to each address in its code
    uint32_t uses, near;
    uint8_t nuses, nnear;
    uint8_t alone;
    uint64_t head, fnv;        // its first 8 bytes and the hash of all of it, with 0 for addresses
};
enum use_kind {
    USE_REL,
    USE_GOT,
    USE_B26,
    USE_LO12
};
struct use {        // code that uses it: in print `print`, `at` bytes from its start
    uint32_t print;
    uint8_t kind;
    uint16_t more;  // x86-64: bytes from the address to the instruction's end. USE_LO12: instructions back to the adrp
    uint32_t at;
};
struct near {       // the function `step` places on is print `print`
    uint32_t print;
    int8_t step;
};
struct thing {      // data: what the uses lead to + `back`, or found by its bytes
    uint32_t at, uses;
    uint8_t nuses, back, code, n, bytes[16];
};
struct fix {        // an address inside a patch: `off` bytes from its start. to: where it leads (0: as it is)
    uint32_t at;
    uint8_t off, more;
    uint32_t to;
};

#if FIND_OS == 1
#include "prints_linux.h"
#include "prints_canary_linux.h"
#elif FIND_OS == 2
#include "../../windows/native_prints.h"
#include "../../windows/native_prints_canary.h"
#else
#include "../../macos/native_prints.h"
#include "../../macos/native_prints_canary.h"
#endif

#define COUNT(a) (sizeof(a) / sizeof *(a))

static const struct set {
    const char *base;
    const struct print *prints;
    const struct use *uses;
    const struct near *near;
    const struct thing *things;
    const struct fix *fixes;
    const uint8_t *fields;
    uint32_t nprints, nthings, nfixes;
    uint64_t *print_at, *thing_at;   // the addresses here, 0: not found
} SETS[] = {
#define SET(p) {p##BASE, p##PRINTS, p##USES, p##NEAR, p##THINGS, p##FIXES, p##FIELDS, COUNT(p##PRINTS), COUNT(p##THINGS), \
    COUNT(p##FIXES), (uint64_t[COUNT(p##PRINTS)]){0}, (uint64_t[COUNT(p##THINGS)]){0}}
    SET(FIND_), SET(OTHER_)};
static const struct set *set = SETS;

#define MOST_PRINTS (COUNT(FIND_PRINTS) > COUNT(OTHER_PRINTS) ? COUNT(FIND_PRINTS) : COUNT(OTHER_PRINTS))
static uint32_t print_hits[MOST_PRINTS];
static uint64_t head_mask[MOST_PRINTS];
static uint64_t const_start, const_end;
static long long find_until;

static uint32_t rd32(const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return v;
}
static uint64_t rd64(const uint8_t *p) {
    uint64_t v;
    memcpy(&v, p, 8);
    return v;
}
#define IMG(a) ((const uint8_t *)(base + (uintptr_t)(a)))

// The program's list of functions: fn_count of them, by address (from FIND_LOW)

static uint32_t fn_count;
static const uint8_t *fn_table;

#if FIND_OS == 1   // .eh_frame_hdr: {start, its entry in .eh_frame}, both from the header's own address
static uint64_t eh_hdr, eh_lo, eh_hi;
static uint64_t fn_start(uint32_t i) { return eh_hdr + (int64_t)(int32_t)rd32(fn_table + 8 * (size_t)i); }
static uint64_t fn_size(uint32_t i) {
    uint64_t entry = eh_hdr + (int64_t)(int32_t)rd32(fn_table + 8 * (size_t)i + 4);
    return entry >= eh_lo && entry + 16 <= eh_hi ? rd32(IMG(entry) + 12) : 0;
}
static int find_layout(void) {
    uint8_t e[64], p[56];
    if (!mem_read(e, IMG(0), sizeof e) || memcmp(e, "\177ELF\2\1", 6) || (e[54] | e[55] << 8) != 56) return 0;
    uint64_t phoff = rd64(e + 32);
    int n = e[56] | e[57] << 8;
    for (int k = 0; k < 2; k++)
        for (int i = 0; i < n; i++) {
            if (!mem_read(p, IMG(phoff + 56 * (uint64_t)i), sizeof p)) return 0;
            uint64_t va = rd64(p + 16), size = rd64(p + 32);
            if (!k && rd32(p) == 0x6474e550) eh_hdr = va;   // PT_GNU_EH_FRAME
            if (k && rd32(p) == 1 && !(rd32(p + 4) & 3) && eh_hdr >= va && eh_hdr + 12 <= va + size) {
                eh_lo = const_start = va;
                eh_hi = const_end = va + size;
            }
        }
    if (!eh_hdr || !eh_hi || rd32(IMG(eh_hdr)) != 0x3b031b01) return 0;
    fn_count = rd32(IMG(eh_hdr) + 8);
    fn_table = IMG(eh_hdr) + 12;
    return fn_count <= (eh_hi - eh_hdr - 12) / 8;
}
#elif FIND_OS == 2   // the exception directory (.pdata): {start, end, unwind info}
static uint64_t fn_start(uint32_t i) { return rd32(fn_table + 12 * (size_t)i); }
static uint64_t fn_size(uint32_t i) { return rd32(fn_table + 12 * (size_t)i + 4) - fn_start(i); }
static int find_layout(void) {
    uint8_t d[64], nt[264], s[40];
    if (!mem_read(d, IMG(0), sizeof d) || d[0] != 'M' || d[1] != 'Z') return 0;
    uint64_t at_ = rd32(d + 60);
    if (!mem_read(nt, IMG(at_), sizeof nt) || memcmp(nt, "PE\0\0\x64\x86", 6) || (nt[24] | nt[25] << 8) != 0x20b) return 0;
    uint64_t dir = rd32(nt + 24 + 112 + 24), size = rd32(nt + 24 + 112 + 28), sec = at_ + 24 + (nt[20] | nt[21] << 8);
    int in = 0;
    for (int i = 0; i < (nt[6] | nt[7] << 8); i++) {
        if (!mem_read(s, IMG(sec + 40 * (uint64_t)i), sizeof s)) return 0;
        uint64_t n = rd32(s + 8), va = rd32(s + 12);
        in |= dir >= va && dir + size <= va + n;
        if (!memcmp(s, ".rdata\0", 8)) {
            const_start = va;
            const_end = va + n;
        }
    }
    fn_table = IMG(dir);
    fn_count = (uint32_t)(size / 12);
    return in && fn_count;
}
#else   // LC_FUNCTION_STARTS: the steps from each to the next, in bytes of 7 bits
static uint32_t *fn_list;
static uint64_t fn_start(uint32_t i) { return FIND_LOW + fn_list[i]; }
static uint64_t fn_size(uint32_t i) { return i + 1 < fn_count ? fn_list[i + 1] - fn_list[i] : 0; }
static int find_layout(void) {
    uint8_t h[32];
    if (!mem_read(h, IMG(FIND_LOW), sizeof h) || rd32(h) != 0xfeedfacf || rd32(h + 4) != 0x0100000c) return 0;
    uint64_t link_at = 0, link_off = 0, link_n = 0, off = 0, n = 0, end = 32 + (uint64_t)rd32(h + 20);
    if (end > 0x8000) return 0;
    for (uint64_t c = 32; c + 8 <= end;) {
        const uint8_t *p = IMG(FIND_LOW + c);
        uint64_t size = rd32(p + 4);
        if (size < 8 || c + size > end) return 0;
        if (rd32(p) == 0x19 && size >= 72) {   // LC_SEGMENT_64
            if (!memcmp(p + 8, "__LINKEDIT", 11)) link_at = rd64(p + 24), link_off = rd64(p + 40), link_n = rd64(p + 48);
            uint32_t k = !memcmp(p + 8, "__TEXT", 7) ? rd32(p + 64) : 0;
            for (uint32_t i = 0; i < k && 72 + 80 * (uint64_t)(i + 1) <= size; i++)
                if (!memcmp(p + 72 + 80 * i, "__const", 8)) {
                    const_start = rd64(p + 72 + 80 * i + 32);
                    const_end = const_start + rd64(p + 72 + 80 * i + 40);
                }
        } else if (rd32(p) == 0x26 && size >= 16) off = rd32(p + 8), n = rd32(p + 12);
        c += size;
    }
    if (!n || off < link_off || off + n > link_off + link_n) return 0;
    const uint8_t *q = IMG(link_at + (off - link_off)), *stop = q + n;
    uint32_t count = 0;
    for (const uint8_t *k = q; k < stop; k++) count += *k < 0x80;
    if (!(fn_list = malloc((size_t)count * 4 + 4))) return 0;
    uint64_t a = 0;
    for (; q < stop && fn_count < count; a &= 0xffffffff) {
        uint64_t step = 0;
        int shift = 0;
        while (q < stop && *q >= 0x80 && shift < 28) step |= (uint64_t)(*q++ & 0x7f) << shift, shift += 7;
        if (q < stop) step |= (uint64_t)(*q++ & 0x7f) << shift;
        if (!step) break;
        a += step;
        fn_list[fn_count++] = (uint32_t)a;
    }
    return fn_count != 0;
}
#endif

static uint64_t hash_more(uint64_t h, const uint8_t *p, size_t n) {
    while (n--) h = (h ^ *p++) * 0x100000001b3ull;
    return h;
}
// with the linker's own id or checksum in it; 0: not as expected
static uint64_t program_id(void) {
    const uint64_t h = 0xcbf29ce484222325ull;
#if FIND_OS == 1
    return hash_more(h, IMG(0), 1024);
#elif FIND_OS == 2
    uint8_t d[64], nt[264];
    if (!mem_read(d, IMG(0), sizeof d) || !mem_read(nt, IMG(rd32(d + 60)), sizeof nt)) return 0;
    memset(nt + 48, 0, 8);   // where it's loaded
    return hash_more(h, nt, sizeof nt);
#else
    uint32_t n = 32 + rd32(IMG(FIND_LOW) + 20);
    return n <= 0x8000 ? hash_more(h, IMG(FIND_LOW), n) : 0;
#endif
}
static uint64_t hash_zeros(uint64_t h, size_t n) {
    while (n--) h *= 0x100000001b3ull;
    return h;
}

#if FIND_OS == 3
#define FIELD_STEP 4
// The bits that aren't an address
static uint32_t fixed_bits(uint32_t w) {
    if ((w & 0x7c000000) == 0x14000000) return 0xfc000000;                              // b, bl
    if ((w & 0xff000000) == 0x54000000 || (w & 0x7e000000) == 0x34000000 || (w & 0x3b000000) == 0x18000000)
        return ~0x00ffffe0u;                                                            // b.cond, cbz, ldr literal
    if ((w & 0x7e000000) == 0x36000000) return ~0x0007ffe0u;                            // tbz
    if ((w & 0x9f000000) == 0x10000000 || (w & 0x9f000000) == 0x90000000) return ~0x60ffffe0u;   // adr, adrp
    return 0xffc003ff;                                                                  // add, ldr, str
}
#else
#define FIELD_STEP 1
#endif

static int same_code(uint32_t i, uint64_t a) {
    const struct print *p = &set->prints[i];
    if (a < code_start || a >= code_end || p->size > code_end - a) return 0;
    const uint8_t *c = IMG(a);
    uint64_t head = 0;
#if FIND_OS != 3
    memcpy(&head, c, p->size < 8 ? p->size : 8);
    if ((head & head_mask[i]) != p->head) return 0;
#else
    head = rd32(c);
    if (p->nfields && !set->fields[p->fields]) head &= fixed_bits((uint32_t)head);
    if (head != (uint32_t)p->head) return 0;
#endif
    uint64_t h = 0xcbf29ce484222325ull;
    size_t done = 0, at_ = 0;
    for (uint32_t k = 0; k < p->nfields; k++) {
        uint8_t step = set->fields[p->fields + k];
        at_ += (size_t)step * FIELD_STEP;
        if (step == 255) continue;
        if (at_ + 4 > p->size) return 0;
        h = hash_more(h, c + done, at_ - done);
#if FIND_OS == 3
        uint32_t w = rd32(c + at_);
        w &= fixed_bits(w);
        h = hash_more(h, (const uint8_t *)&w, 4);
#else
        h = hash_zeros(h, 4);
#endif
        done = at_ + 4;
    }
    return hash_more(h, c + done, p->size - done) == p->fnv;
}

#define SIZES 1024
static uint16_t of_size[SIZES], next_of_size[MOST_PRINTS];

static void find_prepare(void) {
    memset(of_size, 0, sizeof of_size);
    for (uint32_t i = 1; i < set->nprints; i++) {
        const struct print *p = &set->prints[i];
        uint8_t m[8];
        memset(m, 0xff, 8);
        size_t at_ = 0;
        for (uint32_t k = 0; k < p->nfields && at_ < 8; k++) {
            at_ += set->fields[p->fields + k];
            if (set->fields[p->fields + k] != 255)
                for (size_t j = at_; j < at_ + 4 && j < 8; j++) m[j] = 0;
        }
        head_mask[i] = rd64(m);
        set->print_at[i] = print_hits[i] = 0;
        if (p->alone || p->nnear) {
            next_of_size[i] = of_size[p->size % SIZES];
            of_size[p->size % SIZES] = (uint16_t)i;
        }
    }
    memset(set->thing_at, 0, set->nthings * sizeof *set->thing_at);
}

static int near_fit(const struct print *p, uint32_t i) {
    for (uint32_t k = p->near; k < p->near + p->nnear; k++) {
        int64_t j = (int64_t)i + set->near[k].step;
        if (j < 0 || j >= fn_count || fn_size((uint32_t)j) != set->prints[set->near[k].print].size ||
            !same_code(set->near[k].print, fn_start((uint32_t)j)))
            return 0;
    }
    return 1;
}

#define AHEAD (16u << 20)
#define PIECE (4u << 20)
static uint64_t read_to;

static int find_functions(void) {
    if (read_to < code_start) read_to = code_start;
    for (uint32_t i = 0; i < fn_count; i++) {
        if (!(i & 1023) && oncord_now_ms() > find_until) return 0;
        uint64_t a = fn_start(i), size = fn_size(i);
        while (read_to < code_end && a + AHEAD > read_to && oncord_now_ms() <= find_until) {
            uint64_t n = code_end - read_to < PIECE ? code_end - read_to : PIECE;
            read_ahead(IMG(read_to), n);
            read_to += n;
        }
        for (uint32_t k = of_size[size % SIZES]; k; k = next_of_size[k])
            if (set->prints[k].size == size && print_hits[k] < 2 && same_code(k, a) && near_fit(&set->prints[k], i)) {
                print_hits[k]++;
                set->print_at[k] = a;
            }
    }
    for (uint32_t i = 1; i < set->nprints; i++)
        if (print_hits[i] != 1) set->print_at[i] = 0;
    return 1;
}

#if FIND_OS == 3
static int64_t signed_bits(uint64_t v, int bits) { return (int64_t)(v << (64 - bits)) >> (64 - bits); }
#endif

// 0: the function it's in isn't found.
static uint64_t used_at(const struct use *u) {
    uint64_t at_ = set->print_at[u->print];
    if (!at_) return 0;
    at_ += u->at;
    uint32_t w = rd32(IMG(at_));
#if FIND_OS != 3
    uint64_t to = at_ + u->more + (int64_t)(int32_t)w;
    if (u->kind == USE_GOT) {
        uint64_t held;
        if (!mem_read(&held, IMG(to), 8)) return 1;
        to = held - (uint64_t)base;
    }
    return to;
#else
    if (u->kind == USE_B26) return at_ + 4 * signed_bits(w & 0x3ffffff, 26);
    uint32_t page = rd32(IMG(at_ - 4 * (uint64_t)u->more));
    int scale = (w & 0x7fc00000) == 0x11000000 ? 0 : (w >> 26 & 1) && (w >> 23 & 1) && !(w >> 30) ? 4
                                                                                                  : (int)(w >> 30);
    return ((at_ - 4 * (uint64_t)u->more) & ~0xfffull) + (signed_bits((page >> 5 & 0x7ffff) << 2 | (page >> 29 & 3), 21) * 4096) +
        ((uint64_t)(w >> 10 & 0xfff) << scale);
#endif
}

// 0: none is found, 1: they don't agree.
static uint64_t uses_say(uint32_t first, uint32_t n) {
    uint64_t said = 0;
    for (uint32_t k = first; k < first + n; k++) {
        uint64_t a = used_at(&set->uses[k]);
        if (a && said && a != said) return 1;
        if (a) said = a;
    }
    return said;
}

static void find_used(void) {
    static uint8_t wrong[MOST_PRINTS];
    memset(wrong, 0, sizeof wrong);
    for (int again = 1; again;) {
        again = 0;
        for (uint32_t i = 1; i < set->nprints; i++) {
            uint64_t a = wrong[i] ? 0 : uses_say(set->prints[i].uses, set->prints[i].nuses);
            if (!a && set->print_at[i] && print_hits[i] != 1) a = 1;
            if (!a || a == set->print_at[i]) continue;
            // two or more places fit: that's what the uses are for
            if (set->print_at[i] || !same_code(i, a)) {
                wrong[i] = 1;
                set->print_at[i] = 0;
            } else set->print_at[i] = a;
            again = 1;
        }
    }
}

// For a number (up to 8 bytes of data) the first will do.
static uint64_t find_bytes(const struct thing *t) {
    int code = t->code;
    uint64_t from = code ? code_start : const_start, to = code ? code_end : const_end, there = 0;
    uint32_t step = t->at & -t->at;
    if (step > 16) step = 16;
    for (uint64_t a = (from + step - 1) & ~(uint64_t)(step - 1); a + t->n <= to; a += step) {
        const uint8_t *p = IMG(a);
        if (*p != t->bytes[0] || memcmp(p, t->bytes, t->n)) {
            if (!(a & 0xffff0) && oncord_now_ms() > find_until) return 0;
            continue;
        }
        if (!code && t->n <= 8) return a;
        if (there) return 0;
        there = a;
    }
    return there;
}

static int in_code(uint64_t a) { return a >= code_start && a < code_end; }

static uint64_t thing_used(const struct thing *t) {
    uint64_t a = uses_say(t->uses, t->nuses);
    return a > 1 && !in_code(a) ? a + t->back : 0;
}

static void find_things(void) {
    for (uint32_t i = 1; i < set->nthings; i++) {
        const struct thing *t = &set->things[i];
        set->thing_at[i] = t->n ? find_bytes(t) : thing_used(t);
    }
}

static int find_lists(int ms) {
    find_until = oncord_now_ms() + ms;
    fn_count = 0;
    find_prepare();
    if (!find_layout()) return 0;
#if FIND_OS == 1
    read_ahead(IMG(eh_hdr), eh_hi - eh_hdr);
#elif FIND_OS == 2
    read_ahead(fn_table, 12 * (size_t)fn_count);
#endif
    return 1;
}
static int find_in_lists(void) {
    int ok = find_functions();
    if (ok) {
        find_used();
        find_things();
    }
#if FIND_OS == 3
    free(fn_list);
    fn_list = NULL;
#endif
    return ok;
}
static int find_all(int ms) { return find_lists(ms) && find_in_lists(); }

static int found_share(void) {
    int all = 0, there = 0;
    for (uint32_t i = 1; i < set->nprints; i++) {
        if (!set->prints[i].alone && !set->prints[i].nuses && !set->prints[i].nnear) continue;
        all++;
        there += set->print_at[i] != 0;
    }
    return all ? there * 100 / all : 0;
}

static uintptr_t found_at(uintptr_t old) {
    uint64_t at_ = old - FIND_LOW;
    for (uint32_t i = 1; i < set->nprints; i++)
        if (at_ >= set->prints[i].at && at_ - set->prints[i].at < set->prints[i].size)
            return set->print_at[i] ? (uintptr_t)(set->print_at[i] + (at_ - set->prints[i].at)) : 0;
    for (uint32_t i = 1; i < set->nthings; i++)
        if (set->things[i].at == at_) return (uintptr_t)set->thing_at[i];
    return 0;
}
