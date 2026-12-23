# SPDX-License-Identifier: GPL-3.0-or-later
"""A volume above 200% stays on this PC (core/volumes.py): what Discord gets, and what Phoenix gets back."""

import base64
import json
import struct

from parity_common import answer, send, turn_on

import gateway
import settings_proto
import volumes

PATH = "/api/v9/users/@me/settings-proto/1"
LOUD = 794.3282  # 400% on the slider


def field(number, kind, value):
    out = settings_proto._varint(number << 3 | kind)
    if kind == 2:
        return out + settings_proto._varint(len(value)) + value
    return out + value


def entry(user, volume, when, muted=False):
    """A person's entry: Phoenix leaves out what has its default value."""
    setting = field(1, 0, b"\x01") if muted else b""
    setting += field(2, 5, struct.pack("<f", volume)) if volume is not None else b""
    setting += field(3, 1, struct.pack("<Q", when)) + field(9, 2, b"not known yet")
    return field(1, 1, struct.pack("<Q", user)) + field(2, 2, setting)


def settings(people=(), streams=()):
    audio = b"".join(field(1, 2, entry(*e)) for e in people) + b"".join(field(2, 2, entry(*e)) for e in streams)
    # the rest: a float like a volume in another field, and a field after ours
    other = field(5, 2, field(2, 5, struct.pack("<f", LOUD)))
    return other + field(16, 2, audio) + field(17, 2, b"\xff\x00after")


def text(data):
    return base64.b64encode(data).decode()


def patch(data):
    """What Discord gets when Phoenix saves these settings."""
    flow, out = send("PATCH", PATH, {"settings": text(data), "required_data_version": 7})
    assert flow.response is None and out["required_data_version"] == 7
    return base64.b64decode(out["settings"])


def back(data):
    """What Phoenix gets when these settings come from Discord, in all four ways."""
    ways = [answer(PATH, {"settings": text(data), "x": 1}, method)["settings"] for method in ("GET", "PATCH")]
    ready = {"user": {"id": "42"}, "guilds": [], "user_settings_proto": text(data)}
    gateway._dispatch("READY", ready)
    update = {"settings": {"type": 1, "proto": text(data)}, "partial": False}
    gateway._dispatch("USER_SETTINGS_PROTO_UPDATE", update)
    ways += [ready["user_settings_proto"], update["settings"]["proto"]]
    assert len(set(ways)) == 1, ways
    return base64.b64decode(ways[0])


def test_out():
    mine = settings([(7, LOUD, 1000), (8, 150.0, 1001, True), (9, None, 1002)], [(7, 398.1, 1003), (8, 200.0, 1004)])
    capped = settings([(7, 200.0, 1000), (8, 150.0, 1001, True), (9, None, 1002)], [(7, 200.0, 1003), (8, 200.0, 1004)])
    for on in (("VolumeBooster",), ()):  # the native part lives until the restart, also when switched off
        turn_on(*on)
        assert patch(mine) == capped
    # nothing above 200: sent exactly as it was, and so is anything that can't be read
    for body in (capped, settings(), b"", b"\xff\xff\xff", field(16, 2, b"\x07\x07\x07"), field(16, 0, b"\x05")):
        assert patch(body) == body
    # the JSON around it isn't written anew either
    raw = b'{ "settings" : "%s",  "z": 1.0 }' % text(mine).encode()
    assert _raw(raw) == raw.replace(text(mine).encode(), text(capped).encode())
    for raw in (b"", b"[]", b"no json", b'{"settings": "?"}', b'{"settings": null}'):
        assert _raw(raw) == raw
    # an escaped slash in the JSON
    slashed = settings([(7, LOUD, 1000), (0xFFFFFFFFFFFFFFF, 1.0, 1)])
    raw = json.dumps({"settings": text(slashed)}).replace("/", "\\/").encode()
    assert b"\\/" in raw
    sent = base64.b64decode(json.loads(_raw(raw))["settings"])
    assert sent == settings([(7, 200.0, 1000), (0xFFFFFFFFFFFFFFF, 1.0, 1)])


def _raw(body):
    from mitmproxy.test import tflow, tutils

    import oncord

    f = tflow.tflow()
    f.request = tutils.treq(method=b"PATCH", path=PATH.encode(), host="discord.com", port=443)
    f.request.headers["host"] = "discord.com"
    f.request.content = body
    oncord.request(f)
    return f.request.content


def test_other_places():
    turn_on("VolumeBooster")

    def event(kind, volume):
        return {"type": kind, "properties": {"volume": volume, "target_user_id": "7"}}

    name = "user_volume_setting_updated"
    _f, out = send("POST", "/api/v9/science", {"token": "t", "events": [event(name, LOUD), event("other", 500)]})
    assert out == {"token": "t", "events": [event(name, 200), event("other", 500)]}, out

    def command(volume):
        update = {"type": "AUDIO_SETTINGS_UPDATE", "context": "user", "id": "7", "volume": volume, "muted": False}
        return {"op": 29, "d": {"target_session_id": "s", "payload": update}}

    class Message:
        pass

    for volume, want in ((LOUD, 200), (120.5, 120.5)):
        msg = Message()
        msg.content = json.dumps(command(volume)).encode()
        assert gateway.on_client_message(msg) is None and json.loads(msg.content) == command(want)


def test_back():
    turn_on("VolumeBooster")
    mine = settings([(7, LOUD, 1000), (8, 150.0, 1001)], [(7, 398.1, 1003)])
    theirs = patch(mine)
    assert theirs != mine and back(theirs) == mine
    volumes.load()  # after a restart too
    assert back(theirs) == mine
    # another type of settings has other fields
    update = {"settings": {"type": 2, "proto": text(theirs)}}
    assert not gateway._dispatch("USER_SETTINGS_PROTO_UPDATE", update)
    # switched off: Phoenix gets what Discord has, and the volumes are there when it's on again
    turn_on()
    assert back(theirs) == theirs
    turn_on("VolumeBooster")
    assert back(theirs) == mine
    # an answer that is older than the volume changes nothing
    older = settings([(7, 100.0, 900)])
    assert back(older) == older and back(theirs) == mine
    # set to exactly 200 or to less on another device: that counts
    newer = settings([(7, 200.0, 2000)], [(7, 60.0, 2001)])
    assert back(newer) == newer and back(theirs) == theirs
    # set lower here
    patch(mine)
    assert back(theirs) == mine
    lower = settings([(7, 90.0, 3000)], [(7, 398.1, 1003)])
    assert patch(lower) == settings([(7, 90.0, 3000)], [(7, 200.0, 1003)])
    assert back(patch(lower)) == lower
    # settings and files that can't be read
    assert back(b"\xff\xff") == b"\xff\xff"
    volumes.FILE.write_text('{"1:7": 5}', encoding="utf-8")
    volumes.load()
    assert back(theirs) == theirs


if __name__ == "__main__":
    test_out()
    test_other_places()
    test_back()
    print("volumes ok")
