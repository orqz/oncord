import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from oncord_api import outgoing_message, set_json_body

NAME = "ClearURLs"
DESCRIPTION = "Remove tracking parameters (utm, si, fbclid...) from links you send"
ENABLED_BY_DEFAULT = False

URL = re.compile(r"https?://[^\s<>()\[\]]+")
ANYWHERE = re.compile(r"^(utm_\w+|fbclid|gclid|dclid|gbraid|wbraid|msclkid|yclid|mc_cid|mc_eid|"
                      r"_hsenc|_hsmi|igshid|igsh|srsltid|ref_src|ref_url|mkt_tok|oly_\w+|vero_\w+)$", re.I)
PER_SITE = {
    "youtube.com": {"si", "pp", "feature"}, "youtu.be": {"si", "feature"},
    "spotify.com": {"si", "context", "nd"}, "x.com": {"s", "t"}, "twitter.com": {"s", "t"},
    "instagram.com": {"igsh", "img_index"}, "tiktok.com": {"_r", "_t", "is_from_webapp", "sender_device"},
    "reddit.com": {"share_id", "utm_name"}, "amazon.com": {"ref", "pd_rd_r", "pd_rd_w", "pf_rd_r", "pf_rd_p"},
}


def site_params(host):
    host = host.lower()
    for site, params in PER_SITE.items():
        if host == site or host.endswith("." + site):
            return params
    return set()


def clean(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if not parts.query:
        return url
    extra = site_params(parts.hostname or "")
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if not ANYWHERE.match(k) and k not in extra]
    return urlunsplit(parts._replace(query=urlencode(kept, doseq=True)))


def clean_text(text):
    return URL.sub(lambda m: clean(m.group(0)), text)


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str):
        new = clean_text(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)
