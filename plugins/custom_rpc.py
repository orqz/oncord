import re
import threading
import time
import uuid

import oncord_api
from oncord_api import (COMPETING, LISTENING, PLAYING, STREAMING, WATCHING, PluginSettings,
                        config, presence_of, resend_presence, save_config)

NAME = "CustomRPC"
DESCRIPTION = "Add a fully customisable Rich Presence (Game status) to your Discord profile"
ENABLED_BY_DEFAULT = False

NONE, NOW, TIME, CUSTOM = 0, 1, 2, 3
TYPE_OPTIONS = [(PLAYING, "Playing"), (STREAMING, "Streaming"), (LISTENING, "Listening"),
                (WATCHING, "Watching"), (COMPETING, "Competing")]
TIMESTAMP_OPTIONS = [(NONE, "None"), (NOW, "Since discord open"),
                     (TIME, "Same as your current time (not reset after 24h)"), (CUSTOM, "Custom")]
TIMESTAMP_WORDS = {"none": NONE, "now": NOW, "time": TIME, "custom": CUSTOM}


def _max(n, required=False):
    def check(v):
        if required and not v:
            return "filled in (it is required)"
        if len(v) > n:
            return "not longer than {} characters".format(n)
    return check


def _app_id(v):
    if v and not re.match(r"^\d{16,21}$", v):
        return "a valid Discord ID"


def _url(v):
    if v and not re.match(r"^https?://.+", v):
        return "a valid URL"


def _stream(v):
    if v and not re.search(r"https?://(www\.)?(twitch\.tv|youtube\.com)/\w+", v):
        return "a valid Twitch or YouTube URL"
    if len(v) > 512:
        return "not longer than 512 characters"


def _image(v):
    if re.search(r"https?://(cdn|media)\.discordapp\.(com|net)/", v):
        return "an Imgur image link, not a Discord link"
    if re.search(r"https?://(?!i\.)?imgur\.com/", v):
        return "a direct Imgur link (https://i.imgur.com/...): right click the image, 'Copy image address'"
    if re.search(r"https?://(?!media\.)?tenor\.com/", v):
        return "a direct Tenor link (https://media.tenor.com/...): right click the GIF, 'Copy image address'"


def _positive(v):
    if v < 0:
        return "a positive number"


def _s(label, desc, check=None):
    return {"type": "string", "label": label, "description": desc, "default": "", "check": check}


def _n(label, desc):
    return {"type": "number", "label": label, "description": desc, "default": 0, "check": _positive}


PROFILE_DEFS = {
    "label": _s("Profile name", "Profile name"),
    "type": {"type": "select", "label": "Activity type", "description": "Activity Type",
             "default": PLAYING, "options": TYPE_OPTIONS},
    "appID": _s("Application ID", "Application ID (optional)", _app_id),
    "appName": _s("Application name", "Application Name", _max(128, True)),
    "details": _s("Detail", "Detail (line 1)", _max(128)),
    "detailsURL": _s("Detail URL", "Detail URL", _url),
    "state": _s("State", "State (line 2)", _max(128)),
    "stateURL": _s("State URL", "State URL", _url),
    "streamLink": _s("Stream link", "Stream Link (Twitch or YouTube, only if activity type is Streaming)",
                     _stream),
    "partySize": _n("Party size", "Party Size"),
    "partyMaxSize": _n("Maximum party size", "Maximum Party Size"),
    "imageBig": _s("Large image", "Large Image URL/Key", _image),
    "imageBigTooltip": _s("Large image text", "Large Image Text", _max(128)),
    "imageBigURL": _s("Large image URL", "Large Image clickable URL", _url),
    "imageSmall": _s("Small image", "Small Image URL/Key", _image),
    "imageSmallTooltip": _s("Small image text", "Small Image Text", _max(128)),
    "imageSmallURL": _s("Small image URL", "Small Image clickable URL", _url),
    "buttonOneText": _s("Button 1 text", "Button1 Text", _max(31)),
    "buttonOneURL": _s("Button 1 URL", "Button1 URL", _url),
    "buttonTwoText": _s("Button 2 text", "Button2 Text", _max(31)),
    "buttonTwoURL": _s("Button 2 URL", "Button2 URL", _url),
    "timestampMode": {"type": "select", "label": "Timestamp mode", "description": "Timestamp Mode",
                      "default": NONE, "options": TIMESTAMP_OPTIONS},
    "startTime": _n("Start timestamp", "Start Timestamp (in milliseconds)"),
    "endTime": _n("End timestamp", "End Timestamp (in milliseconds)"),
}
ACTIVITY_KEYS = [k for k in PROFILE_DEFS if k != "label"]
ALIASES = {"name": "appName", "url": "streamLink"}


_LEGACY = ("name", "type", "details", "state", "url", "timer", "since")


def _cfg():
    cfg = config(NAME)
    if "profiles" not in cfg and any(k in cfg for k in _LEGACY):
        old = {k: cfg.pop(k) for k in _LEGACY if k in cfg}
        p = {"id": "default"}
        if old.get("name"):
            p["appName"] = old["name"]
        t = str(old.get("type", "playing")).lower()
        p["type"] = next((v for v, l in TYPE_OPTIONS if l.lower() == t), PLAYING)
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
    cfg = cfg if cfg is not None else _cfg()
    profiles = cfg.get("profiles") or []
    return next((p for p in profiles if p.get("id") == cfg.get("selectedProfileId")),
                profiles[0] if profiles else None)


def changed():
    global _set_at
    _set_at = int(time.time() * 1000)
    resend_presence()


def select_profile(pid):
    cfg = _cfg()
    cfg["selectedProfileId"] = pid
    _save(cfg)
    changed()


def add_profile(label="New profile"):
    cfg = _cfg()
    pid = str(uuid.uuid4())
    cfg.setdefault("profiles", []).append({"id": pid, "label": label})
    cfg["selectedProfileId"] = pid
    _save(cfg)
    changed()
    return pid


def edit_profile(changes):
    cfg = _cfg()
    sel = selected_profile(cfg)
    if sel is None:
        sel = {"id": "default", "label": changes.get("appName") or "Default"}
        cfg.setdefault("profiles", []).append(sel)
        cfg["selectedProfileId"] = sel["id"]
    for k, v in changes.items():
        if v is None:
            sel.pop(k, None)
        else:
            sel[k] = v
    _save(cfg)
    changed()


def delete_profile(pid):
    cfg = _cfg()
    cfg["profiles"] = [p for p in cfg.get("profiles") or [] if p.get("id") != pid]
    sel = selected_profile(cfg)
    cfg["selectedProfileId"] = sel["id"] if sel else None
    _save(cfg)
    changed()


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
        if key == "type" and str(value).strip().lower() not in [str(v) for v, _l in TYPE_OPTIONS] + \
                [l.lower() for _v, l in TYPE_OPTIONS]:
            raise ValueError("one of: " + ", ".join(l.lower() for _v, l in TYPE_OPTIONS))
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


SETTINGS = RpcSettings(NAME, dict({
    "enablePresence": {"type": "bool", "label": "Enable presence", "description": "Whether to show the presence",
                       "default": True, "on_change": lambda _v: changed()},
    "selectedProfileId": {"type": "select", "label": "Profile", "description": "Select a profile",
                          "default": "", "options": [("add", "Add profile")]},
}, **PROFILE_DEFS))


_assets = {}
_pending = set()


def _run(fn):   # tests swap this for a direct call
    threading.Thread(target=fn, daemon=True).start()


def _fetch_asset(app_id, key):
    if key.startswith("mp:"):
        return key
    if re.match(r"^https?://", key):
        status, data = oncord_api.api("POST", "/applications/{}/external-assets".format(app_id), {"urls": [key]})
        if status == 200 and isinstance(data, list) and data and data[0].get("external_asset_path"):
            return "mp:" + data[0]["external_asset_path"]
        return None
    status, data = oncord_api.api("GET", "/oauth2/applications/{}/assets".format(app_id))
    if status == 200 and isinstance(data, list):
        return next((str(a["id"]) for a in data if isinstance(a, dict) and a.get("name") == key), None)
    return None


def asset(app_id, key):
    k = (app_id, key)
    if k in _assets:
        return _assets[k]
    if k not in _pending:
        _pending.add(k)

        def work():
            try:
                _assets[k] = _fetch_asset(app_id, key)
            except Exception:
                _assets[k] = None
            _pending.discard(k)
            if _assets[k]:
                resend_presence()
        _run(work)
    return _assets.get(k)


# ---------------------------------------------------------------- the activity

_set_at = None


def _midnight(ms):
    t = time.localtime(ms / 1000)
    return ms - (t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec) * 1000


def activity(profile=None):
    global _set_at
    p = profile if profile is not None else selected_profile()
    if not p or not p.get("appName"):
        return None
    if _set_at is None:
        _set_at = int(time.time() * 1000)
    app_id = p.get("appID") or "0"
    t = p.get("type", PLAYING)
    a = {"application_id": app_id, "name": p["appName"], "state": p.get("state"),
         "details": p.get("details"), "type": t if t is not None else PLAYING, "flags": 1 << 0}
    if t == STREAMING:
        a["url"] = p.get("streamLink")
    mode = p.get("timestampMode", NONE)
    if mode == NOW:
        a["timestamps"] = {"start": _set_at}
    elif mode == TIME:
        a["timestamps"] = {"start": _midnight(_set_at)}
    elif mode == CUSTOM and (p.get("startTime") or p.get("endTime")):
        a["timestamps"] = {}
        if p.get("startTime"):
            a["timestamps"]["start"] = int(p["startTime"])
        if p.get("endTime"):
            a["timestamps"]["end"] = int(p["endTime"])
    if p.get("detailsURL"):
        a["details_url"] = p["detailsURL"]
    if p.get("stateURL"):
        a["state_url"] = p["stateURL"]
    if p.get("buttonOneText"):
        a["buttons"] = [x for x in (p.get("buttonOneText"), p.get("buttonTwoText")) if x]
        a["metadata"] = {"button_urls": [x for x in (p.get("buttonOneURL"), p.get("buttonTwoURL")) if x]}
    assets = {}
    if p.get("imageBig"):
        assets.update(large_image=asset(app_id, p["imageBig"]), large_text=p.get("imageBigTooltip") or None,
                      large_url=p.get("imageBigURL") or None)
    if p.get("imageSmall"):
        assets.update(small_image=asset(app_id, p["imageSmall"]), small_text=p.get("imageSmallTooltip") or None,
                      small_url=p.get("imageSmallURL") or None)
    assets = {k: v for k, v in assets.items() if v is not None}
    if assets:
        a["assets"] = assets
    if p.get("partyMaxSize") and p.get("partySize"):
        a["party"] = {"size": [int(p["partySize"]), int(p["partyMaxSize"])]}
    return {k: v for k, v in a.items() if k == "type" or (v and not (hasattr(v, "__len__") and len(v) == 0))}


def on_send(op, d):
    global _set_at
    p = presence_of(op, d)
    if p is None:
        return False
    if op == 2:
        _set_at = int(time.time() * 1000)
    if not SETTINGS.store.enablePresence:
        return False
    a = activity()
    if a is None:
        return False
    acts = p.get("activities")
    if not isinstance(acts, list):
        acts = p["activities"] = []
    acts[:] = [x for x in acts if not (isinstance(x, dict) and x.get("name") == a["name"]
                                       and x.get("type") == a["type"])]
    acts.insert(0, a)
    return True


def describe(profile=None):
    p = profile if profile is not None else selected_profile()
    a = activity(p) if p else None
    if a is None:
        return "No custom activity yet. Start with `customrpc set appName <game>`."
    kind = dict(TYPE_OPTIONS).get(a["type"], "Playing")
    lines = ["Profile **{}**".format(p.get("label") or "Unnamed profile"),
             "{} **{}**".format(kind, a["name"])]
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
    return "\n".join("{}{}. {}".format("> " if p is sel else "", i, p.get("label") or "Unnamed profile")
                     for i, p in enumerate(profiles, 1)) + "\nSelect one with `customrpc profile <number>`."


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
            arg or "New profile")
    if sub == "rename" and arg and selected_profile():
        edit_profile({"label": arg})
        return "Profile renamed to **{}**.".format(arg)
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
            edit_profile({k: None for k in ACTIVITY_KEYS})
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
