# SPDX-License-Identifier: GPL-3.0-or-later
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from native_c import CC, function, run  # noqa: E402

from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401

import oncord  # noqa: E402


def test_parity_platform_indicators():
    PI = "PlatformIndicators"
    pi = P[PI]
    pi.FILE = pathlib.Path(tempfile.mkdtemp()) / "native-platforms.txt"  # never your real file
    turn_on(PI)

    d = pi.SETTINGS.defs
    assert (
        d["list"]["description"] == "Adds the icons to the member list, friends and DMs"
        and d["list"]["label"] == "Lists"
    )
    assert d["badges"]["description"] == "Adds the icons to profiles"
    assert d["messages"]["description"] == "Adds the icons to names in chat"
    assert all(pi.SETTINGS.get(k) is True for k in d) and all(v["type"] == "bool" and v["label"] for v in d.values())

    # READY: you, a friend, a bot; your sessions give your own icons
    dispatch(
        "READY",
        {
            "user": {"id": ME, "username": "me"},
            "users": [{"id": "7", "username": "bob"}, {"id": "8", "username": "robo", "bot": True}],
            "private_channels": [
                {"id": "50", "type": 1, "recipient_ids": ["7"]},
                {"id": "51", "type": 1, "recipient_ids": ["8"]},
            ],
            "merged_presences": {
                "friends": [
                    {"user_id": "7", "status": "online", "client_status": {"desktop": "online", "mobile": "idle"}},
                    {"user_id": "8", "status": "online", "client_status": {"desktop": "online"}},
                    {"user_id": ME, "status": "dnd", "client_status": {"web": "dnd"}},  # your sessions win
                ]
            },
            "sessions": [
                {"session_id": "all", "status": "online", "client_info": {"client": "unknown", "os": "unknown"}},
                {"session_id": "a", "status": "online", "client_info": {"client": "desktop", "os": "linux"}},
                {"session_id": "b", "status": "idle", "client_info": {"client": "desktop", "os": "windows"}},
                {"session_id": "c", "status": "dnd", "client_info": {"client": "mobile", "os": "android"}},
                {"session_id": "d", "status": "idle", "client_info": {"client": "mobile", "os": "ios"}},
            ],
        },
    )
    # not written until READY_SUPPLEMENTAL (the friends' presences): the old file keeps the icons meanwhile
    assert not pi.FILE.exists()
    dispatch("READY_SUPPLEMENTAL", {})
    text = pi.FILE.read_text(encoding="utf-8").splitlines()
    assert "7\tdesktop:online mobile:idle" in text and "50\tdesktop:online mobile:idle" in text, text
    assert not any(ln.startswith(("8\t", "51\t")) for ln in text), "bots get no icons"
    assert f"{ME}\tdesktop:online mobile:idle" in text, text  # online beats idle, idle beats dnd

    dispatch(
        "SESSIONS_REPLACE", [{"session_id": "x", "status": "idle", "client_info": {"client": "web", "os": "linux"}}]
    )
    assert f"{ME}\tweb:idle" in pi.FILE.read_text(encoding="utf-8").splitlines()
    for order in (1, -1):
        every = [
            ("mobile", "invisible"),
            ("mobile", "dnd"),
            ("vr", "online"),
            ("desktop", "invisible"),
            ("web", "idle"),
        ]
        dispatch("SESSIONS_REPLACE", [{"status": s, "client_info": {"client": c}} for c, s in every[::order]])
        assert f"{ME}\tdesktop:invisible mobile:dnd web:idle" in pi.FILE.read_text(encoding="utf-8").splitlines()
    dispatch("SESSIONS_REPLACE", [{"status": "idle", "client_info": {"client": "web"}}])
    dispatch("PRESENCE_UPDATE", {"user": {"id": ME}, "status": "online", "client_status": {"desktop": "online"}})
    assert f"{ME}\tweb:idle" in pi.FILE.read_text(encoding="utf-8").splitlines()

    before = pi.FILE.read_text(encoding="utf-8")
    dispatch("READY", {"user": {"id": ME, "username": "me"}})
    dispatch("PRESENCE_UPDATE", {"user": {"id": "10"}, "status": "online", "client_status": {"web": "online"}})
    assert pi.FILE.read_text(encoding="utf-8") == before
    pi._hold_until[0] -= pi.HOLD_S + 1
    dispatch("PRESENCE_UPDATE", {"user": {"id": "10"}, "status": "online", "client_status": {"web": "idle"}})
    assert "10\tweb:idle" in pi.FILE.read_text(encoding="utf-8").splitlines()

    pi.AUTHORS.path = pi.FILE.with_name("native-platform-authors.txt")
    dispatch(
        "MESSAGE_CREATE", {"id": "900", "channel_id": "50", "author": {"id": "7", "username": "bob"}, "content": "hi"}
    )
    dispatch(
        "MESSAGE_CREATE",
        {"id": "901", "channel_id": "50", "author": {"id": "8", "username": "robo", "bot": True}, "content": ""},
    )
    assert pi.AUTHORS.path.read_text(encoding="utf-8").splitlines() == ["900\t7"]

    class Req:
        method, oncord_path = "GET", "/channels/50/messages"

    pi.on_response(Req, [{"id": "902", "channel_id": "50", "author": {"id": ME, "username": "me"}, "content": ""}])
    assert pi.AUTHORS.path.read_text(encoding="utf-8").splitlines() == ["900\t7", f"902\t{ME}"]

    dispatch("PRESENCE_UPDATE", {"user": {"id": "9"}, "status": "online", "client_status": {"web": "online"}})
    assert "9\tweb:online" in pi.FILE.read_text(encoding="utf-8").splitlines()
    dispatch(
        "GUILD_MEMBER_LIST_UPDATE",
        {
            "ops": [
                {
                    "op": "SYNC",
                    "items": [
                        {
                            "member": {
                                "user": {"id": "9", "username": "hook", "bot": True},
                                "presence": {"status": "online", "client_status": {"web": "online"}},
                            }
                        }
                    ],
                }
            ]
        },
    )
    assert not any(ln.startswith("9\t") for ln in pi.FILE.read_text(encoding="utf-8").splitlines())

    for k in ("list", "badges", "messages"):
        set_setting(PI, k, False)
    assert pi.FILE.read_text(encoding="utf-8") == ""
    set_setting(PI, "messages", True)
    assert "7\tdesktop:online mobile:idle" in pi.FILE.read_text(encoding="utf-8").splitlines()
    rows = {r[1]: r[3] for r in oncord.plugin_setting_rows() if r[0] == PI}
    assert rows == {"list": False, "badges": False, "messages": True}, rows

    for line in pi.FILE.read_text(encoding="utf-8").splitlines():
        key, rest = line.split("\t")
        assert key.isdigit() and all(w.split(":")[0] in pi.DEVICES for w in rest.split())
    print("PlatformIndicators parity ok")


def test_plain_names_stay_still():
    """A name of one colour in Discord's own font is drawn once, not 60 times a second. Others keep moving."""
    if not CC:
        print("no C compiler, skipped")
        return
    src = pathlib.Path(__file__).with_name("native.c").read_text(encoding="utf-8")
    c = "#include <stdint.h>\n#include <stdio.h>\n"
    c += "".join(line + "\n" for line in src.splitlines() if line.startswith("#define NAME_"))
    c += function(src, "keep_plain_still")
    c += """
int main(void) {
    static const uint8_t names[][3] = {{2, 0, 0}, {1, 0, 0}, {0, 0, 0}, {2, 1, 0}, {2, 0, 3}, {7, 0, 0}};
    for (int i = 0; i < 6; i++) {
        uint8_t self[0x110] = {0};
        for (int k = 0; k < 3; k++) self[NAME_MOTION + k] = names[i][k];
        keep_plain_still(self);
        printf("%d%d%d ", self[NAME_MOTION], self[NAME_EFFECT], self[NAME_FONT]);
    }
}
"""
    assert run(c).split() == ["100", "100", "000", "210", "203", "700"]
    print("PlatformIndicators names ok")


if __name__ == "__main__":
    test_parity_platform_indicators()
    test_plain_names_stay_still()
