import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch
from datetime import datetime, timedelta

st = P["SendTimestamps"]
MSG = "/api/v9/channels/9/messages"
turn_on("SendTimestamps")
assert st.SETTINGS.store.replaceMessageContents is True and st.SETTINGS.store.oncordShortTimestamps is False
assert st.SETTINGS.defs["replaceMessageContents"]["description"] == "Replace timestamps in message contents"


def at(now, h, m, days=0):
    d = now.date() + timedelta(days=days)
    return "<t:{}:t>".format(int(datetime(d.year, d.month, d.day, h, m).astimezone().timestamp()))


now = datetime.now().astimezone().replace(hour=12, minute=30, second=0, microsecond=0)
c = lambda s: st.convert(s, now)
assert c("`18:00`") == at(now, 18, 0)
assert c("`3:51`") == at(now, 3, 51, 1), "already passed today: tomorrow"
assert c("`12:30`") == at(now, 12, 30), "now itself is not in the past"
assert c("`24:00`") == at(now, 0, 0, 1)
assert c("`12:00 AM`") == at(now, 0, 0, 1)
assert c("`0:13PM`") == at(now, 12, 13, 1)
assert c("`12:45 pm`") == at(now, 12, 45)
assert c("`11:00 PM`") == at(now, 23, 0)
for bad in ("`25:00`", "`24:01`", "`13:00 PM`", "`9:75`", "`123:00`", "18:00", "<t:18:00>"):
    assert c(bad) == bad, bad
assert c("meet `18:00` or `19:00`") == f"meet {at(now, 18, 0)} or {at(now, 19, 0)}"

# through the proxy: sends only
_, b = send("POST", MSG, {"content": "at `23:59`"})
assert b["content"].startswith("at <t:") and b["content"].endswith(":t>"), b
_, b = send("PATCH", MSG + "/5", {"content": "at `23:59`"})
assert b["content"] == "at `23:59`", "edits are left alone, like Vencord"
_, b = send("POST", MSG, {"content": "at <t:18:30>"})
assert b["content"] == "at <t:18:30>", "the oncord shortcut is off by default"
set_setting("SendTimestamps", "replaceMessageContents", False)
_, b = send("POST", MSG, {"content": "at `23:59`"})
assert b["content"] == "at `23:59`"

set_setting("SendTimestamps", "oncordShortTimestamps", True)
_, b = send("POST", MSG, {"content": "meet <t:18:30> or <t:9:05:R>"})
want = int(datetime.now().astimezone().replace(hour=18, minute=30, second=0, microsecond=0).timestamp())
assert f"<t:{want}:t>" in b["content"] and ":R>" in b["content"] and "<t:9:05" not in b["content"], b
_, b = send("PATCH", MSG + "/5", {"content": "<t:18:30>"})
assert b["content"] == f"<t:{want}:t>"
print("SendTimestamps parity ok")
