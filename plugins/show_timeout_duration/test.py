# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowTimeoutDuration: when a timeout ends, as a header label (native-timeouts.txt). No network."""

import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import message, temp_xdg  # noqa: E402

XDG = temp_xdg()  # before the plugins load, so their native-*.txt go here
from parity_common import P, answer, dispatch, turn_on  # noqa: E402


def test_parity_show_timeout_duration():
    N = "ShowTimeoutDuration"
    s = P[N]
    assert s.DESCRIPTION and s.NATIVE is True and s.RESTART_NEEDED is False

    UTC = datetime.UTC
    now = datetime.datetime(2026, 12, 21, 12, 0, tzinfo=UTC)

    def msg(mid, until=None, member=True):
        m = message(mid, "5", "hi", "7", "ana", guild_id="9")
        if member:
            m["member"] = {"communication_disabled_until": until}
        return m

    def iso(t):
        return t.isoformat().replace("+00:00", "Z")

    later = now + datetime.timedelta(hours=2)
    loc = later.astimezone()
    want = f"· timed out until {loc.hour:02d}:{loc.minute:02d}"
    if loc.date() != now.astimezone().date():
        want = f"· timed out until {loc:%b} {loc.day}, {loc.hour:02d}:{loc.minute:02d}"
    assert s.label(msg("1", iso(later)), now) == want
    far = now + datetime.timedelta(days=3)
    assert s.label(msg("1", iso(far)), now).startswith(f"· timed out until {far.astimezone():%b} ")
    assert s.label(msg("1", iso(now - datetime.timedelta(minutes=1))), now) is None  # over
    assert s.label(msg("1", None), now) is None and s.label(msg("1", member=False), now) is None
    assert s.label(msg("1", "not a time"), now) is None

    def labels():
        p = XDG / "oncord" / "native-timeouts.txt"
        return dict(line.split("\t", 1) for line in p.read_text(encoding="utf-8").splitlines())

    turn_on(N)
    soon = iso(datetime.datetime.now(UTC) + datetime.timedelta(hours=1))
    m = dispatch("MESSAGE_CREATE", msg("10", soon))
    assert m["member"]["communication_disabled_until"] == soon  # the message goes on unchanged
    answer("/api/v9/channels/5/messages", [msg("11", soon), msg("12", None)])
    f = labels()
    assert f["@color"] == s.COLOR and f["10"].startswith("· timed out until ") and f["11"] == f["10"] and "12" not in f
    dispatch("MESSAGE_UPDATE", msg("10", None))  # lifted
    assert "10" not in labels()
    print("ShowTimeoutDuration ok")


if __name__ == "__main__":
    test_parity_show_timeout_duration()
