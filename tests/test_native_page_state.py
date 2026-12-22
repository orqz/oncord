# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import FILES, run

STATE = (ROOT / "preload" / "core" / "state.c").read_text(encoding="utf-8")
SEARCH = (ROOT / "preload" / "ui" / "search.c").read_text(encoding="utf-8")

CODE = (
    '#include <string.h>\n#include <stdint.h>\n#define LOG(...)\n#pragma GCC diagnostic ignored "-Wunused-variable"\n'
    + FILES
    + STATE
    + SEARCH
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
    FILE *f = fopen(argv[1], "w");   // the proxy's next state: two restart plugins flipped, one plain one
    fputs("Old\t1\tA plugin\nNew\t0\tFlips\nPlain\t0\tNo restart\nLater\t1\tx\n"
          "%New\t*\tplugin\tNew One\tChat\t1\n%Plain\t*\tplugin\tPlain\t\t0\n%Later\t*\tplugin\tLater\tChat\t1\n", f);
    fclose(f);
    state_mtime.tv_sec = 0;   // read it again even if written within the same tick
    state_next_look = 0;
    load_state();
    printf("R %zu\n", restart_pending());
    const char *m[][2] = {{"WhoReacted", "who reacted"}, {"Who Reacted", "whoreacted"}, {"AlwaysAnimate", "ANIM"},
                          {"NoMosaic", "mosaics"}, {"x", ""}, {"Better Folders", "  folders "}};
    for (size_t i = 0; i < sizeof m / sizeof *m; i++) printf("M%d", matches(m[i][0], m[i][1]));
    printf("\n");
    return 0;
}
"""
)


def test_page_state():
    with tempfile.TemporaryDirectory() as d:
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
    assert lines[8] == "R 0" and lines[9] == "R 2", lines  # New and Later flipped; Plain needs none
    assert req == "%More\tcount\t8\n", req
    assert lines[10] == "M1M1M1M0M1M1", lines


if __name__ == "__main__":
    test_page_state()
    print("page state ok")
