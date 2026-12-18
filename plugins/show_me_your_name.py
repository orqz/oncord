from oncord_api import my_id, walk

NAME = "ShowMeYourName"
DESCRIPTION = "Show @username next to nicknames and display names"
ENABLED_BY_DEFAULT = False
MARK = " (@"


def tag(name, username):
    if not name or not username or MARK in name or name.lower() == username.lower():
        return None
    return f"{name}{MARK}{username})"


def fix(d):
    me = my_id()
    changed = False
    if "username" in d and "id" in d and d.get("id") != me and not d.get("bot"):
        new = tag(d.get("global_name"), d.get("username"))
        if new:
            d["global_name"] = new
            changed = True
    user = d.get("user")
    if isinstance(user, dict) and d.get("nick") and user.get("id") != me:
        new = tag(d["nick"], user.get("username"))
        if new:
            d["nick"] = new
            changed = True
    return changed


def on_dispatch(event, data):
    if event in ("READY", "READY_SUPPLEMENTAL"):
        mine = data.get("user") if isinstance(data, dict) else None
        if isinstance(data, dict):
            data["user"] = None
        try:
            return walk(data, fix)
        finally:
            if isinstance(data, dict):
                data["user"] = mine
    return walk(data, fix)


def on_response(req, data):
    if req.oncord_path.startswith("/users/@me") and not req.oncord_path.startswith("/users/@me/channels"):
        return False
    return walk(data, fix)
