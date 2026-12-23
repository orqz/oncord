# SPDX-License-Identifier: GPL-3.0-or-later
"""CopyUserURLs' menu entry. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, menu, turn_on  # noqa: E402


def test_parity_copy_user_urls():
    N = "CopyUserURLs"
    cu = P[N]
    assert cu.DESCRIPTION
    turn_on(N)

    link, got = "https://discord.com/users/123456789012345678", []
    cu.copy_text = lambda text: got.append(text) or True
    assert menu("user", N, "copy", "123456789012345678") == f"Copied {link}" and got == [link]
    cu.copy_text = lambda text: False
    assert link in menu("user", N, "copy", "123456789012345678", "5")
    print("CopyUserURLs ok")


if __name__ == "__main__":
    test_parity_copy_user_urls()
