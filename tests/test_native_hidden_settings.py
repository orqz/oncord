# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P

import plugin_commands


def test_hidden_settings_left_out():
    defs = P["NoSuperReactions"].SETTINGS.defs
    hidden = {k for k, d in defs.items() if d.get("hidden")}
    assert hidden, "NoSuperReactions has hidden settings to check with"
    rows = [r for r in plugin_commands.plugin_setting_rows() if r[0] == "NoSuperReactions"]
    keys = {r[1] for r in rows}
    assert not keys & hidden, keys & hidden
    assert keys == set(defs) - hidden, keys
    print("hidden settings left out ok")


if __name__ == "__main__":
    test_hidden_settings_left_out()
