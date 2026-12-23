# SPDX-License-Identifier: GPL-3.0-or-later
"""Blocks Discord's analytics and metrics.

Analytics are {"events": [{"type", "properties"}]} posted to /science. With allowBadgeTracking the events that badges
count stay in: games, and your own streams. Crash reports sent straight
to sentry.io don't pass oncord's proxy, so they can't be stopped here.
"""

import re

from oncord_api import block, define_settings, json_body, set_json_body

NAME = "NoTrack"
DESCRIPTION = "Keeps usage data from reaching Discord"
CATEGORY = "Privacy"
ENABLED_BY_DEFAULT = True

SETTINGS = define_settings(
    NAME,
    {
        "disableAnalytics": {
            "type": "bool",
            "label": "Block analytics",
            "description": "Stops usage data and metrics from reaching Discord, but not crash reports",
            "default": True,
        },
        "allowBadgeTracking": {
            "type": "bool",
            "label": "Allow badge progress",
            "description": "Lets through the few events that count towards badges",
            "default": True,
        },
    },
)

SCIENCE = re.compile(r"^/(science|track)/?$")
METRICS = re.compile(r"^/metrics(/|$)")
SENTRY_PATH = re.compile(r"^/error-reporting-proxy(/|$)")

GAME_EVENTS = {"launch_game", "running_game_heartbeat"}
STREAM_EVENTS = {"media_session_joined", "video_stream_started", "video_stream_ended"}


def is_badge_event(type_, properties):
    if type_ in GAME_EVENTS:
        return True
    return (
        type_ in STREAM_EVENTS
        and isinstance(properties, dict)
        and properties.get("context") == "stream"
        and properties.get("participant_type") != "receiver"
    )


def on_request(req):
    if not SETTINGS.store.disableAnalytics:
        return None
    path = req.oncord_path
    if SENTRY_PATH.match(path):
        return block(204)
    if req.method != "POST":
        return None
    if METRICS.match(path):
        return block(204)
    if not SCIENCE.match(path):
        return None
    if not SETTINGS.store.allowBadgeTracking:
        return block(204)
    body = json_body(req)
    if not isinstance(body, dict) or not isinstance(body.get("events"), list):
        return block(204)
    keep = [e for e in body["events"] if isinstance(e, dict) and is_badge_event(e.get("type"), e.get("properties"))]
    if not keep:
        return block(204)
    if len(keep) != len(body["events"]):
        body["events"] = keep
        set_json_body(req, body)
    return None


def on_cdn(req):
    """Gets every request to a host other than discord.com."""
    host = req.host.lower()
    if SETTINGS.store.disableAnalytics and (host == "sentry.io" or host.endswith(".sentry.io")):
        return block(200, {})
    return None
