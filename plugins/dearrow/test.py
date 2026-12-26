# SPDX-License-Identifier: GPL-3.0-or-later
"""DeArrow: a video without a title is a normal answer, and after a real failure the others wait. No network."""

import json
import pathlib
import sys
import time
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, go_to, menu, sent, set_setting, shows, turn_on

da = P["Dearrow"]
asked = []


def fake_download(url, **_):
    vid = url[-11:]
    asked.append(vid)
    code = {"unknown-vid": 404, "broken--vid": 500}.get(vid)
    if code:
        raise urllib.error.HTTPError(url, code, "", None, None)
    return json.dumps({"titles": [{"title": "Calm", "votes": 1}], "thumbnails": []}).encode()


def show(mid, vid):
    embed = {
        "provider": {"name": "YouTube"},
        "title": "LOUD",
        "video": {"url": f"https://www.youtube.com/embed/{vid}"},
    }
    dispatch("MESSAGE_CREATE", {"id": mid, "channel_id": "9", "content": "", "embeds": [embed]})


def updated():
    return [d["id"] for e, d in sent if e == "MESSAGE_UPDATE"]


def wait_for(what):
    end = time.time() + 5
    while not what() and time.time() < end:
        time.sleep(0.02)
    assert what(), (asked, updated())


def test_dearrow():
    da.download = fake_download
    da.PAUSE = 1.0
    turn_on("Dearrow")
    go_to("9")
    show("1", "unknown-vid")
    wait_for(lambda: "unknown-vid" in da.answers)
    show("2", "video-two-2")
    wait_for(lambda: updated() == ["2"])
    show("3", "unknown-vid")
    time.sleep(0.4)
    assert asked == ["unknown-vid", "video-two-2"], "each video once"

    show("4", "broken--vid")
    wait_for(lambda: "broken--vid" in asked)
    show("5", "video-five5")
    time.sleep(0.4)
    assert "video-five5" not in asked, "DeArrow has trouble: left alone for a while"
    wait_for(lambda: updated() == ["2", "5"])
    assert asked.count("broken--vid") == 1

    def title():
        return [d["embeds"][0]["title"] for e, d in sent if d["id"] == "2"][-1]

    assert title() == "Calm" and shows("button", "Dearrow", "original", "2")
    menu("button", "Dearrow", "original", "0", "2")
    assert title() == "LOUD" and shows("button", "Dearrow", "replace", "2")
    assert not shows("button", "Dearrow", "original", "2") and not shows("button", "Dearrow", "original", "1")
    copy = {"id": "2", "embeds": [dict(sent[-1][1]["embeds"][0])]}
    assert not da.on_resend("MESSAGE_UPDATE", copy)
    menu("button", "Dearrow", "replace", "0", "2")
    assert title() == "Calm" and da.on_resend("MESSAGE_UPDATE", copy) and copy["embeds"][0]["title"] == "Calm"
    set_setting("Dearrow", "hideButton", True)
    assert not shows("button", "Dearrow", "original", "2")


if __name__ == "__main__":
    test_dearrow()
    print("DeArrow ok")
