# SPDX-License-Identifier: GPL-3.0-or-later
"""Your own account, as Discord's READY describes it."""

me = {"id": "0", "username": "you", "discriminator": "0", "avatar": None}


def on_ready(d):
    if isinstance(d, dict) and isinstance(d.get("user"), dict):
        me.update({k: d["user"].get(k) for k in ("id", "username", "global_name", "discriminator", "avatar")})


def my_id():
    """Your user id, or None while Discord hasn't said it."""
    return me["id"] if me["id"] != "0" else None
