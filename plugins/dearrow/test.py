# SPDX-License-Identifier: GPL-3.0-or-later
"""DeArrow: a video nobody sent a title for is a normal answer, and after a real failure the others wait. No network."""

import json
import pathlib
import sys
import time
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import P, dispatch, go_to, sent, turn_on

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


if __name__ == "__main__":
    test_dearrow()
    print("DeArrow ok")
