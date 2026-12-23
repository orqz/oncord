# SPDX-License-Identifier: GPL-3.0-or-later
"""Header labels (chat_rows.h: cr_hook_labels, cr_label) of ShowTimeoutDuration, MessageLatency and
UserMessagesPronouns: their tables match IrcColors' and ReplyTimestamp's rows, and the name hook runs
against stand-ins.

The labels are the line builder's first extra: after the name, before the APP tag and the timestamp, icons first. An
extra already in that slot goes after them in the row.
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import check_native
from native_c import KEEP, NATIVE, function, run


def test_native_header_labels():
    plugins = check_native.native_plugins()
    irc, rt = plugins["irc_colors"], plugins["reply_timestamp"]
    style = plugins["in_app_notices"]["os"]
    for stem, pre, name in (
        ("hide_media", "HM", "HideMedia"),
        ("show_timeout_duration", "STD", "ShowTimeoutDuration"),
        ("message_latency", "ML", "MessageLatency"),
        ("user_messages_pronouns", "UMP", "UserMessagesPronouns"),
    ):
        p = plugins[stem]
        assert p["name"] == name and set(p["os"]) == {"linux", "windows", "mac"}, stem
        for osname, tables in p["os"].items():
            t = tables["2.0.101989"]
            assert t["fn"][f"{pre}_NAME"] == irc["os"][osname]["2.0.101989"]["fn"]["IRC_NAME"], (stem, osname)
            assert t["start"][f"{pre}_NAME"] == irc["os"][osname]["2.0.101989"]["start"]["IRC_NAME"], (stem, osname)
            for n in ("NODE_NEW", "NODE_ADD", "TEXT_SET", "TEXT_HSLA"):
                assert t["fn"][f"{pre}_{n}"] == rt["os"][osname]["2.0.101989"]["fn"][f"RT_{n}"], (stem, osname, n)
            assert t["fn"][f"{pre}_NODE_STYLE"] == style[osname]["2.0.101989"]["fn"]["IAN_NODE_STYLE"], (stem, osname)
            ump = plugins["user_messages_pronouns"]["os"][osname]["2.0.101989"]
            for n in ("LINE", "LINE2"):
                assert t["fn"][f"{pre}_{n}"] == ump["fn"][f"UMP_{n}"], (stem, osname, n)
                assert t["start"][f"{pre}_{n}"] == ump["start"][f"UMP_{n}"], (stem, osname, n)
            assert t["fn"][f"{pre}_LINE"][0] != t["fn"][f"{pre}_LINE2"][0]
        code = (NATIVE.parent.parent / "plugins" / stem / "native.c").read_text(encoding="utf-8")
        assert f'native_on("{name}")' in code and f"cr_hook_labels(b, {pre}_NAME, {pre}_LINE, {pre}_LINE2, " in code, (
            stem
        )
        assert f"cr_styles(b, {pre}_NODE_STYLE)" in code, stem
        py = (ROOT / "plugins" / stem / "plugin.py").read_text(encoding="utf-8")
        assert "NATIVE = True" in py and "RESTART_NEEDED = False" in py, stem

    cr = (NATIVE / "chat_rows.h").read_text(encoding="utf-8")
    HARNESS = r"""
    #include <stdio.h>
    #include <stdint.h>
    #include <stdlib.h>
    #include <string.h>
    #define CR_MAX_CALLBACKS 4
    %(params)s
    typedef void *(*cr_fwd_fn)(CR_PARAMS);
    typedef int (*cr_name_fn)(uint64_t message, int coloured, uint32_t *rgba);
    static cr_name_fn cr_name_cbs[CR_MAX_CALLBACKS];
    static size_t cr_nname;
    static cr_fwd_fn cr_orig_name;
    static cr_name_fn cr_chosen_name;
    %(keep)s
    static void cr_hsla(uint32_t rgba, float out[4]) { out[0] = (float)(rgba >> 24); out[1] = out[2] = 0; out[3] = 1; }

    /* Phoenix-shaped stand-ins: a node has a text, a colour and child nodes. */
    struct node { char text[32]; struct node *kids[8]; int n; uint32_t rgba; uint8_t style[0x280]; };
    static struct node pool[256]; static int npool;
    static void *node_new(void) { return &pool[npool++]; }
    static void *(*cr_node_new)(void) = node_new;
    static void *cr_add(void *node, void *child) {
        if (!node || !child) return node;
        struct node *a = node; a->kids[a->n++] = child;
        return node;
    }
    static void *cr_text_node(const char *text, uint32_t rgba) {
        struct node *n = node_new(); n->rgba = rgba; snprintf(n->text, 32, "%%s", text); return n;
    }
    typedef uint8_t *(*cr_style_fn)(void **node);
    static uint8_t *style_of(void **n) { return ((struct node *)*n)->style; }
    %(line)s
    static void len(const char *what, const uint8_t *s, size_t at) {
        uint32_t tag; float v; memcpy(&tag, s + at, 4); memcpy(&v, s + at + 4, 4);
        printf(" %%s %%u/%%g", what, (unsigned)tag, v);
    }
    /* the table: message id -> text, and the colour option */
    struct cr_table { const char *color; uint64_t id[4]; const char *text[4]; };
    static const char *cr_get(struct cr_table *t, uint64_t id) {
        for (int i = 0; i < 4; i++) if (t->id[i] == id) return t->text[i];
        return NULL;
    }
    static const char *cr_opt(struct cr_table *t, const char *key) { return strcmp(key, "color") ? NULL : t->color; }
    static uint32_t cr_rgb(const char *s) { unsigned v; return s && sscanf(s, "%%6x", &v) == 1 ? (v << 8) | 0xff : 0; }

    /* the producer: the name's node, its text and colour */
    static uint32_t seen_colour;
    static void *producer(CR_PARAMS) {
        const struct { uint32_t tag; float hsla[4]; } *c = a3;
        seen_colour = c && c->tag ? (uint32_t)c->hsla[0] : 0;
        struct node *n = node_new(); snprintf(n->text, 32, "Ana"); return n;
    }
    /* a line builder: [lead, name, extras...] */
    static void *line(void *metrics, void *lead, void *name, void **extras) {
        (void)metrics;
        struct node *l = node_new(); snprintf(l->text, 32, "line");
        cr_add(cr_add(l, lead), name);
        for (int i = 0; i < 4; i++) cr_add(l, extras[i]);
        return l;
    }
    %(header)s
    %(label)s
    static struct cr_table timeouts = {"f23f43", {10}, {"until 21:30"}};
    static struct cr_table pronouns = {NULL, {10, 11}, {"she/her", ""}};
    static int on = 1;
    static void *l_timeout(void *n, uint64_t m) { return on ? cr_label(n, m, &timeouts) : n; }
    static void *l_pronouns(void *n, uint64_t m) { return on ? cr_label(n, m, &pronouns) : n; }
    static void *l_icon(void *n, uint64_t m) { return on && m == 10 ? cr_after_name(n, cr_text_node("ICON", 0)) : n; }
    static int c_red(uint64_t m, int coloured, uint32_t *rgba) { (void)coloured; if (m == 10) *rgba = 0x7f000000; return m == 10; }
    static int c_chosen(uint64_t m, int coloured, uint32_t *rgba) { (void)coloured; if (m == 10) *rgba = 0x22000000; return m == 10; }
    static void put(struct node *n) {
        printf("%%s", strcmp(n->text, "\xe2\x80\x8b") ? n->text : "ZWSP");
        if (n->rgba) printf("/%%06x", (unsigned)(n->rgba >> 8));
        if (!n->n) return;
        printf("{");
        for (int i = 0; i < n->n; i++) { if (i) printf(" "); put(n->kids[i]); }
        printf("}");
    }
    /* one header: the producer, then (as the builders do) the line builder;
       extras: [tag, time], or [badge, tag, time] with `badge` */
    static struct node *header(uint64_t m, int which, int badge) {
        uint32_t none = 0;
        void *name = cr_name_hook((void *)(uintptr_t)m, 0, 0, &none, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
        struct node *lead = node_new(), *tag = node_new(), *time = node_new(), *b = node_new();
        snprintf(time->text, 32, "time"); snprintf(tag->text, 32, "APP"); snprintf(b->text, 32, "badge");
        void *extras[4] = {badge ? b : NULL, tag, time, NULL};
        return which ? cr_line_hook1(0, lead, name, extras) : cr_line_hook0(0, lead, name, extras);
    }
    static void show(struct node *n) { put(n); printf("\n"); }
    int main(void) {
        cr_orig_name = producer;
        cr_orig_line[0] = cr_orig_line[1] = line;
        cr_label_cbs[cr_nlabel++] = l_timeout;
        cr_label_cbs[cr_nlabel++] = l_pronouns;
        cr_icon_cbs[cr_nicon++] = l_icon;   /* registered last, goes first */
        cr_name_cbs[cr_nname++] = c_red;
        cr_node_style = style_of;
        for (uint64_t m = 10; m <= 12; m++) {
            show(header(m, 0, 0));
            printf("%%u\n", (unsigned)seen_colour);
        }
        show(header(10, 1, 0));                                 /* the other line builder */
        on = 0;
        show(header(10, 0, 0));
        printf("%%d\n", (int)*cr_line_message());
        on = 1;
        show(header(10, 0, 1));                                 /* the first slot taken */
        struct node *l = header(10, 0, 0);
        struct node *row = l->kids[2];
        const uint8_t *s = row->style;
        printf("display %%d dir %%d wrap %%d align %%d", s[CR_S_DISPLAY], s[CR_S_DIRECTION], s[CR_S_WRAP], s[CR_S_ALIGN_ITEMS]);
        len("grow", s, CR_S_GROW); len("shrink", s, CR_S_SHRINK); len("gap", s, CR_S_GAP);
        int touched = 0;
        for (int i = 0; i < 0x280; i++) touched |= l->kids[0]->style[i] | l->kids[1]->style[i] | l->kids[3]->style[i];
        printf(" | lead, name, tag %%s |", touched ? "styled" : "as they were");
        len("strut margin", row->kids[0]->style, CR_S_MARGIN_RIGHT);
        len("label shrink", row->kids[1]->style, CR_S_SHRINK);
        printf("\n");
        /* the line builder alone (no producer call before it): nothing added */
        void *extras[4] = {NULL, cr_text_node("time", 0), NULL, NULL};
        show(cr_line_hook0(0, node_new(), cr_text_node("Bo", 0), extras));
        cr_node_style = NULL;   /* no style function: no label */
        show(header(10, 0, 0));
        cr_chosen_name = c_chosen;   /* registered last, still before every other plugin's colour */
        header(10, 0, 0);
        printf("%%u", (unsigned)seen_colour);
        cr_name_cbs[0] = c_chosen, cr_chosen_name = c_red;
        header(10, 0, 0);
        printf(" %%u\n", (unsigned)seen_colour);
        return 0;
    }
    """
    assert "#define CR_ARGS 14" in cr
    params = (
        "#define CR_PARAMS void *a0, void *a1, void *a2, void *a3, void *a4, void *a5, void *a6, void *a7, "
        "void *a8, void *a9, void *a10, void *a11, void *a12, void *a13\n"
        "#define CR_PASS a0, a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13"
    )
    one_line = "\n".join(
        [line for line in cr.splitlines() if line.startswith(("#define CR_S_", "#define CR_LABEL_GAP"))]
        + ["static cr_style_fn cr_node_style;", "static char cr_line_token;", "THREAD_VAR(void *, cr_row)"]
        + [function(cr, f) for f in ("cr_put", "cr_after_name")]
    )
    i, j = cr.index("typedef void *(*cr_label_fn)"), cr.index("// Hook the name producer (function i_name")
    code = HARNESS % {
        "keep": KEEP,
        "params": params,
        "line": one_line,
        "header": cr[i:j],
        "label": function(cr, "cr_label"),
    }
    out = run(code).splitlines()
    labels = "{ZWSP ICON until 21:30/f23f43 she/her}"  # a text strut first (the row's height)
    assert out[0] == f"line{{ Ana {labels} APP time}}", out  # after the name: icons, labels; then tag, time
    assert out[1] == "127", out  # the colour hand-over still works
    assert out[2] == "line{ Ana APP time}", out and out[3] == "0"  # an empty text: no label
    assert out[4] == "line{ Ana APP time}" and out[5] == "0", out  # no data
    assert out[6] == f"line{{ Ana {labels} APP time}}", out  # the other builder too
    assert out[7] == "line{ Ana APP time}", out  # switched off
    assert out[8] == "0", out  # not building after
    assert out[9] == "line{ Ana {ZWSP ICON until 21:30/f23f43 she/her badge} APP time}", (
        out
    )  # a taken slot: in the row, last
    assert out[10] == (
        "display 1 dir 0 wrap 0 align 5 grow 1/0 shrink 1/0 gap 0/4"
        " | lead, name, tag as they were | strut margin 0/-4 label shrink 1/0"
    ), out  # styled as lead is, plus the gap
    assert out[11] == "line{ Bo time}", out  # no message noted: nothing
    assert out[12] == "line{ Ana APP time}", out  # no style function: no label
    assert out[13] == "34 127", out  # EditUsers' chosen colour before the others, whichever came first
    print("header labels: tables match on every OS; labels as the line's first extra, after the name, icons first")


if __name__ == "__main__":
    test_native_header_labels()
