# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks whether data from Discord has the shape it is documented to have.

Plugins don't check every field. When one raises, plugin_loader asks misfit() whether the data was to blame:
then the event is skipped instead of logged as a plugin crash.
"""

_TEXT = (str,)
_ID = (str, int)
_NUMBER = (int, float)
_OBJECT = (dict,)

# field -> its type when it isn't missing or null
FIELDS = {
    **dict.fromkeys(
        (
            "id",
            "channel_id",
            "guild_id",
            "user_id",
            "message_id",
            "parent_id",
            "role_id",
            "owner_id",
            "last_message_id",
            "session_id",
            "status",
        ),
        _ID,
    ),
    **dict.fromkeys(
        ("content", "username", "global_name", "name", "nick", "nickname", "url", "filename", "pronouns", "bio"), _TEXT
    ),
    **dict.fromkeys(("flags", "mention_count"), _NUMBER),
    **dict.fromkeys(
        (
            "user",
            "author",
            "member",
            "guild_member",
            "user_profile",
            "guild_member_profile",
            "emoji",
            "client_status",
            "client_info",
            "provider",
            "request",
            "message_reference",
            "referenced_message",
            "role",
            "properties",
            "timestamps",
            "video",
        ),
        _OBJECT,
    ),
    "features": (list,),
}
# lists of objects; in "resolved" some of these are tables by id instead
OBJECT_LISTS = {
    "activities",
    "attachments",
    "channel_overrides",
    "channels",
    "embeds",
    "guilds",
    "members",
    "mentions",
    "merged_members",
    "messages",
    "presences",
    "private_channels",
    "reactions",
    "recipients",
    "relationships",
    "roles",
    "sessions",
    "threads",
    "users",
    "voice_states",
}
_LISTS_IN_LISTS = {"messages", "merged_members", "guilds"}  # a search answer's messages; one list per server
# ids in some places (a member's roles), objects in others (a server's roles)
_ITEMS_ARE_IDS = {"ids", "recipient_ids", "ringing", "roles", "users"}


def misfit(data):
    """What is wrong with data, in a few words, or None."""
    if data is None or not isinstance(data, (dict, list)):
        return "the data is " + _kind(data)
    todo = [("the list", data)]
    while todo:
        name, node = todo.pop()
        if isinstance(node, list):
            for item in node:
                if not isinstance(item, dict) and not (isinstance(item, list) and name in _LISTS_IN_LISTS):
                    return f"{name} has {_kind(item)} in it"
                todo.append((name, item))
            continue
        for key, value in node.items():
            if value is None:
                continue
            if key in OBJECT_LISTS or key in _ITEMS_ARE_IDS:
                if isinstance(value, dict) and all(isinstance(v, dict) for v in value.values()):
                    todo += [(key, v) for v in value.values()]
                    continue
                if not isinstance(value, list):
                    return f"{key} is {_kind(value)}"
                if key in _ITEMS_ARE_IDS and all(isinstance(i, _ID) and not isinstance(i, bool) for i in value):
                    continue
                todo.append((key, value))
            elif key in FIELDS and (not isinstance(value, FIELDS[key]) or isinstance(value, bool)):
                return f"{key} is {_kind(value)}"
            elif isinstance(value, dict):
                todo.append((key, value))
            elif isinstance(value, list):
                todo += [(key, item) for item in value if isinstance(item, (dict, list))]
    return None


def fits(data, *names):
    """Do these fields of data have the right type, or are they missing? For plugins that store what they
    get."""
    return isinstance(data, dict) and misfit({name: data.get(name) for name in names}) is None


def _kind(value):
    return {dict: "an object", list: "a list", str: "text", bool: "a yes-no value", type(None): "nothing"}.get(
        type(value), "a number"
    )
