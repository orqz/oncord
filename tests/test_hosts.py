# SPDX-License-Identifier: GPL-3.0-or-later
"""preload/core/hosts.h, compiled as on Linux and macOS: Discord's API, gateways and file server (unless
ONCORD_CDN=0) go through oncord, nothing else."""

import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from mitmproxy.test import tflow, tutils
from native_c import run

import parity_common  # noqa: F401  (loads oncord with temp folders)

import host
import http_traffic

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


def test_the_proxy_takes_the_same_hosts():
    """Everything the hooks send here goes on to Discord, and nothing else does."""

    def asks(name):
        flow = tflow.tflow(req=tutils.treq(host="discord.com", port=443, headers=((b"host", name.encode()),)))
        http_traffic.request(flow)
        return flow.response is None or flow.response.status_code != 403, flow.request.host

    for name in [*THROUGH, "cdn.discordapp.com", "discord.com:443"]:
        assert asks(name) == (True, name.lower().split(":")[0]), name
    for name in [*filter(None, DIRECT), "example.com", "127.0.0.1", "discord.com.example"]:
        assert not asks(name)[0], name
    for name in re.findall(r'"([a-z.]+\.(?:com|gg))"', SRC.split("static int")[0]):  # one added in C only
        assert asks(name)[0], name


def test_own_avatar():
    """The picture next to oncord's messages is answered here; Discord doesn't have it."""
    path = f"/avatars/{host.ONCORD_USER_ID}/{host.ONCORD_AVATAR}.webp?size=80".encode()
    flow = tflow.tflow(req=tutils.treq(path=path, headers=((b"host", b"cdn.discordapp.com"),)))
    http_traffic.request(flow)
    assert flow.response.content == (ROOT / "assets/icon-256.png").read_bytes()
    base, end = re.search(
        r'define OWN_PICTURE\(n\) "(.+)" n "(.+)"', (ROOT / "preload/ui/widgets.c").read_text("utf-8")
    ).groups()
    for n, name in enumerate(host.ONCORD_PICTURES):  # on oncord's page
        path = f"{base}{n:02}{end}".removeprefix("https://cdn.discordapp.com").encode()
        flow = tflow.tflow(req=tutils.treq(path=path, headers=((b"host", b"cdn.discordapp.com"),)))
        http_traffic.request(flow)
        assert flow.response.content == (ROOT / f"assets/page/{name}.webp").read_bytes(), name


def test_banner_moves():
    """The logo on oncord's page has frames to play, and the clouds still cover it at the end of their
    drift."""
    assert (ROOT / "assets/page/logo.webp").read_bytes().count(b"ANMF") > 1
    page = (ROOT / "preload/ui/strip.c").read_text("utf-8")
    height, tiles, turn = (
        float(re.search(rf"#define {name} ([\d.]+)", page)[1]) for name in ("STRIP_HEIGHT", "SKY_CLOUDS", "CLOUDS_TURN")
    )
    assert tiles * height - turn >= 740  # the page's width at most


def test_bunnies():
    """Each bunny the pages name is one of theirs, at the place of its picture, small and moving."""
    strip = (ROOT / "preload/ui/strip.c").read_text("utf-8")
    names = re.findall(r'"(\w+)"', re.search(r"names\[\] = \{(.+?)\}", strip)[1])
    faces = re.search(r"define BUNNY_FACES((?:.*\\\n)+.*)", (ROOT / "preload/ui/widgets.c").read_text("utf-8"))[1]
    places = [int(n) for n in re.findall(r'OWN_PICTURE\("(\d+)"\)', faces)]
    assert [host.ONCORD_PICTURES[n] for n in places] == names, (places, names)
    asked = re.findall(r'(?:view_strip\(|bunny = )"(\w+)"', (ROOT / "preload/ui/page.c").read_text("utf-8"))
    asked += re.findall(r'return "(\w+)", ', (ROOT / "core/updater.py").read_text("utf-8"))
    assert len(asked) > 10 and set(asked) == set(names), (asked, names)
    for name in names:
        data = (ROOT / f"assets/page/{name}.webp").read_bytes()
        assert data.count(b"ANMF") > 10 and len(data) < 120_000, name


def test_skies():
    """Each page's sky and clouds are the ones tools/make-images.py draws."""
    skies = re.search(r"^SKIES = (\{.+?^\})", (ROOT / "tools/make-images.py").read_text("utf-8"), re.M | re.S)[1]
    rows = re.findall(r"\[TAB_\w+\] = \{0x(\w{6})ff, CLOUDS\((.+?)\)", (ROOT / "preload/ui/strip.c").read_text("utf-8"))
    assert len(rows) == 5
    for (sky, places), (page, colours) in zip(rows, ast.literal_eval(skies).items(), strict=True):
        assert f"#{sky}" == colours[0], page
        names = [host.ONCORD_PICTURES[int(n)] for n in re.findall(r"\d+", places)]
        assert names == [f"clouds-{page}-{i}" for i in range(4)], names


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
    test_the_proxy_takes_the_same_hosts()
    test_own_avatar()
    test_banner_moves()
    test_bunnies()
    test_skies()
    test_hosts()
