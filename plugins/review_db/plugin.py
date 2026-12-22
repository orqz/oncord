# SPDX-License-Identifier: GPL-3.0-or-later

import json
import re
import urllib.error
import urllib.request

NAME = "ReviewDB"
DESCRIPTION = "Shows what people wrote about someone on ReviewDB"
LABEL = "ReviewDB"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False
WAITING = True
RESTART_NEEDED = False

API_URL = "https://manti.vendicated.dev/api/reviewdb"
SHOW = 10
SYSTEM = 3
USER_ID = re.compile(r"^(?:<@!?(\d+)>|(\d{15,21}))$")
LIMIT = 300


def fetch(uid):
    req = urllib.request.Request(
        f"{API_URL}/users/{uid}/reviews", headers={"accept": "application/json", "user-agent": "oncord"}
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            return res.status, json.loads(res.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except Exception:
            return e.code, None
    except Exception:
        return 0, None


def line(r):
    sender = r.get("sender") or {}
    who = sender.get("username") or "someone"
    if sender.get("discordID"):
        who = "**{}** (<@{}>)".format(who, sender["discordID"])
    else:
        who = f"**{who}**"
    star = r.get("star") or 0
    stars = " " + "★" * int(star) if isinstance(star, (int, float)) and 0 < star <= 5 else ""
    text = str(r.get("comment") or "").replace("\n", " ").strip()
    if len(text) > LIMIT:
        text = text[:LIMIT] + "…"
    when = " · <t:{}:R>".format(int(r["timestamp"])) if r.get("timestamp") else ""
    return "{}{}{}\n> {}".format(who, stars, when, text or "(empty)")


def on_command(args):
    a = args.strip()
    if not a:
        return None
    m = USER_ID.match(a)
    if not m:
        return "Use: reviewdb <user id or mention>"
    uid = m.group(1) or m.group(2)
    status, data = fetch(uid)
    if status == 429:
        return "ReviewDB says slow down: try again in a moment."
    if status != 200 or not isinstance(data, dict):
        msg = data.get("message") if isinstance(data, dict) else None
        return msg or "Couldn't reach ReviewDB ({}).".format(status or "no answer")
    if data.get("hasOptedOut"):
        return f"<@{uid}> has opted out of ReviewDB."
    reviews = [r for r in data.get("reviews") or [] if isinstance(r, dict) and r.get("type") != SYSTEM]
    if not reviews:
        return f"<@{uid}> has no reviews."
    reviews.sort(key=lambda r: r.get("timestamp") or 0, reverse=True)
    total = data.get("reviewCount") or len(reviews)
    head = "**Reviews for <@{}>** ({}{})".format(uid, total, f", newest {SHOW}" if total > SHOW else "")
    return "\n".join([head] + [line(r) for r in reviews[:SHOW]])
