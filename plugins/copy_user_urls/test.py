# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, turn_on  # noqa: E402

import oncord  # noqa: E402
from plugin_commands import plugin_command  # noqa: E402


def test_parity_copy_user_urls():
    N = "CopyUserURLs"
    cu = P[N]
    assert cu.DESCRIPTION
    assert cu.ENABLED_BY_DEFAULT is False
    turn_on(N)

    def cmd(a):
        return oncord.plugin_command(N, a)

    assert cmd("123456789012345678") == "https://discord.com/users/123456789012345678"
    assert cmd("<@123456789012345678>") == "https://discord.com/users/123456789012345678"
    assert (
        cmd("<@!123456789012345678> 223456789012345678 123456789012345678")
        == "https://discord.com/users/123456789012345678\nhttps://discord.com/users/223456789012345678"
    )
    assert cmd("bob").startswith("Use:") and cmd("").startswith("Use:")
    assert plugin_command("CopyUserURLs", "123456789012345678") == "https://discord.com/users/123456789012345678"
    print("CopyUserURLs ok")


if __name__ == "__main__":
    test_parity_copy_user_urls()
