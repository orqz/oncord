# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, send, set_setting, turn_on


def test_parity_no_super_reactions():
    NAME = "NoSuperReactions"
    pl = P[NAME]
    turn_on(NAME)
    s = pl.SETTINGS.store
    assert (
        s.superReactByDefault,
        s.unlimitedSuperReactionPlaying,
        s.superReactionPlayingLimit,
        s.forceNormalReactions,
    ) == (True, False, 20, True)
    R = "/api/v9/channels/9/messages/5/reactions/%F0%9F%91%8D/@me"
    # off: super reactions are sent as they are
    set_setting(NAME, "forceNormalReactions", False)
    f, _ = send("PUT", R + "?location=Message&type=1")
    assert "type=1" in f.request.path, f.request.path
    assert pl.should_play_burst_reaction(19) and not pl.should_play_burst_reaction(20)
    set_setting(NAME, "superReactionPlayingLimit", 0)
    assert not pl.should_play_burst_reaction(0)
    set_setting(NAME, "unlimitedSuperReactionPlaying", True)
    assert pl.should_play_burst_reaction(1000)
    set_setting(NAME, "forceNormalReactions", True)
    f, _ = send("PUT", R + "?location=Message&type=1")
    assert "type=0" in f.request.path and "location=Message" in f.request.path, f.request.path
    f, _ = send("PUT", R + "?burst=true")
    assert "burst=false" in f.request.path, f.request.path
    f, _ = send("DELETE", R + "?type=1")
    assert "type=1" in f.request.path
    print("NoSuperReactions parity ok")


if __name__ == "__main__":
    test_parity_no_super_reactions()
