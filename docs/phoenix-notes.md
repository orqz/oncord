# Notes on Phoenix

What we learned about Phoenix 2.0.101989 while writing [the native part](native-plugins.md). Addresses, and how each was found,
are in the tables (`native.addr.h`, `builds_linux.h`, `native_builds.h`).

## Nodes and views

Phoenix is written in Rust on gpui. Most of what you see isn't gpui elements but Phoenix's own nodes,
`Rc<RefCell<NodeData>>`, made by small builder functions and passed by pointer. A node's style is gpui's `Style`: margins at
`+0x218..0x238`, the gap at `+0x1b8`.

An image node shows only the first frame, unless its byte `+0x9b` is 1. The offsets are the same on all three systems.

gpui keeps what a view drew until `App::notify(entity)` is called for it. The window's regions (rail, sidebar, header, main,
members, panel, thread) are views of their own. On Linux the event loop (calloop) sleeps in the polling crate's
`Poller::wait`, with raw epoll syscalls, so hooking libc's `epoll_wait` sees nothing.

## Chat rows

A message's header, reply preview and reactions are node trees, built while the row renders and then painted from a cache
until the message changes. An element wrapped around the row is measured but never drawn, so oncord hooks the functions that
build the trees, as Sunbird and phoecord do.

When the data comes later, the row has to be built again. Each row is a view of its own, so `App::notify` with its entity does
that, and only for that row; pictures in it then show by themselves when they have loaded. WhoReacted does it this way
(`pill_drawn`). The other way is `send_event("MESSAGE_UPDATE", msg)`:

- It works only if something in the message is different from what Phoenix has. MessageLogger uses message flags that Discord
  doesn't (bits 28 to 30), but a flag alone doesn't always bring the row back (tried with bits 26 and 27).
- It needs only `id` and `channel_id`. Phoenix reads 18 more fields, all optional: guild_id, author, content, flags,
  edited_timestamp, pinned, mention_everyone, mentions, mention_roles, mention_games, attachments, embeds, components, poll,
  call, resolved, message_snapshots and media_mention.
- Anything else in it is ignored, also `reactions` (Phoenix keeps its own), `referenced_message`, `message_reference` and `type`.
  What a reply points to has to be in the `MESSAGE_CREATE` or the history already. Neither are `sticker_items` read: HideMedia
  leaves stickers out where they're drawn (`HM_STICKERS`).
- A bot's row takes its name and picture from the message itself, and other people's from the user. An `author` alone doesn't change
  the message: it's only taken with an `edited_timestamp`, which replaces the whole message and marks it as edited. A nickname and a
  picture for the server win over both, and `GUILD_MEMBER_UPDATE` changes them at once.

Which rows are on screen: a row that didn't change isn't drawn again, however often the list is laid out. But each time, every row
in view goes through gpui's "prepaint a view" with its entity, bounds and window, and rows that are only measured don't.
QuickReply hooks that (`QR_PLACE`).

- While a view is drawn, its entity is the last of the Vec at the window's `+0x2e30`, on all three systems. That Vec is empty
  when a frame begins with the window's own view.
- A kept view that is drawn again (the user panel) has its bounds at the window's `+0x2c08` meanwhile: x, y, width, height as
  f32, on all three systems (`GAT_BOUNDS`).
- Rows are placed from the top or, when a chat opens, from the bottom.
- When only a view inside a kept one changed (a row with a moving sticker, or the mouse leaving a row), only that view is
  placed, from another function (`QR_ALONE`). Such a frame says nothing about the other rows.
- A deleted message fades out inside the row above it.
- Leaving a channel lets go of the entities of its rows. The chat pane's own entity stays.

A reaction's closure keeps the message id at `+0x308`, the emoji at `+0x2b8` (a server's own: only its name) and its element id,
`reaction-<message>-<emoji or its id>-n`, at `+0x2a0`.

Emojis
- What `:` suggests comes from one search (`FEF_SEARCH`). It returns rows of `0x130` bytes: `+0` 1 for a server's emoji, `+8` its id,
  `+0x10` the name as a String (the main one, also when another name matched), `+0x28` the text it inserts, `+0x40` the server's name.
  At most 50 rows, or 10 when stickers are listed too; a limit of 0 gives all.
- A row's place is its match times a score that Phoenix counts itself from the uses. The `frecency` and `score` in the account's
  settings don't change it.
- Settings of type 2, with the favourites, are asked for when the emoji picker opens, not at the start.

Hang statuses: 2.0.101989 has no text of any of them on Linux, Windows or macOS. The name is only in what it reports to Discord, a
"new" mark nothing loads, and a sound.

MessageLogger marks text with the unused top byte of a piece's own colour, which only the colour function reads. For the
folding it answers Phoenix's "why is this message hidden" function. Changing the group function in timeline.rs instead lets
the layout and the rows disagree for part of a frame, and it panics on a wrong index.

## Inline pictures in text

One recursive function, "the walk", turns a message's markup into styled text. It's the only one that loads both
`UNKNOWN_GAME_PLACEHOLDER` and `CHANNEL_BROWSER_TITLE`. `mentions.h` describes its arguments. An inline picture is a U+FFFC with
an item in a list beside the text, and only some places draw that list. Elsewhere a box shows.

- Drawn: messages in chat, pins, search results and the inbox.
- Not drawn: system messages (joins, boosts, pins), where a box was seen on Windows, and notifications, which don't use the walk.
- No sign of it: reply previews, previews in dialogs, channel topics, thread titles, app descriptions, held messages, AI cards
  and post forms.
- Not known: fields of embeds, forwarded messages.

MentionAvatars counts, per thread, whether a function that draws them is running and adds its picture only then. A custom
emoji's item is `{u64::MAX, name, id, animated at +0x28}`; the plugin makes one with the person's id and swaps its address.

## Names

A DisplayName carries the element id its screen gave it, and that tells the screens apart. The layout is the same on all
three systems, read from the code:

| At | |
|---|---|
| `+0x80` | the id's kind, one byte: `5` is a name with a number |
| `+0x88` | the number: a user's id, or a DM's channel id |
| `+0x90` | the string's kind, one byte: below `0x18` its length, with the text right after it; `0x18` text in the binary; `0x19` shared, the text 16 bytes after the pointer |
| `+0x98`, `+0xa0` | pointer and length, for `0x18` and `0x19` |

Profiles use `profile-name`, the member list `name`; others are `dm-name`, `dm-header-styled-name`, `friend-name` and
`now-playing-member-name`. A message header's name is made of nodes and isn't one of these, so PlatformIndicators' icons go
in through `chat_rows.h` there.

## The oncord page

Page 16 is Phoenix's own "Phoenix" page. Accounts in the experiment `2026-11-phoenix-switch-entrypoint` have a row for it.
oncord's rows borrow Connected Apps' click (page 19), set page 16 and draw oncord's page in its place. `page_is_ours` tells
the two apart: only oncord's rows set it, and Discord's row or another page clears it. The page name "Phoenix" comes from
7 bytes of ours (`PAGE_NAMES`), which say "oncord " (the space is dropped) while oncord's page is open.

A switch sends its page's message as an `Rc<dyn Any>`. The page's handler downcasts it and panics on another type, so
oncord's switches send a `SystemMsg` with a number of their own (`0x4f4e0000 + index`) and a hook on the handler takes those
first.

Icons are looked up by name in Phoenix's list. It has no plug, so the Plugins row asks for `ExperimentalPineappleHouse` and
a hook on gpui's `SvgRenderer::render` hands it oncord's svg.

CI has no account, so Settings can't open there. `ONCORD_NATIVE_SHOWCASE=0` to `4` draws that tab of the page (in the order of
`preload/ui/ui.h`) in place of the sign-in form.
On macOS, `ONCORD_NATIVE_SELFTEST=1` also sends one switch click through the real path.

## Right-click menus

- Messages, people, roles and group chats use one type, `MenuItem` (0x220 bytes). oncord makes its rows with Phoenix's own
  constructors and puts them in one "oncord" submenu.
- A few entries stand in the menu itself, right above the "oncord" row: those Vencord has there too (`top=True`). Entries
  about a picture or an emoji come last, below Phoenix's own for it, and those about marked text below "Search with Google".
- A row's click handler gets `(&mut Menu, &mut Window, &mut Context<Menu>)`. The context's first word is the `App`.
- Phoenix's picture viewer takes a list of addresses and has no direct way for bytes, so the proxy answers an address of ours.
- The menu on a stream in a call is built elsewhere (`StreamContextMenu`) and has no oncord entries.
- The server menu's rows are another type (0x4b0 bytes) with a text id. The menu asks a function for each row's click
  handler, and oncord answers for its own ids.
- A role's menu in a profile doesn't say which server it's in, so the proxy works it out from the roles it has seen.
- A group chat's menu is only reached through a table of functions, so it has no direct callers to search for.

## Role dots

One function draws the dot of a role, for the small profile and the full one. It has no click handler. BetterRoleDot puts the
finished dot in a box of the same size that has one. The dot's colour is all it gets: for a gradient that is the first.

## Colours (QuickCSS)

Every colour comes from one `u32[752]` (`0xRRGGBBAA`). `THEME(cx)` returns the `ManaTheme`; its colour reference is a tag at
`+0x10` and a pointer at `+0x18`. Tag 0 points at the colours of a built-in theme (Light, Ash, Dark, Onyx: one static array),
tag 1 is an `Arc` of a whole theme, with the colours 0x70 into it, and tag 2, for colours Phoenix worked out itself
(contrast or saturation changed), is an `Arc` with them 0x10 into it. The 752 token names are in the binary in
the same order, starting with `activity-timebar-progress-background`. oncord checks a hash of all of them.

The big surfaces: `background-base-lower` is the chat and the member list, `background-base-lowest` the server and channel
lists (one token, so they can't differ), `background-base-low` the account panel and Settings, and
`chat-background-default` the chat bar. On top of them: `background-surface-high` is the emoji, sticker and GIF window,
profiles, the inbox, threads, embeds and tooltips, `background-surface-higher` menus and the inbox's messages,
`background-surface-highest` small things on those, and `modal-background` dialogs and the quick switcher. Most Vencord
themes set none of these, so `fill_in()` in `core/shades.py` makes them from the chat's colour. Every search
field is `input-background-default`. No code was found that reads `chat-background`, `channel-background-default` or `app-frame-background`.
The texts a theme leaves out (mentions, code, warnings and so on) come from `core/readable.py`.

Phoenix has a colour picker (`leyline/src/color_picker.rs`). It's a view with entities for its state, its sliders and its
code field, so oncord's page draws its own from buttons instead (`preload/ui/colours.c`). A button paints its own
background, so a colour goes on a box around a see-through button.

Phoenix keeps finished pieces, colours and all: rows of the channel and member lists, some icons. It makes them again when
its theme changes, going by a number in its per-window copies of the theme (`+0x60`). `SYNC_THEMES(NULL, app)`, which
Phoenix calls after every theme switch, raises that number, and `REFRESH(app)` draws all windows in full. oncord calls both
once after each change. On Windows it also makes every window one pixel narrower and back.

### Gradients

`PAINT_QUAD(window, &PaintQuad)` is gpui's `Window::paint_quad`: every box goes through it, with its place in the window,
before clipping. `struct quad` in `plugins/quick_css/native.gradient.c` is the whole argument. The window's size is two
floats in the Window (`WINDOW_SIZE`), which the same function reads when nothing clips.

A box's background is one colour or a gradient between two. The shader turns the angle by the box's shape (90° off: up is
0, then the shorter side scales its part), and places can lie outside 0 to 1. So a box can show any piece of a bigger
gradient, once angle and places are worked out for it. For more than two colours, boxes lie on top of each other, each from
see-through to its colour. Phoenix does the same for its own themes.

Phoenix's Nitro themes are elements of their own (`gradient_theme.rs`: one behind the window and see-through surfaces),
which it only makes for such a theme. oncord doesn't touch them. It swaps the background of boxes that are filled with the
colour of a surface (`core/gradients.py` gives each its own) for that surface's piece of the gradient.

Phoenix has a short cut for solid boxes, not for gradients. With a graphics card nobody notices. Without one (llvmpipe on
Linux, WARP on Windows) scrolling with a gradient took four times the processor time. `native.software.c` finds out, and
then a big box is painted as small solid ones, about one colour step apart. `paint_quad` rounds boxes to whole pixels, so
the pieces overlap by one, and it writes into the box it's given: each needs its own copy.

## The chat bar's draft and voice messages

- The typed text is a String in the box's state (`draft.h`), in the form that is sent: `<@id>`, `<:name:id>`.
- Files waiting in the chat bar are uploaded as soon as they are added. Where Phoenix keeps their list hasn't been found from
  anything a chat bar button is handed.
- The menu of the "+" is made by one function (`VM_PLUS`), which hands its rows to one that every menu uses (`VM_ROWS`).
- Phoenix has a recorder of its own: a "Record Voice Message" row in that menu and a bar over the message box. It's behind
  Discord's experiment `2026-09-desktop-voice-message-recording`. oncord leaves that switch alone,
  and puts "Send Sound File" below that row (`record-voice-message`). While that bar is there, the "+" isn't.
- libopus is in the program on every system, as plain C functions. It takes floats (`VM_ENCODE`).

## Volumes

- A volume is an amplitude in percent, shown on a curve: above 100 %, 6 dB per 100 %. 200 % is 199.5, 300 % is 398.1,
  400 % is 794.3.
- Calls and streams play in the media engine, `libdiscord_media_core.so`. It limits every volume to 200 again.
- It has two gains per person, multiplied: the volume (up to 2x) and the source gain (up to 10x). Phoenix sets the source
  gain itself, from 0 to 1. VolumeBooster uses it for the rest.

## Channel rows

A channel's row is a finished gpui element, so nothing can be added to it. TypingIndicator changes its text instead: it hands
the function that makes the name another string, "name •••".

A server's channel list mixes two kinds of rows. Voice and stage channels are views (`ChannelRowView`), so notifying one
redraws it. Text channels, forums and threads are plain elements: their list, `ChannelListRetained`, keeps each one while its
row number stays the same, and a notify alone changes nothing. Phoenix has a function that gives rows new numbers
(`TI_TOUCH`).

The member list is the same kind of list, with the user ids as its rows' keys. ForceOwnerCrown gives a row a new number when
the owner arrives (`FC_REVS`, `FC_TOUCH`).

## Typing line

The bold line above the message box and the plain "Several people are typing..." come from different functions. Their text
keys sit in tables of offsets, so searching for code that loads a key finds only the plain ones.

The bold line is a list of pieces, each a text and a flag for bold; the names are the bold ones.

## Account row

One function draws the microphone with its arrow and the headphones with theirs, called twice (`GAT_PAIR`). A node keeps
its tooltip at +0xa0 (`GAT_TIP`).

## Role colours

- The store has them: a member's colour in a server, and a role's name and colour. Both are lookups in memory. Reading
  needs the store's lock, which may be taken again on the same thread (`RCE_READ`, `RCE_DROP`).
- The store belongs to a session, and a session to a view (`RCE_SESSION`). Some draws happen outside any view.

## Profiles

- The small profile and the one beside a DM are one function that builds elements (Div); the full profile is another that
  builds nodes. An older full profile is still in the program, but nothing opens it.
- A node becomes an element with a handler for messages of type `()`. Any other type stops Phoenix ("a view tree held a
  message of the wrong type"), and a button's message is another type, so `node_host.h` takes those first.
- Phoenix loads some pictures (faces beside reactions, avatars in profiles) only about half a minute after it starts.
- `NODE_IMAGE`'s sizes are zoomed by Phoenix; paddings and widths aren't.

## Gateway events sent to Phoenix

- READY is partial: servers come with `data_mode: "partial"` and only `channel_updates`, because Phoenix sends
  `client_state.guild_versions` when it connects. Without one or two servers in there, those come in full. Without any,
  Phoenix reconnects forever.
- A `CHANNEL_UPDATE` needs a `version`, a time in milliseconds newer than Phoenix's copy. Channels from the REST API have
  none, and without it Phoenix drops the connection.
- `send_event` works from any thread.

## macOS

- A hook is a 16-byte jump, with the first four instructions moved to a JIT page. Code is written with `VM_PROT_COPY`.
- Phoenix unwinds on a panic, so stubs with a frame need CFI.
- The search text's message type has two vtables (Linux has one). Rust's TypeId is the same on every system, which is how
  both were found.
- `div()` takes no `Location` here.
- Nobody has used the native part on a real Mac yet; CI builds and tests it signed out. Intel Macs have no port.
