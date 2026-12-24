# How it works

```
Phoenix ──► oncord's library ──► mitmproxy + core/oncord.py ──► Discord
            (loaded into it)       plugins/*/plugin.py edit requests
                                   and gateway events here
```

1. A library is loaded into Phoenix: `preload/oncord_preload.c` with `LD_PRELOAD` on Linux, `windows/oncord_win.c` by
   `windows/inject.c`, `macos/oncord_mac.c` with `DYLD_INSERT_LIBRARIES`. It hooks two calls that every connection makes:
   `getaddrinfo` (discord.com becomes the fake address 127.77.0.1) and `connect` (that address becomes the oncord proxy). Voice
   and the updater are left alone. Images (cdn.discordapp.com) go through the proxy too, so that it can answer for
   oncord's own avatar and plugins' pictures. It also corrects the addresses of the sticker window's server icons, which
   Phoenix gets wrong. `ONCORD_CDN=0` turns that off.
2. The proxy (mitmproxy in reverse mode) decrypts the traffic. Only Phoenix trusts its certificate, your system's trust store
   isn't changed. On Linux the launcher sets `SSL_CERT_FILE`, which Phoenix's TLS library (rustls) reads. On Windows and macOS the
   library accepts the proxy's certificates itself when Phoenix asks the system about them.
3. `core/oncord.py` passes each HTTP request to the plugins' `on_request`. The gateway is one compressed stream per
   connection (zstd-stream, or zlib-stream as a fallback), so it decompresses each message, passes `op 0` events to
   `on_dispatch` and compresses again with its own stream for Phoenix.

Most plugins change data and not the program, because addresses and bytes change with every Phoenix build, and Discord's routes
and gateway JSON much less often. The oncord pages in Settings and the [native plugins](native-plugins.md) do work inside
Phoenix. They check its bytes first and stay off when those don't match.

## The modules in `core/`

`core/oncord.py` is the file mitmdump loads. It connects the others to each other (`wire()`) and starts the background threads
(`start()`).

| Module | Its job |
|---|---|
| Traffic | |
| `http_traffic.py` | requests from Phoenix and Discord's answers, past the plugins |
| `gateway.py` | gateway messages, both ways, past the plugins |
| `gateway_codec.py` | the gateway's zstd / zlib streams |
| `injector.py` | open gateway connections, and putting events of our own into them |
| `phoenix_access.py` | lets an account in that Discord hasn't given Phoenix yet ([below](#accounts-without-phoenix)) |
| `presence.py` | your presence: what Phoenix sent, what plugins make of it, resending it |
| `oncord_guilds.py` | one shared picture of your servers, channels, roles and voice states |
| Plugins | |
| `plugin_files.py` | where the plugins are: a folder each, or a single file |
| `plugin_loader.py` | loads the plugins, knows which are on, calls them |
| `own_plugins.py` | the user's own plugins, in a folder no update touches: reads, loads and reloads them, and says what is wrong |
| `own_guard.py` | calls those: limits their time, and takes over only what is whole |
| `data_shapes.py` | tells a plugin's bug from data that isn't what Discord always sends |
| `event_filter.py` | which gateway events a plugin does something with |
| `nested_people.py` | someone in a message inside another one: makes Phoenix take what the plugins changed about them |
| `plugin_switch.py` | switching a plugin, and the restart prompt |
| `plugin_commands.py` | how settings, menu clicks and native panels reach a plugin |
| `plugin_info.py` | the readable name, group and description rules of plugins |
| What plugins import | |
| `oncord_api.py` | the plugin API: every helper, from here or the modules below |
| `discord_api.py` | `api()`: calling Discord as Phoenix does, and the rate limiter |
| `plugin_settings.py` | `define_settings()` |
| `discord_data.py` | what Discord's data looks like: ids, flags, messages, pictures |
| `discord_users.py` | `find_user()`: people by id, from what the proxy has seen |
| `plugin_tools.py` | `Recent`, `download()`, `Lookups`, `hold()` |
| `open_channel.py` | which channel is open, and `OpenLookups`: looking things up only for messages in it |
| `menus.py` | entries in Phoenix's right-click menus |
| `chat_rows.py` | the messages the proxy has seen, and the `native-<name>.txt` files of native plugins |
| `role_info.py` | a role's server, colours and icon |
| `pictures.py` | pictures from elsewhere, for a plugin's `on_cdn` |
| `desktop.py` | notifications, opening links, the clipboard |
| `file_picker.py` | the system's open-file window |
| `discord_window.py` | Phoenix's window on Windows, so that a window of oncord's can open in front of it |
| oncord's own screens | |
| `oncord_native.py` | the files shared with the page inside Phoenix ([native-ipc.md](native-ipc.md)) |
| `settings_page.py` | oncord's own options and the page's buttons |
| `themes.py`, `colours.py`, `gradients.py`, `shades.py`, `readable.py`, `backup.py` | the Themes page, its colours and gradients, and Backup & Restore |
| `local_only.py` | keeps requests about messages oncord made up away from Discord |
| `hidden_channels.py` | answers what Phoenix asks about the channels ShowHiddenChannels lists, so Discord isn't asked |
| `clock.py` | how Discord writes times and dates now (its language and time format), so that ours look the same |
| `volumes.py` | tells Discord 200% at most for a volume VolumeBooster raised, and puts yours back when the settings return |
| `settings_proto.py` | takes ids out of the synced settings Phoenix sends |
| `connections_page.py` | plugin switches on Settings → Connections, when oncord's page isn't there |
| `phoenix_fit.py` | one notice per new Phoenix version that oncord doesn't fully know: which plugins are off |
| `notices.py` | `notify()`: a banner inside Discord, else a desktop notification (`desktop_notify`) |
| Shared | |
| `paths.py`, `logs.py`, `files.py` | folders, `oncord.log`, safe file writes |
| `settings_store.py` | `settings.json` |
| `account.py` | `me`: the account you are signed in to |
| `host.py` | the tables through which the plugin API reaches the proxy |
| `facade.py` | lets `oncord` and `oncord_api` answer for names in other modules |
| Run on their own | |
| `launcher.py`, `proxy_args.py` | taking over Discord's shortcuts; mitmdump's command line. Standard library only, and no other module of `core/` but the next |
| `discord_installs.py` | which Discord to use: the normal one, PTB or Canary (the installer uses it too) |
| `updater.py` | new versions of oncord (the Windows launcher uses it too) |
| `git_update.py`, `update_command.py` | updating a git checkout on Linux; `oncord update` |

The modules are loaded as top-level names (`import paths`), because mitmproxy, the plugins and the frozen Windows builds all find
them through `core/` on `sys.path`. So a new one can't be called like a standard library module, an installed package or a file
in a plugin's folder. `tests/test_core_layout.py` checks that.

Discord sends far more presence and typing events than anything else, and most plugins ignore them. `event_filter.py` reads each
`on_dispatch` once per event name and leaves out the calls that would do nothing.

## Accounts without Phoenix

Discord gives Phoenix to accounts bit by bit. An account that isn't in yet can sign in, but sees "No Access". Phoenix decides this
from two of Discord's experiments, which arrive in READY and in `GET /apex/experiments`: app access
(`2026-12-phoenix-app-access-desktop`) and the rollout (`2026-12-phoenix-rollout-desktop`). Variant 1 of either lets the
account in.

`phoenix_access.py` answers yes to app access when Discord's own answer is no or missing. It changes no other experiment, nothing
for an account that Discord let in, and nothing about what an account may do in Discord. It needs no addresses from a Phoenix
build. The names carry a month, so it answers for every month since November 2026. An account whose rollout says "old app"
(variant 2) gets in, but Phoenix may later switch it back.

It's on by default, since an account without access can't reach oncord's settings. To turn it off, put `"phoenix_access": false`
in `~/.config/oncord/settings.json` or start oncord with `ONCORD_PHOENIX_ACCESS=0`, then restart Discord. In `oncord.log`, the
line starting with `phoenix access:` says what Discord answered and what oncord did.

### Getting Phoenix

If you only have the normal Discord, the installer shows **Get Phoenix**, a download of about 300 MB. It needs an up-to-date
Discord from discord.com. On Linux that is the `.deb` or `.tar.gz`, or a package made from them, not Flatpak or Snap.

`installer/phoenix_download.py` lets Discord's own `updater_bootstrap` do it, the program Discord's launcher uses for this:

```
updater_bootstrap --no-gui --distribution phoenix <Discord's folder> stable
```

oncord never unpacks or writes Discord's files. The tool works in a hidden folder, renames it to `phoenix-<version>` when it's
complete and notes the version in Discord's `installer.db`, so Discord keeps updating it. It starts nothing and leaves
`launcher_settings.toml` alone: without oncord, Discord's launcher still opens the app it opened before.

## Discord PTB and Canary

oncord uses the normal Discord. If that one has no Phoenix, it takes Discord PTB, then Discord Canary, Discord's two test versions.
Each has its own Phoenix, from its own update channel, in its own folder:

| | Windows (`%LOCALAPPDATA%`) | Linux (`~/.config`) | macOS (`~/Library/Application Support`) |
|---|---|---|---|
| Discord | `Discord\phoenix-*\Discord.exe` | `discord/phoenix-*/bin/discord-phoenix` | `discord/phoenix-*/Discord.app` |
| Discord PTB | `DiscordPTB\phoenix-*\DiscordPTB.exe` | `discordptb/phoenix-*/bin/discord-phoenix` | `discordptb/phoenix-*/Discord PTB.app` |
| Discord Canary | `DiscordCanary\phoenix-*\DiscordCanary.exe` | `discordcanary/phoenix-*/bin/discord-phoenix` | `discordcanary/phoenix-*/Discord Canary.app` |

Only the shortcuts, the start with the system and the processes of the Discord it uses are touched. `launcher.json` notes which one
that is. While that Discord is installed, oncord never moves on to one further down the list by itself, only up, when the normal
Discord gets Phoenix.

Canary's Phoenix is a new build almost every day. oncord looks for its places in it (`preload/core/find.c`), but too much is
different most of the time: then the native parts stay off, and only plugins that change data work, with their switches in
Settings → Connected Apps. A PTB build is close to the normal one, and mostly everything is found.

## oncord in Settings

Settings has an oncord category after Games & Apps, with the pages General, Plugins, Themes, Updater and Backup & Restore. It's
drawn inside Phoenix by `preload/oncord_native.c` and `preload/ui/`, with Discord's own UI code:

1. Rows. A hook on the function that makes sidebar rows waits for Log Out's row. By then the other entries are in place (a Vec
   of 0xa8-byte entries). oncord puts in a separator, the heading and its five rows, made with that same function.
2. Clicks. A row's click runs the Connected Apps row's own click (copied each frame), so Phoenix changes the page with its real
   state. That row is found by the page number in its click: names and ids change with Discord's language. The hook on the page setter sees that it's ours, opens page 16 instead (a page with no row) and remembers which row it
   was. Connected Apps stays Phoenix's own page.
3. The page. A hook on page 16's render function builds oncord's page with Discord's own rows, cards, switches and buttons, whose
   clicks come to oncord first.
4. Saving. A switch appends `Name<TAB>1|0` (or `@option<TAB>1|0`) to `native-requests.txt`. The proxy (`core/oncord_native.py`)
   applies it and rewrites `native-state.txt`, which the page reads ([native-ipc.md](native-ipc.md)).

Every Phoenix function it calls or hooks is checked against a fingerprint of its bytes first. If one differs after a Phoenix
update, oncord changes nothing and Phoenix runs as normal. If only some native plugins don't fit, only those are off, and their
cards say so. A notice names what is off. To check beforehand:

```bash
.venv/bin/python tests/check_native.py
```

`ONCORD_NATIVE=0` turns the native part off. Plugins can then be switched
[another way](plugins.md#without-the-oncord-page).

## Installing and updating

- Each release has a `SHA256SUMS` file. The installer, `core/updater.py` and `site/install.sh` refuse a file that isn't on it or
  differs, and a release newer than v0.2.1 without one. This finds damaged and swapped files, not a release made by someone who
  got into the GitHub account: the list isn't signed.
- On Linux and macOS an update is all or nothing. It's unpacked and set up in `app.oncord-update` beside `app`, with a copy of its
  Python environment (`install.sh --prepare`). Then the two folders change places in one step. If anything fails, you have the
  version you had.
- Once an update is in, a notification says so, on Linux with a **Restart Discord** button. `oncord update` in a terminal does
  all of it too: it installs the newest version, and restarts Discord if it's open with an older oncord.
- A git checkout on Linux is updated when you click **Update Now**, on the Updater page or in the notification (one a day), or run
  `oncord update`. The branch you are on moves to the release's commit, which has to be the one GitHub lists for that tag. That
  only happens if the branch's remote is this repository, no file is changed and no commit of yours would be left out.
  Otherwise nothing changes, and it tells you why. The new version is set up in a folder beside the checkout first. If a later
  step fails, everything goes back, also at the next start after a power cut. `git log -1 refs/oncord/before` is the commit you had.
  On Windows and macOS a checkout still needs `git pull`.
- On Windows the new setup is downloaded, and runs at the next start before Discord opens.
- oncord looks for a new version a few seconds after you open Discord, but at most every 10 minutes, and every 6 hours while
  it stays open. The launchers touch `update/opened`, the updater keeps its last look in `update/last-check.json`.
- The proxy ends 30 seconds after Discord was closed, except during a download on Windows.
- `oncord.exe` has the SHA-256 of the `oncord.dll` and `oncord-inject.exe` it was released with (`hooks.sha256`). If a file
  differs or is missing, it runs the setup of its version once more. Without one it tells you to run the installer. If
  oncord can't start at all, it says why and opens Discord without oncord.
- Uninstalling removes the logs and the proxy's private key. Your settings stay (the Windows uninstaller asks), and so do your own
  plugins and petpet's GIFs.

### Betas and releases

- A push to `dev` runs `beta.yml`: the checks, then `release.yml` builds and publishes `v<VERSION>-beta.<N>` as a pre-release, and
  the older betas are deleted (`tools/ci/beta.py`). Nothing is built if only docs changed. The Mac files are added when a Mac was
  free. Only an oncord with **Get beta versions** on looks at pre-releases, and an update whose beta was just deleted takes the
  next one.
- In a git checkout a beta is that tag's commit. The next release may not have it in its history, so an unchanged checkout of a
  published version may also move without a fast forward.
- With that switch off, a beta installs the newest normal release, although it's older, and the next start uses it. If Discord
  doesn't start any more, run the installer (**Leave the beta**, Install and Reinstall all do it) or, on Linux and macOS,
  `curl -fsSL https://oncord.dev/install.sh | bash`. Both install the normal version and switch betas off. Older versions ignore
  settings they don't know, so yours stay.
- Releases come from a `v0.2.3` tag, which must equal `VERSION`. A beta never becomes GitHub's "latest".
- Release builds use pinned versions: actions by commit, packages and tools by hash (`tools/ci/`). After changing a
  requirements file, run `tools/ci/lock.sh`.

### Windows blocks the installer (error 4551)

That is Smart App Control, a part of Windows Security that stops programs without a paid signature. oncord isn't signed, so it
can't be installed or updated on a PC where Smart App Control is on. An oncord you already have keeps working on its version.

## Discord's copy on macOS

macOS lets nothing load a library into Phoenix as Discord signed it. So `macos/oncord` makes a copy in
`~/.local/share/oncord/phoenix/` and signs that one itself ("ad hoc"). Discord's own app isn't changed. The copy has less
protection than the original:

- no hardened runtime: another program running as you could load code into it, as oncord does
- no Discord certificate: macOS can't tell you that it comes from Discord, or notice if a file in it was replaced and signed again
- not in Discord's keychain group: it can't read what Discord's own app saved in the keychain, so you sign in once more

## Private data

- `~/.local/share/oncord/mitmproxy/` holds the proxy's private key. Keep it private. On Linux and macOS only you can open oncord's
  folders (`paths.keep_private()`, each time the proxy starts).
- The proxy only passes requests on to the hosts in `preload/core/hosts.h`. `core/http_traffic.py` has the same ones, so a host
  added in one has to be added in the other.
- A log over 5 MB starts again and the older lines are kept in `<name>.log.1`. People paste `oncord.log` into bug reports, so log a
  request with `logs.where()` and an error with `logs.what()`, and never what someone wrote.
- NoTrack blocks the crash reports Phoenix sends through discord.com. Any that go straight to a `sentry.io` host don't pass the
  proxy.
