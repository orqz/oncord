import shutil
import subprocess

from oncord_api import my_id, notify, users_in, walk

NAME = "VcNarrator"
DESCRIPTION = "Say aloud who joins or leaves your voice channel"
ENABLED_BY_DEFAULT = False
SPEAKERS = (["spd-say", "--"], ["espeak-ng"], ["espeak"])

where = {}
names = {}
_warned = False


def remember(user, member=None):
    if isinstance(member, dict) and member.get("nick"):
        names[user["id"]] = member["nick"]
    elif isinstance(user, dict) and user.get("id"):
        names[user["id"]] = user.get("global_name") or user.get("username") or names.get(user["id"], "someone")


def say(text):
    global _warned
    for cmd in SPEAKERS:
        if shutil.which(cmd[0]):
            subprocess.Popen(cmd + [text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return True
    if not _warned:
        _warned = True
        notify("VcNarrator needs a speech program: install `espeak-ng` (or speech-dispatcher).")
    return False


def on_dispatch(event, data):
    if event in ("READY", "READY_SUPPLEMENTAL", "GUILD_CREATE"):
        for u in users_in(data):
            remember(u)

        def state(d):
            if "session_id" in d and d.get("user_id") and "channel_id" in d:
                where[d["user_id"]] = d["channel_id"]
        walk(data, state)
        return False
    if event != "VOICE_STATE_UPDATE" or not isinstance(data, dict):
        return False
    uid, new = data.get("user_id"), data.get("channel_id")
    member = data.get("member")
    if isinstance(member, dict) and isinstance(member.get("user"), dict):
        remember(member["user"], member)
    old = where.get(uid)
    where[uid] = new
    mine = where.get(my_id())
    if uid == my_id() or not mine or old == new:
        return False
    if new == mine:
        say("{} joined".format(names.get(uid, "someone")))
    elif old == mine:
        say("{} left".format(names.get(uid, "someone")))
    return False
