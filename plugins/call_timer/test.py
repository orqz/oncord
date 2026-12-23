# SPDX-License-Identifier: GPL-3.0-or-later
"""CallTimer: when you joined, the file for native.c, and the two time formats in C. No network, no Discord."""

import pathlib
import re
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, set_setting, turn_on  # noqa: E402


def test_parity_call_timer():
    N = "CallTimer"
    ct = P[N]
    assert ct.DESCRIPTION and "vcs" not in ct.DESCRIPTION
    assert ct.NATIVE is True and ct.RESTART_NEEDED is False
    assert ct.SETTINGS.defs["format"]["default"] == "stopwatch"
    ct.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-call-timer.txt"  # not the real one

    def opts():
        return dict(re.findall(r"^@(\w+)\t(.*)$", ct.FILE.path.read_text(encoding="utf-8"), re.M))

    turn_on(N)
    ct.on_dispatch("READY", {"session_id": "S1"})
    assert not ct.FILE.path.exists(), "nothing to write before a call"
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": "7", "channel_id": "100", "session_id": "X"})
    assert not ct.FILE.path.exists(), "someone else's voice state"
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": ME, "channel_id": "100", "session_id": "OTHER"})
    assert not ct.FILE.path.exists(), "you, on another device"
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": ME, "channel_id": "100", "session_id": "S1"})
    o = opts()
    assert o["format"] == "stopwatch" and int(o["since"]) > 1.7e12, o
    since = o["since"]
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": ME, "channel_id": "100", "session_id": "S1", "self_mute": True})
    assert opts()["since"] == since, "muting doesn't restart the timer"
    ct.time = SimpleNamespace(time=lambda: 1.0)
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": ME, "channel_id": "200", "session_id": "S1"})
    assert opts()["since"] == "1000", "moving to another channel starts again (Vencord: deps [channelId])"
    set_setting(N, "format", "human")
    assert opts()["format"] == "human", "the setting reaches the native side at once"
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": ME, "channel_id": None, "session_id": "S1"})
    assert opts()["since"] == ""

    # the formats of Vencord's formatDuration (src/utils/text.ts)
    c = (pathlib.Path(__file__).resolve().parents[2] / "plugins" / "call_timer" / "native.c").read_text(
        encoding="utf-8"
    )
    assert '"In voice for %s"' in c and '"%s%02lld:%02lld:%02lld"' in c and '"%02lld:%02lld"' in c
    assert '"%s%lldh %lldm %llds"' in c and '"%lldm %llds"' in c and '"%llds"' in c
    print("CallTimer ok")


if __name__ == "__main__":
    test_parity_call_timer()
