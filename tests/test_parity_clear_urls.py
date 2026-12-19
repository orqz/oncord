import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parity_common import P, ME, sent, notes, turn_on, set_setting, send, answer, dispatch  # noqa: F401

N = "ClearURLs"
pl = P[N]
turn_on(N)
MSG = "/api/v9/channels/9/messages"

assert pl.DESCRIPTION == "Automatically removes tracking elements from URLs you send"
assert pl.CLEAR_URLS_JSON_URL == "https://raw.githubusercontent.com/ClearURLs/Rules/master/data.min.json"
assert pl.OFFLINE, "tests never download the ruleset"


def boom():
    raise AssertionError("network used in a test")


pl._download = boom


def out(text, method="POST", path=MSG):
    _, b = send(method, path, {"content": text})
    return b["content"]


before = ("https://www.amazon.com/dp/exampleProduct/ref=sxin_0_pb?__mk_de_DE=ÅMÅŽÕÑ&keywords=tea&pd_rd_i=exampleProduct"
          "&pd_rd_r=8d39e4cd-1e4f-43db-b6e7-72e969a84aa5&pd_rd_w=1pcKM&pd_rd_wg=hYrNl&pf_rd_p=50bbfd25-5ef7-41a2-68d6-74d854b30e30"
          "&pf_rd_r=0GMWD0YYKA7XFGX55ADP&qid=1517757263&rnid=2914120011")
assert out(before) == "https://www.amazon.com/dp/exampleProduct", out(before)

assert out("see https://shop.com/p?id=5&utm_source=nl&fbclid=1 now") == "see https://shop.com/p?id=5 now"
assert out("https://shop.com/p?utm_campaign=x&a=b", "PATCH", MSG + "/77") == "https://shop.com/p?a=b"
assert out("(https://shop.com/p?a=1&gclid=2).") == "(https://shop.com/p?a=1)."
assert out("[x](https://shop.com/?utm_medium=e), 'https://shop.com/?fbclid=1'") == "[x](https://shop.com/), 'https://shop.com/'"
assert out("<https://shop.com/?fbclid=1>") == "<https://shop.com/>"
assert out("https://shop.com/?UTM_Source=1&my_fbclid_x=2&k=v") == "https://shop.com/?k=v"
assert out("https://Shop.com/ref=abc") == "https://Shop.com/ref=abc"
assert out("https://www.amazon.com/dp/X/ref=abc") == "https://www.amazon.com/dp/X/ref=abc"
assert out("no links here") == "no links here"
# site providers
assert out("https://youtu.be/abc?si=TRACK&t=10") == "https://youtu.be/abc?t=10"
assert out("https://x.com/a/status/1?s=20&t=xx") == "https://x.com/a/status/1"
assert out("https://open.spotify.com/track/1?si=abc") == "https://open.spotify.com/track/1"
# exceptions skip a provider
assert out("https://accounts.google.com/o?utm_source=x") == "https://accounts.google.com/o?utm_source=x"
assert out("https://shop.com/p?q=a+b&fbclid=1#top") == "https://shop.com/p?q=a+b#top"
assert out("https://shop.com?fbclid=1") == "https://shop.com/"

assert pl.create_rules({"providers": {
    "ex": {"urlPattern": r"^https?:\/\/(?:[a-z0-9-]+\.)*?example\.com", "completeProvider": False,
           "rules": ["track"], "rawRules": [r"\/promo\/[0-9]+"], "exceptions": [r"^https?:\/\/example\.com\/keep"]},
    "bad": {"urlPattern": "("}}})
assert [r[0] for r in pl.rules] == ["ex"]
assert out("https://a.example.com/promo/12/x?track=1&tracker=2&ok=3") == "https://a.example.com/x?ok=3"
assert out("https://example.com/keep?track=1") == "https://example.com/keep?track=1"
assert out("https://shop.com/?utm_source=1") == "https://shop.com/?utm_source=1", "only the loaded providers"
assert not pl.create_rules({}) and [r[0] for r in pl.rules] == ["ex"], "an empty download keeps the old rules"
pl.create_rules(pl.FALLBACK)

turn_on()
assert out("https://shop.com/?utm_source=1") == "https://shop.com/?utm_source=1", "off: unchanged"
print("ClearURLs parity ok")
