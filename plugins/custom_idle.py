import threading

from oncord_api import config, presence_of, resend_presence, save_config

NAME = "CustomIdle"
DESCRIPTION = "Never go idle on your own, or only later (`customidle 30`)"
ENABLED_BY_DEFAULT = False

_last_status = "online"   # your status before Phoenix made you idle
_timer = None
_allow_idle = False


def auto_idle(p):
    return p.get("status") == "idle" and (p.get("afk") is True or bool(p.get("since")))


def _let_idle():
    global _allow_idle
    _allow_idle = True
    resend_presence()


def on_send(op, d):
    global _last_status, _timer, _allow_idle
    p = presence_of(op, d)
    if not p:
        return False
    if not auto_idle(p):
        if p.get("status") in ("online", "dnd", "idle", "invisible"):
            _last_status = p["status"]
        if _timer:
            _timer.cancel()
            _timer = None
        _allow_idle = False
        return False
    if _allow_idle:
        return False
    minutes = config(NAME).get("minutes", 0)
    if minutes and _timer is None:
        _timer = threading.Timer(minutes * 60, _let_idle)
        _timer.daemon = True
        _timer.start()
    p["status"] = _last_status
    p["afk"] = False
    p["since"] = 0
    return True


def on_command(args):
    word = args.strip().lower()
    if word == "never":
        save_config(NAME, {"minutes": 0})
        return "You won't go idle on your own."
    if word.isdigit() and int(word) > 0:
        save_config(NAME, {"minutes": int(word)})
        return "You'll go idle {} minutes after Phoenix would.".format(word)
    return None
