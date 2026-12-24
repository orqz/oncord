// SPDX-License-Identifier: GPL-3.0-or-later
// The Windows side of preload/oncord_native.c: where Rust calls differently from Linux.

// Rust keeps the order of arguments, so the same C function types work. But it returns two words (a
// &str, an Rc<dyn Any>) in rax and rdx, which a C function on Windows can't: hence the asm below.

static uintptr_t code_start, code_end;   // defined again in preload/core/image.c: the same variables

// Finds where Phoenix (Discord.exe) is loaded and where its code (.text) is.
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

// Rust's two-word returns, from C: calls fn(arg) and stores rax, rdx in out[0..1].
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

// The same for fn(a, b, c).
void oncord_call2_3(void *fn, const void *a, uint32_t b, uint32_t c, void *out[2]);
__asm__(
    ".text\n"
    ".globl oncord_call2_3\n"
    ".def oncord_call2_3; .scl 2; .type 32; .endef\n"
    ".seh_proc oncord_call2_3\n"
    "oncord_call2_3:\n"
    "    push %rbx\n"
    "    .seh_pushreg %rbx\n"
    "    sub $0x20, %rsp\n"
    "    .seh_stackalloc 0x20\n"
    "    .seh_endprologue\n"
    "    mov 0x50(%rsp), %rbx\n"
    "    mov %rcx, %rax\n"
    "    mov %rdx, %rcx\n"
    "    mov %r8d, %edx\n"
    "    mov %r9d, %r8d\n"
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

// Rc::new(SystemMsg) returns the Rc<dyn Any> in rax, rdx. This hook retags the message
// (msg_rc_retag), then jumps to Phoenix's function, which returns straight to its caller.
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

// gpui's SvgRenderer::render(out, self, params, bytes, bytes_len): Linux's takes one pointer to the
// rest (svg_render_hook in preload/ui/svg.c)
typedef void *(*svg_render_fn)(void *out, void *self, void *params, const char *bytes, size_t len);
static svg_render_fn orig_svg_render;
static void *svg_render_hook(void *out, void *self, void *params, const char *bytes, size_t len) {
    if (!bytes) {
        struct str path = str_of(params);
        const struct str *ours = our_svg(path.p, path.n);
        if (ours) return orig_svg_render(out, self, params, ours->p, ours->n);
    }
    return orig_svg_render(out, self, params, bytes, len);
}
#define SVG_DETOUR svg_render_hook

// The title above oncord's page, as in preload/ui/page_title.c. The site:
//     lea  rax, [rip + "Phoenix"]      ; the English fallback
//     ...  mov qword ptr [rcx+8], 7    ; its length
//     lea  rdx, [rip + "PHOENIX"]      ; translation key
//     movabs r9, hash                  ; the key's hash
// Only this site uses that "Phoenix", so name_page() writes over it.
static const struct {
    const char *version;
    struct fn site;
    uint32_t text;
} PAGE_NAMES[] = {
    {"2.0.101989", {0xa0a0deb, 0x3d, 0xea25e0360b57a9f4}, 0x174b69fe},
    {"2.0.102170", {0xa0a0deb, 0x3d, 0x05a3a67acabf7754}, 0x174bba0e},
};

static void rename_page(void) {
    extern int __attribute__((ms_abi)) VirtualProtect(void *, size_t, uint32_t, uint32_t *);
    for (size_t i = 0; i < sizeof PAGE_NAMES / sizeof *PAGE_NAMES; i++) {
        if (strcmp(PAGE_NAMES[i].version, table_version())) continue;
        struct fn site = PAGE_NAMES[i].site, text = {PAGE_NAMES[i].text, 14, 0}, *s = &site;
        if (!here(s) || !here(&text)) break;
        uint8_t *p = (uint8_t *)(base + s->addr);
        char *name = (char *)(base + text.addr);
        if (s->addr < code_start || s->addr + s->len > code_end || fnv1a(p, s->len) != s->fnv ||
            memcmp(name, "PhoenixPHOENIX", 14)) break;
        uint32_t old;
        if (!VirtualProtect(name, 7, 0x04 /* PAGE_READWRITE */, &old)) break;
        if (make_writable(p, s->len, 1)) break;
        p[0x35] ^= 0x6f;      // movabs r9, (another hash)
        make_writable(p, s->len, 0);
        page_name = name;
        LOG("page title: oncord's\n");
        return;
    }
    fprintf(stderr, "[oncord] native: page title not found, it says Phoenix\n");
}

// QuickCSS (palette_* in plugins/quick_css/native.c). A timer on the UI thread reads
// native-palette.txt once a second, so only that thread writes the palette, between frames.

// Phoenix keeps most views' last drawing, and gpui draws a whole window again after a size change.
// So each window gets WM_SIZE for one pixel narrower, then its real size. Sent, not posted: no
// frame is drawn in between.
typedef void *HWND_;
typedef int(__attribute__((ms_abi)) * enum_wnd_fn)(HWND_, intptr_t);
typedef void(__attribute__((ms_abi)) * timer_fn)(HWND_, uint32_t, uintptr_t, uint32_t);
struct rect_ {
    int32_t left, top, right, bottom;
};
extern uintptr_t __attribute__((ms_abi)) SetTimer(HWND_, uintptr_t, uint32_t, timer_fn);
extern int __attribute__((ms_abi)) KillTimer(HWND_, uintptr_t);
extern int __attribute__((ms_abi)) EnumThreadWindows(uint32_t, enum_wnd_fn, intptr_t);
extern uint32_t __attribute__((ms_abi)) GetCurrentThreadId(void);
extern int __attribute__((ms_abi)) IsWindowVisible(HWND_);
extern int __attribute__((ms_abi)) IsIconic(HWND_);
extern int __attribute__((ms_abi)) IsZoomed(HWND_);
extern int32_t __attribute__((ms_abi)) GetWindowLongW(HWND_, int);
extern int __attribute__((ms_abi)) GetClientRect(HWND_, struct rect_ *);
extern intptr_t __attribute__((ms_abi)) SendMessageW(HWND_, uint32_t, uintptr_t, intptr_t);
extern int __attribute__((ms_abi)) InvalidateRect(HWND_, const struct rect_ *, int);

static int palette_load(void);
static void palette_apply(void);

static int __attribute__((ms_abi)) palette_redraw_window(HWND_ h, intptr_t unused) {
    (void)unused;
    if (!IsWindowVisible(h) || IsIconic(h) || (GetWindowLongW(h, -16 /* GWL_STYLE */) & 0x40000000 /* WS_CHILD */))
        return 1;
    struct rect_ r;
    if (!GetClientRect(h, &r) || r.right < 2 || r.bottom < 1) return 1;
    uintptr_t how = IsZoomed(h) ? 2 /* SIZE_MAXIMIZED */ : 0 /* SIZE_RESTORED */;
    SendMessageW(h, 0x0005 /* WM_SIZE */, how, ((intptr_t)r.bottom << 16) | (r.right - 1));
    SendMessageW(h, 0x0005, how, ((intptr_t)r.bottom << 16) | r.right);
    InvalidateRect(h, NULL, 0);
    return 1;
}

static void __attribute__((ms_abi)) palette_tick(HWND_ h, uint32_t msg, uintptr_t id, uint32_t ms) {
    (void)h;
    (void)msg;
    (void)id;
    (void)ms;
    if (!palette_load()) return;
    palette_apply();
    EnumThreadWindows(GetCurrentThreadId(), palette_redraw_window, 0);
}

// Called from the theme hook, so on the UI thread. 1 once the timer runs.
static int palette_timer_start(void) {
    return SetTimer(NULL, 0, 1000, palette_tick) != 0;
}
