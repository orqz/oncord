static uintptr_t code_start, code_end;

static void find_image(void) {
    extern void *__attribute__((ms_abi)) GetModuleHandleW(const unsigned short *);
    uint8_t *img = GetModuleHandleW(NULL);
    base = (uintptr_t)img;
    uint8_t *nt = img + *(uint32_t *)(img + 0x3c);
    uint16_t nsec = *(uint16_t *)(nt + 6), optsz = *(uint16_t *)(nt + 20);
    uint8_t *sec = nt + 24 + optsz;
    for (int i = 0; i < nsec; i++, sec += 40)
        if (!memcmp(sec, ".text", 6)) {
            code_start = *(uint32_t *)(sec + 12);
            code_end = code_start + *(uint32_t *)(sec + 8);
        }
}

void oncord_call2(void *fn, const void *arg, void *out[2]);
__asm__(
    ".text\n"
    ".globl oncord_call2\n"
    ".def oncord_call2; .scl 2; .type 32; .endef\n"
    ".seh_proc oncord_call2\n"
    "oncord_call2:\n"
    "    push %rbx\n"
    "    .seh_pushreg %rbx\n"
    "    sub $0x20, %rsp\n"
    "    .seh_stackalloc 0x20\n"
    "    .seh_endprologue\n"
    "    mov %r8, %rbx\n"
    "    mov %rcx, %rax\n"
    "    mov %rdx, %rcx\n"
    "    call *%rax\n"
    "    mov %rax, (%rbx)\n"
    "    mov %rdx, 8(%rbx)\n"
    "    add $0x20, %rsp\n"
    "    pop %rbx\n"
    "    ret\n"
    ".seh_endproc\n");

static struct str str_of(const void *shared) {
    void *r[2];
    oncord_call2(at(STR_OF), shared, r);
    return (struct str){r[0], (size_t)r[1]};
}

void *oncord_orig_msg_rc;
void oncord_msg_rc_hook(void);
static void msg_rc_retag(uint64_t *msg);
void oncord_msg_rc_retag(uint64_t *msg) { msg_rc_retag(msg); }
__asm__(
    ".text\n"
    ".globl oncord_msg_rc_hook\n"
    ".def oncord_msg_rc_hook; .scl 2; .type 32; .endef\n"
    ".seh_proc oncord_msg_rc_hook\n"
    "oncord_msg_rc_hook:\n"
    "    push %rcx\n"
    "    .seh_pushreg %rcx\n"
    "    sub $0x20, %rsp\n"
    "    .seh_stackalloc 0x20\n"
    "    .seh_endprologue\n"
    "    call oncord_msg_rc_retag\n"
    "    add $0x20, %rsp\n"
    "    pop %rcx\n"
    "    jmp *oncord_orig_msg_rc(%rip)\n"
    ".seh_endproc\n");

typedef void *(*svg_render_fn)(void *out, void *self, void *params, const char *bytes, size_t len);
static svg_render_fn orig_svg_render;
static void *svg_render_hook(void *out, void *self, void *params, const char *bytes, size_t len) {
    static const char want[] = "icons/" PLUG_ICON ".svg";
    if (!bytes) {
        struct str path = str_of(params);
        if (path.n == sizeof want - 1 && !memcmp(path.p, want, path.n))
            return orig_svg_render(out, self, params, PLUG_SVG, sizeof PLUG_SVG - 1);
    }
    return orig_svg_render(out, self, params, bytes, len);
}
#define SVG_DETOUR svg_render_hook

static const char *config_dir(void) {
    static char dir[1024];
    const char *cfg = getenv("XDG_CONFIG_HOME"), *home = getenv("USERPROFILE");
    if (cfg && *cfg) snprintf(dir, sizeof dir, "%s\\oncord", cfg);
    else snprintf(dir, sizeof dir, "%s\\.config\\oncord", home ? home : ".");
    return dir;
}

static const struct { const char *version; struct fn site; uint32_t text; } PAGE_NAMES[] = {
    {"2.0.101989", {0xa0a0deb, 0x3d, 0xea25e0360b57a9f4}, 0x174b69fe},
};

static void rename_page(void) {
    extern int __attribute__((ms_abi)) VirtualProtect(void *, size_t, uint32_t, uint32_t *);
    for (size_t i = 0; i < sizeof PAGE_NAMES / sizeof *PAGE_NAMES; i++) {
        if (strcmp(PAGE_NAMES[i].version, B->version)) continue;
        const struct fn *s = &PAGE_NAMES[i].site;
        uint8_t *p = (uint8_t *)(base + s->addr);
        char *name = (char *)(base + PAGE_NAMES[i].text);
        if (s->addr < code_start || s->addr + s->len > code_end || fnv1a(p, s->len) != s->fnv ||
            memcmp(name, "PhoenixPHOENIX", 14)) break;
        uint32_t old;
        if (!VirtualProtect(name, 7, 0x04 /* PAGE_READWRITE */, &old)) break;
        memcpy(name, "oncord", 6);
        VirtualProtect(name, 7, old, &old);
        if (make_writable(p, s->len, 1)) break;
        p[0x13] = 6;
        p[0x35] ^= 0x6f;      // movabs r9, (another hash)
        make_writable(p, s->len, 0);
        LOG("page title: oncord\n");
        return;
    }
    fprintf(stderr, "[oncord] native: page title not found, it says Phoenix\n");
}
