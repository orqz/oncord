# SPDX-License-Identifier: GPL-3.0-or-later
"""ShowTimeoutDuration: when a timeout ends, as a header label (native-timeouts.txt)."""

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

    UTC = datetime.UTC
    now = datetime.datetime(2026, 12, 21, 12, 0, tzinfo=UTC)

    def msg(mid, until=None, member=True):
        m = message(mid, "5", "hi", "7", "ana", guild_id="9")
        if member:
            m["member"] = {"communication_disabled_until": until}
        return m

    def iso(t):
        return t.isoformat().replace("+00:00", "Z")

    def label(until):
        return s.label(s.ends({"communication_disabled_until": until}), now)

    later = now + datetime.timedelta(hours=2)
    loc = later.astimezone()
    want = f"· timed out until {loc.hour:02d}:{loc.minute:02d}"
    if loc.date() != now.astimezone().date():
        want = f"· timed out until {loc:%b} {loc.day}, {loc.hour:02d}:{loc.minute:02d}"
    assert label(iso(later)) == want
    far = now + datetime.timedelta(days=3)
    assert label(iso(far)).startswith(f"· timed out until {far.astimezone():%b} ")
    assert label(iso(now - datetime.timedelta(minutes=1))) is None
    assert label(None) is None and label("not a time") is None and s.ends({}) is None

    def labels():
        p = XDG / "oncord" / "native-timeouts.txt"
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        return dict(line.split("\t", 1) for line in text.splitlines())

    turn_on(N)
    soon = iso(datetime.datetime.now(UTC) + datetime.timedelta(hours=1))
    dispatch("GUILD_CREATE", {"id": "9", "channels": [{"id": "5"}]})
    answer("/api/v9/channels/5/messages", [msg("11", member=False), msg("12", member=False)])
    assert set(labels()) <= {"@color"}
    ana = {"user": {"id": "7", "username": "ana"}, "communication_disabled_until": soon}
    dispatch("GUILD_MEMBERS_CHUNK", {"guild_id": "8", "members": [ana]})
    assert set(labels()) <= {"@color"}, "another server"
    dispatch("GUILD_MEMBERS_CHUNK", {"guild_id": "9", "members": [ana]})
    f = labels()
    assert f["@color"] == s.COLOR and f["11"].startswith("· timed out until ") and f["12"] == f["11"]
    m = dispatch("MESSAGE_CREATE", msg("13", soon))
    assert m["member"]["communication_disabled_until"] == soon
    answer("/api/v9/channels/5/messages", [msg("10", member=False)])
    f = labels()
    assert f["13"] == f["10"] == f["11"]
    dispatch("GUILD_MEMBER_UPDATE", dict(ana, guild_id="9", communication_disabled_until=None))
    assert set(labels()) == {"@color"}
    ready = {"guilds": [{"id": "9"}], "merged_members": [[{"user_id": "7", "communication_disabled_until": soon}]]}
    dispatch("READY", ready)
    assert "13" in labels()
    print("ShowTimeoutDuration ok")


if __name__ == "__main__":
    test_parity_show_timeout_duration()
