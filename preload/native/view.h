// SPDX-License-Identifier: GPL-3.0-or-later
// Runs our code with one of Phoenix's views borrowed, from its handle (chat_pane.h says what that is).

// Phoenix does this with
//     upgrade(out: Option<entity>, &weak) and update(app, &entity, type name, its length, &mut closure, vtable)
// update borrows the view and calls the vtable at +0x20: (closure, the view, its Any vtable, the App).
// Rows a plugin's table needs (copy them from quick_mention/native.addr.h):
//   upgrade  fn    returns through its first argument (macOS: x8)
//   drop     fn    the entity's destructor
//   update   fn    gpui's entity update
#ifndef ONCORD_VIEW_H
#define ONCORD_VIEW_H

#include "chat_pane.h"

struct view_rows {
    const struct native_build *b;
    int upgrade, drop, update;
};
// `cx`: a gpui Context for the view: the App, then the handle.
typedef void (*view_fn)(void *data, uint8_t *view, void **cx);
struct view_job {
    view_fn fn;
    void *data;
    const uint8_t *type, *handle;
    int ran;
};
typedef void(CP_ABI *view_upgrade_fn)(uint8_t out[CP_HANDLE], const uint8_t *weak);
typedef void(CP_ABI *view_drop_fn)(uint8_t *entity);
typedef void(CP_ABI *view_update_fn)(void *app, uint8_t *entity, const char *name, size_t len, void *closure,
    const void *vtable);

static void CP_ABI view_call(void *closure, uint8_t *view, const uintptr_t *any, void *app) {
    struct view_job *job = closure;
    uint8_t type[16];
    void *cx[1 + CP_HANDLE / 8] = {app};
    cp_type_of(any[3], type, view);
    if (memcmp(type, job->type, 16)) return;
    memcpy(cx + 1, job->handle, CP_HANDLE);
    job->ran = 1;
    job->fn(job->data, view, cx);
}

// Runs fn(data, view, cx) now. `type`: the view's TypeId, `name`: the type's name. 1 if it ran, 0 when
// the view is gone. Not while Phoenix has the view borrowed itself (when it draws it).
static int view_update(const struct view_rows *r, void *app, const uint8_t *handle, const uint8_t *type,
    const char *name, size_t name_len, view_fn fn, void *data) {
    // the closure's vtable: drop, size, align, then the call at +0x20, a plain blr
    static uintptr_t vt[5] = {0, sizeof(struct view_job), 8, 0, 0};
    uint8_t entity[CP_HANDLE] __attribute__((aligned(16)));
    if (memcmp(handle + 16, type, 16)) return 0;
    vt[4] = (uintptr_t)RAW((void *)view_call);
    CALL_OUT((view_upgrade_fn)NATIVE_AT(r->b, r->upgrade), entity, handle);
    uint32_t some;
    memcpy(&some, entity, 4);
    if (!some) return 0;
    struct view_job job = {fn, data, type, handle, 0};
    ((view_update_fn)NATIVE_AT(r->b, r->update))(app, entity, name, name_len, &job, vt);
    ((view_drop_fn)NATIVE_AT(r->b, r->drop))(entity);
    return job.ran;
}

// An id a view names, or 0: what fn(view, app) -> Option<u64> returns, in two registers.
#if NATIVE_WINDOWS
__asm__(
    ".text\n"
    ".p2align 4\n"
    ".seh_proc oncord_view_id\n"
    "oncord_view_id:\n"           // (fn: rcx, view: rdx, app: r8); C has no name for rdx
    "    sub $0x28, %rsp\n"
    "    .seh_stackalloc 0x28\n"
    "    .seh_endprologue\n"
    "    mov %rcx, %rax\n"
    "    mov %rdx, %rcx\n"
    "    mov %r8, %rdx\n"
    "    call *%rax\n"
    "    xor %ecx, %ecx\n"
    "    cmp $1, %rax\n"
    "    mov %rdx, %rax\n"
    "    cmovne %rcx, %rax\n"
    "    add $0x28, %rsp\n"
    "    ret\n"
    ".seh_endproc\n");
uint64_t oncord_view_id(void *fn, void *view, void *app);
#define view_id oncord_view_id
#else
struct view_option {
    uint64_t some, id;
};
typedef struct view_option (*view_id_fn)(void *view, void *app);
static uint64_t view_id(void *fn, void *view, void *app) {
    struct view_option o = ((view_id_fn)fn)(view, app);
    return o.some == 1 ? o.id : 0;
}
#endif

#endif
