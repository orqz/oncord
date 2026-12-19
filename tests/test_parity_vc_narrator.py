import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, notes, turn_on, set_setting, dispatch  # noqa: E402
import oncord  # noqa: E402

N = "VcNarrator"
vn = P[N]
said, ran = [], []
real_say = vn.say
vn.subprocess.Popen = lambda argv, **kw: ran.append(argv)     # nothing is ever played
vn.say = lambda text: (said.append(text), real_say(text))[1]
cmd = lambda a: oncord.plugin_command(N, a)

turn_on(N)
assert vn.DESCRIPTION == "Announces when users join, leave, or move voice channels via narrator"
want = {"voice": "", "volume": 1, "rate": 1, "sayOwnName": False, "latinOnly": False,
        "joinMessage": "{{USER}} joined", "leaveMessage": "{{USER}} left",
        "moveMessage": "{{USER}} moved to {{CHANNEL}}", "muteMessage": "{{USER}} muted",
        "unmuteMessage": "{{USER}} unmuted", "deafenMessage": "{{USER}} deafened",
        "undeafenMessage": "{{USER}} undeafened"}
assert {k: v for k, _d, v in vn.SETTINGS.items()} == want
assert vn.SETTINGS.defs["volume"]["type"] == "number" and vn.SETTINGS.defs["volume"]["description"] == "Narrator Volume"
assert vn.SETTINGS.defs["rate"]["description"] == "Narrator Speed"
assert vn.SETTINGS.defs["muteMessage"]["description"] == "Mute Message (only self for now)"
assert all(d.get("label") for _k, d, _v in vn.SETTINGS.items())
assert "sayOwnName" in cmd("settings")

assert vn.clean("  ｌｕｋｅ★__x___y 🎮 ") == "luke_x_y", vn.clean("  ｌｕｋｅ★__x___y 🎮 ")
assert vn.clean("Νίκος_bob") == "Νίκος_bob"
set_setting(N, "latinOnly", True)
assert vn.clean("Νίκος bob é") == "bob é"
assert vn.format_text("{{USER}}/{{DISPLAY_NAME}}/{{NICKNAME}} in {{CHANNEL}}", "Νίκος", "", "x", "y") == \
    "Someone/x/y in channel"
set_setting(N, "latinOnly", False)
assert vn.format_text("{{USER}} joined", "", "c", "", "") == " joined"
assert vn.format_text("{{USER}} {{USER}}", "🎮", "", "", "") == "Someone Someone"

# speech program arguments: voice / volume / rate
assert vn.command("hi", "espeak-ng") == ["espeak-ng", "-s", "175", "-a", "100", "--", "hi"]
assert vn.command("hi", "spd-say") == ["spd-say", "-r", "0", "-i", "100", "--", "hi"]
set_setting(N, "rate", 10); set_setting(N, "volume", 0.5); set_setting(N, "voice", "en-gb")
assert vn.command("hi", "espeak-ng") == ["espeak-ng", "-s", "450", "-a", "50", "-v", "en-gb", "--", "hi"]
assert vn.command("hi", "spd-say") == ["spd-say", "-r", "100", "-i", "0", "-y", "en-gb", "--", "hi"]
set_setting(N, "rate", 0.1)
assert vn.command("hi", "spd-say")[2] == "-100" and vn.command("hi", "espeak")[2] == "80"
for k in ("rate", "volume", "voice"):
    set_setting(N, k, want[k])
vn.shutil.which = lambda p: None
assert real_say("hi") is False and any("espeak-ng" in n for n in notes) and not ran
vn.shutil.which = lambda p: "/usr/bin/" + p if p == "espeak-ng" else None
assert real_say("") is False and not ran                      # empty template: silent
assert real_say("hello") is True and ran[-1][0] == "espeak-ng" and ran[-1][-1] == "hello"

# gateway: READY gives names, nicknames, channels, voice states, our session
dispatch("READY", {"session_id": "S", "user": {"id": ME, "username": "orqz"}, "guilds": [{
    "id": "g", "channels": [{"id": "vc", "name": "General ⚡", "type": 2}, {"id": "vc2", "name": "Games", "type": 2},
                            {"id": "st", "name": "Stage", "type": 13}],
    "members": [{"user": {"id": "7", "username": "luke", "global_name": "Luke"}, "nick": "Lukey"},
                {"user": {"id": ME, "username": "orqz", "global_name": "Orqz"}, "nick": None}],
    "voice_states": [{"user_id": ME, "channel_id": "vc", "session_id": "S"},
                     {"user_id": "9", "channel_id": "vc2", "session_id": "x"}]}]})
vs = lambda uid, ch, sid="t", **kw: dispatch("VOICE_STATE_UPDATE", {"user_id": uid, "channel_id": ch,
                                                                    "session_id": sid, "guild_id": "g", **kw})
said.clear()
vs("7", "vc"); vs("7", "vc2"); vs("7", "vc"); vs("7", None)
assert said == ["luke joined", "luke moved to Games", "luke moved to General", "luke left"], said
said.clear()
vs("8", "vc2"); vs("9", None)                                  # not our channel
assert said == []
set_setting(N, "joinMessage", "{{DISPLAY_NAME}} aka {{NICKNAME}} came to {{CHANNEL}}")
set_setting(N, "leaveMessage", "")
vs("7", "vc"); vs("7", None)
assert said == ["Luke aka Lukey came to General", ""], said
set_setting(N, "joinMessage", want["joinMessage"]); set_setting(N, "leaveMessage", want["leaveMessage"])

# ourselves: own name only with sayOwnName; other sessions of ours ignored
said.clear()
vs(ME, "vc2", "S")
vs(ME, "vc", "PHONE")
set_setting(N, "sayOwnName", True)
vs(ME, None, "S")
vs(ME, "vc", "S")
assert said == [" moved to Games", "orqz left", "orqz joined"], said
set_setting(N, "sayOwnName", False)

# self mute / deafen: the voice state Phoenix sends (op 4)
said.clear()
op4 = lambda mute, deaf, ch="vc": oncord.apply_send(4, {"guild_id": "g", "channel_id": ch,
                                                        "self_mute": mute, "self_deaf": deaf})
op4(True, False); op4(False, False); op4(True, True); op4(True, False); op4(True, False)
assert said == [" muted", " unmuted", " deafened", " undeafened"], said
said.clear()
op4(False, False, "vc2")                                       # joining another channel: not a toggle
op4(False, False, None)
assert said == [], said

# stage channels: silent
vs(ME, "st", "S")
said.clear()
vs("7", "st"); vs("7", None)
assert said == [], said
vs(ME, None, "S")
assert said == [" left"], said

print("VcNarrator parity ok")
