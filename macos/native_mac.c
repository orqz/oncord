// SPDX-License-Identifier: GPL-3.0-or-later
// The macOS side of preload/oncord_native.c: finding Phoenix, hooking arm64 code, and the stubs for
// its calls. A hook is a 16-byte jump (ldr x16, #8; br x16; .quad target) over 4 instructions.

// Code pages are read+execute, so a patch gets a private copy (VM_PROT_COPY). That's allowed
// because oncord's copy of Phoenix is signed without the hardened runtime (macos/oncord).

#include <libkern/OSCacheControl.h>
#include <libproc.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <mach/mach.h>
#include <pthread.h>

#if defined(__aarch64__)

// from <mach/mach_vm.h>
extern kern_return_t mach_vm_protect(vm_map_t task, mach_vm_address_t address, mach_vm_size_t size,
    boolean_t set_maximum, vm_prot_t new_protection);

// ldr x16, #8; br x16; .quad target
static void put_jump(uint8_t *p, const void *target) {
    static const uint32_t ins[2] = {0x58000050, 0xd61f0200};
    memcpy(p, ins, sizeof ins);
    memcpy(p + 8, &target, 8);
}

// Writes n bytes into Phoenix's code.
static int write_code(void *at_, const void *bytes, size_t n) {
    mach_vm_address_t page = (uintptr_t)at_ & ~(uintptr_t)(vm_page_size - 1);
    mach_vm_size_t len = ((uintptr_t)at_ + n - page + vm_page_size - 1) & ~(uintptr_t)(vm_page_size - 1);
    kern_return_t kr = mach_vm_protect(mach_task_self(), page, len, FALSE,
        VM_PROT_READ | VM_PROT_WRITE | VM_PROT_COPY);
    if (kr != KERN_SUCCESS) {
        fprintf(stderr, "[oncord] native: can't write to Phoenix's code (%d)\n", kr);
        return -1;
    }
    memcpy(at_, bytes, n);
    kr = mach_vm_protect(mach_task_self(), page, len, FALSE, VM_PROT_READ | VM_PROT_EXECUTE);
    sys_icache_invalidate(at_, n);
    return kr == KERN_SUCCESS ? 0 : -1;
}

// Trampolines: one page of JIT memory (allowed outside the hardened runtime).
static uint8_t *tramps;
static size_t tramps_used;
#define TRAMPS_SIZE 0x4000

static void *make_trampoline(const uint8_t *code, size_t n, const void *back) {
    if (!tramps) {
        void *m = mmap(NULL, TRAMPS_SIZE, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
        if (m == MAP_FAILED) {
            fprintf(stderr, "[oncord] native: no memory for hooks\n");
            return NULL;
        }
        tramps = m;
    }
    if (tramps_used + n + 16 > TRAMPS_SIZE) return NULL;
    uint8_t *t = tramps + tramps_used;
    pthread_jit_write_protect_np(0);
    memcpy(t, code, n);
    put_jump(t + n, back);
    pthread_jit_write_protect_np(1);
    sys_icache_invalidate(t, n + 16);
    tramps_used += (n + 16 + 15) & ~(size_t)15;
    return t;
}

static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour) {
    fn = RAW(fn);
    if (n != 16 || memcmp(fn, expect, n)) return NULL;
    uint8_t *t = make_trampoline(fn, n, fn + n);
    if (!t) return NULL;
    uint8_t jump[16];
    put_jump(jump, RAW(detour));
    if (write_code(fn, jump, sizeof jump)) return NULL;
    return CODE(t);
}

// Replaces a whole function (at least 16 bytes long) with a jump to ours.
static int replace(uint8_t *fn, size_t len, void *with) {
    fn = RAW(fn);
    if (len < 16) return -1;
    uint8_t jump[16];
    put_jump(jump, RAW(with));
    return write_code(fn, jump, sizeof jump);
}

// The svg renderer: render(out: x8, self: x0, params: x1, svg: x2, svg_len: x3). With svg = NULL it
// loads the file at the params' path.
__attribute__((used, visibility("hidden"))) struct str oncord_svg_bytes(const void *params) {
    struct str path = ((str_of_fn)at(STR_OF))(params);
    const struct str *ours = our_svg(path.p, path.n);
    return ours ? *ours : (struct str){NULL, 0};
}

// The stubs save x0-x8 (x8: where the result goes), run oncord's part, restore them and go on.
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_row_thunk\n"
    "_oncord_row_thunk:\n"              // row(out: x8, id: x0, id_len: x1, label, icon, selected, danger, closure)
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x60]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x60\n"
    "    .cfi_offset w30, -0x58\n"
    "    .cfi_offset w29, -0x60\n"
    "    stp x0, x1, [sp, #0x10]\n"
    "    stp x2, x3, [sp, #0x20]\n"
    "    stp x4, x5, [sp, #0x30]\n"
    "    stp x6, x7, [sp, #0x40]\n"
    "    str x8, [sp, #0x50]\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    bl _oncord_row_seen\n"         // oncord_row_seen(out, id, id_len)
    "    ldp x0, x1, [sp, #0x10]\n"
    "    ldp x2, x3, [sp, #0x20]\n"
    "    ldp x4, x5, [sp, #0x30]\n"
    "    ldp x6, x7, [sp, #0x40]\n"
    "    ldr x8, [sp, #0x50]\n"
    "    ldp x29, x30, [sp], #0x60\n"
    "    adrp x16, _oncord_row_tramp@PAGE\n"
    "    ldr x16, [x16, _oncord_row_tramp@PAGEOFF]\n"
    "    br x16\n"
    "\n"
    "    .cfi_endproc\n"
    ".p2align 2\n"
    ".private_extern _oncord_svg_thunk\n"
    "_oncord_svg_thunk:\n"              // render(out: x8, self: x0, params: x1, svg: x2, svg_len: x3)
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x40]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x40\n"
    "    .cfi_offset w30, -0x38\n"
    "    .cfi_offset w29, -0x40\n"
    "    stp x0, x1, [sp, #0x10]\n"
    "    stp x2, x3, [sp, #0x20]\n"
    "    str x8, [sp, #0x30]\n"
    "    mov x0, x1\n"
    "    bl _oncord_svg_bytes\n"        // -> x0: oncord's svg or NULL, x1: its length
    "    mov x9, x0\n"
    "    mov x10, x1\n"
    "    ldp x0, x1, [sp, #0x10]\n"
    "    ldp x2, x3, [sp, #0x20]\n"
    "    ldr x8, [sp, #0x30]\n"
    "    ldp x29, x30, [sp], #0x40\n"
    "    cbz x9, 1f\n"
    "    mov x2, x9\n"
    "    mov x3, x10\n"
    "1:  adrp x16, _oncord_svg_tramp@PAGE\n"
    "    ldr x16, [x16, _oncord_svg_tramp@PAGEOFF]\n"
    "    br x16\n\n"
    "\n"
    "    .cfi_endproc\n"
    ".p2align 2\n"
    ".private_extern _oncord_name_view_thunk\n"
    "_oncord_name_view_thunk:\n"         // request_layout(out: x8, self: x0, a, b, window, c)
    "    .cfi_startproc\n"
    "    stp x29, x30, [sp, #-0x60]!\n"
    "    mov x29, sp\n"
    "    .cfi_def_cfa w29, 0x60\n"
    "    .cfi_offset w30, -0x58\n"
    "    .cfi_offset w29, -0x60\n"
    "    stp x0, x1, [sp, #0x10]\n"
    "    stp x2, x3, [sp, #0x20]\n"
    "    stp x4, x5, [sp, #0x30]\n"
    "    stp x6, x7, [sp, #0x40]\n"
    "    str x8, [sp, #0x50]\n"
    "    bl _oncord_name_view_seen\n"   // oncord_name_view_seen(self)
    "    ldp x0, x1, [sp, #0x10]\n"
    "    ldp x2, x3, [sp, #0x20]\n"
    "    ldp x4, x5, [sp, #0x30]\n"
    "    ldp x6, x7, [sp, #0x40]\n"
    "    ldr x8, [sp, #0x50]\n"
    "    ldp x29, x30, [sp], #0x60\n"
    "    adrp x16, _oncord_name_view_tramp@PAGE\n"
    "    ldr x16, [x16, _oncord_name_view_tramp@PAGEOFF]\n"
    "    br x16\n"
    "\n"
    "    .cfi_endproc\n"
    ".p2align 2\n"
    ".private_extern _oncord_name_thunk\n"
    "_oncord_name_thunk:\n"              // DisplayName::render(out: x8, self, window, cx)
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_name_render\n"         // (out, self, window, cx): name_render_hook
    "\n"
    ".p2align 2\n"
    ".private_extern _oncord_slot_thunk\n"
    "_oncord_slot_thunk:\n"              // a reaction pill's slot (out: x8, &closure, window, cx)
    "    mov x3, x2\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_slot_render\n"        // (out, &closure, window, cx): slot_hook
    "\n"
    ".p2align 2\n"
    ".private_extern _oncord_sret\n"
    "_oncord_sret:\n"                    // oncord_sret(out, fn, a .. g) -> fn(a .. g) with x8 = out; g is on the stack
    "    mov x16, x1\n"
    "    mov x8, x0\n"
    "    mov x0, x2\n"
    "    mov x1, x3\n"
    "    mov x2, x4\n"
    "    mov x3, x5\n"
    "    mov x4, x6\n"
    "    mov x5, x7\n"
    "    ldr x6, [sp]\n"
    "    br x16\n");

__attribute__((used, visibility("hidden"))) void *oncord_name_render(void *out, uint8_t *self, void *window, void *cx) {
    return name_render_hook(out, self, window, cx);
}

static void *slot_hook(void *out, void **arg, void *window, void **cx);   // who_reacted/native.c
__attribute__((used, visibility("hidden"))) void *oncord_slot_render(void *out, void **arg, void *window, void **cx) {
    return slot_hook(out, arg, window, cx);
}

// The other vtable of the text input's message (INPUT_MSG_TWINS), or 0.
static uintptr_t input_msg_twin(void) {
    for (size_t i = 0; i < sizeof INPUT_MSG_TWINS / sizeof *INPUT_MSG_TWINS; i++) {
        struct fn f = INPUT_MSG_TWINS[i].after_drop;
        if (!strcmp(INPUT_MSG_TWINS[i].version, table_version()) && here(&f) && fnv1a((const uint8_t *)(base + f.addr), f.len) == f.fnv)
            return f.addr - 8;
    }
    return 0;
}

// The title above oncord's page, as in preload/ui/page_title.c: the site builds {text, length} and
// the hash of key PHOENIX. With another hash no translation matches.
static void rename_page(void) {
    struct fn site = {0}, *s = &site;
    for (size_t i = 0; i < sizeof PAGE_NAMES / sizeof *PAGE_NAMES; i++)
        if (!strcmp(PAGE_NAMES[i].version, table_version())) site = PAGE_NAMES[i].site;
    if (!here(s) || s->addr < code_start || s->addr + s->len > code_end ||
        fnv1a((const uint8_t *)(base + s->addr), s->len) != s->fnv) {
        fprintf(stderr, "[oncord] native: page title not found, it says Phoenix\n");
        return;
    }
    uint32_t *p = (uint32_t *)(base + s->addr), w[12];
    // the text must be within adrp's reach (4 GB) of the code: ours, or a page near Phoenix
    static char ours[] = "Phoenix";
    char *name = ours;
    intptr_t pages = (intptr_t)(((uintptr_t)name >> 12) - ((uintptr_t)p >> 12));
    if (pages >= (1 << 20) || pages < -(1 << 20)) {
        char *m = mmap((void *)((base + code_end + 0x100000) & ~(uintptr_t)0x3fff), 0x4000,
            PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
        if (m == MAP_FAILED) return;
        memcpy(m, ours, sizeof ours);
        name = m;
        pages = (intptr_t)(((uintptr_t)name >> 12) - ((uintptr_t)p >> 12));
        if (pages >= (1 << 20) || pages < -(1 << 20)) return;
    }
    memcpy(w, p, sizeof w);
    w[0] = 0x90000009u | (uint32_t)(pages & 3) << 29 | (uint32_t)((pages >> 2) & 0x7ffff) << 5;  // adrp x9, name
    w[1] = 0x91000129u | (uint32_t)((uintptr_t)name & 0xfff) << 10;                              // add x9, x9, :lo12:name
    w[11] ^= 0x6f6eu << 5;                                                                         // movk x2, #(other), lsl #48
    if (write_code(p, w, sizeof w)) return;
    page_name = name;
    LOG("page title: oncord's\n");
}

// CI only (tests/macos/smoke.sh, ONCORD_NATIVE_SELFTEST=1), as Settings can't open signed out:
// clicks the first plugin's switch the way Phoenix delivers it (an Rc<dyn Any> to our PhoenixPage
// handler hook), waits for the proxy's new state, and clicks it back.
static int selftest_click(const char *name, int on) {
    size_t i = 0;
    while (i < nplugins && strcmp(plugins[i].name, name)) i++;
    if (i == nplugins) return 0;
    const size_t *vt = (const size_t *)(base + B->msg_vtable);
    size_t align = vt[2] > 16 ? vt[2] : 16;
    _Alignas(64) uint8_t box[128] = {0};
    ((size_t *)box)[0] = ((size_t *)box)[1] = 1;   // the Rc's counters
    uint64_t *m = (uint64_t *)(box + align);
    m[0] = VIEW_MSG + i;
    ((uint8_t *)m)[8] = (uint8_t)on;
    void *msg[2] = {box, (void *)vt};
    struct stat st;
    struct timespec before = stat(state_path, &st) == 0 ? st.st_mtimespec : (struct timespec){0, 0};
    phx_msg_hook(NULL, msg, NULL, NULL);
    for (int t = 0; t < 100; t++) {   // 10 s
        usleep(100000);
        if (stat(state_path, &st) || (st.st_mtimespec.tv_sec == before.tv_sec && st.st_mtimespec.tv_nsec == before.tv_nsec))
            continue;
        load_state();
        for (size_t k = 0; k < nplugins; k++)
            if (!strcmp(plugins[k].name, name) && plugins[k].on == on) return 1;
        before = st.st_mtimespec;
    }
    return 0;
}

static void *selftest(void *unused) {
    (void)unused;
    const size_t *vt = (const size_t *)(base + B->msg_vtable);
    fprintf(stderr, "[oncord] selftest: message type size %zu, align %zu\n", vt[1], vt[2]);
    for (int t = 0; t < 100 && !nplugins; t++) {
        load_state();
        if (!nplugins) usleep(100000);
    }
    if (!nplugins) {
        fprintf(stderr, "[oncord] selftest: FAILED, no plugins from the proxy\n");
        return NULL;
    }
    char *name = strdup(plugins[0].name);
    int was = plugins[0].on;
    int ok1 = selftest_click(name, !was);
    fprintf(stderr, "[oncord] selftest: %s %s: %s\n", name, was ? "off" : "on", ok1 ? "the proxy agreed" : "FAILED");
    int ok2 = selftest_click(name, was);
    fprintf(stderr, "[oncord] selftest: %s %s again: %s\n", name, was ? "on" : "off", ok2 ? "the proxy agreed" : "FAILED");
    return NULL;
}

#else   // Intel Macs: nothing is hooked yet

static void *hook(uint8_t *fn, const uint8_t *expect, size_t n, void *detour) {
    (void)fn;
    (void)expect;
    (void)n;
    (void)detour;
    return NULL;
}
static int replace(uint8_t *fn, size_t len, void *with) {
    (void)fn;
    (void)len;
    (void)with;
    return -1;
}
void oncord_row_thunk(void) {}
void oncord_svg_thunk(void) {}
void oncord_name_thunk(void) {}
void oncord_name_view_thunk(void) {}
void *oncord_sret(void *out, const void *fn, const void *a, const void *b, const void *c, const void *d,
    const void *e, const void *f, const void *g) {
    (void)fn;
    (void)a;
    (void)b;
    (void)c;
    (void)d;
    (void)e;
    (void)f;
    (void)g;
    return out;
}

#endif  // __aarch64__

// Is this Phoenix's main process, not a helper or a child process of its own?
static int is_phoenix(void) {
    char exe[PATH_MAX], real[PATH_MAX], parent[PROC_PIDPATHINFO_MAXSIZE];
    uint32_t n = sizeof exe;
    if (_NSGetExecutablePath(exe, &n) || !realpath(exe, real)) return 0;
    static const char *const tails[] = {"/Discord.app/Contents/MacOS/Discord",
        "/Discord PTB.app/Contents/MacOS/Discord PTB", "/Discord Canary.app/Contents/MacOS/Discord Canary"};
    size_t len = strlen(real);
    int app = 0;
    for (int i = 0; i < 3; i++) {
        size_t t = strlen(tails[i]);
        app |= len > t && !strcmp(real + len - t, tails[i]);
    }
    if (!app) return 0;
    // Phoenix starts helpers (crash reports) from its own program; they draw no settings
    if (proc_pidpath(getppid(), parent, sizeof parent) > 0 && !strcmp(parent, real)) return 0;
    return 1;
}

#if defined(__aarch64__)
// The program's __TEXT,__text section: where its code is.
static const struct section_64 *text_section(const struct mach_header_64 *mh) {
    const struct load_command *lc = (const void *)(mh + 1);
    for (uint32_t i = 0; i < mh->ncmds; i++, lc = (const void *)((const char *)lc + lc->cmdsize)) {
        if (lc->cmd != LC_SEGMENT_64) continue;
        const struct segment_command_64 *seg = (const void *)lc;
        const struct section_64 *sec = (const void *)(seg + 1);
        for (uint32_t j = 0; j < seg->nsects; j++)
            if (!strcmp(sec[j].segname, "__TEXT") && !strncmp(sec[j].sectname, "__text", 16)) return &sec[j];
    }
    return NULL;
}
#endif

__attribute__((constructor)) static void oncord_native_mac_init(void) {
    if (!is_phoenix()) return;
#if !defined(__aarch64__)
    fprintf(stderr, "[oncord] native: oncord's Settings menu isn't ported to Intel Macs yet\n");
    (void)oncord_native_start;
    (void)PLUG_SVG;
    (void)name_render_hook;
#else
    // Phoenix's own image: the one program (MH_EXECUTE) dyld loaded
    for (uint32_t i = 0; i < _dyld_image_count(); i++) {
        const struct mach_header_64 *mh = (const struct mach_header_64 *)_dyld_get_image_header(i);
        if (!mh || mh->filetype != MH_EXECUTE) continue;
        const struct section_64 *text = text_section(mh);
        if (!text) return;
        base = (uintptr_t)_dyld_get_image_vmaddr_slide(i);
        code_start = text->addr;
        code_end = text->addr + text->size;
        if (!oncord_native_start()) return;
        rename_page();
        pthread_t t;
        if (getenv("ONCORD_NATIVE_SELFTEST") && pthread_create(&t, NULL, selftest, NULL) == 0) pthread_detach(t);
        return;
    }
#endif
}
