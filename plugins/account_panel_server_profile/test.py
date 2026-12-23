# SPDX-License-Identifier: GPL-3.0-or-later
"""AccountPanelServerProfile: the id for native.c, and what native.c does with clicks, with a stand-in Phoenix."""

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import check_native  # noqa: E402
from native_c import function, run, struct  # noqa: E402

from parity_common import P, dispatch, turn_on  # noqa: E402

N = "AccountPanelServerProfile"
ap = P[N]
ap.FILE.path = pathlib.Path(tempfile.mkdtemp()) / "native-account-panel.txt"
turn_on(N)
dispatch("READY", {"user": {"id": "42"}})
assert ap.FILE.path.read_text(encoding="utf-8") == "@me\t42\n"
assert set(check_native.native_plugins()["account_panel_server_profile"]["os"]) == {"linux", "windows", "mac"}

src = (ROOT / "plugins" / "account_panel_server_profile" / "native.c").read_text(encoding="utf-8")
pane = (ROOT / "preload" / "native" / "chat_pane.h").read_text(encoding="utf-8")
card = (ROOT / "preload" / "native" / "person_card.h").read_text(encoding="utf-8")
defines = "".join(
    line + "\n"
    for text, names in ((pane, ("CP_TAG_MOUSE", "CP_MOUSE_", "CP_LEFT")), (src, ("AP ", "AP_RIGHT")))
    for line in text.splitlines()
    if line.startswith(tuple(f"#define {n}" for n in names))
)
code = (
    """
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define NATIVE_MAC 0
#define LOG(format, ...) ((void)(__VA_ARGS__))
#define CP_KEY_CTRL 0
#define CP_KEY_PLATFORM 0
"""
    + defines
    + struct(card, "pc_click")
    + """
static int ap_over, ap_pressed, swap, server, on = 1, opened;
static uint64_t ap_me(void) { return 42; }
static int native_on(const char *n) { (void)n; return on; }
static int native_setting_on(const char *p, const char *k, int d) { (void)p, (void)k, (void)d; return swap; }
static int ap_run(struct pc_click *k, void *app) { (void)app; if (server && k->person) opened++; return server; }
"""
    + function(src, "ap_event")
    + """
static void send(uint32_t tag, uint8_t button) {
    uint8_t e[0x40] = {0};
    memcpy(e, &tag, 4);
    e[CP_MOUSE_BUTTON] = button;
    if (ap_event(NULL, e, NULL)) printf("taken ");
    printf("%d ", e[CP_MOUSE_BUTTON]);
}
int main(void) {
    int over, button;
    while (scanf("%d %d %d %d %d", &on, &swap, &server, &over, &button) == 5) {
        opened = 0;
        ap_over = 1;
        send(CP_TAG_MOUSE_MOVE, 0);
        if (ap_over) return 1;
        ap_over = over;
        send(CP_TAG_MOUSE_DOWN, (uint8_t)button);
        send(CP_TAG_MOUSE_UP, (uint8_t)button);
        printf("%d\\n", opened);
    }
    return 0;
}
"""
)
LEFT, RIGHT = 2, 3
cases = {  # on, swapped, a server is open, over the account, button: the button Phoenix gets, opened
    (1, 0, 1, 1, RIGHT): (RIGHT, 1),
    (1, 0, 1, 1, LEFT): (LEFT, 0),
    (1, 0, 0, 1, RIGHT): (RIGHT, 0),
    (1, 0, 1, 0, RIGHT): (RIGHT, 0),
    (0, 0, 1, 1, RIGHT): (RIGHT, 0),
    (1, 1, 1, 1, LEFT): (RIGHT, 1),
    (1, 1, 1, 1, RIGHT): (LEFT, 0),
    (1, 1, 0, 1, LEFT): (LEFT, 0),
    (1, 1, 1, 0, LEFT): (LEFT, 0),
    (0, 1, 1, 1, LEFT): (LEFT, 0),
}
out = run(code, stdin="".join(" ".join(map(str, c)) + "\n" for c in cases))
if out is not None:
    want = [f"0 {button} {button} {opened}" for button, opened in cases.values()]
    assert out.splitlines() == want, out
print("AccountPanelServerProfile ok")
