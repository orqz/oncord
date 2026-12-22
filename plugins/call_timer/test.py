# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, set_setting, turn_on  # noqa: E402


def test_parity_call_timer():
    N = "CallTimer"
    ct = P[N]
    assert ct.DESCRIPTION and "vcs" not in ct.DESCRIPTION
    assert ct.NATIVE is True and ct.RESTART_NEEDED is False and ct.ENABLED_BY_DEFAULT is False
    assert ct.SETTINGS.defs["format"]["default"] == "stopwatch"
    ct.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-call-timer.txt"  # not the real one

    def opts():
        return dict(re.findall(r"^@(\w+)\t(.*)$", ct.FILE.path.read_text(encoding="utf-8"), re.M))

    fd = ct.format_duration
    assert fd(0) == "00:00" and fd(65_000) == "01:05" and fd(3_725_000) == "01:02:05"
    assert fd(2 * 86_400_000 + 5_000) == "2d 00:00:05"
    assert fd(0, True) == "0s" and fd(65_000, True) == "1m 5s" and fd(3_725_000, True) == "1h 2m 5s"
    assert fd(86_400_000 + 60_000, True) == "1d 0h 1m 0s"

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
    assert ct.on_command("").startswith("In voice for 00:0"), ct.on_command("")
    ct.joined("200", now_ms=1_000)
    assert opts()["since"] == "1000", "moving to another channel starts again (Vencord: deps [channelId])"
    set_setting(N, "format", "human")
    assert opts()["format"] == "human", "the setting reaches the native side at once"
    ct.on_dispatch("VOICE_STATE_UPDATE", {"user_id": ME, "channel_id": None, "session_id": "S1"})
    assert opts()["since"] == "" and "not in a voice call" in ct.on_command("")

    c = (pathlib.Path(__file__).resolve().parents[2] / "plugins" / "call_timer" / "native.c").read_text(
        encoding="utf-8"
    )
    assert '"In voice for %s"' in c and '"%s%02lld:%02lld:%02lld"' in c and '"%02lld:%02lld"' in c
    assert '"%s%lldh %lldm %llds"' in c and '"%lldm %llds"' in c and '"%llds"' in c
    print("CallTimer ok")


if __name__ == "__main__":
    test_parity_call_timer()
