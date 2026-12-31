# SPDX-License-Identifier: GPL-3.0-or-later
"""The Plugins tab's data: plugin lines in native-state.txt with and without their "%Name<TAB>*" lines."""

import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from native_c import FILES, function, run

STATE = (ROOT / "preload" / "core" / "state.c").read_text(encoding="utf-8")
DRIFT = (ROOT / "preload" / "ui" / "drift.c").read_text(encoding="utf-8")
SEARCH = (ROOT / "preload" / "ui" / "search.c").read_text(encoding="utf-8")
PAGE = (ROOT / "preload" / "ui" / "page.c").read_text(encoding="utf-8")
UI = (ROOT / "preload" / "ui" / "ui.h").read_text(encoding="utf-8")
STRINGS = (ROOT / "preload" / "ui" / "strings.c").read_text(encoding="utf-8")

CODE = (
    '#include <string.h>\n#include <stdint.h>\n#define LOG(...)\n#pragma GCC diagnostic ignored "-Wunused-variable"\n'
    + FILES
    + STATE
    + SEARCH
    + """
static long open_plugin = -1, editing = -1;
static const char *open_name, *edit_plugin, *edit_key;
"""
    + function(PAGE, "page_load")
    + function(STRINGS, "whole_chars")
    + r"""
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%s", argv[1]);
    snprintf(requests_path, sizeof requests_path, "%s.req", argv[1]);
    load_state();
    const struct state_table *st = state_ui();
    for (size_t i = 0; i < nplugins; i++)
        printf("P %s|%s|%s|%s|%d|%d|%d|%s\n", plugins[i].name, plugins[i].label, plugins[i].category, plugins[i].desc,
               plugins[i].on, plugins[i].restart, plugins[i].locked, plugins[i].note);
    for (size_t i = 0; i < st->nop; i++) printf("O %s|%s|%s|%d\n", st->op[i].name, st->op[i].label, st->op[i].desc, st->op[i].on);
    for (size_t i = 0; i < st->nset; i++)
        printf("S %s|%s|%s|%s|%s|%s|%s\n", st->set[i].plugin, st->set[i].key, st->set[i].type, st->set[i].value,
               st->set[i].label, st->set[i].desc, st->set[i].choices);
    printf("R %zu\n", restart_pending());
    set_setting(0, "8");
    open_plugin = 3, open_name = "Later";   // its page is open, and this setting's field
    editing = 2, edit_plugin = "Bare", edit_key = "key";
    page_load();
    printf("page %ld %ld\n", open_plugin, editing);
    FILE *f = fopen(argv[1], "w");   // the proxy's next state: two restart plugins flipped, one plain one
    fputs("Old\t1\tA plugin\nLater\t1\tx\nNew\t0\tFlips\nPlain\t0\tNo restart\n"
          "%Plain\tyes\tbool\t0\n%Plain\tyes\tbool\t1\n%New\t*\tplugin\tNew One\tChat\t1\n%Plain\t*\tplugin\tPlain\t\t0\n%Later\t*\tplugin\tLater\tChat\t1\n", f);
    fclose(f);
    state_file.cur->mtime.tv_sec = 0;   // read it again even if written within the same tick
    page_load();
    printf("page %ld %ld\n", open_plugin, editing);
    printf("R %zu\n", restart_pending());
    const char *m[][2] = {{"WhoReacted", "who reacted"}, {"Who Reacted", "whoreacted"}, {"AlwaysAnimate", "ANIM"},
                          {"NoMosaic", "mosaics"}, {"x", ""}, {"Better Folders", "  folders "}};
    for (size_t i = 0; i < sizeof m / sizeof *m; i++) printf("M%d", matches(m[i][0], m[i][1]));
    printf("\n");
    char cut[6][5] = {"abcd", "ab\xc3\xa9", "abc\xc3", "a\xe2\x80\xa6", "ab\xe2\x80", "\xf0\x9f\x98\x80"};
    for (int i = 0; i < 6; i++) printf("%zu", strlen(whole_chars(cut[i])));
    printf("\n");
    printf("on %d%d%d\n", native_setting_on("More", "gone", 1), native_setting_on("More", "gone", 0),
           native_setting_on("Plain", "yes", 0));
    return 0;
}
"""
)


def test_page_state():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = pathlib.Path(d) / "native-state.txt"
        st.write_text(
            "Old\t1\tA plugin\n"
            "New\t1\tFlips\n"
            "Plain\t1\tNo restart\n"
            "Later\t0\tx\n"
            "%New\t*\tplugin\tNew One\tChat\t1\n"
            "%Plain\t*\tplugin\tPlain\t\t0\n"
            "%Later\t*\tlocked\tLater\tChat\t1\t0\tLine 3: invalid syntax\n"
            "%Gone\t*\tplugin\tNo such plugin\tChat\t1\n"
            "@auto_update\t0\tUpdate automatically\tInstalls new versions\n"
            "%More\tcount\tnumber\t5\tHow many\tReactions shown\t\n"
            "%Folders\ticon\tselect\talways\tFolder icon\t\talways=Always|never=Never\n"
            "%Bare\tkey\tbool\t1\n"
        )
        out = run(CODE, st)
        if out is None:
            return
        req = (pathlib.Path(d) / "native-state.txt.req").read_text(encoding="utf-8")
    lines = out.splitlines()
    assert lines[:4] == [
        "P Old|Old||A plugin|1|0|0|",
        "P New|New One|Chat|Flips|1|1|0|",
        "P Plain|Plain||No restart|1|0|0|",
        "P Later|Later|Chat|x|0|1|1|Line 3: invalid syntax",
    ], lines
    assert lines[4] == "O auto_update|Update automatically|Installs new versions|0", lines
    assert lines[5:8] == [
        "S More|count|number|5|How many|Reactions shown|",
        "S Folders|icon|select|always|Folder icon||always=Always|never=Never",
        "S Bare|key|bool|1|key||",
    ], lines
    assert lines[8:10] == ["R 0", "page 3 2"], lines
    # Bare's setting is gone, so its Save has nothing to write to
    assert lines[10] == "page 1 -1", lines
    assert lines[11] == "R 2", lines
    assert re.fullmatch(r"&\d+\n%More\tcount\t8\n", req), req
    assert lines[12] == "M1M1M1M0M1M1", lines
    assert lines[13] == "443424", lines  # a character cut at the end goes
    assert lines[14] == "on 101", lines


def between(text, start, end):
    return text[text.index(start) : text.index(end, text.index(start))]


TYPES = (
    "#include <string.h>\n#include <stdint.h>\n#include <stdlib.h>\n#define LOG(...)\n"
    '#pragma GCC diagnostic ignored "-Wunused-variable"\n#pragma GCC diagnostic ignored "-Wunused-function"\n'
    + FILES
    + STATE
    + SEARCH
    + between(UI, "#define VIEW_MSG", "#define DRIFT_STEP_MS")
    + between(PAGE, "#define ui_options", "static int option_tab")
    + between(PAGE, "static const char *const ACTIONS[]", "#define NO_PROXY")
    + between(PAGE, "static long open_plugin", "static void page_reset(void) {")
    + """
#define COLOURS_PART "~colours"
static long long clicked_at, checking_since;
static int checking_apply;
static unsigned checking_gen;
static long long oncord_now_ms(void) { return 0; }
static void sky_wake(void) {}
static void name_page(int ours) { (void)ours; }
static void colour_open(void) {}
static void colour_follow(void) {}
static void colour_reset(size_t i) { (void)i; }
static void colour_click(size_t i, size_t act) { (void)i, (void)act; }
static void colour_part_open(size_t part) { (void)part; }
static int colour_part_first;
#define EDIT_CAN 0
#define EDIT_START() ((void)0)
"""
    + function(STRINGS, "whole_chars")
    + between(PAGE, "static int next_choice", "static long long clicked_at")
    + "\n"
    + "\n".join(function(PAGE, f) for f in ("page_left", "take_msg", "find_types", "plugin_matches"))
    + r"""
static void click(int act) {
    uint64_t m[7] = {VIEW_MSG + BUTTON_MSG + (uint64_t)act};
    take_msg(m);
}
static int type(const char *name) {   // its button's number
    for (size_t i = 0; i < ntypes; i++)
        if (!strcmp(types[i], name)) return ACT_TYPE + 1 + (int)i;
    return -1;
}
static void show(void) {   // as view_tab_plugins draws it
    find_types();
    printf("%s:", shown_type[0] ? shown_type : "all");
    for (size_t i = 0; i < nplugins; i++)
        if (plugin_matches(&plugins[i])) printf(" %s", plugins[i].name);
    printf("\n");
}
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%s", argv[1]);
    snprintf(requests_path, sizeof requests_path, "%s.req", argv[1]);
    load_state();
    show();
    for (size_t i = 0; i < ntypes; i++) printf("%s%s", i ? "|" : "", types[i]);
    printf("\n");
    click(type("Appearance")), show();
    click(ACT_SHOW + SHOW_ON), show();
    click(ACT_SHOW + SHOW_OFF), show();
    click(type("Servers & Members")), show();
    click(ACT_SHOW + SHOW_ALL), search = "dots", show();
    click(type("Appearance")), show();
    click(ACT_TYPE + 1 + (int)ntypes), show();   // no such button
    click(ACT_TYPE), show();
    search = "", click(type("Zoo")), show();
    FILE *f = fopen(argv[1], "w");   // the proxy's next state: a type less before it, then without it
    fputs("Z\t1\tx\nV\t0\tx\n%Z\t*\tplugin\tZ\tZoo\t0\n%V\t*\tplugin\tV\tVoice\t0\n", f);
    fclose(f);
    state_file.cur->mtime.tv_sec = 0;
    load_state();
    show();
    f = fopen(argv[1], "w");
    fputs("V\t0\tx\n%V\t*\tplugin\tV\tVoice\t0\n%Gone\t*\tplugin\tGone\tChat\t0\n", f);
    fclose(f);
    state_file.cur->mtime.tv_sec = 0;
    load_state();
    show();
    click(type("Voice")), show();
    page_left(), show();
    return 0;
}
"""
)


OPTION_TEST = (
    TYPES[: TYPES.index("int main(")]
    + r"""
static void option_click(size_t i, int on) {
    uint64_t m[7] = {VIEW_MSG + OPTION + i, (uint64_t)on};
    take_msg(m);
}
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%s", argv[1]);
    snprintf(requests_path, sizeof requests_path, "%s.req", argv[1]);
    load_state();
    option_click(0, 1);
    printf("%d\n", state_ui()->op[0].on);
    return 0;
}
"""
)


def test_option_messages_toggle():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = pathlib.Path(d) / "native-state.txt"
        st.write_text("@auto_update\t0\tUpdate automatically\tx\n")
        out = run(OPTION_TEST, st)
        if out is None:
            return
        req = (pathlib.Path(d) / "native-state.txt.req").read_text(encoding="utf-8")
    assert out.strip() == "1", out
    assert re.fullmatch(r"&\d+\n@auto_update\t1\n", req), req


def test_types():
    from core.plugin_info import CATEGORIES

    order = between(PAGE, "static const char *const ORDER[]", "};")
    assert tuple(re.findall(r'"([^"]+)"', order)) == CATEGORIES, "page.c has other types than core/plugin_info.py"
    own = re.search(r'#define OWN_TYPE "([^"]+)"', PAGE)[1]
    assert (
        own == re.search(r'^TYPE = "([^"]+)"', (ROOT / "core" / "own_plugins.py").read_text(encoding="utf-8"), re.M)[1]
    )
    plugins = {
        "A": (1, "red dots", "Appearance"),
        "B": (0, "blue", "Appearance"),
        "C": (1, "dots", "Chat"),
        "S": (0, "x", "Servers & Members"),
        "Z": (1, "x", "Zoo"),
        "N": (1, "x", ""),
        "M": (0, "x", own),
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = pathlib.Path(d) / "native-state.txt"
        st.write_text(
            "".join(f"{n}\t{on}\t{desc}\n" for n, (on, desc, _) in plugins.items())
            + "".join(f"%{n}\t*\tplugin\t{n}\t{kind}\t0\n" for n, (_, _, kind) in plugins.items())
        )
        out = run(TYPES, st)
    if out is None:
        return
    assert (
        out.splitlines()
        == [
            "all: A B C S Z N M",
            "Your plugins|Chat|Appearance|Servers & Members|Zoo",  # the user's own, our order, one that isn't in it last, none without a plugin
            "Appearance: A B",
            "Appearance: A",
            "Appearance: B",
            "Servers & Members: S",
            "Servers & Members:",
            "Appearance: A",
            "Appearance: A",
            "all: A C",
            "Zoo: Z",
            "Zoo: Z",
            "all: V",
            "Voice: V",
            "all: V",
        ]
    ), out


RISKS = (
    TYPES[: TYPES.index("int main(")]
    + r"""
static void flip(size_t i, int on) {
    uint64_t m[7] = {VIEW_MSG + i, (uint64_t)on};
    take_msg(m);
    printf("%s %d, asks '%s'\n", plugins[i].name, plugins[i].on, asking);
}
static void answer(int act) {
    click(act);
    printf("%d%d%d, asks '%s'\n", plugins[0].on, plugins[1].on, plugins[2].on, asking);
}
int main(int argc, char **argv) {
    snprintf(state_path, sizeof state_path, "%s", argv[1]);
    snprintf(requests_path, sizeof requests_path, "%s.req", argv[1]);
    load_state();
    answer(ACT_RISK_YES);          // no question shows
    flip(2, 1);                    // no risk
    flip(0, 1), answer(ACT_RISK_NO);
    flip(0, 1), flip(0, 1);        // a second click isn't a yes
    flip(1, 1), answer(ACT_RISK_YES);   // the question went to the other one
    flip(1, 0), flip(1, 1);        // once is enough
    flip(3, 0);                    // was on before there were questions
    flip(3, 1), page_left();
    printf("left '%s'\n", asking);
    flip(3, 1), click(ACT_BACK);
    printf("back '%s'\n", asking);
    asks_plainly = 1;
    flip(0, 1), flip(0, 1);
    return 0;
}
"""
)


def test_risky_plugins_ask_first():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = pathlib.Path(d) / "native-state.txt"
        st.write_text(
            "A\t0\tx\nB\t0\tx\nC\t0\tx\nOld\t1\tx\n%Else\tA\ttext\t1\n"
            + "".join(f"%~risk\t{name}\ttext\t0\tDoes a risky thing\n" for name in ("A", "B", "Old"))
        )
        out = run(RISKS, st)
        if out is None:
            return
        req = (pathlib.Path(d) / "native-state.txt.req").read_text(encoding="utf-8")
        req = re.sub(r"^&\d+\n", "", req, flags=re.M)  # which Phoenix wrote the next line
    assert out.splitlines() == [
        "000, asks ''",
        "C 1, asks ''",
        "A 0, asks 'A'",
        "001, asks ''",
        "A 0, asks 'A'",
        "A 0, asks 'A'",
        "B 0, asks 'B'",
        "011, asks ''",
        "B 0, asks ''",
        "B 1, asks ''",
        "Old 0, asks ''",
        "Old 0, asks 'Old'",
        "left ''",
        "Old 0, asks 'Old'",
        "back ''",
        "A 0, asks 'A'",
        "A 1, asks ''",
    ], out
    assert req.splitlines() == [
        "C\t1",
        "%~risk\tB\t1",
        "B\t1",
        "B\t0",
        "B\t1",
        "Old\t0",
        "%~risk\tA\t1",
        "A\t1",
    ], req


# a pretend frame per redraw and a tick that a test runs itself
NEWS = (
    TYPES[: TYPES.index("int main(")]
    + """
enum { APP_NOTIFY, PAGE_VIEW };
#define fits(b, i) 1
#define at(i) NULL
static int redraws, asked;
static void (*tick)(void);
static void rd_set_notify(void *fn) { (void)fn; }
static void rd_start(void) {}
static int rd_on_tick(void (*fn)(void)) { return tick = fn, 0; }
static void rd_view(int slot, void **cx) { (void)slot, (void)cx; }
static void rd_redraw(int slot) { (void)slot, redraws++, asked = 1; }
"""
    + between(DRIFT, "static int page_drawn;", "#if !defined")
    + function(PAGE, "page_load")
    + r"""
static void frame(void) {   // as phx_render_hook draws the Plugins page
    asked = 0;
    page_load();
    if (open_plugin >= 0) printf("settings of %s\n", plugins[open_plugin].name);
    else show();
    watch_news(NULL);
}
static void news(const char *path, const char *lines) {   // the proxy writes, then half a second passes, twice
    FILE *f = fopen(path, "w");
    fputs(lines, f);
    fclose(f);
    if (state_file.cur) state_file.cur->mtime.tv_sec = 0;
    for (int i = 0; i < 2; i++) {
        tick();
        if (asked) frame();
    }
}
#define A "A\t1\tx\n%A\t*\tplugin\tA\tChat\t0\n"
#define MINE "Mine\t0\tx\n%Mine\t*\town\tMine\tYour plugins\t0\n%Mine\tword\tstring\tx\n"
int main(int argc, char **argv) {
    const char *path = argv[1];
    snprintf(state_path, sizeof state_path, "%s", path);
    snprintf(requests_path, sizeof requests_path, "%s.req", path);
    frame();
    tick(), tick();
    printf("%d\n", redraws);   // nothing new
    news(path, A MINE);
    printf("%d\n", redraws);
    click(type("Your plugins")), frame();
    news(path, A);              // the last one goes with its filter on
    news(path, A MINE);
    search = "min", frame();
    news(path, A);
    news(path, A MINE);
    click(ACT_OPEN + 1), click(ACT_EDIT), frame();
    printf("typing %d\n", editing >= 0);
    news(path, A);              // with its settings open
    printf("typing %d\n", editing >= 0);
    news(path, MINE A);         // and back: the list stays
    redraws = 0;                // Settings was closed: nothing draws the page any more
    news(path, A), asked = 0;
    redraws = 0;
    page_drawn = 1;
    FILE *f = fopen(path, "w");
    fputs(MINE, f), fclose(f);
    state_file.cur->mtime.tv_sec = 0;
    for (int i = 0; i < 9; i++) tick();
    printf("%d\n", redraws);
    return 0;
}
"""
)


def test_news_on_the_open_page():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = pathlib.Path(d) / "native-state.txt"
        st.write_text("A\t1\tx\n%A\t*\tplugin\tA\tChat\t0\n")
        out = run(NEWS, st)
    if out is None:
        return
    assert out.splitlines() == [
        "all: A",
        "0",
        "all: A Mine",
        "1",
        "Your plugins: Mine",
        "all: A",
        "all: A Mine",
        "all: Mine",
        "all:",
        "all: Mine",
        "settings of Mine",
        "typing 1",
        "all:",
        "typing 0",
        "all: Mine",
        "all:",
        "1",
    ], out


if __name__ == "__main__":
    test_option_messages_toggle()
    test_page_state()
    test_types()
    test_risky_plugins_ask_first()
    test_news_on_the_open_page()
    print("page state ok")
