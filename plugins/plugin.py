from datetime import datetime
import profile_lines
from oncord_api import this_account, someone_else, user_menu

NAME = "FriendsSince"
LABEL = "FriendsSince"
DESCRIPTION = "Shows how long you've been friends with someone for"
EVENTS = ("READY", "RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE", "RELATIONSHIP_REMOVE")
CATEGORY = "Profiles"
RESTART_NEEDED = True
_accounts = {}
_sections = profile_lines.Sections("friends-since")


def _update(rows, rel, remove=False):
    if not isinstance(rel, dict):
        return
    uid = str(rel.get("id") or (rel.get("user") or {}).get("id") or "")
    if not uid.isdecimal():
        return
    if remove or str(rel.get("type", 1 if uid in rows else 0)) != "1":
        rows.pop(uid, None)
        return
    if "since" not in rel and uid in rows:
        return
    try:
        stamp = datetime.fromisoformat(str(rel.get("since")).replace("Z", "+00:00"))
        rows[uid] = stamp.astimezone().strftime("%b %d, %Y").replace(" 0", " ")
    except (ValueError, OverflowError, OSError):
        rows[uid] = None


def _load(account, items):
    rows = {}
    for item in items:
        _update(rows, item)
    _accounts[str(account)] = rows


def on_dispatch(event, data):
    if event == "READY":
        account = (data.get("user") or {}).get("id") or this_account()
        if account:
            _load(account, data.get("relationships") or [])
    elif (account := this_account()):
        rows = _accounts.setdefault(str(account), {})
        _update(rows, data, event == "RELATIONSHIP_REMOVE")
        uid = str(data.get("id") or (data.get("user") or {}).get("id") or "")
        if uid.isdecimal() and someone_else(uid):
            _publish(uid, rows.get(uid))


def lookup(user_id, *_):
    rows = _accounts.get(str(this_account()))
    if rows is None:
        return "Restart Discord to load friends."
    date = rows.get(str(user_id))
    return "Friends Since " + date if date else "No friendship date available."


def _publish(uid, date):
    items = [profile_lines.item(date)] if date else []
    _sections.set(uid, None, profile_lines.LABELS, "Friends Since", items, first=1)


def on_response(req, data):
    account = this_account()
    if not account or req.method != "GET":
        return False
    if req.oncord_path.split("?")[0].rstrip("/") == "/users/@me/relationships":
        if isinstance(data, list):
            _load(account, data)
        return False
    opened = profile_lines.opened(req, data)
    if opened:
        uid = str(opened[0])
        if uid.isdecimal() and someone_else(uid):
            _publish(uid, _accounts.get(str(account), {}).get(uid))
    return False


user_menu(NAME, "since", "Friends Since", lookup)
