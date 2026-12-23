# Writing a plugin

Make a folder `plugins/my_plugin/` with a `plugin.py`:

```python
from oncord_api import DROP, block

NAME = "MyPlugin"
DESCRIPTION = "Hides messages that say hello"
CATEGORY = "Chat"


def on_request(req):            # every HTTP request to discord.com
    # req.method, req.oncord_path ("/channels/123/messages"), req.headers
    return None                 # or block() to stop it


def on_response(req, data):     # the JSON Discord answered
    return False                # or edit `data` in place and return True


def on_dispatch(event, data):   # every gateway event, such as "MESSAGE_CREATE"
    return False                # or edit `data` and return True, or return DROP to hide it
```

All of them are optional. The other hooks:

| | |
|---|---|
| `on_send(op, d)` | a gateway message from Phoenix; op 3 is your presence. `DROP` keeps it from Discord |
| `on_cdn(req)` | a request for a picture; return an `http.Response` to answer it yourself. Addresses below `/oncord/` never go to Discord, so use those for your own |
| `on_resend(event, data)` | an event a plugin sends Phoenix again, for plugins that change how messages or people look |
| `on_switch(on)` | the plugin was switched. When off, send back the real values of anything Phoenix keeps |
| `on_command(args)` | a click on the plugin's own panel ([native-plugins.md](native-plugins.md#user-panel-rows)) |

In the folder you can also have a `test.py` ([CONTRIBUTING.md](../CONTRIBUTING.md#tests)), a `native.c` ([native-plugins.md](native-plugins.md))
and data files. Add a `README.md` only for what the description and settings can't say. A single file `plugins/my_plugin.py`
works too. Keep your own plugins in a git checkout: an update replaces the whole `plugins` folder of an installed oncord.

## Names and descriptions

- `NAME` is the key in settings.json, so it never changes.
- `CATEGORY` is Chat, Appearance, Privacy, Voice, Servers & Members, Profiles, Utility or Developer.
- `DESCRIPTION` is one plain sentence without a full stop, at most 80 characters: what you get, not how it works.
- `LABEL` is the shown name, only when splitting `NAME` into words isn't good enough. Different words than the name's go in
  `RENAMED` in tests/test_plugin_texts.py.

A setting's description follows the same rules, with 90 characters. `tests/test_plugin_texts.py` checks all of this.

## Settings

```python
from oncord_api import define_settings

SETTINGS = define_settings(NAME, {
    "logEdits": {"type": "bool", "label": "Keep edits", "description": "Remembers the earlier text of edited messages", "default": True},
    "deleteStyle": {"type": "select", "label": "Delete style", "description": "The style of deleted messages",
                    "default": "text", "options": [("text", "Red text"), ("overlay", "Red overlay")]},
})

if SETTINGS.store.logEdits: ...
```

The types are `bool`, `select`, `string`, `number` and `color` (six hex digits, `"2a1f3d"`; Settings shows a colour picker).
`button` (its `options` are buttons, `on_click` gets the clicked one's value) `info` (only a text) and `add` (a field for something new, which `set` gets) save nothing. For a list
that changes, such as saved commands, `define_settings(NAME, defs, more=fn)`: see `core/plugin_settings.py`.
They show up in Settings by themselves. In a port, use Vencord's setting names and defaults, and your own words.

## Optional lines

| | |
|---|---|
| `EVENTS = ("MESSAGE_CREATE",)` | the only events `on_dispatch` gets. Without it, oncord reads the start of `on_dispatch` to see which ones it ignores, so test the event's name first |
| `RESTART_NEEDED = False` | whether switching it needs a restart. Without it, oncord guesses: yes with `on_dispatch`, `on_response` or `on_cdn`, since Phoenix keeps what it has loaded, and yes without any hook |
| `ENABLED_BY_DEFAULT = True` | starts on. Only for what the [rules](../CONTRIBUTING.md#rules-for-plugins) name |
| `HOW = "Right-click a server, then oncord"` | for a plugin that shows nothing by itself: where people find it. Settings adds it to its description. One with menu entries that also shows something by itself says `HOW = None` |
| `SETUP = "pick a colour in its settings"` | for a plugin that does nothing until you give it something. Settings adds "To start, ..." to its description |
| `RUN_FIRST = True` | its hooks run before all others: it reads what Discord sent, not what a plugin made of it |
| `RUN_LAST = True` | its hooks run after all others |
| `PARTLY_NATIVE = True` | beside `NATIVE = True`: it still does its main job when its native part doesn't fit a new Phoenix |
| `SYSTEMS = ("linux",)` | the only systems it can work on: `linux`, `windows`, `mac` |

## Talking to Discord

Requests go through `api(method, path, body)` and nothing else. It keeps them few and refuses automatic writes; read
[discord-requests.md](discord-requests.md) before you use it. Something that changes an account or a server must come from
a click or a setting. Wrap a thread that a click starts in `user_action(fn)`.

Often you don't need a request:

- `oncord_guilds` knows servers, channels, roles and voice states: `guild(id)`, `channel(id)`, `member_roles(id)` and more.
  Don't read them from READY, which is incomplete. `ask=True` fetches what's missing; never do that on the gateway's thread.
- `find_user(id)` knows everyone the proxy has seen.

Never block a hook. If an answer needs something slow, return `later(work)` from `on_request`, `on_response` or `on_cdn`:
only that request waits while `work()` runs in a thread. Pins and search results don't take a later `MESSAGE_UPDATE`, so a
plugin that looks things up holds those answers with `hold()`, 1.5 s at most.

From `on_dispatch`, `later(work)` holds that event. Later events of the same channel wait behind it, so the order stays.
After 2 seconds it goes on as it is. Use it only for what a `MESSAGE_UPDATE` can't add afterwards, as ValidReply does: a
second at most, and only when there is something to look up.

## Helpers

All from `oncord_api`. Look here first:

| | |
|---|---|
| `outgoing_message(req)`, `set_json_body(req, body)` | change a message you send |
| `messages_in(event, data)`, `top_messages(data)` | the messages in an event or an answer |
| `watch_messages(note)`, `hide_fields(*keys)` | ready-made hooks: show every message to a function, empty some fields everywhere |
| `walk(data, fn)`, `users_in(data)` | every dict or user inside something |
| `fetch_message(channel, message)` | one message, or what went wrong |
| `created_ms(id)`, `new_id()`, `id_number(id)` | ids: when made, a new one, comparing |
| `default_avatar(user_id)`, `CDN` | pictures |
| `Recent(keep)`, `Lookups(lock)`, `OpenedChannel()` | a dict of the newest things, a queue of things to look up, the channel you're in |
| `OpenLookups(NAME, lock)` | the same queue for things in messages, each looked up only while its channel is open. Use it for anything a message makes you ask for |
| `MessageCopies(lock)` | messages to send to Phoenix again later, kept up to date |
| `download(url)` | a file from another service |
| `upload(url, path, size)` | a file to an upload address Discord gave, without your login |
| `message_menu`, `user_menu`, `server_menu`, `role_menu`, `group_menu` | an entry in a right-click menu: `message_menu(NAME, "copy", "Copy It", on_click)` |
| `picture_menu`, `emoji_menu`, `text_menu` | the same for what was right-clicked in a message; the handler gets it as its third argument |
| `message_button` | a button over a message: `message_button(NAME, "copy", "Copy It", on_click, icon="Copy")`. `when=`, `needs_send=`, `own_label=` with `button_name()`: see `core/menus.py` |
| `message_note(NAME, message, text, foot)` | a text under a message; False if this Phoenix can't show it |
| `message_hover` | runs when the mouse rests on a message, for lookups nobody should wait for |
| `ask_menu`, `Ask` | the same for something big: the first click asks, a second entry does it: `ask_menu("server", NAME, "wipe", "Wipe It", lambda gid: Ask("Wipe it all?", "Yes, Wipe It", lambda: wipe(gid)))` |
| `notify(text)`, `local_message(channel, text)` | a banner; a message only you see |
| `copy_text(text)`, `open_link(url)` | the clipboard, the browser |
| `config(NAME)`, `save_config(NAME, dict)`, `data_dir()`, `cache_dir()` | your own data |

`account`, `chat_rows`, `pictures` and `role_info` are imported by their own name. Code that two plugins need goes in `core/`.

Fields may be missing or null: write `data.get("embeds") or []`. You don't have to check types beyond that. If Discord sends
something odd, oncord skips the event and logs what was wrong.
