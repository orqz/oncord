# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from helpers import temp_xdg  # noqa: E402

XDG = temp_xdg()  # before the plugins load: their native-*.txt go here
from helpers import message  # noqa: E402

from parity_common import ME, P, dispatch, set_setting, turn_on  # noqa: E402

import oncord  # noqa: E402


def test_parity_message_latency():
    N = "MessageLatency"
    ml = P[N]
    assert ml.DESCRIPTION
    assert ml.ENABLED_BY_DEFAULT is False
    assert ml.NATIVE is True and ml.RESTART_NEEDED is False
    EPOCH = 1420070400000

    def sf(ms):
        return str((ms - EPOCH) << 22)

    T = 1766000000000

    def msg(delay_ms, **kw):
        m = message(sf(T + delay_ms), "5", "hi", "7", "bob", nonce=sf(T), guild_id="6")
        m.update(kw)
        return m

    turn_on(N)
    assert ml.in_words(3000) == ml.in_words(3999) == "3 seconds"
    assert ml.in_words(61000) == "1 minute 1 second" and ml.in_words(60000) == "1 minute"
    assert ml.in_words(ml.DAY + 2 * 3600000 + 61000) == "1 day 2 hours"  # the two biggest units
    set_setting(N, "showMillis", True)
    assert ml.in_words(3500) == "3.5 seconds" and ml.in_words(59999) == "59.999 seconds"
    assert ml.in_words(3661250) == "1 hour 1 minute 1.25 seconds" and ml.in_words(1000) == "1 second"
    assert ml.label(ml.timing(msg(2050))) == "· 2.05 seconds late"
    set_setting(N, "latency", 0)
    assert ml.timing(msg(0)) is None and ml.label(ml.timing(msg(7))) == "· 0.007 seconds late"
    set_setting(N, "showMillis", False)
    assert ml.timing(msg(999)) is None  # nothing to write without milliseconds
    set_setting(N, "latency", 2)

    assert ml.timing(msg(1999)) is None and ml.timing(msg(-1999)) is None  # under the threshold
    assert ml.label(ml.timing(msg(2000))) == "· 2 seconds late"
    assert ml.timing(msg(5000, nonce=None)) is None
    assert ml.timing(msg(5000, nonce="abc")) is None
    assert ml.timing(msg(5000, nonce="12345")) is None  # a number, but no id
    assert ml.timing(msg(5000, author={"id": "7", "bot": True})) is None
    assert ml.tooltip(ml.timing(msg(-4000))) == "Sender's clock runs 4 seconds fast."
    old = msg(-ml.OLD_ANDROID_FAST + 500)
    assert ml.tooltip(ml.timing(old)) == "Probably sent from the old Android app."
    late = msg(-ml.OLD_ANDROID_FAST + 5000)
    assert ml.tooltip(ml.timing(late)) == "Reached Discord 5 seconds late. Probably sent from the old Android app."
    set_setting(N, "detectDiscordKotlin", False)
    assert ml.timing(old) is None and ml.tooltip(ml.timing(late)) == "Reached Discord 5 seconds late."
    set_setting(N, "detectDiscordKotlin", True)
    set_setting(N, "ignoreSelf", True)
    assert ml.timing(msg(5000, author={"id": ME, "username": "me"})) is None
    set_setting(N, "ignoreSelf", False)

    assert "Nothing late so far" in oncord.plugin_command(N, "")
    m = dispatch("MESSAGE_CREATE", msg(3000))
    assert m["content"] == "hi"  # markSlow off
    out = oncord.plugin_command(N, "")
    assert "bob: Reached Discord 3 seconds late." in out and "channels/6/5/" in out

    set_setting(N, "markSlow", True)
    assert dispatch("MESSAGE_CREATE", msg(3000))["content"] == "hi\n-# took 3 seconds to send"
    assert dispatch("MESSAGE_CREATE", msg(-3000))["content"] == "hi"  # clock ahead
    assert dispatch("MESSAGE_CREATE", msg(6 * 60000))["content"] == "hi"  # too long to be true
    assert dispatch("MESSAGE_CREATE", msg(3000, author={"id": ME, "username": "me"}))["content"] == "hi"  # yours
    assert dispatch("MESSAGE_UPDATE", msg(3000))["content"] == "hi"  # only new messages
    assert oncord.plugin_command(N, "clear").startswith("Cleared")

    def labels():
        p = XDG / "oncord" / "native-message-latency.txt"
        return dict(line.split("\t", 1) for line in p.read_text(encoding="utf-8").splitlines())

    set_setting(N, "markSlow", False)
    dispatch("MESSAGE_CREATE", msg(3000))
    dispatch("MESSAGE_CREATE", msg(0, id=sf(T + 1), nonce=sf(T + 4001)))
    dispatch("MESSAGE_CREATE", msg(0, id=sf(T + 2), nonce=sf(T + 2 + ml.OLD_ANDROID_FAST - 500)))
    dispatch("MESSAGE_CREATE", msg(500, id=sf(T + 3)))
    f = labels()
    assert f["@color"] == ml.COLOR
    assert f[sf(T + 3000)] == "· 3 seconds late"
    assert f[sf(T + 1)] == "· clock 4 seconds fast"
    assert f[sf(T + 2)] == "· old Android app"
    assert sf(T + 3) not in f  # on time: no label
    print("MessageLatency ok")


if __name__ == "__main__":
    test_parity_message_latency()
