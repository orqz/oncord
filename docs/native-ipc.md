# The files between the proxy and Phoenix

What oncord draws inside Phoenix talks to the proxy (`core/oncord_native.py`) through plain text files in `~/.config/oncord/`:
UTF-8, one record per line, fields separated by a tab (`⇥` below). The proxy turns tabs and line breaks inside a value into
spaces. "Whole" files are replaced in one step, so a reader never sees half of one.

| File | Written by | Read by |
|---|---|---|
| `native-state.txt` | proxy, whole | the page, and native plugins that have settings |
| `native-requests.txt` | page, appended | proxy, a few times a second; then it's emptied |
| `native-active` | page | proxy: Phoenix's pid, once the page's hooks are in |
| `native-fit.txt` | the native side, whole, at every start of Phoenix | proxy (`core/phoenix_fit.py`): [what fits this Phoenix](#native-fittxt) |
| `native-trying.txt` | the native side, on a Phoenix without tables | itself: starts with places it found that ended within 15 s. After 3 it stops using them; 0: Phoenix ran well with them |
| `native-ready` | proxy, once `native-state.txt` is its own | launchers: they delete it, start a proxy and wait for it (at most 10 s) before opening Discord, as mitmproxy opens its port before the addon has loaded |
| `native-message-menu.txt` | proxy, whole | `preload/native/menu_entries.h` |
| `native-menu-when.txt` | proxy, whole | `preload/native/menu_entries.h` |
| `native-message-notes.txt` | proxy (`core/message_notes.py`) | `preload/native/message_bar.h`: texts under messages, `message id⇥notes`. `\x1e` between two plugins' notes; in one, `\v` is a line break and `\f` comes before the small last line |
| `native-button-names.txt` | proxy (`core/message_notes.py`) | `preload/native/message_bar.h`: `message id⇥tooltip` of the button whose entry says `names` |
| `native-clock.txt` | `core/clock.py`, whole | `plugins/send_timestamps/native.c`: `@hours24⇥1` if Discord writes 13:12 and not 1:12 PM, `@american⇥1` if it writes the month before the day |
| `native-notices.txt` | proxy, appended | `plugins/in_app_notices/native.c` |
| `native-message-logger.txt` | proxy, whole | MessageLogger's drawing: a line per deleted or edited message, `message id⇥channel id⇥flags⇥number of old versions`. Flags: `d` deleted, `h` highlight switched off, `-` none |
| `native-hide-stickers.txt` | proxy | `plugins/hide_media/native.c`: `message id⇥1` per message whose stickers aren't drawn |
| `native-hide-media-active` | `plugins/hide_media/native.c` | proxy: Phoenix's pid while stickers can be hidden; 0 if the function couldn't be hooked |
| `native-no-reply-mention-active` | `plugins/no_reply_mention/native.c` | proxy: Phoenix's pid while the reply bar starts as set, so replies are sent as the bar says; 0 if it couldn't be hooked |
| `native-message-logger-active` | MessageLogger's drawing | proxy: Phoenix's pid while it marks deleted messages itself, so they need no "deleted" line; 0 once it can't |
| `native-pin-dms.txt` | proxy, whole | `plugins/pin_dms/native.c`: `#number⇥RRGGBB or -⇥name` per group, then `channel id⇥group number⇥place` per DM (place 0: Phoenix's order), for the account signed in |
| `native-hidden-channels.txt` | ShowHiddenChannels' drawing, whole | `core/hidden_channels.py`: Phoenix's pid, then a line per listed channel you can't open: `channel id⇥server id⇥type⇥o or -⇥roles let in⇥roles kept out⇥people let in⇥name`. `o`: Discord sent it without name and roles. Role ids end in commas |
| `native-fake-nitro.txt` | FakeNitro's native part, appended; emptied when Phoenix starts using it | `plugins/fake_nitro/plugin.py`: Phoenix's pid, then a line per emoji or sticker it let through and per channel you may use them in. The lines are described at the top of `plugins/fake_nitro/native.c` |
| `native-profile-<name>.txt` | `core/profile_lines.py`, whole, when a profile's answer passes | `preload/native/profile.h`: a line per person, `user id⇥server id or 0⇥look⇥shown at first or 0⇥heading⇥item⇥…`. Look: `b` buttons, `p` labels, `r` rows. An item is a text, a picture, a command, a second line and a colour with `0x1f` between them |
| `native-dialog.txt` | `core/dialogs.py`, whole | `preload/native/dialog.h`: `dialog⇥number⇥Plugin`, `title⇥text⇥second line`, then `icon⇥address`, `picture⇥address⇥height in % of its width`, `field⇥label⇥value` and `button⇥label⇥command` lines. A new number opens it |
| `native-dialog-active` | `preload/native/dialog.h` | proxy: the pid of a Phoenix that draws dialogs |
| `native-edit-users.txt` | EditUsers, whole | EditUsers: `message id⇥RRGGBB`, and `@open`, `@id`, `@who`, `@face`, `@name`, `@picture`, `@colour` for its window, which opens when `@open` changes. Save sends the plugin command `save <id>` with the three texts, each after a 0x1f |
| `voice-message-<number>.tmp` | VoiceMessages, on a click on Send | `plugins/voice_messages/plugin.py`, which reads it and deletes it at once: the recording. `plugins/voice_messages/native.c` describes it |
| `native-voice-message.txt` | `plugins/voice_messages/plugin.py`, whole | VoiceMessages' window: `@sent⇥number`, or `@failed⇥number why`. For a sound file `@picked⇥number name`, then `@file⇥number name` when the next one is there, or `@cancelled⇥number` |
| `voice-file-<number>.tmp` | `plugins/voice_messages/plugin.py`, after Choose File | `plugins/voice_messages/native.file.h`, which deletes it when it opens it (Windows: when it has read it): the file's sound, on Windows its path |
| `native-notices-active` | `plugins/in_app_notices/native.c` | proxy: the pid of a Phoenix that draws banners, 0 once it can't |

Files of `ChatFile` (`core/chat_rows.py`) and `native-platforms.txt` are written whole now and then. In between, changed lines
are added at the end: the last line of a key wins. Other native plugins have a data file of their own, `native-<name>.txt`, described at the top of their `plugin.py` or `native.c`.

## `native-state.txt`

The first character says what a line is about.

| Line | Meaning |
|---|---|
| `Name⇥1\|0⇥description` | a plugin, on or off |
| `@key⇥1\|0⇥label⇥description` | one of oncord's own options |
| `%Plugin⇥key⇥type⇥value⇥label⇥description⇥choices` | a plugin setting. `type`: `bool` (value `1` or `0`), `select`, `string`, `number`, `info` (only the texts), `add` (a field with an Add button), `color` (`2a1f3d`, or empty for none). `choices`, for `select`: `value=Label\|value=Label`, up to 12; for `string` up to 4 buttons beside Edit; for `color`, what it is without a value: `default=2a1f3d`, or `token=text-link` for the colour Discord draws that token with |
| `%Plugin⇥*⇥plugin⇥label⇥category⇥1\|0[⇥1\|0[⇥note]]` | how to show a plugin: its readable name, its group, and whether switching it needs a restart. Then a `1` if it still does its main job when its native part doesn't fit (`PARTLY_NATIVE`), and what is wrong with it. The third field is `own` for one of the user's own plugins, and `locked` if that can't be switched on: it gets no switch |
| `#line` | a line of the About tab. `#*text` is a heading, `#-text` a list item, `#!apply` says that an update waits. `#!bunny`, `#!title`, `#!line`, `#!do` and `#!button`, each with a text, make the strip on the Updater page: the picture, the headline, the small line, and the button's action and label. `#!beta`: this is a beta. Line 1 is the version, line 2 the update's state in one sentence |

The plugin's label comes as a line of its own because older native sides show whatever
follows a plugin's switch as its description, but pass over `%` lines they don't know. No
setting is called `*`. A page that finds no such line for a plugin shows its name. `~themes`, `~colours`, `~backup` and
`~own` in a plugin's place are parts of the page (`core/settings_page.py`). One of the user's own plugins without a usable name is
called `~own/folder`.

The groups, in the order to show them: Chat, Appearance, Privacy, Voice, Servers & Members,
Profiles, Utility, Developer (`core/plugin_info.py`). "Your plugins" comes before them. Requests always use the plugin's name,
never the label.

## `native-palette.txt`

    token⇥rrggbbaa
    @token⇥x y rrggbb@place rrggbb@place ...

The colours QuickCSS, themes and ClientTheme give Phoenix's tokens. An `@` line, after all colours, is the gradient for
everything in that token's colour: its direction in the window in 1/10000 (`0 10000` is down), then 2 to 6 colours and how
far along they are, in 1/1000. A native side that doesn't know these lines, or can't draw gradients, shows the plain colour.

## `native-fit.txt`

    pid⇥version⇥1|0
    Plugin
    Plugin

First Phoenix's pid, its version and whether oncord's page is in. Then a line for each native plugin that stays off
because this Phoenix isn't the one it was written for, by name, also those the user has switched off. On a Phoenix
oncord doesn't know and can't find its places in, that is every one. QuickCSS stands for themes and picked colours too.

The version comes from Phoenix's folder, else from the build that fits. Without either (a new build on macOS) it is
`build-` and a number made from its code. It's only compared, never shown. The file counts while that pid runs. A second
Discord that hands over to the first and quits also writes one; the proxy then goes on with the first one's.

It is written again with 0 when Settings was drawn twice and oncord's rows never got in, and with 1 if they do later.

A native side that isn't there (ARM64, an Intel Mac, `ONCORD_NATIVE=0`) writes no file, and nothing is said.
`phoenix-told.txt`, beside it, is the proxy's own: the last version the user got the notice about.

## `native-requests.txt`

| Line | Meaning |
|---|---|
| `Name⇥1\|0` | switch a plugin |
| `@key⇥1\|0` | switch an option |
| `%Plugin⇥key⇥value` | change a plugin setting. An empty `color` is a reset |
| `!Plugin⇥command` | a click on a plugin's panel: its `on_command` gets this text (`!SpotifyControls⇥panel next`) |
| `*action` | a button of the page: `open_settings`, `open_logs`, `open_source`, `check_updates`, `apply_update`, `restart`, `open_css`, `open_themes`, `export_settings`, `import_settings`, `open_plugins`, `open_guide`, `allow_plugins` (the user has read what their own plugins can do) |
| `?Plugin⇥action⇥channel id⇥message id` | a click on an entry in a message's menu |
| `?Plugin⇥action⇥user id⇥server id or 0⇥user` | the same in a person's menu |
| `?Plugin⇥action⇥server id⇥0⇥server` | the same in a server's menu |
| `?Plugin⇥action⇥role id⇥server id or 0⇥role` | the same in a role's menu |
| `?Plugin⇥action⇥channel id⇥0⇥group` | the same in a group chat's menu |
| `?Plugin⇥action⇥channel id⇥message id⇥picture\|emoji\|text⇥what` | the same for a picture's address, an emoji (id or character) or marked text. `%`, tabs and line ends in it are written `%25`, `%09`, `%0a` |

Lines that fit none of these, or name a plugin that doesn't exist, are ignored.

`*no_page_rows` and `*no_last_row` come from no button: Settings is open without oncord's rows, because no row there
opens a page the known way, or because Log Out's row never came by. The proxy logs it and shows the notice once.

## The menu files

`native-message-menu.txt` lists the entries plugins added (`message_menu`, `user_menu`,
`server_menu`, `role_menu`, `group_menu`, `picture_menu`, `emoji_menu`, `text_menu` in `core/menus.py`):

    Plugin⇥action⇥label⇥icon[⇥menu[⇥hide|show|(empty)[⇥unless[⇥needs⇥place]]]]

No fifth field means a message's menu. The sixth is there when the entry has a `when`
condition: `hide` entries show only for the ids listed in `native-menu-when.txt`, `show`
entries everywhere except for those. A seventh field, when there, names another plugin: the
entry hides while that one is on (BetterRoleContext's "Copy Role Colour" gives way to
BetterRoleDot's). `native-menu-when.txt` has one line per id:

    Plugin⇥action⇥menu⇥id

The menu `button` is the bar over a message, and `hover` runs once the mouse has rested on the message.

`needs`: `manage` only where the server's menu has Server Settings, `custom` only for a server's own emoji, `picture` for a
click that opens a picture in Discord's viewer. For buttons, `send` only where you may write, and
`names` takes the tooltip from `native-button-names.txt`. `place`: empty is under "oncord", `top` in Discord's menu itself,
`top/Name` there in a submenu of that name, `by/row-id` below that row of a server's menu.

The viewer loads `https://cdn.discordapp.com/oncord/user/<Plugin>/<action>/<user id>/<server id or 0>/<n>.png`. The proxy
answers those itself with what the plugin returns; they never reach Discord. `n` makes each address new, as Phoenix
keeps pictures.

## `native-notices.txt`

`title⇥body`, one line per banner. Only lines added while that Phoenix runs are shown, so
the proxy empties the file when it starts (unless a Phoenix is reading it), and starts it
again when it gets larger than 64 KB. Banners are drawn in the main view, so Settings
covers them: oncord's page says what matters there itself (its restart bar).
