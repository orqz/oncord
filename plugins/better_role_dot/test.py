# SPDX-License-Identifier: GPL-3.0-or-later
"""BetterRoleDot: a click on the dot. The role's menu: tests/test_role_menu.py. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, notes, set_setting, turn_on


def test_dot():
    N = "BetterRoleDot"
    pl = P[N]
    turn_on(N)
    copied = []
    pl.copy_text = lambda text: copied.append(text) or True
    pl.on_command("3498db")
    set_setting(N, "format", "rgb")
    pl.on_command("0000ff")
    assert copied == ["#3498db", "rgb(0, 0, 255)"] and notes[-2:] == ["Copied #3498db", "Copied rgb(0, 0, 255)"]
    pl.on_command("nonsense")
    assert len(copied) == 2
    pl.copy_text = lambda text: False
    pl.on_command("0000ff")
    assert notes[-1] == "Couldn't reach the clipboard; here it is: rgb(0, 0, 255)"
    print("BetterRoleDot ok")


if __name__ == "__main__":
    test_dot()
