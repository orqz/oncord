from oncord_api import DROP, define_settings

NAME = "NoBlockedMessages"
DESCRIPTION = "Hides all blocked/ignored messages from chat completely"
ENABLED_BY_DEFAULT = False
BLOCKED = 2

SETTINGS = define_settings(NAME, {
    "ignoreMessages": {"type": "bool", "label": "Ignore messages",
                       "description": "Completely ignores incoming messages from blocked and ignored (if enabled) users",
                       "default": False},
    "applyToIgnoredUsers": {"type": "bool", "label": "Apply to ignored users",
                            "description": "Additionally apply to 'ignored' users", "default": True},
})

blocked = set()
ignored = set()


def rel_user_id(r):
    return r.get("user_id") or r.get("id") or (r.get("user") or {}).get("id")


def author_id(m):
    return (m.get("author") or {}).get("id") if isinstance(m, dict) else None


def track(r):
    if not isinstance(r, dict):
        return
    uid = rel_user_id(r)
    if not uid:
        return
    if "type" in r:
        (blocked.add if r["type"] == BLOCKED else blocked.discard)(uid)
    if "user_ignored" in r:
        (ignored.add if r["user_ignored"] else ignored.discard)(uid)


def should_ignore_user(uid):
    if not uid:
        return False
    return uid in blocked or (bool(SETTINGS.store.applyToIgnoredUsers) and uid in ignored)


def on_dispatch(event, data):
    if not isinstance(data, dict):
        return False
    if event == "READY":
        blocked.clear()
        ignored.clear()
        for r in data.get("relationships") or []:
            track(r)
    elif event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        track(data)
    elif event == "RELATIONSHIP_REMOVE":
        uid = rel_user_id(data)
        blocked.discard(uid)
        ignored.discard(uid)
    elif event == "MESSAGE_CREATE" and should_ignore_user(author_id(data)):
        return DROP
    return False


def on_response(req, data):
    if req.oncord_path.endswith("/messages") and isinstance(data, list) and (blocked or ignored):
        kept = [m for m in data if not should_ignore_user(author_id(m))]
        if len(kept) != len(data):
            data[:] = kept
            return True
    return False
