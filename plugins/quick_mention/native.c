// SPDX-License-Identifier: GPL-3.0-or-later
// QuickMention: "Mention" in a message's menu types "<@author> " into the message box. Nothing is
// sent.

// plugin.py writes native-quick-mention.txt ("number<TAB>unix seconds<TAB>text"). On the next mouse
// or key event (which gives the App) the chat pane is updated with a callback of ours that types
// the text (composer.h). A request older than QM_FRESH is dropped.

#include "../../preload/native/chat_rows.h"          // cr_path: where oncord's files are
#include "../../preload/native/redraw.h"            // rd_wall_ms: the request's time is a Unix time
#include "native.addr.h"
#include "../../preload/native/composer.h"

#define QM_FRESH 15              // seconds a request stays good
#define QM_POLL_MS 40            // how often the file is looked at, at most
#define QM_TEXT_MAX 64

struct qm_request {
    unsigned long long seq;
    long long at;
    char text[QM_TEXT_MAX];
};

// One request line. 0 if it isn't one, or the text isn't a single user mention ("<@digits> ").
static int qm_parse(const char *line, struct qm_request *r) {
    char *end;
    r->seq = strtoull(line, &end, 10);
    if (end == line || *end != '\t') return 0;
    const char *p = end + 1;
    r->at = (long long)strtoull(p, &end, 10);
    if (end == p || *end != '\t') return 0;
    p = end + 1;
    size_t n = strcspn(p, "\r\n");
    if (n < 5 || n >= QM_TEXT_MAX || strncmp(p, "<@", 2) || p[n - 2] != '>' || p[n - 1] != ' ') return 0;
    for (size_t i = 2; i < n - 2; i++)
        if (p[i] < '0' || p[i] > '9') return 0;
    memcpy(r->text, p, n);
    r->text[n] = 0;
    return 1;
}

// A new, fresh request to act on? `last` is updated either way, so each is looked at once.
static int qm_take(const struct qm_request *r, unsigned long long *last, long long now) {
    if (r->seq == *last) return 0;
    *last = r->seq;
    return r->at <= now + 2 && now - r->at <= QM_FRESH;
}

// What the pane update's callback gets.
struct qm_job {
    const struct native_build *b;
    const char *text;
    size_t len;
    int typed;
};

typedef void(CP_ABI *qm_upgrade_fn)(uint8_t out[CP_HANDLE], const uint8_t *weak);
typedef void(CP_ABI *qm_drop_fn)(uint8_t *entity);
typedef void(CP_ABI *qm_update_fn)(void *app, uint8_t *entity, const char *name, size_t len, void *closure,
    const void *vtable);

// Called by Phoenix's update with the pane borrowed: (closure, the pane, its Any vtable, the App)
static void CP_ABI qm_call(void *closure, uint8_t *pane, const uintptr_t *any, void *app) {
    struct qm_job *job = closure;
    uint8_t type[16];
    cp_type_of(any[3], type, pane);
    if (memcmp(type, NATIVE_DATA(job->b, CP_PANE_TYPE), 16)) return;
    job->typed = composer_insert(job->b, QM_UPDATE, QM_INSERT, QM_EDITOR_NAME, QM_VTABLE, QM_EDITOR,
        app, pane, job->text, job->len);
}

// The closure's vtable as Phoenix's update reads it: drop, size, align, then the call at +0x20
static const uintptr_t qm_vtable[5] = {0, sizeof(struct qm_job), 8, 0, 0};
static uintptr_t qm_vt[5];

static const struct native_build *qm_b;
static unsigned long long qm_last;
static long long qm_checked;
static struct timespec qm_mtime;
static char qm_path[512];

// Types `text` into the chat pane. 1 if Phoenix ran the insert.
static int qm_type(void *app, const char *text) {
    if (!cp_have_pane || !cp_handle_ok(cp_pane)) return 0;
    uint8_t entity[CP_HANDLE] __attribute__((aligned(16)));
    CALL_OUT((qm_upgrade_fn)NATIVE_AT(qm_b, QM_UPGRADE), entity, cp_pane);   // macOS: through x8
    uint32_t some;
    memcpy(&some, entity, 4);
    if (!some) return 0;                        // the pane is gone
    struct qm_job job = {qm_b, text, strlen(text), 0};
    ((qm_update_fn)NATIVE_AT(qm_b, QM_UPDATE))(app, entity, (const char *)NATIVE_DATA(qm_b, QM_PANE_NAME), 0x2e,
        &job, qm_vt);
    ((qm_drop_fn)NATIVE_AT(qm_b, QM_ENTITY_DROP))(entity);
    return job.typed;
}

static int qm_event(void *window, uint8_t *event, void *app) {
    (void)window;
    (void)event;
    long long now = oncord_now_ms();
    if (now - qm_checked < QM_POLL_MS) return 0;
    qm_checked = now;
    struct stat st;
    if (stat(qm_path, &st) != 0) return 0;
    if (st.st_mtim.tv_sec == qm_mtime.tv_sec && st.st_mtim.tv_nsec == qm_mtime.tv_nsec) return 0;
    qm_mtime = st.st_mtim;
    char line[160] = {0};
    FILE *f = fopen(qm_path, "r");
    if (!f) return 0;
    int got = fgets(line, sizeof line, f) != NULL;
    fclose(f);
    struct qm_request r;
    if (!got || !qm_parse(line, &r) || !qm_take(&r, &qm_last, rd_wall_ms() / 1000)) return 0;
    if (!native_on("QuickMention")) return 0;
    int typed = qm_type(app, r.text);
    LOG("QuickMention: %s\n", typed ? "typed the mention" : "no chat pane to type into");
    return 0;                                   // the event goes on to Phoenix as usual
}

static void qm_install(const struct native_build *b) {
    memcpy(qm_vt, qm_vtable, sizeof qm_vt);
    qm_vt[4] = (uintptr_t)RAW((void *)qm_call);   // Phoenix calls it with a plain blr
    qm_b = b;
    cr_path(qm_path, sizeof qm_path, "native-quick-mention.txt");
    // a request left from before this start is never acted on
    struct stat st;
    if (stat(qm_path, &st) == 0) {
        qm_mtime = st.st_mtim;
        FILE *f = fopen(qm_path, "r");
        char line[160];
        struct qm_request r;
        if (f) {
            if (fgets(line, sizeof line, f) && qm_parse(line, &r)) qm_last = r.seq;
            fclose(f);
        }
    }
    if (cp_install(b, qm_event)) return;
    LOG("QuickMention: \"Mention\" in a message's menu types its author's mention\n");
}

NATIVE_PLUGIN(quick_mention, "QuickMention", QM_BUILDS, QM_NFN, QM_NDATA, qm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&quick_mention)
