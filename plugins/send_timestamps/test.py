# SPDX-License-Identifier: GPL-3.0-or-later
"""SendTimestamps: times in backticks and the short codes."""

import calendar
import os
import pathlib
import random
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from datetime import date, datetime, timedelta

from native_c import function, run

from parity_common import P, send, set_setting, turn_on


def test_parity_send_timestamps():
    st = P["SendTimestamps"]
    MSG = "/api/v9/channels/9/messages"
    turn_on("SendTimestamps")
    assert st.SETTINGS.store.replaceMessageContents is True and st.SETTINGS.store.oncordShortTimestamps is False
    assert (
        st.SETTINGS.defs["replaceMessageContents"]["description"]
        == "Turns a time you put in backticks into a timestamp"
    )

    def at(now, h, m, days=0):
        d = now.date() + timedelta(days=days)
        return f"<t:{int(datetime(d.year, d.month, d.day, h, m).astimezone().timestamp())}:t>"

    now = datetime.now().astimezone().replace(hour=12, minute=30, second=0, microsecond=0)

    def c(s):
        return st.convert(s, now)

    assert c("`18:00`") == at(now, 18, 0)
    assert c("`3:51`") == at(now, 3, 51, 1), "already passed today: tomorrow"
    assert c("`12:30`") == at(now, 12, 30), "now itself is not in the past"
    late = now.replace(second=40)
    assert st.convert("`12:30`", late) == at(now, 12, 30), "the minute we are in is still now"
    assert st.convert("`12:29`", late) == at(now, 12, 29, 1)
    assert c("`24:00`") == at(now, 0, 0, 1)
    assert c("`12:00 AM`") == at(now, 0, 0, 1)
    assert c("`0:13PM`") == at(now, 12, 13, 1)
    assert c("`12:45 pm`") == at(now, 12, 45)
    assert c("`11:00 PM`") == at(now, 23, 0)
    for bad in ("`25:00`", "`24:01`", "`13:00 PM`", "`9:75`", "`123:00`", "18:00", "<t:18:00>"):
        assert c(bad) == bad, bad
    assert c("meet `18:00` or `19:00`") == f"meet {at(now, 18, 0)} or {at(now, 19, 0)}"

    # through the proxy: sends only
    _, b = send("POST", MSG, {"content": "at `23:59`"})
    assert b["content"].startswith("at <t:") and b["content"].endswith(":t>"), b
    _, b = send("PATCH", MSG + "/5", {"content": "at `23:59`"})
    assert b["content"] == "at `23:59`", "edits are left alone, like Vencord"
    _, b = send("POST", MSG, {"content": "at <t:18:30>"})
    assert b["content"] == "at <t:18:30>", "the oncord shortcut is off by default"
    set_setting("SendTimestamps", "replaceMessageContents", False)
    _, b = send("POST", MSG, {"content": "at `23:59`"})
    assert b["content"] == "at `23:59`"

    # oncordShortTimestamps
    set_setting("SendTimestamps", "oncordShortTimestamps", True)
    _, b = send("POST", MSG, {"content": "meet <t:18:30> or <t:9:05:R>"})
    want = int(datetime.now().astimezone().replace(hour=18, minute=30, second=0, microsecond=0).timestamp())
    assert f"<t:{want}:t>" in b["content"] and ":R>" in b["content"] and "<t:9:05" not in b["content"], b
    _, b = send("PATCH", MSG + "/5", {"content": "<t:18:30>"})
    assert b["content"] == f"<t:{want}:t>"
    print("SendTimestamps parity ok")


C = (pathlib.Path(__file__).resolve().parent / "native.c").read_text(encoding="utf-8")
PARTS = ("st_days", "st_weekday", "st_month_days", "st_add_months", "st_unix", "st_read_time", "st_from_now", "st_look")
CODE = (
    r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define NATIVE_WINDOWS 0
struct st_time { int year, month, day, hour, minute; };
static int st_24, st_american = 1;
"""
    + "".join(
        C[C.index(a) : C.index(";", C.index(a)) + 1] + "\n"
        for a in ("static const char *const ST_MONTHS", "static const char *const ST_WEEKDAYS")
    )
    + "\n".join(function(C, f) for f in PARTS)
    + r"""
int main(int argc, char **argv) {
    char out[96];
    struct st_time t = {atoi(argv[2]), argc > 3 ? atoi(argv[3]) : 0, 0, 0, 0};
    if (*argv[1] == 'm') {
        struct st_time u = {t.year, t.month, 1, 0, 0};
        st_add_months(&u, atoi(argv[4]));
        printf("%d %d %d %d", st_weekday(st_days(t.year, t.month, 1)), st_month_days(t.year, t.month), u.year, u.month);
    } else if (*argv[1] == 'r') {
        int no = st_read_time(argv[2], &t.hour, &t.minute);
        printf(no ? "no" : "%02d:%02d", t.hour, t.minute);
    } else {
        if (argc > 8) st_24 = 1, st_american = 0;
        t.day = atoi(argv[4]), t.hour = atoi(argv[5]), t.minute = atoi(argv[6]);
        printf("%lld", st_unix(&t));
        for (const char *l = "tTdDfFsSR"; *l; l++) {
            st_look(out, sizeof out, *l, &t, atoll(argv[7]));
            printf("|%s", out);
        }
    }
}
"""
)


def test_window():
    if run(CODE, "m", "2026", "1", "0") is None:
        return print("no C compiler: skipped")
    for y, m, n in (
        (2026, 12, 1),
        (2026, 1, -1),
        (2024, 2, 0),
        (2027, 2, 25),
        (2000, 2, 0),
        (2099, 12, 1),
        (1971, 1, -12),
    ):
        first, days = calendar.monthrange(y, m)
        months = y * 12 + m - 1 + n
        to = (months // 12, months % 12 + 1) if 1970 * 12 < months < 2100 * 12 else (y, m)
        assert run(CODE, "m", str(y), str(m), str(n)) == f"{first} {days} {to[0]} {to[1]}", (y, m, n)
    for text, want in {
        "18:30": "18:30",
        " 9.05 ": "09:05",
        "1830": "18:30",
        "930": "09:30",
        "7": "07:00",
        "6:30 PM": "18:30",
        "12am": "00:00",
        "12 p": "12:00",
        "0:15": "00:15",
    }.items():
        assert run(CODE, "r", text) == want, text
    for text in ("", "24:00", "13 pm", "12:5", "12:60", "x", "1:2:3", "18:30x", "12345", ":30"):
        assert run(CODE, "r", text) == "no", text

    zone = os.environ.get("TZ")
    if hasattr(time, "tzset"):  # not on Windows, which uses the computer's own zone
        os.environ["TZ"] = "Europe/Athens"
        time.tzset()
    try:
        for days in random.Random(4).sample(range(20000), 12):
            d = date(2000, 1, 1) + timedelta(days)
            at = datetime(d.year, d.month, d.day, 18, 5)
            unix, *looks = run(CODE, "l", str(d.year), str(d.month), str(d.day), "18", "5", "7300").split("|")
            assert int(unix) == int(at.timestamp()), d
            short, long = f"{d.month}/{d.day}/{d:%y}", f"{d:%B} {d.day}, {d.year}"
            assert looks == [
                "6:05 PM",
                "6:05:00 PM",
                short,
                long,
                f"{long} at 6:05 PM",
                f"{d:%A}, {long} at 6:05 PM",
                f"{short}, 6:05 PM",
                f"{short}, 6:05:00 PM",
                "in 2 hours",
            ]
            # with Discord in a language that writes 24 hours, and the day first
            _, *looks = run(CODE, "l", str(d.year), str(d.month), str(d.day), "18", "5", "7300", "24").split("|")
            short, long = f"{d.day}/{d.month}/{d:%y}", f"{d.day} {d:%B} {d.year}"
            assert looks == [
                "18:05",
                "18:05:00",
                short,
                long,
                f"{long} at 18:05",
                f"{d:%A}, {long} at 18:05",
                f"{short}, 18:05",
                f"{short}, 18:05:00",
                "in 2 hours",
            ]
    finally:
        if hasattr(time, "tzset"):
            os.environ.pop("TZ") if zone is None else os.environ.update(TZ=zone)
            time.tzset()

    for seconds, want in {"30": "now", "-90": "a minute ago", "3600": "in an hour", "-172800": "2 days ago"}.items():
        assert run(CODE, "l", "2026", "1", "1", "0", "0", seconds).endswith("|" + want)

    # its Copy, and nothing else that comes that way
    st = P["SendTimestamps"]
    copied, st.copy_text = [], lambda text: copied.append(text) or True
    said, st.notice = [], lambda *a: said.append(a)
    st.on_command("copy <t:1798041600:F>")
    st.on_command("copy rm -rf")
    assert copied == ["<t:1798041600:F>"] and len(said) == 1


if __name__ == "__main__":
    test_parity_send_timestamps()
    test_window()
