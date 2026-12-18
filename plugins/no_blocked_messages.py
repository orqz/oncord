from oncord_api import DROP

NAME = "NoBlockedMessages"
DESCRIPTION = "Hide messages from blocked users entirely (no 'blocked message' bar)"
ENABLED_BY_DEFAULT = False
BLOCKED = 2
blocked = set()


def rel_user_id(r):
    return r.get("user_id") or r.get("id") or (r.get("user") or {}).get("id")


def author_id(m):
    return (m.get("author") or {}).get("id") if isinstance(m, dict) else None


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        blocked.clear()
        blocked.update(rel_user_id(r) for r in data.get("relationships") or [] if r.get("type") == BLOCKED)
    elif event == "RELATIONSHIP_ADD" and data.get("type") == BLOCKED:
        blocked.add(rel_user_id(data))
    elif event == "RELATIONSHIP_REMOVE":
        blocked.discard(rel_user_id(data))
    elif event == "MESSAGE_CREATE" and author_id(data) in blocked:
        return DROP
    return False


def on_response(req, data):
    if req.oncord_path.endswith("/messages") and isinstance(data, list) and blocked:
        kept = [m for m in data if author_id(m) not in blocked]
        if len(kept) != len(data):
            data[:] = kept
            return True
    return False
