# SPDX-License-Identifier: GPL-3.0-or-later
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tests"))
from parity_common import ME, P, answer, dispatch, notes, send, sent, set_setting, turn_on  # noqa: F401

N = "ClearURLs"
pl = P[N]
turn_on(N)
MSG = "/api/v9/channels/9/messages"

assert pl.DESCRIPTION
assert not hasattr(pl, "download"), "the rules come with oncord, never from the network"


def out(text, method="POST", path=MSG):
    _, b = send(method, path, {"content": text})
    return b["content"]


# the amazon provider's rules drop the tracking parameters, its /ref= raw rule that path segment
before = (
    "https://www.amazon.de/dp/B0OCRD1234/ref=oncord_test_7?crid=QWERTY42&keywords=green+tea"
    "&qid=1766300000&sprefix=green&pd_rd_r=00000000-aaaa-bbbb-cccc-111111111111&pf_rd_p=demo&th=1"
)
assert out(before) == "https://www.amazon.de/dp/B0OCRD1234", out(before)
# parameters the rules don't know stay
assert out("https://www.amazon.de/dp/B0OCRD1234?psc=1&qid=5") == "https://www.amazon.de/dp/B0OCRD1234?psc=1"

# global rules apply on any site, and to edits
assert out("see https://shop.com/p?id=5&utm_source=nl&fbclid=1 now") == "see https://shop.com/p?id=5 now"
assert out("https://shop.com/p?utm_campaign=x&a=b", "PATCH", MSG + "/77") == "https://shop.com/p?a=b"
# a link ends before trailing punctuation / ) / ] / | / quotes
assert out("(https://shop.com/p?a=1&gclid=2).") == "(https://shop.com/p?a=1)."
assert (
    out("[x](https://shop.com/?utm_medium=e), 'https://shop.com/?fbclid=1'")
    == "[x](https://shop.com/), 'https://shop.com/'"
)
assert out("<https://shop.com/?fbclid=1>") == "<https://shop.com/>"
# a rule is for the whole name, ignoring case: amazon's "th" and "qid" aren't in "path" and "myqid"
assert out("https://shop.com/?UTM_Source=1&%66bclid=2&k=v") == "https://shop.com/?k=v"
assert out("https://www.amazon.de/s?path=1&th=1&myqid=2") == "https://www.amazon.de/s?path=1&myqid=2"
# nothing to remove: left exactly as typed
for same in ("https://Shop.com/ref=abc", "https://Shop.com?a=%7e~&&b#x?fbclid=1", "https://shop.com/?", "https://)"):
    assert out(same) == same, same
# raw rules work without parameters too
assert out("https://www.amazon.com/dp/X/ref=abc") == "https://www.amazon.com/dp/X"
assert out("no links here") == "no links here"
# site providers
assert out("https://youtu.be/abc?si=TRACK&t=10") == "https://youtu.be/abc?t=10"
assert out("https://x.com/a/status/1?s=20&t=xx") == "https://x.com/a/status/1"
assert out("https://open.spotify.com/track/1?si=abc") == "https://open.spotify.com/track/1"
# exceptions skip a provider
assert out("https://accounts.google.com/o?utm_source=x") == "https://accounts.google.com/o?utm_source=x"
# what stays isn't encoded again, and fragments stay
assert out("https://shop.com/p?q=a+b&fbclid=1#top") == "https://shop.com/p?q=a+b#top"
assert out("https://Shop.com?q=a%20b~&fbclid=1&e=") == "https://Shop.com?q=a%20b~&e="
assert out("https://shop.com?fbclid=1") == "https://shop.com"

# a ruleset in data.min.json's format
assert pl.load_rules(
    {
        "providers": {
            "ex": {
                "urlPattern": r"^https?:\/\/(?:[a-z0-9-]+\.)*?example\.com",
                "completeProvider": False,
                "rules": ["track(?:er)?", "(", 5],
                "rawRules": [r"\/promo\/[0-9]+"],
                "exceptions": [r"^https?:\/\/example\.com\/keep"],
            },
            "bad": {"urlPattern": "("},
        }
    }
)
assert [p.name for p in pl.providers] == ["ex"]
assert out("https://a.example.com/promo/12/x?track=1&tracker=2&ok=3") == "https://a.example.com/x?ok=3"
assert out("https://example.com/keep?track=1") == "https://example.com/keep?track=1"
assert out("https://shop.com/?utm_source=1") == "https://shop.com/?utm_source=1", "only the loaded providers"
for useless in ({}, None, [], {"providers": []}, {"providers": {"x": 1}}):
    assert not pl.load_rules(useless) and [p.name for p in pl.providers] == ["ex"], "the old rules stay"
pl.load_rules(json.loads(pl.RULES.read_text(encoding="utf-8")))

# no bundled pattern may hang on a long link (4000 characters is Discord's limit)
start = time.monotonic()
for site in ("https://a.com/", "https://www.google.com/search?", "https://www.amazon.com/", "https://"):
    for piece in ("a", "a.", "/", "&a=", "-", "%2F", "ref="):
        pl.clean_text((site + piece * 4000)[:4000])
assert time.monotonic() - start < 5, time.monotonic() - start

turn_on()
assert out("https://shop.com/?utm_source=1") == "https://shop.com/?utm_source=1", "off: unchanged"
print("ClearURLs parity ok")
