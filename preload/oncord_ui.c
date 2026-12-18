#define _GNU_SOURCE
#include <elf.h>
#include <link.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

struct label {
    const char *fallback;
    int exact_len;
    const char *key;
    const char *next;
    const char *text;
};

static const struct label LABELS[] = {
    {"Phoenix", 1, "PHOENIX", "System", "oncord"},
};
#define NLABELS (sizeof(LABELS) / sizeof(LABELS[0]))

struct seg { uintptr_t start, end; };
static struct seg ro, text, relro;
static uintptr_t image_end;

static int find_main(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size; (void)data;
    // the first object is the program itself
    for (int i = 0; i < info->dlpi_phnum; i++) {
        const ElfW(Phdr) *p = &info->dlpi_phdr[i];
        if (p->p_type == PT_GNU_RELRO) {
            relro.start = info->dlpi_addr + p->p_vaddr;
            relro.end = relro.start + p->p_memsz;
        }
        if (p->p_type != PT_LOAD) continue;
        uintptr_t s = info->dlpi_addr + p->p_vaddr, e = s + p->p_memsz;
        if (e > image_end) image_end = e;
        if ((p->p_flags & PF_X) && !text.start) text = (struct seg){s, e};
        else if (!(p->p_flags & (PF_X | PF_W)) && !ro.start) ro = (struct seg){s, e};
    }
    return 1;
}

static int in_ro(uintptr_t a, size_t n) { return a >= ro.start && a + n <= ro.end; }

static uintptr_t rip_target(const uint8_t *insn) {
    int32_t d;
    memcpy(&d, insn + 3, 4);
    return (uintptr_t)insn + 7 + (intptr_t)d;
}

static int points_to(const uint8_t *insn, const char *s, size_t n) {
    uintptr_t t = rip_target(insn);
    return in_ro(t, n) && memcmp((const void *)t, s, n) == 0;
}

struct site { uint8_t *lea_rax, *len_imm, *hash_imm; };

static int is_rip_lea(const uint8_t *q) {
    return (q[0] == 0x48 || q[0] == 0x4c) && q[1] == 0x8d && (q[2] & 0xc7) == 0x05;
}

static int match(uint8_t *p, const struct label *l, struct site *out) {
    size_t fl = strlen(l->fallback), kl = strlen(l->key);
    if (!points_to(p, l->fallback, fl)) return 0;
    uint8_t *len = NULL, *key = NULL, *hash = NULL;
    for (uint8_t *q = p + 7; q < p + 0xa0; q++) {
        if (!len && q[0] == 0x49 && q[1] == 0xc7 && q[2] == 0x40 && q[3] == 0x08) len = q + 4;
        if (len && !key && q[0] == 0x48 && q[1] == 0x8d && q[2] == 0x35 &&
            points_to(q, l->key, kl) && ((const char *)rip_target(q))[kl] != '_') key = q;
        if (key && q > key && q[0] == 0x48 && q[1] == 0xb9) { hash = q + 2; break; }
        if (!key && q > p + 7 && q[0] == 0x48 && q[1] == 0x8d && q[2] == 0x05) return 0;
    }
    if (!len || !key || !hash || hash > key + 0x20) return 0;
    uint32_t n;
    memcpy(&n, len, 4);
    if (l->exact_len ? n != fl : n < fl) return 0;
    if (l->next) {
        int found = 0;
        size_t nl = strlen(l->next);
        for (uint8_t *q = hash + 8; q < hash + 0x90 && !found; q++)
            if (is_rip_lea(q)) found = points_to(q, l->next, nl);
        if (!found) return 0;
    }
    *out = (struct site){p, len, hash};
    return 1;
}


static char *alloc_near(size_t size) {
    uintptr_t page = (uintptr_t)sysconf(_SC_PAGESIZE);
    for (uintptr_t hint = (image_end + 0x100000) & ~(page - 1); hint < image_end + 0x40000000; hint += 0x1000000) {
        void *m = mmap((void *)hint, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
        if (m != MAP_FAILED) return m;
    }
    return NULL;
}

static int writable(void *a, size_t n, int on) {
    uintptr_t page = (uintptr_t)sysconf(_SC_PAGESIZE);
    uintptr_t s = (uintptr_t)a & ~(page - 1), e = ((uintptr_t)a + n + page - 1) & ~(page - 1);
    return mprotect((void *)s, e - s, PROT_READ | PROT_EXEC | (on ? PROT_WRITE : 0));
}

__attribute__((constructor)) static void oncord_ui_patch(void) {
    const char *off = getenv("ONCORD_SIDEBAR");
    if (off && strcmp(off, "0") == 0) return;
    char exe[512];
    ssize_t n = readlink("/proc/self/exe", exe, sizeof(exe) - 1);
    if (n <= 0) return;
    exe[n] = 0;
    const char *base = strrchr(exe, '/');
    if (!base || strcmp(base + 1, "discord-phoenix") != 0) return;

    dl_iterate_phdr(find_main, NULL);
    if (!ro.start || !text.start) return;

    struct site sites[NLABELS];
    int counts[NLABELS] = {0};
    for (uint8_t *p = (uint8_t *)text.start; p + 0x100 < (uint8_t *)text.end; p++) {
        if (p[0] != 0x48 || p[1] != 0x8d || p[2] != 0x05) continue;
        uintptr_t t = rip_target(p);
        if (!in_ro(t, 1)) continue;
        for (size_t i = 0; i < NLABELS; i++) {
            struct site s;
            if (*(const char *)t == LABELS[i].fallback[0] && match(p, &LABELS[i], &s)) {
                sites[i] = s;
                counts[i]++;
            }
        }
    }
    for (size_t i = 0; i < NLABELS; i++) {
        int count = counts[i];
        if (count != 1) {
            fprintf(stderr, "[oncord] settings sidebar: label %zu found %d times, not patching\n", i, count);
            return;
        }
    }

    char *mem = alloc_near(0x1000);
    if (!mem) { fprintf(stderr, "[oncord] settings sidebar: no memory near the program\n"); return; }
    char *w = mem;
    for (size_t i = 0; i < NLABELS; i++) {
        struct site *s = &sites[i];
        size_t tl = strlen(LABELS[i].text);
        memcpy(w, LABELS[i].text, tl);
        intptr_t disp = (intptr_t)w - (intptr_t)(s->lea_rax + 7);
        if (disp != (int32_t)disp) { fprintf(stderr, "[oncord] settings sidebar: text too far away\n"); return; }
        int32_t d = (int32_t)disp;
        uint32_t len = (uint32_t)tl;
        uint64_t h;
        memcpy(&h, s->hash_imm, 8);
        h ^= 0x6f6e636f72640000ULL;
        if (writable(s->lea_rax, 0x40, 1) != 0) { perror("[oncord] mprotect"); return; }
        memcpy(s->lea_rax + 3, &d, 4);
        memcpy(s->len_imm, &len, 4);
        memcpy(s->hash_imm, &h, 8);
        writable(s->lea_rax, 0x40, 0);
        w += tl + 1;
    }
    mprotect(mem, 0x1000, PROT_READ);
    if (getenv("ONCORD_DEBUG")) fprintf(stderr, "[oncord] settings sidebar: patched %zu labels\n", NLABELS);
}
