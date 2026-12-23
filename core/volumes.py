# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps a volume above 200% (VolumeBooster) on this PC: Discord only knows volumes up to 200.

Every way Phoenix tells Discord a volume is capped here, always: VolumeBooster's native part works until Phoenix
restarts, also once switched off. The synced settings come back with that 200, so FILE remembers the real volume with
Phoenix's time for the entry, and a newer entry from another device replaces it. Field 16 (audio_context_settings) holds
two maps, people and streams: id -> {1 muted, 2 volume (float), 3 modified_at, ...}.
"""

import base64
import json
import re
import struct

import plugin_loader
import settings_proto
from files import write_atomic
from logs import log, what
from paths import data_dir

MOST = 200.0
PLUGIN = "VolumeBooster"
PATH = re.compile(r"/users/@me/settings-proto/1")
FILE = data_dir() / "volumes.json"
KEEP = 1000
AUDIO, KEY, VALUE, VOLUME, MODIFIED = 16, 1, 2, 2, 3  # field numbers
PRELOADED = 1  # the type of settings that volumes are in
REMOTE_COMMAND = 29  # gateway op

_kept = {}  # "map:id" -> [volume, modified_at], for volumes above MOST


def load():
    _kept.clear()
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        _kept.update({str(k): [float(volume), int(when)] for k, (volume, when) in data.items()})
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError, AttributeError) as e:
        log.warning("your saved volumes in %s are unreadable: %s", FILE.name, what(e))


def _save():
    while len(_kept) > KEEP:
        del _kept[next(iter(_kept))]
    try:
        write_atomic(FILE, json.dumps(_kept))
    except OSError as e:
        log.warning("your volumes were not saved in %s: %s", FILE.name, what(e))


load()


def _entries(data):
    """[(key, volume, modified_at, where the volume's 4 bytes are)] of synced settings."""
    out = []
    for number, _kind, audio, at in settings_proto.placed(data):
        if number != AUDIO or not isinstance(audio, bytes):
            continue
        for which, _kind, entry, entry_at in settings_proto.placed(audio, at):
            if not isinstance(entry, bytes):
                continue
            parts = {n: (kind, value, place) for n, kind, value, place in settings_proto.placed(entry, entry_at)}
            if KEY not in parts or VALUE not in parts or not isinstance(parts[VALUE][1], bytes):
                continue
            _, setting, setting_at = parts[VALUE]
            inner = {n: (kind, value, place) for n, kind, value, place in settings_proto.placed(setting, setting_at)}
            if VOLUME in inner and inner[VOLUME][0] == settings_proto.FIXED32:
                place = inner[VOLUME][2]
                modified = inner.get(MODIFIED, (None, 0))[1]
                volume = struct.unpack_from("<f", data, place)[0]
                out.append((f"{which}:{parts[KEY][1]}", volume, modified if isinstance(modified, int) else 0, place))
    return out


def _with(data, volumes):
    """volumes: {place: volume}."""
    out = bytearray(data)
    for place, volume in volumes.items():
        struct.pack_into("<f", out, place, volume)
    return bytes(out)


def _change(text, work):
    """work(settings) on base64 text. The new text, or None if nothing changed."""
    data = base64.b64decode(text, validate=True)
    new = work(data)
    return None if new == data else base64.b64encode(new).decode()


def _cap(data):
    entries = _entries(data)
    if plugin_loader.is_on(PLUGIN):
        before = dict(_kept)
        for key, volume, modified, _place in entries:
            _kept.pop(key, None)
            if volume > MOST:
                _kept[key] = [volume, modified]
        if _kept != before:
            _save()
    return _with(data, {place: MOST for _key, volume, _modified, place in entries if volume > MOST})


def _restore(data):
    back, newer = {}, []
    for key, volume, modified, place in _entries(data):
        mine, when = _kept.get(key, (None, 0))
        if mine is None:
            continue
        if modified == when and volume == MOST:
            back[place] = mine
        elif modified > when:
            newer.append(key)  # set on another device
    for key in newer:
        del _kept[key]
    if newer:
        _save()
    return _with(data, back)


# out


def on_request(req):
    """A request from Phoenix, before it is sent."""
    path = req.oncord_path
    if req.method == "GET" or not (path == "/science" or PATH.fullmatch(path)):
        return
    try:
        body = req.get_content(strict=False) or b""
        if path == "/science":
            data = json.loads(body) if b"volume" in body else None
            if _cap_events(data):
                req.content = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()
            return
        data = json.loads(body)
        old = data["settings"]
        new = _change(old, _cap)
        if new is None:
            return
        if body.count(old.encode()) == 1:  # the rest of the body stays as it is, byte for byte
            req.content = body.replace(old.encode(), new.encode())
        else:
            data["settings"] = new
            req.content = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()
        log.info("a volume above 200%% stays on this PC, Discord gets 200%%")
    except Exception as e:
        log.warning("could not read the volumes in %s: %s", path, what(e))


def _too_loud(value):
    return isinstance(value, int | float) and not isinstance(value, bool) and value > MOST


def _cap_events(data):
    changed = False
    for event in (data.get("events") or []) if isinstance(data, dict) else []:
        if not isinstance(event, dict) or event.get("type") != "user_volume_setting_updated":
            continue
        info = event.get("properties")
        if isinstance(info, dict) and _too_loud(info.get("volume")):
            info["volume"] = int(MOST)
            changed = True
    return changed


def on_send(op, d):
    """A gateway message from Phoenix. True if it was changed."""
    command = d.get("payload") if op == REMOTE_COMMAND else None
    if isinstance(command, dict) and _too_loud(command.get("volume")):
        command["volume"] = int(MOST)
        return True
    return False


# back


def _restore_in(box, key):
    if not _kept or not isinstance(box, dict) or not isinstance(box.get(key), str) or not plugin_loader.is_on(PLUGIN):
        return False
    new = _change(box[key], _restore)
    if new is None:
        return False
    box[key] = new
    return True


def on_answer(path, data):
    """Discord's answer to a settings request. True if it was changed."""
    return bool(PATH.fullmatch(path)) and _restore_in(data, "settings")


def on_dispatch(event, d):
    """A gateway event. True if it was changed."""
    if event == "READY":
        return _restore_in(d, "user_settings_proto")
    if event == "USER_SETTINGS_PROTO_UPDATE" and isinstance(d, dict):
        settings = d.get("settings")
        return isinstance(settings, dict) and settings.get("type") == PRELOADED and _restore_in(settings, "proto")
    return False
