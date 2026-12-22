# SPDX-License-Identifier: GPL-3.0-or-later
"""UserVoiceShow: who is in which voice channel, from gateway voice states. No network."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, dispatch, menu, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_guilds
from plugin_commands import plugin_command  # noqa: E402


def test_parity_user_voice_show():
    N = "UserVoiceShow"
    uv = P[N]
    assert uv.DESCRIPTION
    assert uv.ENABLED_BY_DEFAULT is False

    def cmd(a):
        return oncord.plugin_command(N, a)

    turn_on()
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": "50", "user_id": "1", "session_id": "x"})
    assert oncord_guilds.voice_of("1") == ("5", "50")  # off: the shared view still tracks it
    assert cmd("1").startswith("**<@1>** is in <#50> on **5**."), cmd("1")  # switched on later: it knows

    turn_on(N)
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
    out = cmd("juice")
    assert out.startswith("**Juice WRLD** is in **studio** on **No Matter What**.") and "channels/5/50" in out, out
    assert cmd("<@1>") == out and cmd("1") == out and cmd("JUICE WRLD") == out
    assert cmd("ski").startswith("**ski** isn't in any voice channel oncord has seen")
    assert cmd("sk").startswith("Which one?")
    assert cmd("nobody") == "I haven't seen anyone called that."

    dispatch(
        "READY_SUPPLEMENTAL",
        {"guilds": [{"id": "6", "voice_states": [{"channel_id": "60", "user_id": "2", "session_id": "b"}]}]},
    )
    out = cmd("ski")
    assert out.startswith("**ski** is in <#60> on **Other**."), out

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
    assert "<#51>" in cmd("juice")
    dispatch("CHANNEL_UPDATE", {"id": "51", "name": "booth", "guild_id": "5"})
    assert "**booth**" in cmd("juice")
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": None, "user_id": "1", "session_id": "a"})
    assert "isn't in any voice channel" in cmd("juice")

    # a full GUILD_CREATE replaces that server's list
    dispatch(
        "GUILD_CREATE", {"id": "6", "name": "Other", "channels": [{"id": "60", "name": "lounge"}], "voice_states": []}
    )
    assert "isn't in any" in cmd("ski")

    # DM calls
    dispatch(
        "CALL_CREATE", {"channel_id": "900", "voice_states": [{"user_id": "3", "channel_id": "900", "session_id": "c"}]}
    )
    out = cmd("skimask")
    assert out.startswith("**skimask** is in a call in <#900>.") and "channels/@me/900" in out, out
    dispatch("CALL_DELETE", {"channel_id": "900"})
    assert "isn't in any" in cmd("skimask")

    # server gone
    dispatch("VOICE_STATE_UPDATE", {"guild_id": "5", "channel_id": "50", "user_id": "1", "session_id": "a"})
    dispatch("GUILD_DELETE", {"id": "5"})
    assert "isn't in any" in cmd("juice")
    assert cmd("").startswith("Use:")
    assert plugin_command("UserVoiceShow", "juice").startswith("**Juice WRLD**")

    dispatch(
        "GUILD_CREATE",
        {
            "id": "6",
            "name": "Other",
            "channels": [{"id": "60", "name": "lounge", "type": 2}],
            "voice_states": [{"channel_id": "60", "user_id": "2", "session_id": "z"}],
        },
    )
    assert menu("user", N, "find", "2", "6") == "ski is in lounge on Other."
    assert menu("user", N, "find", "1") == "Juice WRLD isn't in a voice channel that oncord has seen."
    print("UserVoiceShow ok")


if __name__ == "__main__":
    test_parity_user_voice_show()
