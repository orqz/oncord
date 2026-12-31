# The files between the proxy and Phoenix

What oncord draws inside Phoenix talks to the proxy (`core/oncord_native.py`) through plain text files in `~/.config/oncord/`:
UTF-8, one record per line, fields separated by a tab (`⇥` below). The proxy turns tabs and line breaks inside a value into
spaces. "Whole" files are replaced in one step, so a reader never sees half of one.

| File | Written by | What it is |
|---|---|---|
| `native-state.txt` | proxy, whole | what the page shows, and the plugins' settings |
| `native-requests.txt` | page, appended | clicks for the proxy, which empties it |
| `native-active` | page | Phoenix's pid, once the page's hooks are in |
| `native-fit.txt` | Phoenix's side, whole, at every start | [what fits this Phoenix](#native-fittxt) |
| `native-found.bin` | Phoenix's side, whole | where everything is in a Phoenix without tables, so only its first start searches |
| `native-trying.txt` | Phoenix's side | counts starts that ended within 15 s, on a Phoenix without tables. After 3 it stops using the places it found |
| `native-ready` | proxy | `native-state.txt` is its own now. Launchers wait for it before they open Discord |
| `native-message-menu.txt`, `native-menu-when.txt` | proxy, whole | [menu entries](#the-menu-files) |
| `native-message-notes.txt` | proxy | texts under messages: `message id⇥notes`. `\x1e` between two plugins' notes; in one, `\v` is a line break and `\f` comes before the small last line |
| `native-button-names.txt` | proxy | `message id⇥tooltip` of the button whose entry says `names` |
| `native-clock.txt` | proxy, whole | `@hours24⇥1` for 13:12 instead of 1:12 PM, `@american⇥1` for the month before the day |
| `native-notices.txt` | proxy, appended | [banners](#native-noticestxt) |
| `native-profile-<name>.txt` | proxy, whole | a line per person, `user id⇥server id or 0⇥look⇥shown at first or 0⇥heading⇥item⇥…`. Look: `b` buttons, `p` labels, `r` rows. An item is a text, a picture, a command, a second line and a colour with `0x1f` between them |
| `native-dialog.txt` | proxy, whole | `dialog⇥number⇥Plugin`, `title⇥text⇥second line`, then `icon⇥address`, `picture⇥address⇥height in % of its width`, `field⇥label⇥value` and `button⇥label⇥command` lines. A new number opens it |
| `themes-reading` | proxy | its pid while it reads a theme. Left over at the next start: oncord stopped there, so it makes `no-themes` |
| `no-themes` | proxy or you, a file or a folder | no theme, CSS file, own colours or pictures while it's there |
| `native-<name>-active` | Phoenix's side | the pid of a Phoenix that does this part itself (dialogs, notices, hide-media, no-reply-mention, message-logger, fake-nitro); 0 once it can't |

Plugins' own files:

| File | What it says |
|---|---|
| `native-message-logger.txt` | `message id⇥channel id⇥flags⇥0`, only deleted messages. Flags: `d` deleted, `h` highlight switched off |
| `native-hide-stickers.txt` | `message id⇥1` per message whose stickers aren't drawn |
| `native-fake-nitro-stickers.txt` | `sticker id⇥1` per sticker that a message shows itself, so its link isn't drawn |
| `native-pin-dms.txt` | `#number⇥RRGGBB or -⇥name` per group, then `channel id⇥group number⇥place` per DM (place 0: Phoenix's order) |
| `native-hidden-channels.txt` | from Phoenix's side: its pid, then `channel id⇥server id⇥type⇥o or -⇥roles let in⇥roles kept out⇥people let in⇥name`. `o`: Discord sent it without name and roles |
| `native-edit-users.txt` | `message id⇥RRGGBB`, and `@` lines for its window, which opens when `@open` changes |
| `native-voice-message.txt` | `@sent⇥number` or `@failed⇥number why`; for a sound file `@picked⇥number name`, `@file⇥number name`, `@cancelled⇥number` |

Other native plugins, and the `voice-*.tmp` files, are described at the top of their `plugin.py` or `native.c`. In files of `ChatFile`
(`core/chat_rows.py`) and `native-platforms.txt`, changed lines are added at the end: the last line of a key wins.

## `native-state.txt`

The first character says what a line is about.

| Line | Meaning |
|---|---|
| `Name⇥1\|0⇥description` | a plugin, on or off |
| `@key⇥1\|0⇥label⇥description` | one of oncord's own options |
| `%Plugin⇥key⇥type⇥value⇥label⇥description⇥choices` | a plugin setting. `type`: `bool` (value `1` or `0`), `select`, `picker`, `string`, `number`, `info` (only the texts), `add` (a field with an Add button), `color` (`2a1f3d`, or empty for none). `choices`, for `select`: `value=Label\|value=Label`, up to 12; for `picker`: `value=Label=icon url\|...` and `value` is the chosen values separated by commas; for `string` up to 4 buttons beside Edit; for `color`, what it is without a value: `default=2a1f3d`, or `token=text-link` for the colour Discord draws that token with |
| `%Plugin⇥*⇥plugin⇥label⇥category⇥1\|0[⇥1\|0[⇥note]]` | how to show a plugin: its readable name, its group, and whether switching it needs a restart. Then a `1` if it still does its main job when its native part doesn't fit (`PARTLY_NATIVE`), and what is wrong with it. The third field is `own` for one of the user's own plugins, and `locked` if that can't be switched on: it gets no switch |
| `#line` | a line of the About tab. `#*text` is a heading, `#-text` a list item, `#!apply` says that an update waits. `#!bunny`, `#!title`, `#!line`, `#!do` and `#!button`, each with a text, make the strip on the Updater page: the picture, the headline, the small line, and the button's action and label. `#!beta`: this is a beta. Line 1 is the version, line 2 the update's state in one sentence |

A page that finds no `*` line for a plugin shows its name. `~themes`, `~colours`, `~share`, `~backup`, `~list`, `~own` and `~risk` in a plugin's place are parts of
the page (`core/settings_page.py`). `%~risk⇥Plugin⇥text⇥0⇥its RISK` makes the page ask before it switches that plugin on;
after a yes it writes `%~risk⇥Plugin⇥1`, then `Plugin⇥1`, and the 0 becomes a 1. One of the user's own plugins without a usable name is called `~own/folder`. Requests always use the
plugin's name, never the label. The groups are in `core/plugin_info.py`.

## `native-palette.txt`

    token⇥rrggbbaa
    @token⇥x y rrggbb@place rrggbb@place ...
    &region⇥rrggbbaa[ x y rrggbb@place rrggbb@place ...]
    %window⇥file width height strength
    %region⇥file width height strength

The colours QuickCSS, themes and ClientTheme give Phoenix's tokens. An `@` line, after all colours, is the gradient for
everything in that token's colour: its direction in the window in 1/10000 (`0 10000` is down), then 2 to 6 colours and how
far along they are, in 1/1000. A native side that doesn't know these lines, or can't draw gradients, shows the plain colour.

An `&` line is the colour of one part of the window alone: `rail` (the server list and the bar at the top), `sidebar`,
`header`, `main`, `members`, `panel` (your account) or `thread`. The names are in `core/window_parts.py`. The rest of the line is
that part's own gradient, as in an `@` line, but across the part alone.

A `%` line is the user's own picture behind the window (`core/backgrounds.py`): the name of its file without `.webp`, its size
in px and how much of it shows, in percent. Phoenix loads it from `cdn.discordapp.com/oncord/background/<file>.webp`, which the
proxy answers itself. With a region in the place of `window` it's that part's own. A `-` as the file, with size `0 0`, means
the window's picture, but as strong as this line says.

## `native-fit.txt`

    pid⇥version⇥1|0|again
    Plugin
    Plugin

First Phoenix's pid, its version and whether oncord's page is in. `again`: nothing is, but it will be at the next start,
because finding oncord's places in a new Phoenix took too long. Then a line for each native plugin that stays off
because this Phoenix isn't the one it was written for, also those the user has switched off. QuickCSS stands for themes and
picked colours too. The file counts while that pid runs. It's written again with 0 when Settings was drawn twice and oncord's
rows never got in, and with 1 if they do later.

A native side that isn't there (ARM64, an Intel Mac, `ONCORD_NATIVE=0`) writes no file, and nothing is said.
`phoenix-told.txt`, beside it, is the last version the user got the notice about.

## `native-requests.txt`

| Line | Meaning |
|---|---|
| `&pid` | the Phoenix that wrote the next line. With two accounts connected, the proxy finds out from it which one a click was made in |
| `Name⇥1\|0` | switch a plugin |
| `@key⇥1\|0` | switch an option |
| `%Plugin⇥key⇥value` | change a plugin setting. An empty `color` is a reset |
| `!Plugin⇥command` | a click on a plugin's panel: its `on_command` gets this text (`!SpotifyControls⇥panel next`) |
| `*action` | a button of the page: `open_settings`, `open_logs`, `open_source`, `check_updates`, `apply_update`, `restart`, `open_css`, `open_themes`, `export_settings`, `import_settings`, `open_plugins`, `open_guide`, `allow_plugins` (the user has read what their own plugins can do), `copy_plugins` |
| `?Plugin⇥action⇥channel id⇥message id` | a click on an entry in a message's menu |
| `?Plugin⇥action⇥user id⇥server id or 0⇥user` | the same in a person's menu |
| `?Plugin⇥action⇥server id⇥0⇥server` | the same in a server's menu |
| `?Plugin⇥action⇥role id⇥server id or 0⇥role` | the same in a role's menu |
| `?Plugin⇥action⇥channel id⇥0⇥group` | the same in a group chat's menu |
| `?Plugin⇥action⇥channel id⇥0⇥channel` | the same in the menu of a channel in a server's list |
| `?Plugin⇥action⇥1⇥0⇥dms` | the same in the menu of an empty spot in the DM list, which PinDMs opens |
| `?Plugin⇥action⇥channel id⇥message id⇥picture\|emoji\|text⇥what` | the same for a picture's address, an emoji (id or character) or marked text. `%`, tabs and line ends in it are written `%25`, `%09`, `%0a` |

Lines that fit none of these, or name a plugin that doesn't exist, are ignored.

`*no_page_rows` and `*no_last_row` come from no button: Settings is open without oncord's rows, because no row there
opens a page the known way, or because Log Out's row never came by. The proxy logs it and shows the notice once.

## The menu files

`native-message-menu.txt` lists the entries plugins added (`message_menu`, `user_menu`,
`server_menu`, `role_menu`, `group_menu`, `channel_menu`, `dm_list_menu`, `picture_menu`, `emoji_menu`, `text_menu` in `core/menus.py`):

    Plugin⇥action⇥label⇥icon[⇥menu[⇥hide|show|(empty)[⇥unless[⇥needs⇥place]]]]

No fifth field means a message's menu. The sixth is there when the entry has a `when`
condition: `hide` entries show only for the ids listed in `native-menu-when.txt`, `show`
entries everywhere except for those. A seventh field, when there, names another plugin: the
entry hides while that one is on (BetterRoleContext's "Copy Role Colour" gives way to
BetterRoleDot's). `native-menu-when.txt` has one line per id:

    Plugin⇥action⇥menu⇥id

The menu `dms` has only plugins' entries, and its id is always 1. `button` is the bar over a message, and `hover` runs once the mouse has rested on the message.

`needs`: `manage` only where the server's menu has Server Settings, `custom` only for a server's own emoji, `picture` for a
click that opens a picture in Discord's viewer. For buttons, `send` only where you may write, and
`names` takes the tooltip from `native-button-names.txt`. `place`: empty is under "oncord", `top` in Discord's menu itself,
`top/Name` there in a submenu of that name, `by/row-id` below that row of a server's menu,
`danger` in red above Report (a message's or a server's menu), or without that row above Delete Message or Leave Server.

The viewer loads `https://cdn.discordapp.com/oncord/user/<Plugin>/<action>/<user id>/<server id or 0>/<n>.png`. The proxy
answers those itself with what the plugin returns; they never reach Discord. `n` makes each address new, as Phoenix
keeps pictures.

## `native-notices.txt`

`title⇥body` or `title⇥body⇥seconds`, one line per banner. Without `seconds` it stays 5 to 15 seconds, by the length of its text. Only lines added while that Phoenix runs are shown. The proxy
overwrites each with empty lines after 10 seconds, or at its next start after a crash, and starts the file
again when it gets larger than 64 KB. Settings cover the main view, so banners are drawn in oncord's page while that is open.
On Discord's own pages `native-notices-active` has the pid with a minus: new notices are desktop notifications then, and
the time of banners that are already there stops. After the pid it says `seconds`: older versions of oncord, which can
still run in Discord right after an update, don't, and get no `seconds`.
