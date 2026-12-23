# SPDX-License-Identifier: GPL-3.0-or-later
"""Reads the reviews at reviewdb.mantikafasi.dev about a person or a server.
A click on a menu entry or on the profile's button asks for them, with the id of whoever they're about.
Writing, reporting and deleting need a login at ReviewDB, so that is left to its website."""

import json
import re
import threading
import time
import unicodedata
import urllib.error
from datetime import datetime

import dialogs
import oncord_guilds
import profile_lines
from oncord_api import (
    Recent,
    default_avatar,
    define_settings,
    download,
    known_user,
    notify,
    open_link,
    server_menu,
    user_menu,
    who,
)

NAME = "ReviewDB"
DESCRIPTION = "Shows reviews from ReviewDB, which gets the ID of whoever you look up"
CATEGORY = "Profiles"
HOW = "Click See Reviews in someone's profile"
NATIVE = True
PARTLY_NATIVE = True
RESTART_NEEDED = False

API = "https://manti.vendicated.dev/api/reviewdb/users"
SITE = "https://reviewdb.mantikafasi.dev/users"
PER_PAGE = 25  # at most dialogs.MAX_ROWS
SHORT = 200  # characters of a review before "Read More"
MAX_BYTES = 2_000_000
FRESH = 300  # seconds an answer is used again
NO_WARNING = 2  # the API's flag for leaving out its warning
SYSTEM = 3  # the type of a review that ReviewDB itself wrote
BLOCKED = 2  # relationship type
FACE = re.compile(r"https://cdn\.discordapp\.com/(?:avatars/\d+/\w+|embed/avatars/\d)\.(?:png|webp|jpe?g|gif)(?:\?|$)")
EMOJI = re.compile(r"<a?(:\w+:)\d+>")
TURNS_TEXT = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")  # these would reorder what stands beside it

lock = threading.RLock()
answers = Recent(60)  # (id, page, flags) -> (time, answer)
blocked = set()
sections = profile_lines.Sections("reviews")


def _forget(_value=None):
    with lock:
        answers.clear()


def _count_changed(on):
    if not on:
        for uid, _gid in sections.people():
            button(uid)


SETTINGS = define_settings(
    NAME,
    {
        "showWarning": {
            "type": "bool",
            "label": "Show the warning",
            "description": "Shows ReviewDB's own note about abusive reviews above the others",
            "default": True,
            "on_change": _forget,
        },
        "hideTimestamps": {
            "type": "bool",
            "label": "Hide dates",
            "description": "Leaves out when a review was written",
            "default": False,
        },
        "hideBlockedUsers": {
            "type": "bool",
            "label": "Hide blocked people",
            "description": "Leaves out reviews by people you blocked on Discord",
            "default": True,
        },
        "countInProfiles": {
            "type": "bool",
            "label": "Count in profiles",
            "description": "Sends ReviewDB the ID of everyone whose profile or menu you open, to show the count",
            "default": False,
            "on_change": _count_changed,
        },
    },
)


# reading


def fetch(about, page):
    """(answer, None) or (None, what went wrong)."""
    flags = 0 if SETTINGS.store.showWarning else NO_WARNING
    key = (str(about), page, flags)
    with lock:
        at, answer = answers.get(key, (0, None))
    if answer and time.monotonic() - at < FRESH:
        return answer, None
    url = f"{API}/{int(about)}/reviews?limit={PER_PAGE}&offset={page * PER_PAGE}&flags={flags}"
    try:
        answer = json.loads(download(url, limit=MAX_BYTES))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return None, "ReviewDB wants a break. Try again in a minute."
        return None, f"ReviewDB didn't answer ({e.code})."
    except (OSError, ValueError):
        return None, "Couldn't reach ReviewDB."
    if not isinstance(answer, dict) or not answer.get("success"):
        return None, "ReviewDB couldn't answer that."
    with lock:
        answers[key] = (time.monotonic(), answer)
    return answer, None


def total(answer):
    n = answer.get("reviewCount")
    return n if isinstance(n, int) and n >= 0 else len(written(answer))


def written(answer):
    """The reviews in the answer, without the warning (id 0)."""
    reviews = answer.get("reviews")
    return [r for r in (reviews if isinstance(reviews, list) else []) if isinstance(r, dict) and r.get("id")]


def plain(text, limit):
    """What a stranger wrote, as one line that stays in its place."""
    out, marks = [], 0
    for c in TURNS_TEXT.sub("", EMOJI.sub(r"\1", str(text or ""))):
        marks = marks + 1 if unicodedata.category(c) in ("Mn", "Me") else 0
        if marks < 3:  # no towers of accents over the other lines
            out.append(c)
    text = " ".join("".join(out).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# showing


def counted(n):
    return "1 review" if n == 1 else f"{n:,} reviews"


def button(uid, answer=None):
    """The button in the small profile."""
    if answer and answer.get("hasOptedOut"):
        items = [profile_lines.item("Opted out")]
    else:
        label = "See Reviews" if answer is None else counted(total(answer)).capitalize()
        items = [profile_lines.item(label, command=f"open {uid} user")]
    sections.set(uid, None, profile_lines.BUTTONS, "User Reviews", items)


def row(review, command):
    sender = review.get("sender") if isinstance(review.get("sender"), dict) else {}
    face, uid = str(sender.get("profilePhoto") or ""), str(sender.get("discordID") or "")
    if not FACE.match(face):  # nothing is loaded from anywhere but Discord
        face = default_avatar(uid if uid.isdigit() else "0")
    about = []
    if review.get("type") == SYSTEM:
        about.append("System")
    if review.get("timestamp") and not SETTINGS.store.hideTimestamps:
        try:
            when = datetime.fromtimestamp(review["timestamp"])
            about.append(f"{when.day} {when:%b %Y}")
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    if isinstance(review.get("score"), int) and review["score"]:
        about.append(f"{review['score']:+,}")
    whole = plain(review.get("comment"), dialogs.ROW_CHARS)
    name = plain(sender.get("username"), 40) or "Someone"
    short = plain(whole, SHORT) if command else whole
    more = [command, "Read More"] if short != whole else []
    return [face, name, " · ".join(about), short, *more]


def name_of(about, kind):
    if kind == "server":
        return (oncord_guilds.guild(about) or {}).get("name") or "This server"
    person = known_user(about)
    return who(person) if person else "This person"


def show(about, kind, page=0, whole=()):
    """Open the window, or return a text for a notice. whole: ids of the reviews to show at full length."""
    answer, wrong = fetch(about, page)
    if wrong:
        return wrong
    name = plain(name_of(about, kind), 40)
    if kind == "user" and (str(about), "0") in sections.people():
        button(about, answer)
    if answer.get("hasOptedOut"):
        return f"{name} opted out of ReviewDB."
    count, real = total(answer), written(answer)
    hidden = [r for r in real if SETTINGS.store.hideBlockedUsers and author(r) in blocked]
    rows = []
    if count:
        for r in answer.get("reviews") or []:
            if not isinstance(r, dict) or r in hidden:
                continue
            rid = str(r.get("id"))
            command = "" if not r.get("id") or rid in whole else " ".join(["open", about, kind, str(page), *whole, rid])
            rows.append(row(r, command))
    text = counted(count) if count else "Nobody has written one so far"
    pages = max(1, -(-count // PER_PAGE))
    if pages > 1:
        text += f" · page {page + 1:,} of {pages:,}"
    if hidden:
        text += f" · {len(hidden)} by people you blocked"
    buttons = [("Write a Review", f"write {about}")]
    if page:
        buttons.append(("Previous", f"open {about} {kind} {page - 1}"))
    if page + 1 < pages and real:
        buttons.append(("Next", f"open {about} {kind} {page + 1}"))
    if dialogs.show(NAME, f"Reviews of {name}", text, rows=rows, place=f"{about} {page}", buttons=buttons):
        return None
    if not real:
        return f"{name}: nobody has written a review so far."
    first = next((r for r in real if r not in hidden), None)
    said = f" The newest: {plain(first.get('comment'), 120)}" if first else ""
    return f"{name}: {counted(count)}.{said}"


def author(review):
    sender = review.get("sender")
    return str(sender.get("discordID")) if isinstance(sender, dict) else ""


def on_command(args):
    """A click on the profile's button or one of the window's."""
    what, *rest = args.split() or [""]
    if what == "write" and len(rest) == 1 and rest[0].isdigit():
        if not open_link(f"{SITE}/{rest[0]}"):
            notify("Couldn't open your browser.")
    elif what == "open" and len(rest) >= 2 and rest[0].isdigit() and all(x.isdigit() for x in rest[2:]):
        said = show(rest[0], "server" if rest[1] == "server" else "user", int(rest[2]) if rest[2:] else 0, rest[3:])
        if said:
            notify(said)


# what Discord sends


def on_dispatch(event, data):
    if event == "READY" and isinstance(data, dict):
        blocked.clear()
        for r in data.get("relationships") or []:
            relation(r)
    elif event in ("RELATIONSHIP_ADD", "RELATIONSHIP_UPDATE"):
        relation(data)
    elif event == "RELATIONSHIP_REMOVE" and isinstance(data, dict):
        blocked.discard(str(data.get("id")))
    return False


def relation(r):
    if isinstance(r, dict) and r.get("id") and "type" in r:
        (blocked.add if r["type"] == BLOCKED else blocked.discard)(str(r["id"]))


def on_response(req, data):
    opened = profile_lines.opened(req, data)
    if opened:
        uid = opened[0]
        with lock:
            seen = [a for (about, _page, _flags), (_at, a) in answers.items() if about == uid]
        button(uid, seen[-1] if seen else None)
        if not seen and SETTINGS.store.countInProfiles:
            threading.Thread(target=count_later, args=(uid,), daemon=True, name="oncord-reviews").start()
    return False


def count_later(uid):
    answer, _wrong = fetch(uid, 0)
    if answer:
        button(uid, answer)


user_menu(NAME, "reviews", "View Reviews", lambda uid, _gid: show(uid, "user"), top=True)
server_menu(NAME, "reviews", "View Reviews", lambda gid: show(gid, "server"), top=True)
