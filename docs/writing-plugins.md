# Writing a plugin

## Your first plugin

A plugin is a folder with a file `plugin.py`. Your own go in the `plugins` folder beside oncord's settings, which no update,
reinstall or version switch touches:

| | |
|---|---|
| Linux, macOS | `~/.config/oncord/plugins/` (Linux: in `$XDG_CONFIG_HOME/oncord/`, if you set that) |
| Windows | `%USERPROFILE%\.config\oncord\plugins\` |

1. In Discord, open **Settings → oncord → Plugins** and press **Open Plugins Folder**. It makes the folder if there is none.
2. Make a folder `my_first` in it, and in that a text file `plugin.py`:

```python
from oncord_api import message_menu, outgoing_message, set_json_body

NAME = "MyFirst"
DESCRIPTION = "Turns (shrug) into a shrug and shows message IDs"


def on_request(req):
    message = outgoing_message(req)
    if message and "(shrug)" in (message.get("content") or ""):
        message["content"] = message["content"].replace("(shrug)", "¯\\_(ツ)_/¯")
        set_json_body(req, message)


def show_id(channel_id, message_id):
    return f"This message has the ID {message_id}"  # a text that is returned shows as a notice


message_menu(NAME, "id", "Show ID", show_id)
```

3. It shows up under **Your plugins** after a second or two, switched off. The first time, read what is written there and
   press **I Understand**. Then switch it on.
4. Send a message with `(shrug)` to a friend or a server of your own, and right-click any message: **oncord ▸ Show ID**.

A plugin is a program with full access to your PC and your Discord account, and oncord doesn't check it. Never switch on one
that you haven't written or understood. Nothing in the folder runs before you switch it on; oncord only reads its name and texts.
It never downloads plugins either.

### Testing it

- Save `plugin.py` while it's on and it loads again, without a restart. A notice in Discord says so, or what is wrong.
- What Discord has already loaded stays as it was. If you change `on_dispatch`, `on_response` or `on_cdn`, restart Discord to
  see the change in messages and lists that are already open.
- A thread you started runs on in the old copy after a reload. The plugin's card then says that Discord needs a restart.
- Mistakes show on the card, with the line. The full error is in `oncord.log` (**Logs Folder**). To write something there
  yourself: `from logs import log`, then `log.info("got here")`.
- A hook that takes longer than 3 seconds is stopped and the plugin switched off, because Discord waits for it. So is a plugin
  with 20 errors in 5 minutes. Switch it on again to give it another try.
- If oncord itself stops twice within a minute of its start, all your own plugins are switched off.

### What is different from oncord's own plugins

- Only Python. A `native.c` has to be built into oncord, so it's left out there. The rest of the plugin works.
- Only Python's own modules and what oncord brings, such as `mitmproxy`. There is no `pip install`.
- One file. Put data files beside it and find them with `Path(__file__).parent`.
- `NAME` can have letters, digits, `-` and `_`. A name that one of oncord's plugins has is taken.
- Its hooks change a copy of Discord's data, which counts only if you return `True`.
- A backup has its settings, but not the plugin, nor whether it's on. If the plugin has settings on this PC already, a restore
  leaves them alone.
- If you take its folder away and put it back, it's off again.

To work on oncord itself, or to share a plugin with everyone, use a git checkout ([CONTRIBUTING.md](../CONTRIBUTING.md)) and put the
folder in its `plugins/`. It needs a few more things there, such as a `CATEGORY`.

## The hooks

```python
from oncord_api import DROP, block

NAME = "MyPlugin"
DESCRIPTION = "Hides messages that say hello"
CATEGORY = "Chat"
EVENTS = ("MESSAGE_CREATE",)    # what on_dispatch gets


def on_request(req):            # every HTTP request to discord.com
    # req.method, req.oncord_path ("/channels/123/messages"), req.headers
    return None                 # or block() to stop it


def on_response(req, data):     # the JSON Discord answered
    return False                # or edit `data` in place and return True


def on_dispatch(event, data):   # the gateway events in EVENTS
    return False                # or edit `data` and return True, or return DROP to hide it
```

All of them are optional. The other hooks:

| | |
|---|---|
| `on_send(op, d)` | a gateway message from Phoenix; op 3 is your presence. `DROP` keeps it from Discord |
| `on_cdn(req)` | a request for a picture; return an `http.Response` to answer it yourself. Addresses below `/oncord/` never go to Discord, so use those for your own |
| `on_resend(event, data)` | an event a plugin sends Phoenix again, for plugins that change how messages or people look |
| `on_save(req)` | every POST, PUT and PATCH to discord.com, also while the plugin is off. Take what the plugin only showed out of it, with `drop_ours(req, {field: values})`: Phoenix keeps showing it, and a form sends back what it was filled with. When something was typed on to it, `ask_if_left(req, field, ours, text)` refuses the save once and says why. `return block()` keeps the whole save from Discord |
| `on_switch(on)` | the plugin was switched. When off, send back the real values of anything Phoenix keeps |
| `slash_commands()` | a list of `SlashCommand(name, description, run, options)` for Discord's own "/" list. `run(channel_id, values)` returns a text only you see, `Send(text)` to send it as you, or None. Options come from `slash_option(name, description, kind, required)`; the kinds are text, whole, number, switch and person |
| `on_command(args)` | a click on the plugin's own panel ([native-plugins.md](native-plugins.md#user-panel-rows)) |

In oncord's own `plugins/`, the folder can also have a `test.py` ([CONTRIBUTING.md](../CONTRIBUTING.md#tests)), a `native.c` ([native-plugins.md](native-plugins.md))
and data files. Add a `README.md` only for what the description and settings can't say.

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

The types are `bool`, `select`, `picker`, `string`, `number` and `color` (six hex digits, `"2a1f3d"`; Settings shows a colour picker).
A `picker` is a searchable list with add and remove buttons. Its `options` returns `(value, label, icon url)` triples, and its
value is a comma-separated list of chosen values.
`button` (its `options` are buttons, `on_click` gets the clicked one's value), `info` (only a text) and `add` (a field for something new, which `set` gets) save nothing. For a list
that changes, such as saved commands, `define_settings(NAME, defs, more=fn)`: see `core/plugin_settings.py`.
They show up in Settings by themselves. In a port, use Vencord's setting names and defaults, and your own words.

## Optional lines

| | |
|---|---|
| `EVENTS = ("MESSAGE_CREATE",)` | the only events `on_dispatch` gets. Without it, it gets all of them. Discord sends far more presence and typing events than anything else, so always add it |
| `RESTART_NEEDED = False` | whether switching it needs a restart. Without it, oncord guesses: yes with `on_dispatch`, `on_response` or `on_cdn`, since Phoenix keeps what it has loaded, and yes without any hook |
| `ENABLED_BY_DEFAULT = True` | starts on. Only for what the [rules](../CONTRIBUTING.md#rules-for-plugins) name |
| `HOW = "Right-click a server, then oncord"` | for a plugin that shows nothing by itself: where people find it. Settings adds it to its description. One with menu entries that also shows something by itself says `HOW = None` |
| `SETUP = "pick a colour in its settings"` | for a plugin that does nothing until you give it something. Settings adds "To start, ..." to its description |
| `RISK = "Sends Discord requests by itself"` | for a plugin with a real risk: one that gets round something Discord sells or limits, shows what Discord hides, often sends requests by itself, sends things that aren't true, or takes a protection away. One short sentence of at most 90 characters that starts with what it does and says the reason. Settings shows it in red and asks before the plugin goes on. |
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
| `outside_code(text, change)` | change a text, but not the code in it |
| `theirs(message)` | is it someone else's? Leave the user's own messages and profile as they are: an edit would post what you showed |
| `messages_in(event, data)`, `top_messages(data)` | the messages in an event or an answer |
| `watch_messages(note)`, `hide_fields(*keys)` | ready-made hooks: show every message to a function, empty some fields everywhere |
| `walk(data, fn)`, `users_in(data)` | every dict or user inside something |
| `fetch_message(channel, message)` | one message, or what went wrong |
| `is_mine(id)`, `someone_else(id)` | two accounts can be connected, and `my_id()` is only the last one. Check `someone_else()` before you change how anyone looks |
| `this_account()` | the account whose event, request or click this is, or None if it isn't certain |
| `in_front()` | is that the account on the screen of its Discord? None if it isn't certain. After a switch, `on_send` gets the last presence of each once more |
| `introduce(users)` | makes Phoenix know people, so a card or mention of them has a name |
| `created_ms(id)`, `new_id()`, `id_number(id)` | ids: when made, a new one, comparing |
| `default_avatar(user_id)`, `CDN` | pictures |
| `Recent(keep)`, `Lookups(lock)`, `OpenedChannel()` | a dict of the newest things, a queue of things to look up, the channel you're in |
| `OpenLookups(NAME, lock)` | the same queue for things in messages, each looked up only while its channel is open. Use it for anything a message makes you ask for |
| `MessageCopies(lock)` | messages to send to Phoenix again later, kept up to date |
| `give_back.GiveBack()` | for a message you change so that it doesn't ping: gives it back what Discord sent a moment later, also if the connection breaks |
| `download(url)` | a file from another service |
| `upload(url, path, size)` | a file to an upload address Discord gave, without your login. `through=` changes it on the way |
| `names_to_send(names)` | the names for files you upload: AnonymiseFileNames' while that is on |
| `message_menu`, `user_menu`, `server_menu`, `role_menu`, `group_menu`, `channel_menu` | an entry in a right-click menu: `message_menu(NAME, "copy", "Copy It", on_click)`. The first entry in a channel's menu shows after a restart of Discord |
| `picture_menu`, `emoji_menu`, `text_menu` | the same for what was right-clicked in a message; the handler gets it as its third argument |
| `message_button` | a button over a message: `message_button(NAME, "copy", "Copy It", on_click, icon="Copy")`. `when=`, `needs_send=`, `own_label=` with `button_name()`: see `core/menus.py` |
| `message_note(NAME, message, text, foot)` | a text under a message; False if this Phoenix can't show it |
| `message_hover` | runs when the mouse rests on a message, for lookups nobody should wait for. It's no click, so it can only read, within the limits of automatic requests |
| `ask_menu`, `Ask` | the same for something big: the first click asks, a second entry does it: `ask_menu("server", NAME, "wipe", "Wipe It", lambda gid: Ask("Wipe it all?", "Yes, Wipe It", lambda: wipe(gid)))` |
| `notify(text, seconds=20)`, `local_message(channel, text)` | a banner, `seconds` is optional; a message only you see |
| `copy_text(text)`, `open_link(url)` | the clipboard, the browser |
| `config(NAME)`, `save_config(NAME, dict)`, `data_dir()`, `cache_dir()` | your own data |
| `save_keys(NAME, {"key": value})` | the same for a few keys: the others stay, also if a setting is changed at that moment |

`account`, `chat_rows`, `give_back`, `pictures` and `role_info` are imported by their own name. Code that two plugins need goes in `core/`.

Fields may be missing or null: write `data.get("embeds") or []`. You don't have to check types beyond that. If Discord sends
something odd, oncord skips the event and logs what was wrong.
