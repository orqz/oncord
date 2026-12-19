"""RevealSpoilers parity with Vencord's revealAllSpoilers."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
import oncord_api

MSG = "/api/v9/channels/9/messages"
turn_on("RevealSpoilers")
assert P["RevealSpoilers"].DESCRIPTION.startswith("Reveal all spoilers in a message by Ctrl-clicking")
u = P["RevealSpoilers"].unspoil
assert u("it was ||the butler|| and ||him||") == "it was the butler and him"
assert u("||a\nb||") == "a\nb"
assert u("code `||x||` stays") == "code `||x||` stays"
assert u("```\n||fenced||\n``` but ||this|| goes") == "```\n||fenced||\n``` but this goes"
assert u("||spoiled `code` here||") == "spoiled `code` here"
assert u("``a||b`` ||c||") == "``a||b`` c"
assert u("empty |||| bars") == "empty |||| bars"
assert u("one || bar") == "one || bar"

msgs = answer(MSG, [{"id": "1", "channel_id": "9", "content": "||x|| `||y||`", "author": {"id": "7"},
                     "attachments": [{"filename": "SPOILER_a.png", "flags": 8 | 2}]}])
assert msgs[0]["content"] == "x `||y||`", msgs[0]
assert msgs[0]["attachments"][0] == {"filename": "a.png", "flags": 2}
ev = {"id": "2", "channel_id": "9", "content": "||new||", "author": {"id": "7"}, "attachments": []}
assert dispatch("MESSAGE_CREATE", ev)["content"] == "new"
ev = {"id": "2", "channel_id": "9", "content": "||edit||", "author": {"id": "7"}}
assert dispatch("MESSAGE_UPDATE", ev)["content"] == "edit"
print("RevealSpoilers parity ok")
