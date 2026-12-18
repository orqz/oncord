import re

from oncord_api import block

NAME = "NoTrack"
DESCRIPTION = "Block Discord analytics (science + metrics)"

TRACKING = re.compile(r"^/(science|metrics)(/|$)")


def on_request(req):
    if req.method == "POST" and TRACKING.match(req.oncord_path):
        return block(204)
