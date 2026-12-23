# SPDX-License-Identifier: GPL-3.0-or-later
"""QuickMention's native.c: its address table agrees with QuickReply's and GifPaste's, request lines are
taken once and only while fresh, and the typing path runs against stand-ins for Phoenix's functions."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import NATIVE, defines, function, run, struct


def test_native_quick_mention():
    plugins = check_native.native_plugins()
    p, qr, gp = plugins["quick_mention"], plugins["quick_reply"], plugins["gif_paste"]
    assert p["name"] == "QuickMention" and set(p["os"]) == {"linux", "windows", "mac"}
    for osname, tables in p["os"].items():
        t = tables["2.0.101989"]
        q = qr["os"][osname]["2.0.101989"]
        g = gp["os"][osname]["2.0.101989"]
        shared = {k: v for k, v in q["fn"].items() if k.startswith("CP_")}
        assert shared, "chat_pane.h's rows"
        for name, row in shared.items():
            assert t["fn"][name] == row, (osname, name)
        assert t["start"] == {k: v for k, v in q["start"].items() if k in shared} and all(
            t["data"][k] == v for k, v in q["data"].items()
        ), osname
        assert t["fn"]["QM_UPDATE"] == g["fn"]["GP_UPDATE"] and t["fn"]["QM_INSERT"] == g["fn"]["GP_INSERT"], osname
        assert t["data"]["QM_EDITOR_NAME"] == g["data"]["GP_NAME"], osname
        assert t["data"]["QM_PANE_NAME"][1] == 0x2E, osname
    src = (NATIVE.parent.parent / "plugins" / "quick_mention" / "native.c").read_text(encoding="utf-8")
    comp = (NATIVE / "composer.h").read_text(encoding="utf-8")
    view = (NATIVE / "view.h").read_text(encoding="utf-8")
    py = (ROOT / "plugins" / "quick_mention" / "plugin.py").read_text(encoding="utf-8")
    assert 'native_on("QuickMention")' in src and "NATIVE = True" in py and "RESTART_NEEDED = False" in py
    assert "return 0;                                   // the event goes on" in src, "never takes an event"

    HARNESS = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <string.h>
    #include <stdlib.h>
    #define CP_ABI
    #define CP_HANDLE 32
    #define CODE(p) ((void *)(p))
    #define RAW(p) ((void *)(p))
    static uintptr_t base;
    struct native_fn { uintptr_t addr; size_t len; uint64_t fnv; };
    struct native_build { struct native_fn fn[16]; struct native_fn data[8]; };
    #define NATIVE_AT(b, i) ((void *)(base + (b)->fn[i].addr))
    #define NATIVE_DATA(b, i) ((const void *)(base + (b)->data[i].addr))
    enum { CP_PANE_TYPE, CP_ROW_TYPE, CP_NDATA };
    enum { QM_UPGRADE = 7, QM_ENTITY_DROP, QM_UPDATE, QM_INSERT, QM_NFN };
    enum { QM_PANE_NAME = CP_NDATA, QM_EDITOR_NAME, QM_VTABLE, QM_EDITOR };
    typedef void (*cp_type_fn)(uint8_t out[16], const void *self);
    static void cp_type_of(uintptr_t fn, uint8_t out[16], const void *self) { ((cp_type_fn)fn)(out, self); }
    #define CALL_OUT(f, out, ...) (f)((out), __VA_ARGS__)
    #define QM_FRESH 15
    #define QM_TEXT_MAX 64
    #define NATIVE_MAC 0
    #define EDITOR_AT 0x40
    static const uint8_t EDITOR[7] = {0x48, 0x8d, 0xb7, EDITOR_AT, 0, 0, 0};   /* lea rsi, [rdi + 0x40] */
    static uintptr_t vtable_words[5];
    static uint8_t cp_pane[CP_HANDLE]; static int cp_have_pane = 1;
    static int cp_handle_ok(const uint8_t *h) { return h[0] == 0x5a; }
    %(comp_defs)s
    struct composer_string { size_t cap; const char *ptr; size_t len; };
    typedef void (*composer_update_fn)(void *app, void *entity, const char *name, size_t name_len,
                                       void *closure, const void *vtable);
    %(vt_ok)s
    %(offset)s
    %(insert)s
    struct qm_request { unsigned long long seq; long long at; char text[QM_TEXT_MAX]; };
    %(parse)s
    %(take)s
    %(view_rows)s
    typedef void (*view_fn)(void *data, uint8_t *view, void **cx);
    %(view_job)s
    typedef void (CP_ABI *view_upgrade_fn)(uint8_t out[CP_HANDLE], const uint8_t *weak);
    typedef void (CP_ABI *view_drop_fn)(uint8_t *entity);
    typedef void (CP_ABI *view_update_fn)(void *app, uint8_t *entity, const char *name, size_t len, void *closure,
                                            const void *vtable);
    %(rows)s
    %(job)s
    /* stand-ins */
    static const uint8_t PANE_TYPE[16] = "chat-pane-type!", OTHER_TYPE[16] = "something-else!";
    static uint8_t pane_obj[0x100]; static int pane_gone, wrong_type, drops;
    static char typed[128]; static void *seen_app;
    static void type_of_pane(uint8_t out[16], const void *self) { (void)self; memcpy(out, wrong_type ? OTHER_TYPE : PANE_TYPE, 16); }
    static const uintptr_t pane_any[4] = {0, 0, 0, (uintptr_t)type_of_pane};
    static void upgrade(uint8_t out[32], const uint8_t *weak) { memset(out, 0, 32); if (!pane_gone && weak[0] == 0x5a) out[0] = 7; }
    static void drop_entity(uint8_t *e) { (void)e; drops++; }
    /* Phoenix's update: calls the vtable's +0x20 with (closure, the entity's data, its Any vtable, app) */
    static void update(void *app, uint8_t *entity, const char *name, size_t len, void *closure, const void *vt) {
        typedef void (*call_fn)(void *, void *, const void *, void *);
        const uintptr_t *w = vt;
        if (entity == (uint8_t *)pane_obj + EDITOR_AT) {   /* the editor: Phoenix's insert callback */
            void **c = closure; struct composer_string **some = c[0];
            strncat(typed, (*some)->ptr, (*some)->len); *(uint8_t *)c[2] = 1; seen_app = app; return;
        }
        if (len == 0x2e && !memcmp(name, "PANE_NAME_PLACEHOLDER_OF_LENGTH_0x2e__________", 0x2e))
            ((call_fn)w[4])(closure, pane_obj, pane_any, app);
    }
    static void insert_cb(void) {}
    static char names[0x80];
    static struct native_build B;
    %(view_call)s
    %(view_update)s
    %(call)s
    %(type)s
    static struct composer_rows qm_rows = {{&B, QM_UPGRADE, QM_ENTITY_DROP, QM_UPDATE}, QM_INSERT,
                                           CP_PANE_TYPE, QM_PANE_NAME, QM_EDITOR_NAME, QM_VTABLE, QM_EDITOR};
    %(qm_type)s
    int main(void) {
        memcpy(names, "PANE_NAME_PLACEHOLDER_OF_LENGTH_0x2e__________", 0x2e);
        B.fn[QM_UPGRADE].addr = (uintptr_t)upgrade; B.fn[QM_ENTITY_DROP].addr = (uintptr_t)drop_entity;
        B.fn[QM_UPDATE].addr = (uintptr_t)update; B.fn[QM_INSERT].addr = (uintptr_t)insert_cb;
        B.data[QM_PANE_NAME].addr = (uintptr_t)names; B.data[QM_EDITOR_NAME].addr = (uintptr_t)names;
        B.data[CP_PANE_TYPE].addr = (uintptr_t)PANE_TYPE;
        B.data[QM_VTABLE].addr = (uintptr_t)vtable_words; B.data[QM_EDITOR].addr = (uintptr_t)EDITOR;
        vtable_words[1] = 0x18; vtable_words[2] = 8; vtable_words[4] = (uintptr_t)insert_cb;
        cp_pane[0] = 0x5a; memcpy(cp_pane + 16, PANE_TYPE, 16);
        struct qm_request r; unsigned long long last = 0;
        const char *lines[] = {"5\t1000\t<@123> \n", "x\t1000\t<@1> ", "6\t1000\t<@12a> ", "7\t1000\t@everyone ",
                               "8\t1000\t<@1>", "9\t1000\t<@123> <@4> "};
        for (int i = 0; i < 6; i++) printf("%%d", qm_parse(lines[i], &r));
        printf("\n");
        qm_parse(lines[0], &r);
        int t1 = qm_take(&r, &last, 1005), t2 = qm_take(&r, &last, 1005); printf("%%d %%d ", t1, t2);   /* once */
        r.seq = 6; printf("%%d ", qm_take(&r, &last, 1000 + QM_FRESH + 1));            /* stale */
        r.seq = 7; printf("%%d\n", qm_take(&r, &last, 990));                           /* from the future */
        void *app = (void *)0xa99;
        int ok = qm_type(app, "<@123> "); printf("%%d %%s %%d %%d\n", ok, typed, seen_app == app, drops);
        wrong_type = 1; typed[0] = 0;
        ok = qm_type(app, "<@1> "); printf("%%d [%%s] %%d\n", ok, typed, drops);
        wrong_type = 0; pane_gone = 1;
        ok = qm_type(app, "<@1> "); printf("%%d [%%s] %%d\n", ok, typed, drops);
        pane_gone = 0; cp_have_pane = 0;
        printf("%%d\n", qm_type(app, "<@1> "));
        return 0;
    }
    """
    code = HARNESS % {
        "comp_defs": defines(comp, "COMPOSER_NAME_LEN"),
        "vt_ok": function(comp, "composer_vtable_ok"),
        "offset": function(comp, "composer_offset"),
        "insert": function(comp, "composer_insert"),
        "parse": function(src, "qm_parse"),
        "take": function(src, "qm_take"),
        "rows": struct(comp, "composer_rows"),
        "job": struct(comp, "composer_job"),
        "view_rows": struct(view, "view_rows"),
        "view_job": struct(view, "view_job"),
        "view_call": function(view, "view_call"),
        "view_update": function(view, "view_update"),
        "call": function(comp, "composer_job_run"),
        "type": function(comp, "composer_type"),
        "qm_type": function(src, "qm_type"),
    }
    out = run(code)
    if out is None:
        print("QuickMention: table ok; no C compiler, C half skipped")
        return
    lines = out.splitlines()
    assert lines[0] == "100000", lines  # only a single "<@digits> "
    assert lines[1] == "1 0 0 0", lines  # each request once, fresh ones only
    assert lines[2] == "1 <@123>  1 1", lines  # typed into the pane's editor with the App; entity dropped
    assert lines[3] == "0 [] 2", lines  # not the chat pane: nothing typed, still dropped
    assert lines[4] == "0 [] 2", lines  # the pane is gone: nothing to drop
    assert lines[5] == "0", lines  # no handle yet
    print("QuickMention: table ok; requests taken once and fresh; typed through the pane's update")


if __name__ == "__main__":
    test_native_quick_mention()
