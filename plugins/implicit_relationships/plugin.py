# SPDX-License-Identifier: GPL-3.0-or-later

from oncord_api import api, define_settings, users_in, who

NAME = "ImplicitRelationships"
DESCRIPTION = "Lists people you may know who aren't your friends"
CATEGORY = "Servers & Members"
ENABLED_BY_DEFAULT = False
WAITING = True
RESTART_NEEDED = False

SETTINGS = define_settings(
    NAME,
    {
        "sortByAffinity": {
            "type": "bool",
            "label": "Closest first",
            "description": "Puts the people you talk to most at the top",
            "default": True,
        },
    },
)

relations = {"seen": False, "ids": set()}
names = {}
KEEP = 20000
SHOW = 50


def remember(node):
    if len(names) < KEEP and isinstance(node, (dict, list)):
        for u in users_in(node):
            names[str(u["id"])] = who(u)


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        relations["ids"] = {
            str(r.get("id") or (r.get("user") or {}).get("id"))
            for r in data.get("relationships") or []
            if isinstance(r, dict)
        }
        relations["seen"] = True
    elif event == "RELATIONSHIP_ADD" and isinstance(data, dict) and data.get("id"):
        relations["ids"].add(str(data["id"]))
    elif event == "RELATIONSHIP_REMOVE" and isinstance(data, dict) and data.get("id"):
        relations["ids"].discard(str(data["id"]))
    remember(data)
    return False


def on_response(req, data):
    remember(data)
    return False


def related():
    if relations["seen"]:
        return relations["ids"]
    status, data = api("GET", "/users/@me/relationships")
    if status != 200 or not isinstance(data, list):
        return None
    relations["ids"] = {str(r.get("id")) for r in data if isinstance(r, dict)}
    relations["seen"] = True
    remember(data)
    return relations["ids"]


def affinities(data):
    rows = data.get("user_affinities") if isinstance(data, dict) else data
    out = []
    for a in rows or []:
        if not isinstance(a, dict):
            continue
        uid = a.get("other_user_id") or a.get("user_id")
        score = a.get("communication_rank", a.get("user_affinity", a.get("affinity", 0))) or 0
        if uid:
            out.append((str(uid), float(score)))
    return out


def on_command(args):
    status, data = api("GET", "/users/@me/affinities/users")
    if status != 200:
        return f"Discord didn't give your affinities ({status or 'no answer'})."
    have = related()
    if have is None:
        return "Couldn't read your relationships."
    rows = [(u, s) for u, s in affinities(data) if u not in have]
    if SETTINGS.store.sortByAffinity:
        rows.sort(key=lambda r: -r[1])
    else:
        rows.sort(key=lambda r: (names.get(r[0]) or "~").lower())
    lines = [f"**Implicit — {len(rows)}**"]
    for uid, score in rows[:SHOW]:
        lines.append(f"{names.get(uid) or f'<@{uid}>'} ({uid}) · affinity {round(score, 2):g}")
    if len(rows) > SHOW:
        lines.append(f"… and {len(rows) - SHOW} more")
    return "\n".join(lines)
