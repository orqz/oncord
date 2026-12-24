// SPDX-License-Identifier: GPL-3.0-or-later
// Lets oncord choose the title above page 16 in Phoenix's page-name list (name_page). Windows:
// native_win.h, macOS: native_mac.c. The site, PAGE_NAMES in builds_linux.h:
//     lea  rax, [rip + "Phoenix"]          ; the English fallback
//     ...  mov qword ptr [r8 + 8], 7       ; its length
//     lea  rsi, [rip + "PHOENIX"]          ; translation key
//     movabs rcx, hash                     ; the key's hash   (+PAGE_NAME_HASH)

// "Phoenix" shares its bytes with other text, so the lea gets our own string. With another hash
// every translation misses, and our text shows in every language.
#if !defined(_WIN32) && !defined(__APPLE__)
#define PAGE_NAME_HASH 0x2e   // the hash's imm64

// A page for our text above Phoenix's code, within +-2 GB of a rip-relative lea at `from`
static char *page_near(uintptr_t from) {
    uintptr_t page = (uintptr_t)sysconf(_SC_PAGESIZE);
    for (uintptr_t hint = (base + code_end + 0x100000) & ~(page - 1); hint < from + 0x40000000; hint += 0x1000000) {
        void *m = mmap((void *)hint, page, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
        if (m != MAP_FAILED) return m;
    }
    return NULL;
}

static void rename_page(void) {
    for (size_t i = 0; i < sizeof PAGE_NAMES / sizeof *PAGE_NAMES; i++) {
        if (strcmp(PAGE_NAMES[i].version, table_version())) continue;
        struct fn site = PAGE_NAMES[i].site, *s = &site;
        if (!here(s)) break;
        uint8_t *p = (uint8_t *)(base + s->addr);
        if (s->addr < code_start || s->addr + s->len > code_end || fnv1a(p, s->len) != s->fnv) break;
        char *text = page_near((uintptr_t)p);
        if (!text) break;
        memcpy(text, "Phoenix", 7);
        intptr_t disp = (intptr_t)text - (intptr_t)(p + 7);
        if (disp != (int32_t)disp) break;
        int32_t d = (int32_t)disp;
        uint64_t h;
        memcpy(&h, p + PAGE_NAME_HASH, 8);
        h ^= 0x6f6e636f72640000ull;   // a hash no translation has
        if (make_writable(p, s->len, 1)) break;
        memcpy(p + 3, &d, 4);
        memcpy(p + PAGE_NAME_HASH, &h, 8);
        make_writable(p, s->len, 0);
        __builtin___clear_cache((char *)p, (char *)p + s->len);
        page_name = text;
        LOG("page title: oncord's\n");
        return;
    }
    fprintf(stderr, "[oncord] native: page title not found, it says Phoenix\n");
}
#endif
