# SPDX-License-Identifier: GPL-3.0-or-later
"""The Plugins tab's data: plugin lines in native-state.txt with and without their "%Name<TAB>*" lines,
settings, which switches need a restart, and the search."""

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import FILES, function, run

STATE = (ROOT / "preload" / "core" / "state.c").read_text(encoding="utf-8")
SEARCH = (ROOT / "preload" / "ui" / "search.c").read_text(encoding="utf-8")
PAGE = (ROOT / "preload" / "ui" / "page.c").read_text(encoding="utf-8")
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
        printf("P %s|%s|%s|%s|%d|%d\n", plugins[i].name, plugins[i].label, plugins[i].category, plugins[i].desc,
               plugins[i].on, plugins[i].restart);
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
            "%Later\t*\tplugin\tLater\tChat\t1\n"
            "%Gone\t*\tplugin\tNo such plugin\tChat\t1\n"
            "@show_dm\t0\tThe oncord DM\tA DM with switches\n"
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
        "P Old|Old||A plugin|1|0",
        "P New|New One|Chat|Flips|1|1",
        "P Plain|Plain||No restart|1|0",
        "P Later|Later|Chat|x|0|1",
    ], lines
    assert lines[4] == "O show_dm|The oncord DM|A DM with switches|0", lines
    assert lines[5:8] == [
        "S More|count|number|5|How many|Reactions shown|",
        "S Folders|icon|select|always|Folder icon||always=Always|never=Never",
        "S Bare|key|bool|1|key||",
    ], lines
    assert lines[8:10] == ["R 0", "page 3 2"], lines
    # Later is the second plugin now; Bare's setting is gone, so its Save has nothing to write to
    assert lines[10] == "page 1 -1", lines
    assert lines[11] == "R 2", lines  # New and Later flipped; Plain needs none
    assert req == "%More\tcount\t8\n", req
    assert lines[12] == "M1M1M1M0M1M1", lines
    assert lines[13] == "443424", lines  # a character cut at the end goes
    assert lines[14] == "on 101", lines  # the default without a line, else the last line


if __name__ == "__main__":
    test_page_state()
    print("page state ok")
