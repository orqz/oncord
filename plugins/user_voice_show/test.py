# SPDX-License-Identifier: GPL-3.0-or-later
"""UserVoiceShow: who is in which voice channel, from gateway voice states. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import temp_xdg, wait_for  # noqa: E402

temp_xdg()  # before the plugins load, so their native-*.txt go here
from parity_common import ME, P, answer, dispatch, menu, set_setting, turn_on  # noqa: E402

import oncord_guilds  # noqa: E402


def test_parity_user_voice_show():
    N = "UserVoiceShow"
    uv = P[N]
    assert uv.DESCRIPTION

    def find(uid):
        return menu("user", N, "find", uid)

    turn_on()
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": "50", "user_id": "1", "session_id": "x"})
    assert oncord_guilds.voice_of("1") == ("5", "50")  # off: the shared view still tracks it

    turn_on(N)
    assert find("1") == "That person is in a voice channel on a server."  # switched on later: it knows
    dispatch(
        "READY",
        {
            "user": {"id": ME},
            "users": [
                {"id": "1", "username": "juice", "global_name": "Juice WRLD"},
                {"id": "2", "username": "ski", "global_name": None},
                {"id": "3", "username": "skimask"},
            ],
            "guilds": [
                {
                    "id": "5",
                    "properties": {"name": "No Matter What"},
                    "channels": [{"id": "50", "name": "studio", "type": 2}],
                    "voice_states": [{"channel_id": "50", "user_id": "1", "session_id": "a"}],
                },
                {"id": "6", "data_mode": "partial", "properties": {"name": "Other"}},
            ],
        },
    )
    assert find("1") == "Juice WRLD is in studio on No Matter What."
    assert find("2") == "ski isn't in a voice channel that oncord has seen."

    # partial server: voice states come in READY_SUPPLEMENTAL, channel name unknown
    dispatch(
        "READY_SUPPLEMENTAL",
        {"guilds": [{"id": "6", "voice_states": [{"channel_id": "60", "user_id": "2", "session_id": "b"}]}]},
    )
    assert find("2") == "ski is in a voice channel on Other."

    # moves, leaves
    dispatch(
        "VOICE_STATE_UPDATE",
        {
            "guild_id": "5",
            "channel_id": "51",
            "user_id": "1",
            "session_id": "a",
            "member": {"user": {"id": "1", "username": "juice", "global_name": "Juice WRLD"}},
        },
    )
    assert find("1") == "Juice WRLD is in a voice channel on No Matter What."
    dispatch("CHANNEL_UPDATE", {"id": "51", "name": "booth", "guild_id": "5"})
    assert find("1") == "Juice WRLD is in booth on No Matter What."
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": None, "user_id": "1", "session_id": "a"})
    assert "isn't in a voice" in find("1")

    # a full GUILD_CREATE replaces that server's list
    dispatch(
        "GUILD_CREATE", {"id": "6", "name": "Other", "channels": [{"id": "60", "name": "lounge"}], "voice_states": []}
    )
    assert "isn't in a voice" in find("2")

    # DM calls
    dispatch(
        "CALL_CREATE", {"channel_id": "900", "voice_states": [{"user_id": "3", "channel_id": "900", "session_id": "c"}]}
    )
    assert find("3") == "skimask is in a call in a DM or group."
    dispatch("CALL_DELETE", {"channel_id": "900"})
    assert "isn't in a voice" in find("3")

    # server gone
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": "50", "user_id": "1", "session_id": "a"})
    dispatch("GUILD_DELETE", {"id": "5"})
    assert "isn't in a voice" in find("1")
    print("UserVoiceShow ok")


def test_marks_in_the_member_list():
    N = "UserVoiceShow"
    uv = P[N]
    turn_on(N)

    def says(**want):
        want = {k[1:]: v for k, v in want.items()}
        text = lambda: uv.MARKS.path.read_text(encoding="utf-8")  # noqa: E731
        return wait_for(lambda: dict(row.split("\t") for row in text().splitlines()) == want), text()

    def state(uid, channel="50", **more):
        dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": channel, "user_id": uid, **more})

    dispatch("READY", {"user": {"id": ME}, "guilds": []})
    dispatch(
        "GUILD_CREATE",
        {
            "id": "5",
            "name": "No Matter What",
            "channels": [{"id": "50", "name": "studio", "type": 2}],
            "voice_states": [
                {"channel_id": "50", "user_id": "1"},
                {"channel_id": "50", "user_id": "2", "self_mute": True},
            ],
        },
    )
    assert all(says(_1="on", _2="muted")), says(_1="on", _2="muted")
    state("2", self_mute=True, self_deaf=True)
    state("1", None)
    assert says(_2="deaf")[0], says(_2="deaf")
    state("2")
    assert says(_2="on")[0], says(_2="on")
    set_setting(N, "memberList", False)
    assert says()[0], says()
    set_setting(N, "memberList", True)
    assert says(_2="on")[0], says(_2="on")
    turn_on()
    state("1")  # while it's off, only the shared view hears it
    assert says(_2="on")[0], says(_2="on")
    turn_on(N)
    uv.on_command("marks")
    assert says(_1="on", _2="on")[0], says(_1="on", _2="on")
    print("UserVoiceShow marks ok")


def test_profile():
    """The section in a profile: from Phoenix's own answer, with no request."""
    uv = P["UserVoiceShow"]
    turn_on("UserVoiceShow")
    uv.sections.clear()

    def text():
        return uv.sections.path.read_text(encoding="utf-8")

    dispatch(
        "GUILD_CREATE",
        {
            "id": "8",
            "name": "Home",
            "channels": [{"id": "80", "name": "sofa", "type": 2}],
            "voice_states": [{"channel_id": "80", "user_id": "21", "session_id": "a"}],
        },
    )
    answer("/api/v9/users/21/profile", {"user": {"id": "21"}})
    assert text().startswith("21\t0\tr\t0\tIn Voice\tsofa\x1f") and "Home" in text(), text()
    # it follows the person while their profile may be open, and nobody else's is written
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "8", "channel_id": "80", "user_id": "22", "session_id": "b"})
    assert "22\t" not in text()
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "8", "channel_id": None, "user_id": "21", "session_id": "a"})
    assert text() == ""


if __name__ == "__main__":
    test_profile()
    test_parity_user_voice_show()
    test_marks_in_the_member_list()
