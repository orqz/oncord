# SPDX-License-Identifier: GPL-3.0-or-later

import datetime
import re
import threading
import time
import urllib.parse
import uuid
from contextlib import contextmanager

import oncord_api
from oncord_api import (
    COMPETING,
    LISTENING,
    PLAYING,
    STREAMING,
    WATCHING,
    PluginSettings,
    config,
    presence_of,
    resend_presence,
    save_config,
)

NAME = "CustomRPC"
DESCRIPTION = "Shows an activity of your own making on your profile"
SETUP = "give the activity a name in its settings"
LABEL = "Custom Activity"
CATEGORY = "Profiles"
ENABLED_BY_DEFAULT = False

NONE, NOW, TIME, CUSTOM = 0, 1, 2, 3  # timestampMode, as saved in profiles
TYPE_OPTIONS = [
    (PLAYING, "Playing"),
    (STREAMING, "Streaming"),
    (LISTENING, "Listening"),
    (WATCHING, "Watching"),
    (COMPETING, "Competing"),
]
TIMESTAMP_OPTIONS = [
    (NONE, "None"),
    (NOW, "From when Discord started"),
    (TIME, "Your local clock time (keeps counting past a day)"),
    (CUSTOM, "Custom"),
]
TIMESTAMP_WORDS = {"none": NONE, "now": NOW, "time": TIME, "custom": CUSTOM}


def _max(n, required=False):
    def check(v):
        if required and not v:
            return "filled in (it is required)"
        if len(v) > n:
            return f"{n} characters at most"

    return check


def _app_id(v):
    if v and not (v.isascii() and v.isdigit() and 17 <= len(v) <= 20):
        return "an ID of 17 to 20 digits, copied from Discord's developer site"


def _url(v):
    if v and not _host(v):
        return "a link that starts with https:// or http://"


def _host(v):
    """The lower-case host of an http(s) link, or "" if v isn't one."""
    try:
        u = urllib.parse.urlsplit(v.strip())
    except ValueError:
        return ""
    return (u.hostname or "") if u.scheme in ("http", "https") else ""


def _stream(v):
    host = _host(v)
    path = urllib.parse.urlsplit(v.strip()).path.strip("/") if host else ""
    site = host[4:] if host.startswith("www.") else host
    if v and not (site in ("twitch.tv", "youtube.com") and path):
        return "a link to a channel or video on twitch.tv or youtube.com"
    if len(v) > 512:
        return "512 characters at most"


def _image(v):
    host = _host(v)
    if host.endswith(("discordapp.com", "discordapp.net")) and host.split(".")[0] in ("cdn", "media"):
        return "a link from Imgur: Discord's own media links stop working here"
    if host in ("imgur.com", "www.imgur.com"):
        return "the picture's own address on i.imgur.com (open the image and copy its address), not the Imgur page"
    if host in ("tenor.com", "www.tenor.com"):
        return "the GIF's own address on media.tenor.com (copy the image address), not the Tenor page"


def _positive(v):
    if v < 0:
        return "0 or more"


def _s(label, desc, check=None):
    return {"type": "string", "label": label, "description": desc, "default": "", "check": check}


def _n(label, desc):
    return {"type": "number", "label": label, "description": desc, "default": 0, "check": _positive}


PROFILE_DEFS = {
    "label": _s("Profile name", "What you call this activity in the list"),
    "type": {
        "type": "select",
        "label": "Activity type",
        "description": "The word in front of the name, such as Playing",
        "default": PLAYING,
        "options": TYPE_OPTIONS,
    },
    "appID": _s("Application ID", "The ID of a Discord application, for its name and art", _app_id),
    "appName": _s("Name", "What you're playing, watching or listening to", _max(128, True)),
    "details": _s("First line", "The line below the name", _max(128)),
    "detailsURL": _s("First line link", "Where a click on the first line leads", _url),
    "state": _s("Second line", "The line below the first", _max(128)),
    "stateURL": _s("Second line link", "Where a click on the second line leads", _url),
    "streamLink": _s("Stream link", "A Twitch or YouTube link, for the Streaming type", _stream),
    "partySize": _n("Party size", "How many people are in the party"),
    "partyMaxSize": _n("Party size limit", "How many people the party can have"),
    "imageBig": _s("Large picture", "A link to a picture, or the name of the application's art", _image),
    "imageBigTooltip": _s("Large picture text", "What it says when someone points at the large picture", _max(128)),
    "imageBigURL": _s("Large picture link", "Where a click on the large picture leads", _url),
    "imageSmall": _s(
        "Small picture", "A link to the picture in the corner, or the name of the application's art", _image
    ),
    "imageSmallTooltip": _s("Small picture text", "What it says when someone points at the small picture", _max(128)),
    "imageSmallURL": _s("Small picture link", "Where a click on the small picture leads", _url),
    "buttonOneText": _s("Button 1 text", "What the first button says", _max(31)),
    "buttonOneURL": _s("Button 1 link", "Where the first button leads", _url),
    "buttonTwoText": _s("Button 2 text", "What the second button says", _max(31)),
    "buttonTwoURL": _s("Button 2 link", "Where the second button leads", _url),
    "timestampMode": {
        "type": "select",
        "label": "Timer",
        "description": "Where the timer counts from",
        "default": NONE,
        "options": TIMESTAMP_OPTIONS,
    },
    "startTime": _n("Timer start", "The start of a custom timer, as a Unix time in milliseconds"),
    "endTime": _n("Timer end", "The end of a custom timer, as a Unix time in milliseconds"),
}
ACTIVITY_KEYS = [k for k in PROFILE_DEFS if k != "label"]
ALIASES = {"name": "appName", "url": "streamLink"}


_LEGACY = ("name", "type", "details", "state", "url", "timer", "since")


def _cfg():
    """config(NAME), with the old one-activity config moved into a profile."""
    cfg = config(NAME)
    if "profiles" not in cfg and any(k in cfg for k in _LEGACY):
        old = {k: cfg.pop(k) for k in _LEGACY if k in cfg}
        p = {"id": "default"}
        if old.get("name"):
            p["appName"] = old["name"]
        t = str(old.get("type", "playing")).lower()
        p["type"] = next((v for v, line in TYPE_OPTIONS if line.lower() == t), PLAYING)
        for a, b in (("details", "details"), ("state", "state"), ("url", "streamLink")):
            if old.get(a):
                p[b] = old[a]
        if old.get("timer") and old.get("since"):
            p["timestampMode"], p["startTime"] = CUSTOM, int(old["since"])
        p["label"] = p.get("appName") or "Default"
        cfg["profiles"] = [p] if p.get("appName") else []
        _save(cfg)
    return cfg


def _save(cfg):
    sel = selected_profile(cfg)
    cfg["appID"] = (sel or {}).get("appID", "")
    save_config(NAME, cfg)


def selected_profile(cfg=None):
    if cfg is None:
        cfg = _cfg()
    profiles = cfg.get("profiles") or []
    by_id = {p.get("id"): p for p in reversed(profiles)}
    return by_id.get(cfg.get("selectedProfileId")) or next(iter(profiles), None)


def changed():
    """After an edit: the timer's "now" starts again."""
    _restart_timer()
    resend_presence()


@contextmanager
def _editing():
    """The config to change; afterwards it's saved and the new activity is sent."""
    cfg = _cfg()
    if not cfg.get("profiles"):
        cfg["profiles"] = []
    yield cfg
    _save(cfg)
    changed()


def _add(cfg, pid, label):
    profile = {"id": pid, "label": label}
    cfg["profiles"].append(profile)
    cfg["selectedProfileId"] = pid
    return profile


def select_profile(pid):
    with _editing() as cfg:
        cfg["selectedProfileId"] = pid


def add_profile(label="New profile"):
    pid = str(uuid.uuid4())
    with _editing() as cfg:
        _add(cfg, pid, label)
    return pid


def edit_profile(changes):
    with _editing() as cfg:
        profile = selected_profile(cfg) or _add(cfg, "default", changes.get("appName") or "Default")
        profile.update(changes)
        for key in [k for k, v in changes.items() if v is None]:
            del profile[key]


def delete_profile(pid):
    with _editing() as cfg:
        cfg["profiles"] = [p for p in cfg["profiles"] if p.get("id") != pid]
        left = selected_profile(cfg)
        cfg["selectedProfileId"] = left["id"] if left else None


class RpcSettings(PluginSettings):

    def _refresh(self):
        cfg = _cfg()
        opts = [(p["id"], p.get("label") or "Unnamed profile") for p in cfg.get("profiles") or []]
        self.defs["selectedProfileId"]["options"] = opts + [("add", "Add profile")]

    def items(self):
        self._refresh()
        return super().items()

    def get(self, key):
        if key == "selectedProfileId":
            sel = selected_profile()
            return sel["id"] if sel else ""
        if key in PROFILE_DEFS:
            sel = selected_profile() or {}
            try:
                return self.parse(key, sel.get(key, self.defs[key]["default"]))
            except ValueError:
                return self.defs[key]["default"]
        return super().get(key)

    def parse(self, key, value):
        d = self.defs[key]
        if key == "selectedProfileId":
            self._refresh()
        if key == "timestampMode" and str(value).strip().lower() in TIMESTAMP_WORDS:
            return TIMESTAMP_WORDS[str(value).strip().lower()]
        if key == "type" and str(value).strip().lower() not in [str(v) for v, _l in TYPE_OPTIONS] + [
            line.lower() for _v, line in TYPE_OPTIONS
        ]:
            raise ValueError("one of: " + ", ".join(line.lower() for _v, line in TYPE_OPTIONS))
        if d["type"] == "number" and str(value).strip() == "":
            value = 0
        value = super().parse(key, value)
        if d["type"] == "string":
            value = value.strip()
        bad = d.get("check") and d["check"](value)
        if bad:
            raise ValueError(bad)
        return value

    def set(self, key, value):
        if key == "selectedProfileId":
            value = self.parse(key, value)
            if value == "add":
                return add_profile()
            select_profile(value)
            return value
        if key in PROFILE_DEFS:
            value = self.parse(key, value)
            edit_profile({key: value})
            return value
        return super().set(key, value)


SETTINGS = RpcSettings(
    NAME,
    dict(
        {
            "enablePresence": {
                "type": "bool",
                "label": "Show the activity",
                "description": "Shows this activity on your profile",
                "default": True,
                "on_change": lambda _v: changed(),
            },
            "selectedProfileId": {
                "type": "select",
                "label": "Profile",
                "description": "Which of your saved activities is shown",
                "default": "",
                "options": [("add", "Add profile")],
            },
        },
        **PROFILE_DEFS,
    ),
)


_assets = {}  # (app id, key) -> asset id ("mp:..." or a number)
_failed = {}  # the same -> when it may be looked up again
_pending = set()
RETRY = 300  # seconds


def _run(fn):  # tests swap this for a direct call
    threading.Thread(target=fn, daemon=True).start()


def _fetch_asset(app_id, key):
    """The asset id of one picture link or art name, or None."""
    if key.startswith("mp:"):
        return key
    if re.match(r"^https?://", key):
        status, data = oncord_api.api("POST", f"/applications/{app_id}/external-assets", {"urls": [key]})
        if status == 200 and isinstance(data, list) and data and data[0].get("external_asset_path"):
            return "mp:" + data[0]["external_asset_path"]
        return None
    status, data = oncord_api.api("GET", f"/oauth2/applications/{app_id}/assets")
    if status == 200 and isinstance(data, list):
        return next((str(a["id"]) for a in data if isinstance(a, dict) and a.get("name") == key), None)
    return None


def asset(app_id, key):
    """The asset id if it's known. Otherwise None, and it's looked up in the background."""
    k = (app_id, key)
    if k not in _assets and k not in _pending and _failed.get(k, 0) <= time.monotonic():
        _pending.add(k)

        def work():
            try:
                found = _fetch_asset(app_id, key)
            except Exception:
                found = None
            if found:
                _assets[k] = found
                _failed.pop(k, None)
            else:
                _failed[k] = time.monotonic() + RETRY
            _pending.discard(k)
            if found:
                resend_presence()

        _run(work)
    return _assets.get(k)


# ---------------------------------------------------------------- the activity

_since = None  # ms, when the session started or the activity was last edited: a timer from "now" counts from it


def _restart_timer():
    global _since
    _since = int(time.time() * 1000)


def _timer(p):
    """Discord counts up from "start", or down to "end"."""
    mode = p.get("timestampMode")
    if mode == CUSTOM:
        ends = {"start": p.get("startTime"), "end": p.get("endTime")}
        return {k: int(ms) for k, ms in ends.items() if ms}
    if mode not in (NOW, TIME):
        return None
    if _since is None:
        _restart_timer()
    if mode == NOW:
        return {"start": _since}
    clock = datetime.datetime.fromtimestamp(_since // 1000)
    today = clock.replace(hour=0, minute=0, second=0)
    return {"start": _since - int((clock - today).total_seconds()) * 1000}


PICTURES = (
    ("large", "imageBig", "imageBigTooltip", "imageBigURL"),
    ("small", "imageSmall", "imageSmallTooltip", "imageSmallURL"),
)
BUTTONS = (("buttonOneText", "buttonOneURL"), ("buttonTwoText", "buttonTwoURL"))


def _pictures(p, app_id):
    out = {}
    for size, picture, text, link in PICTURES:
        image = asset(app_id, p[picture]) if p.get(picture) else None
        if image:
            out |= {f"{size}_image": image, f"{size}_text": p.get(text), f"{size}_url": p.get(link)}
    return {k: v for k, v in out.items() if v}


def _buttons(p):
    return [(p[text], p[link]) for text, link in BUTTONS if p.get(text) and p.get(link)]


def activity(profile=None):
    """The activity Discord gets, or None if there is nothing to show."""
    p = selected_profile() if profile is None else profile
    if not p or not p.get("appName"):
        return None
    app_id = p.get("appID") or "0"
    kind = p.get("type") or PLAYING
    buttons = _buttons(p)
    party = [int(p.get(k) or 0) for k in ("partySize", "partyMaxSize")]
    optional = {
        "url": p.get("streamLink") if kind == STREAMING else None,
        "details": p.get("details"),
        "details_url": p.get("detailsURL"),
        "state": p.get("state"),
        "state_url": p.get("stateURL"),
        "timestamps": _timer(p),
        "assets": _pictures(p, app_id),
        "party": {"size": party} if all(party) else None,
        "buttons": [text for text, _link in buttons],
        "metadata": {"button_urls": [link for _text, link in buttons]} if buttons else None,
    }
    always = {"application_id": app_id, "name": p["appName"], "type": kind, "flags": 1}  # 1: an instance of a game
    return always | {k: v for k, v in optional.items() if v}


def on_send(op, d):
    p = presence_of(op, d)
    if p is None:
        return False
    if op == 2:  # a new session
        _restart_timer()
    if not SETTINGS.store.enablePresence:
        return False
    a = activity()
    if a is None:
        return False
    acts = p.get("activities")
    if not isinstance(acts, list):
        acts = p["activities"] = []
    acts[:] = [
        x for x in acts if not (isinstance(x, dict) and x.get("name") == a["name"] and x.get("type") == a["type"])
    ]
    acts.insert(0, a)
    return True


def describe(profile=None):
    p = profile if profile is not None else selected_profile()
    a = activity(p) if p else None
    if a is None:
        return "No custom activity yet. Start with `customrpc set appName <game>`."
    kind = dict(TYPE_OPTIONS).get(a["type"], "Playing")
    lines = ["Profile **{}**".format(p.get("label") or "Unnamed profile"), "{} **{}**".format(kind, a["name"])]
    lines += [a[k] for k in ("details", "state") if k in a]
    if "url" in a:
        lines.append(a["url"])
    if "party" in a:
        lines.append("party {} of {}".format(*a["party"]["size"]))
    if "assets" in a:
        lines.append("with images")
    if "buttons" in a:
        lines.append("buttons: " + ", ".join(a["buttons"]))
    if "timestamps" in a:
        lines.append("with a timer")
    if not SETTINGS.store.enablePresence:
        lines.append("(hidden: `customrpc set enablePresence on` to show it)")
    return "\n".join(lines)


def list_profiles():
    cfg = _cfg()
    profiles = cfg.get("profiles") or []
    if not profiles:
        return "No profiles yet. Start with `customrpc set appName <game>` or `customrpc profile add <name>`."
    sel = selected_profile(cfg)
    return (
        "\n".join(
            "{}{}. {}".format("> " if p is sel else "", i, p.get("label") or "Unnamed profile")
            for i, p in enumerate(profiles, 1)
        )
        + "\nSelect one with `customrpc profile <number>`."
    )


def find_profile(word):
    profiles = _cfg().get("profiles") or []
    if word.isdigit() and 1 <= int(word) <= len(profiles):
        return profiles[int(word) - 1]
    return next((p for p in profiles if (p.get("label") or "").lower() == word.lower()), None)


def profile_command(rest):
    words = rest.split(maxsplit=1)
    sub = words[0].lower() if words else ""
    arg = words[1].strip() if len(words) > 1 else ""
    if not sub:
        return list_profiles()
    if sub == "add":
        add_profile(arg or "New profile")
        return "Profile **{}** added and selected. Fill it in with `customrpc set appName <game>`.".format(
            arg or "New profile"
        )
    if sub == "rename" and arg and selected_profile():
        edit_profile({"label": arg})
        return f"Profile renamed to **{arg}**."
    if sub == "delete":
        p = find_profile(arg) if arg else selected_profile()
        if p is None:
            return "No such profile. " + list_profiles()
        delete_profile(p["id"])
        return "Profile **{}** deleted.".format(p.get("label") or "Unnamed profile")
    p = find_profile(rest.strip())
    if p is None:
        return "No such profile. " + list_profiles()
    select_profile(p["id"])
    return describe()


def on_command(args):
    words = args.split(maxsplit=1)
    cmd = words[0].lower() if words else ""
    rest = words[1].strip() if len(words) > 1 else ""
    if cmd == "show":
        return describe()
    if cmd == "profiles":
        return list_profiles()
    if cmd == "profile":
        return profile_command(rest)
    if cmd == "clear":
        if selected_profile():
            edit_profile(dict.fromkeys(ACTIVITY_KEYS))
        return "Custom activity removed."
    if cmd == "unset" and rest:
        word = ALIASES.get(rest.lower(), rest)
        key = next((k for k in ACTIVITY_KEYS if k.lower() == word.lower()), None)
        if key is None:
            return "No field `{}`. Fields: {}".format(rest, ", ".join(ACTIVITY_KEYS))
        if selected_profile():
            edit_profile({key: None})
        return describe()
    if cmd == "timer" and rest.lower() in ("on", "off"):
        if rest.lower() == "on":
            edit_profile({"timestampMode": CUSTOM, "startTime": int(time.time() * 1000), "endTime": None})
        else:
            edit_profile({"timestampMode": NONE})
        return describe()
    if cmd in ("unset", "timer"):
        return "Use `customrpc unset <field>`, `customrpc timer on|off`."
    return None
