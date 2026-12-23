# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterFolders: the switch, and that its options reach native-state.txt in the form native.c reads."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, oncord, set_setting, turn_on  # noqa: E402


def test_parity_better_folders():
    N = "BetterFolders"
    bf = P[N]
    turn_on(N)
    assert bf.DESCRIPTION
    assert bf.NATIVE is True and bf.RESTART_NEEDED is False
    assert list(bf.SETTINGS.defs) == ["sidebar", "closeOthers"]
    d = bf.SETTINGS.defs["closeOthers"]
    assert d["type"] == "bool" and d["default"] is True
    assert d["description"] == "Closes the other folders when you open one"
    assert bf.SETTINGS.store.closeOthers is True  # on, or the switch alone would do nothing

    bar = bf.SETTINGS.defs["sidebar"]
    assert bar["type"] == "bool" and bf.SETTINGS.store.sidebar is True
    assert bar["label"] == "Show an open folder's servers in their own bar"

    # the line native.c looks for: "%BetterFolders<TAB>closeOthers<TAB>bool<TAB>1"
    def state_line():
        for plugin, key, typ, value, *_ in oncord.plugin_setting_rows():
            if plugin == N and key == "closeOthers":
                return "\t".join(["%" + plugin, key, typ, str((1 if value else 0) if typ == "bool" else value)])

    assert state_line() == "%BetterFolders\tcloseOthers\tbool\t1"
    set_setting(N, "closeOthers", "on")
    assert bf.SETTINGS.store.closeOthers is True and state_line() == "%BetterFolders\tcloseOthers\tbool\t1"
    c = (pathlib.Path(__file__).resolve().parents[2] / "plugins" / "better_folders" / "native.c").read_text("utf-8")
    assert 'native_setting("BetterFolders", "closeOthers", "bool")' in c
    assert 'native_setting("BetterFolders", "sidebar", "bool")' in c
    oncord.set_plugin_setting(N, "sidebar", "0")
    assert bf.SETTINGS.store.sidebar is False and bf.SETTINGS.store.closeOthers is True
    oncord.set_plugin_setting(N, "closeOthers", "0")
    assert bf.SETTINGS.store.closeOthers is False
    print("BetterFolders parity ok")


if __name__ == "__main__":
    test_parity_better_folders()
