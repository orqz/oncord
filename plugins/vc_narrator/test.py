# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import wait_for  # noqa: E402

from parity_common import ME, P, dispatch, notes, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402
import oncord_guilds


def test_parity_vc_narrator():
    N = "VcNarrator"
    vn = P[N]
    said, ran = [], []
    real_say = vn.say
    vn.subprocess.Popen = lambda argv, **kw: ran.append(argv)  # nothing is ever played
    vn.say = lambda text: (said.append(text), real_say(text))[1]

    def cmd(a):
        return oncord.plugin_command(N, a)

    turn_on(N)
    assert vn.DESCRIPTION
    want = {
        "voice": "",
        "volume": 1,
        "rate": 1,
        "sayOwnName": False,
        "latinOnly": False,
        "joinMessage": "{{USER}} came in",
        "leaveMessage": "{{USER}} dropped out",
        "moveMessage": "{{USER}} switched to {{CHANNEL}}",
        "muteMessage": "Microphone off",
        "unmuteMessage": "Microphone on",
        "deafenMessage": "Sound off",
        "undeafenMessage": "Sound on",
    }
    assert {k: v for k, _d, v in vn.SETTINGS.items()} == want
    assert (
        vn.SETTINGS.defs["volume"]["type"] == "number"
        and vn.SETTINGS.defs["volume"]["description"] == "How loud the voice is, from 0 to 1"
    )
    assert vn.SETTINGS.defs["rate"]["description"] == "How fast the voice speaks, where 1 is normal"
    assert vn.SETTINGS.defs["muteMessage"]["description"] == "What is said when you mute yourself"
    assert all(d.get("label") for _k, d, _v in vn.SETTINGS.items())
    assert (N, "sayOwnName") in [r[:2] for r in oncord.plugin_setting_rows()]

    # names: only what a voice can read, one space between words
    assert vn.speakable("  ｌｕｋｅ★__x___y 🎮 ") == "luke x y"
    assert vn.speakable("Νίκος_bob") == "Νίκος bob"
    assert vn.speakable("~Bob's [AFK]~") == "Bob's AFK"
    assert vn.speakable("हिन्दी") == "हिन्दी"  # vowel signs stay with their letters
    assert vn.speakable(None) == vn.speakable("🎮 __") == ""
    set_setting(N, "latinOnly", True)
    assert vn.speakable("Νίκος bob é") == "bob é"
    names = {"USER": ["Νίκος"], "DISPLAY_NAME": ["Νίκος", "nikos"], "NICKNAME": [None, "y"]}
    line = vn.fill("{{USER}}/{{DISPLAY_NAME}}/{{NICKNAME}} in {{CHANNEL}}", names, "Κανάλι")
    assert line == "somebody/nikos/y in another channel", line
    set_setting(N, "latinOnly", False)
    assert vn.fill("{{USER}} joined", {}, "c") == "joined"  # nobody named: no gap either
    assert vn.fill("{{OTHER}} {{USER}}", {"USER": ["{{CHANNEL}}"]}, "c") == "{{OTHER}} CHANNEL"

    # speech program arguments: voice / volume / rate
    assert vn.command("hi", "espeak-ng") == ["espeak-ng", "-s", "175", "-a", "100", "--", "hi"]
    assert vn.command("hi", "spd-say") == ["spd-say", "-r", "0", "-i", "100", "--", "hi"]
    set_setting(N, "rate", 10)
    set_setting(N, "volume", 0.5)
    set_setting(N, "voice", "en-gb")
    assert vn.command("hi", "espeak-ng") == ["espeak-ng", "-s", "450", "-a", "50", "-v", "en-gb", "--", "hi"]
    assert vn.command("hi", "spd-say") == ["spd-say", "-r", "100", "-i", "0", "-y", "en-gb", "--", "hi"]
    set_setting(N, "rate", 0.1)
    assert vn.command("hi", "spd-say")[2] == "-100" and vn.command("hi", "espeak")[2] == "80"
    for k in ("rate", "volume", "voice"):
        set_setting(N, k, want[k])
    vn.shutil.which = lambda p: None
    assert real_say("hi") is False and any("espeak-ng" in n for n in notes) and not ran
    vn.shutil.which = lambda p: "/usr/bin/" + p if p == "espeak-ng" else None
    assert real_say("") is False and not ran  # empty template: silent
    assert real_say("hello") is True and ran[-1][0] == "espeak-ng" and ran[-1][-1] == "hello"

    # gateway: READY gives names, nicknames, channels, voice states, our session
    dispatch(
        "READY",
        {
            "session_id": "S",
            "user": {"id": ME, "username": "orqz"},
            "guilds": [
                {
                    "id": "g",
                    "channels": [
                        {"id": "vc", "name": "General ⚡", "type": 2},
                        {"id": "vc2", "name": "Games", "type": 2},
                        {"id": "st", "name": "Stage", "type": 13},
                    ],
                    "members": [
                        {"user": {"id": "7", "username": "luke", "global_name": "Luke"}, "nick": "Lukey"},
                        {"user": {"id": ME, "username": "orqz", "global_name": "Orqz"}, "nick": None},
                    ],
                    "voice_states": [
                        {"user_id": ME, "channel_id": "vc", "session_id": "S"},
                        {"user_id": "9", "channel_id": "vc2", "session_id": "x"},
                    ],
                }
            ],
        },
    )

    def vs(uid, ch, sid="t", **kw):
        return dispatch(
            "VOICE_STATE_UPDATE", {"user_id": uid, "channel_id": ch, "session_id": sid, "guild_id": "g", **kw}
        )

    said.clear()
    vs("7", "vc")
    vs("7", "vc2")
    vs("7", "vc")
    vs("7", None)
    assert said == ["luke came in", "luke switched to Games", "luke switched to General", "luke dropped out"], said
    said.clear()
    vs("8", "vc2")
    vs("9", None)  # not our channel
    assert said == []
    set_setting(N, "joinMessage", "{{DISPLAY_NAME}} aka {{NICKNAME}} came to {{CHANNEL}}")
    set_setting(N, "leaveMessage", "")
    vs("7", "vc")
    vs("7", None)
    assert said == ["Luke aka Lukey came to General", ""], said
    set_setting(N, "joinMessage", want["joinMessage"])
    set_setting(N, "leaveMessage", want["leaveMessage"])

    # ourselves: own name only with sayOwnName; other sessions of ours ignored
    said.clear()
    vs(ME, "vc2", "S")
    vs(ME, "vc", "PHONE")
    set_setting(N, "sayOwnName", True)
    vs(ME, None, "S")
    vs(ME, "vc", "S")
    assert said == ["switched to Games", "orqz dropped out", "orqz came in"], said
    set_setting(N, "sayOwnName", False)

    # self mute / deafen: the voice state Phoenix sends (op 4)
    said.clear()

    def op4(mute, deaf, ch="vc"):
        return oncord.apply_send(4, {"guild_id": "g", "channel_id": ch, "self_mute": mute, "self_deaf": deaf})

    op4(True, False)
    op4(False, False)
    op4(True, True)
    op4(True, False)
    op4(True, False)
    assert said == ["Microphone off", "Microphone on", "Sound off", "Sound on"], said
    said.clear()
    op4(False, False, "vc2")  # joining another channel: not a toggle
    op4(False, False, None)
    assert said == [], said

    # stage channels: silent
    vs(ME, "st", "S")
    said.clear()
    vs("7", "st")
    vs("7", None)
    assert said == [], said
    vs(ME, None, "S")  # leaving it is said
    assert said == ["dropped out"], said

    print("VcNarrator parity ok")


def test_channels_ready_leaves_out():
    """READY is partial: a channel that didn't change has no name there."""
    N, said, asked = "VcNarrator", [], []
    vn = P[N]
    vn.say = said.append
    turn_on(N)
    set_setting(N, "moveMessage", "to {{CHANNEL}}")
    answers = {
        "/channels/911": {"id": "911", "type": 2, "name": "Lounge", "guild_id": "91"},
        "/channels/912": {"id": "912", "type": 13, "name": "Talk", "guild_id": "91"},
        "/channels/913": {"id": "913", "type": 2, "name": "Games", "guild_id": "91"},
    }
    kept = oncord_guilds.oncord_api.api
    oncord_guilds.oncord_api.api = lambda _method, path: (asked.append(path), (200, answers[path]))[1]
    try:
        dispatch(
            "READY",
            {
                "session_id": "S",
                "user": {"id": ME, "username": "orqz"},
                "guilds": [{"id": "91", "data_mode": "partial", "partial_updates": {}}],
            },
        )

        def vs(uid, ch):
            return dispatch(
                "VOICE_STATE_UPDATE", {"user_id": uid, "channel_id": ch, "session_id": "S", "guild_id": "91"}
            )

        vs(ME, "911")
        assert wait_for(lambda: (oncord_guilds.channel("911") or {}).get("name") == "Lounge")
        said.clear()
        vs("7", "911")
        vs("7", "913")
        assert wait_for(lambda: "to Games" in said), said
        vs(ME, "912")  # a stage: known once it was asked for, then silent
        assert wait_for(lambda: (oncord_guilds.channel("912") or {}).get("type") == 13)
        said.clear()
        vs("8", "912")
        assert said == [] and len(asked) == len(set(asked)) == 3, (said, asked)
    finally:
        oncord_guilds.oncord_api.api = kept


if __name__ == "__main__":
    test_parity_vc_narrator()
    test_channels_ready_leaves_out()
