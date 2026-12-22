# SPDX-License-Identifier: GPL-3.0-or-later

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from native_c import run

SRC = (ROOT / "preload" / "core" / "hosts.h").read_text(encoding="utf-8")
THROUGH = [
    "discord.com",
    "DISCORD.com",
    "ptb.discord.com",
    "canary.discord.com",
    "gateway.discord.gg",
    "gateway-us-east1-b.discord.gg",
    "Gateway-eu.Discord.GG",
]
DIRECT = [
    "media.discordapp.net",
    "discord.gg",
    "gateway.discord.gg.example",
    "xgateway-us.discord.gg",
    "status.discord.com",
    "gateway",
    ".discord.gg",
    "",
    "images-ext-1.discordapp.net",
]


def test_hosts():
    code = (
        "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <strings.h>\n"
        + r"""
static int cdn_on(void) { const char *c = getenv("ONCORD_CDN"); return !(c && strcmp(c, "0") == 0); }
#define HOST_EQ(a, b) (strcasecmp(a, b) == 0)
#define HOST_PREFIX(a, b, n) (strncasecmp(a, b, n) == 0)
#define HOST_CDN_ON cdn_on()
"""
        + SRC
        + r"""
int main(int argc, char **argv) {
    if (argv[1][0] == '0') setenv("ONCORD_CDN", "0", 1);
    printf("%d", is_hooked_host(NULL));
    for (int i = 2; i < argc; i++) printf("%d", is_hooked_host(argv[i]));
    return 0;
}
"""
    )
    hosts = THROUGH + DIRECT + ["cdn.discordapp.com"]
    out = run(code, "1", *hosts)
    if out is None:
        print("hosts: no C compiler, skipped")
        return
    assert out == "0" + "1" * len(THROUGH) + "0" * len(DIRECT) + "1", out
    assert run(code, "0", *hosts) == "0" + "1" * len(THROUGH) + "0" * len(DIRECT) + "0"
    print("hosts ok")


if __name__ == "__main__":
    test_hosts()
