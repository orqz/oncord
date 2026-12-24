# Native plugins

A native plugin changes Phoenix itself: it draws something, or rewrites a few bytes of code. Use one only when the
data can't do it ([writing-plugins.md](writing-plugins.md)). A good one to read first is `plugins/dont_round_my_timestamps/`.

| File | What |
|---|---|
| `plugins/<plugin>/native.c` | the code, the same for every OS (`#if NATIVE_MAC` where Rust's calls differ) |
| `plugins/<plugin>/native.addr.h` | where its functions are, per OS and Phoenix build |
| `plugins/<plugin>/plugin.py` | its switch, with `NATIVE = True` and `RESTART_NEEDED` |
| `preload/native/plugins.list` | one `#include` line, kept sorted |

A port's folder is Vencord's plugin name in snake_case.

## 1. Find the functions

| OS | Binary | Addresses | Tool |
|---|---|---|---|
| Linux | `~/.config/discord/phoenix-<version>/bin/discord-phoenix` | vaddr | `tools/re/phx.py` |
| Windows | `%LOCALAPPDATA%\Discord\phoenix-<version>\Discord.exe` | RVA | any PE disassembler, then `tools/re/native_fn.py` |
| macOS arm64 | `Discord`, inside the app | vaddr | `tools/re/macho.py` |

The tools need capstone and numpy, which aren't in `requirements.txt`. Run them with `python -I` and `PHX=<binary>`. What helps,
most reliable first:

- a string only that function uses: an element id, a translation key, a type name (`phx.py str "text"`)
- its source file: a Rust panic has a `Location` with the path, line and column. On Linux the path's pointer is a
  relocation, on Windows an absolute address in `.rdata`
- its callers and callees, their order, and the constants it loads
- the same function on another OS: the strings, call order and struct offsets are mostly the same

Linux calls other crates through GOT slots (`phx.py`'s `got()` follows them), and small math is often inlined on arm64.

What we know about Phoenix is in [phoenix-notes.md](phoenix-notes.md).
[Sunbird](https://github.com/sunbird-tools/sunbird) and [phoecord](https://github.com/Nanda070/phoecord) have found many of the
same functions. Learn facts from them (which function, how it's recognised, offsets), find the address again yourself and never
copy their code ([originality.md](originality.md)).

## 2. Write the table

`tools/re/native_fn.py` prints the rows:

```
python -I tools/re/native_fn.py BINARY fn ADDR [LEN]   # {addr, len, fnv}, and START(...) to hook it
python -I tools/re/native_fn.py BINARY whole ADDR      # the same over the whole function
python -I tools/re/native_fn.py BINARY bytes ADDR N    # FROM(...) for a patch
python -I tools/re/native_fn.py BINARY dis ADDR [N]
```

```c
enum { XX_RENDER, XX_NODE_ADD, XX_NFN };   // functions every OS has
enum { XX_NDATA };                         // data every OS has: none

static const struct native_build XX_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [XX_RENDER]   = {0x10bd4cf6, 0x40, 0x98808ba711d24532},
        [XX_NODE_ADD] = {0x10946cc5, 0x40, 0x6580787bf9793818},
     },
     .start = {[XX_RENDER] = START(0x55, 0x41, 0x57, ...)},
     .patch = {{0x1aa92aec, FROM(0xff, 0x15, ...), TO(0xff, 0x15, ...)}}},
#endif
    {0},
};
```

- `fnv` is FNV-1a over `len` bytes. `0x40` is enough for a function you call or hook. If you patch inside it, take the
  whole function, so any change turns the plugin off.
- `START` is what `native_hook()` moves to a trampoline. On x86-64 at least 14 bytes of whole instructions, without
  jumps, calls or `rip`-relative ones (`hook_call()` handles an early call). On arm64 exactly four instructions, without
  branches, `adr` or literal loads.
- A patch has the same length on both sides. `rel32` = target − (instruction address + instruction length).
- A function that one OS doesn't need gets `[XX_WAIT] = NOT_HERE` there. A row that is just missing keeps the plugin off,
  and `tests/test_native_misfit.py` finds it on any OS.
- Entries after `NFN` and `NDATA` are optional: before you use one, look at `b->fn[i].addr`. An OS without a section logs
  that it isn't ported and stays off.
- Say in a comment how you found each one: the next build is quick to port then.

A plugin starts only when all its rows match, and before any hook of any plugin goes in.

## 3. Write the code

```c
// MyPlugin: what it does.
#include "native.addr.h"

typedef void *(*render_fn)(void *page, void **cx);
static render_fn orig_render;
static const struct native_build *xx_b;

static void *render_hook(void *page, void **cx) {
    void *node = orig_render(page, cx);
    if (!native_on("MyPlugin")) return node;      // checked each time, so the switch is live
    return ((add_fn)NATIVE_AT(xx_b, XX_NODE_ADD))(node, ...);
}

static void xx_install(const struct native_build *b) {
    xx_b = b;
    orig_render = native_hook(b, XX_RENDER, (void *)render_hook);
    LOG("MyPlugin: %s\n", orig_render ? "hooked" : "couldn't hook");
}

NATIVE_PLUGIN(my_plugin, "MyPlugin", XX_BUILDS, XX_NFN, XX_NDATA, xx_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&my_plugin)
```

`NATIVE_PATCH_PLUGIN(my_plugin, "MyPlugin", XX_BUILDS, XX_NFN, XX_NDATA, "folders stay closed")` is enough for one that
only has patches. Those are written at start, so set `RESTART_NEEDED = True`.

`preload/native/plugins.h` says what a plugin can use. The main ones:

| | |
|---|---|
| `native_on("Name")` | the switch. Cheap enough for every frame, on any thread |
| `native_setting`, `native_setting_on`, `native_setting_int` | a setting, as text, switch or number |
| `NATIVE_AT(b, i)`, `NATIVE_DATA(b, i)` | a function to call, a constant's address |
| `native_hook`, `native_patch_all`, `native_poke` | hook a function, write the patches, write bytes |
| `CALL_OUT(fn, out, ...)` | call an arm64 function that returns a big value (its address goes in `x8`), with 7 arguments at most: more don't compile |
| `keep(s)` | a lasting copy of a text Phoenix may go on pointing at. Never freed: not for texts that never repeat |
| `THREAD_VAR(type, name)` | a variable per thread. `__thread` doesn't work: `oncord.dll` has no C runtime |
| `lock(&busy)`, `unlock(&busy)` | a small lock. Never call Phoenix while you hold it |
| `nf_enter`, `nf_get`, `nf_leave` | read a data file from any thread |

- All plugins are one translation unit, so give your statics a short prefix.
- Rust frees what it owns: allocate that with `RUST_ALLOC`.
- A Rust function that returns two words does so in `rax:rdx`. On Windows, call it with `oncord_call2`.
- Hooking an arm64 function that returns through `x8` takes a stub in assembly. A stub with a stack frame needs CFI, or a
  Rust panic below it ends Discord. `tests/test_mac_stub_unwind.py` checks that; copy an existing stub.
- Data from the proxy goes through a file in `~/.config/oncord/` that `plugin.py` writes and `native.c` re-reads.

## 4. Test it

1. `python -I -X utf8 tests/check_native.py <binary>` for each OS you have: every row fits.
2. `python tests/test_native_plugins.py`: the structure.
3. `make -C preload` and `make -C windows`, without new warnings. The macOS library needs a Mac; CI builds it.
4. The other tests ([CONTRIBUTING.md](../CONTRIBUTING.md#tests)), then a row in [live-checklist.md](../tests/live-checklist.md) and a look at it
   in a signed-in Discord.

`tools/phoenix-test/run.sh` starts a second, hidden Phoenix on copies of your data, and `click.sh` clicks in it and takes
a screenshot.

## Shared headers

For things more than one plugin does. Each header is included by the plugins that use it, puts its hooks in once and calls
every plugin's callback; check your own `native_on()` there. Its first comment explains how it works. Copy the rows it
needs from the example's `native.addr.h`. `profile.h` and `dialog.h` have a table of their own (`profile.addr.h`,
`dialog.addr.h`): the plugin's `native.addr.h` only includes it.

| Header | For | Example |
|---|---|---|
| `chat_rows.h` | colours, short texts and icons in a message's header, or in the preview above a reply | IrcColors, ReplyTimestamp |
| `mentions.h` | the look of @mentions | RoleColorEverywhere |
| `redraw.h` | drawing a view again, and a timer on the UI thread | InAppNotices |
| `overlay.h` | drawing over the whole window | Oneko |
| `panel.h` | rows above your account in the bottom left, and a button beside the microphone | CallTimer, GameActivityToggle |
| `chat_bar.h` | icons in the chat bar, left of the gift | SilentTyping |
| `composer.h` | typing into the message box (sends nothing) | GifPaste |
| `draft.h` | reading what is typed in it | PreviewMessage |
| `sound.h` | recording and playing, 20 ms at a time, with what each system comes with | VoiceMessages |
| `chat_pane.h` | starting a reply or an edit, mouse and key events in the chat | MessageClickActions, QuickReply |
| `profile.h` | sections in a person's profile | ShowConnections, MutualGroupDMs |
| `dialog.h` | a dialog in the middle of the window | ServerInfo, ViewIcons, and EditUsers with text fields of its own. `dl_show()` puts a box you draw yourself there: VoiceMessages. Call `dl_own_window()` when such a window opens and closes: dialogs wait meanwhile |
| `person_card.h` | opening someone's small profile at a point. AccountPanelServerProfile has its addresses | WhoReacted |
| `node_host.h` | Phoenix's nodes, with buttons, where it builds elements | used by those two |
| `text_colour.h` | the colour of a text | PinDMs |
| `boxes.h` | building rows of boxes, texts and icons in Discord's colours | MemberCount |
| `mouse.h` | boxes in the user panel, clicks and drags in them | SpotifyControls |
| `member_list.h` | a line above the member list, and marks after the names in it | MemberCount, ShowHiddenThings, UserVoiceShow |
| `rail.h` | a line under Home in the server list | ServerListIndicators |
| `menu_entries.h` | right-click menus | from Python: `oncord_api.message_menu()` and the like |
| `viewer.h` | opening a picture in Discord's own viewer | from Python: `user_menu(picture=...)` |

### Chat rows

Phoenix builds a message once and paints a cached copy after that, so what you add must be known before it's first built.
The Python half writes it while the message passes the proxy:

```python
import chat_rows

FILE = chat_rows.ChatFile("my-plugin")     # native-my-plugin.txt

def on_response(req, data):                # a channel's history
    for m in chat_rows.MODEL.on_response(req, data):
        FILE.set(m.id, "text for this message")
    FILE.option("color", "949ba4")
    FILE.write()
```

A changed line is added at the end of the file and the last line of an id wins, so a reader of your own has to allow for that.
`on_dispatch` does the same with `MODEL.on_dispatch(event, data)`. In C, `cr_table()` opens the file and `cr_get(t, message_id)`
reads it. `cr_hook_names` colours the author (a colour chosen in EditUsers goes first: `cr_chosen_name`, and
`cr_chosen_colour(user)` outside chat), `cr_hook_labels` adds a text after the name, `cr_hook_icons` goes before the labels and `cr_hook_replies` adds to a reply's preview. `cr_icon(path, colour)` is one of Phoenix's icons for a label or name.

### Mentions

`mn_hook_style(b, I_WALK, I_RUN, fn)` lets you change a mention's style, and `mn_member_colour(user)` is the person's colour
in that server. `mn_hook_before` puts something in front of a mention, `mn_role_cb` after a role's. Do that only where Phoenix draws inline pictures, or
a box shows instead: [phoenix-notes.md](phoenix-notes.md#inline-pictures-in-text) lists the places.

### Redraw

Phoenix draws a view again only when that view says it changed. Call `rd_view(slot, cx)` in its render hook and
`rd_redraw(slot)` when something is new. `rd_on_tick(fn)` runs `fn` about twice a second, `rd_after(ms, fn)` once. All of
it is for the UI thread. Notify the view that draws the thing, not one around it. Slots in use: 0 `panel.h`, 1
InAppNotices, 2 Oneko, 3 PinDMs, 4 and 5 the settings, 6 `member_list.h`, 7 `rail.h`, 8 to 10 `profile.h`, 11 `dialog.h`.

### User panel rows

`panel_add(b, "MyPlugin", fill, click)`. `fill` says what the row shows now: a text, a colour and up to six buttons with a
Phoenix icon each. It's called on each tick, and the panel is drawn again when the answer changes. `click` can hand the
click to Python with `panel_request("MyPlugin", "next")`, which calls the plugin's `on_command("next")`; do slow work there
in a thread. Its table starts with the panel's functions.

`panel_beside(b, PAIR, TIP, "MyPlugin", fill, click)` puts one button left of the microphone, with an icon, a tooltip and a
red look for off. There is room for one. When the channel list gets narrower the button gets smaller, then it moves to a thin row above your
account, with `text` beside it: your name keeps a readable width. The plugin's table needs `GAT_BOUNDS` for that.

### Boxes

`bx_row(box, gap)` and `bx_column(box, gap)` start a `bx_box` and return its style, `bx_new(box)` a plain one. Change the
style with `bx_len`, `bx_side`, `bx_fill` and `bx_border`: lengths are pixels at 100 % and grow with the zoom. Put things in with
`bx_text`, `bx_icon` and `bx_add`, then hand the box to Phoenix with `bx_done(box, any)`. Finish each box once.
`bx_colour(cx, "text-muted", otherwise)` is a colour of the current theme. `bx_click(box, "id", fn)` calls `fn()` on a click. Call `bx_use()` first.

### Mouse

For boxes in a view of Phoenix's own nodes (the user panel), and boxes that hear the mouse: `mouse.h`. `ms_node(node, draw, which)`
makes a new node show the box that `draw(box, which)` builds. Phoenix calls it after your function returned, so copy what it needs.
`ms_listen(box, hear, which)` tells `hear` when the left button goes down on the box, and about each move and release
in the window, so a drag may leave the box. `over` says if the pointer is on it, `along` how far across, `app` is gpui's. Set
`style[MS_CURSOR] = MS_HAND` for the hand. Call `ms_use()` first.

### Member list

`ml_on_top(b, I_ROUTE, I_TOP, fn)`: `fn(any, place, cx)` makes a line above the member list of a server, a channel or a thread.
It runs each time the list is drawn, so only read what's ready. `ml_redraw()` draws the list again.

`ml_after_names(b, order, value, draw)`: a mark after each name. `value(server, user)` returns a number for what it says now,
0 for no mark; it's asked for every drawn row twice a second. `draw(value, cx)` makes the mark with `ml_icon()`. When a value
changes, Phoenix makes the rows again. Without a `draw`, only that. The plugin's table starts with the `MLR_` rows.
`ml_name_colour` is IrcColors' and gives the name another colour.

### Server list

`rail_add(b, order, measure, build)` puts a line under the Home button. `measure(&stamp)` returns its height in px at 100 %
(0: not now) and sets `stamp` to a number that changes with what it shows. It runs twice a second, so only read what's
ready. `build(any, cx)` makes the line, at exactly that height: the list places its tiles by it. It's 72 px wide.
`rail_use(b, wait)` only hooks the list, for BetterFolders' bar (`rl_bar`).

### Chat bar

`cb_add(b, "MyPlugin", fill, click, CB_WAIT)` puts an icon in the chat bar (`-1` instead of `CB_WAIT` if the plugin has
no tick). `fill` says how it looks each time the bar is drawn: one of Phoenix's icons (or one of ours,
`preload/ui/svg.c`), a tooltip, and `on` for the white look. Set `narrow` only if it has to stay when the bar is narrow.
In a small window the others go one by one so that there's room to type, the ones that are on last. Your table needs
`CB_BOUNDS` for that. No button shows where you can't write. `click` gets the app and the handle of the chat, for
`composer_type()` (`composer.h`); the keyboard is back in the message box by then. `cb_bar` has the chat pane while
`fill` runs, for `draft_text()` (`draft.h`): the bar is drawn again with every change of the text. `cb_redraw()` draws
it again yourself. For a button that is one of the plugin's switches use `struct cb_switch`: its click calls the
plugin's `on_command("on")` or `("off")`.

### Profile sections

`pf_add(b, "MyPlugin", "native-profile-mine.txt", PF_SMALL, 2)` shows what is in that file: `PF_SMALL` in the small profile
and the one beside a DM, `PF_FULL` in the full one, both with `|`. The last number is the order from top to bottom. The
Python half writes the file when Discord answers with the profile, so it costs no request:

```python
import profile_lines

sections = profile_lines.Sections("mine")

def on_response(req, data):
    opened = profile_lines.opened(req, data)      # (person, server or None), or None
    if opened:
        items = [profile_lines.item("steam", picture="platforms/...", command="open steam")]
        sections.set(opened[0], None, profile_lines.BUTTONS, "Accounts", items, first=9)
    return False
```

`BUTTONS`, `LABELS` and `ROWS` are the looks. A click on an item with a `command` calls the plugin's `on_command`. In the
full profile nothing can be clicked yet.

### Dialogs

`dl_add(b, "MyPlugin")` in C, and `dialogs.show(NAME, title, fields=..., buttons=...)` in Python. It returns False when no
Phoenix can draw it: then answer with a notice. One is open at a time; X, Escape and a click beside it close it, and it
takes the keys meanwhile (`chat_pane.h`'s callback returns `CP_SWALLOW`). An open small profile closes when a dialog opens
(`cp_close_popovers()`), as Phoenix would draw it on top.

`rows=[(picture, name, second text, text, command, label)]` makes it a list with up to 25 rows and texts of up to 1000
characters. It scrolls between the title and the buttons when the window is too low. Leave `command` and `label` out for a
row without a button. Give two dialogs the same `place` and the list stays where it's scrolled to.

`once=True` makes it a question: any button closes it.

A window with text fields draws itself: `edit_users` and `send_timestamps`, whose fields say what's typed through
`nh_on_other` (`node_host.h`).

## A new Phoenix build

oncord finds most places in a new build by itself (`preload/core/find.c`, `found.c`). At start, if no table fits, it looks
through Phoenix's own code in memory for the functions of the newest build in the tables: same size, same code apart from
the addresses in it. A function that isn't there once, and all data, is found through unchanged functions that use it or
stand next to it. Anything else counts as missing, and only the plugins that need it stay off. If one of oncord's own
functions is missing, everything native stays off. Only addresses come from the search: the checks before a hook, the
bytes of patches and the struct offsets are still those of the tables. It takes about 0.1 s and gives up after 3 s.

The tables are still worth doing for each build: they bring back what the search leaves off, and a person looks at it.

`.github/workflows/discord-update.yml` looks for one twice an hour and posts in our Discord server which native parts still
fit. It changes nothing in the repo: the steps below are still yours.

1. Get the new build for each system. Discord keeps old ones too:
   `https://stable.dl2.discordapp.net/distro/phoenix/stable/linux/x64/<version>/full.distro`, a brotli-compressed tar.
2. Once per system, one after the other, run this. OLD is a build the tables know. It takes about a minute:

   ```
   python -I tools/re/port.py OLD NEW --write
   ```

   It adds an entry for the new build beside the old one in every table where it's sure of every address. The rest is a
   list in two parts. Without `--write` it only shows it.
3. **LOOK AT THESE**: every address was found, but code that oncord depends on changed, often a struct offset. Compare the
   old and new code, and the offsets in the plugin's `native.c`. If they still fit, run it again with `--checked NAME,NAME`.
   If one moved, give it a value per build first.
4. **BY HAND**: something wasn't found. The list has the old address, the nearest candidates and a hint. Find it as above
   and add the entry, or run it again with `--found OLD=NEW,OLD=NEW` for functions you found: it writes the rest. Until
   then the plugin stays off. The table called `oncord` comes first: without it no plugin runs.
5. `python -I -X utf8 tests/check_native.py NEW` checks every entry against the program.
6. `python -I tools/re/prints.py NEW` writes what the search looks for (`prints_linux.h`, `native_prints.h`). Run it
   for each system after every change to its tables; `tests/test_native_find.py` fails if it's behind. To see what the
   search finds in another build, `tools/re/find_main.c` runs it on a program file.
7. Build oncord and try the plugins in the new Phoenix. The same code can still get a struct with other fields, if only code
   that oncord doesn't name writes them. No tool here sees that.

You can run step 2 again at any time: it leaves alone what already has an entry for the new build.

An address belongs in a table, never in a `#define` or an array of its own: one that every build shares would be wrong in
the next, and `port.py` keeps that plugin out. A place inside a function can be a row too (`BF_WIDE1` in BetterFolders). Give
a `#define` that only looks like an address, such as a colour, a `u` at the end.

oncord's own tables are `preload/core/builds_linux.h`, `windows/native_builds.h` and `macos/native_builds.h`. If a function
there doesn't fit, oncord leaves that Phoenix alone. Phoenix's developer and staff pages are never touched.
