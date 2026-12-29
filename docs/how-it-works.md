# How it works

```
Phoenix ──► oncord's library ──► mitmproxy + core/oncord.py ──► Discord
            (loaded into it)       plugins/*/plugin.py edit requests
                                   and gateway events here
```

1. A library is loaded into Phoenix (`preload/oncord_preload.c`, `windows/oncord_win.c` or `macos/oncord_mac.c`). It sends
   Phoenix's connections to discord.com and its pictures to the oncord proxy. Voice and Discord's updater are left alone.
2. The proxy (mitmproxy in reverse mode) decrypts the traffic. Only Phoenix trusts its certificate, your system's trust store
   isn't changed. It then connects to Discord, [as Discord itself would](#the-connection-to-discord).
3. `core/oncord.py` passes each HTTP request to the plugins' `on_request`. The gateway is one compressed stream per
   connection, so oncord decompresses each message, passes `op 0` events to `on_dispatch` and compresses them again for Phoenix.

Most plugins change data and not the program, because Phoenix's code changes with every build, and Discord's routes and
gateway JSON much less often. The oncord pages in Settings and the [native plugins](native-plugins.md) do work inside
Phoenix. They compare its bytes with a fingerprint first and stay off when those don't match. If only some don't fit a new
Phoenix, only those are off, and a notice names them. To check beforehand: `.venv/bin/python tests/check_native.py`.

`ONCORD_NATIVE=0` turns the native part off. Plugins can then be switched [another way](plugins.md#without-the-oncord-page).

## Where things are in `core/`

Each file's first lines say what it does. The ones to start with:

| | |
|---|---|
| `oncord.py` | what mitmdump loads: connects the others (`wire()`) and starts the background threads (`start()`) |
| `upstream.py`, `discord_reached.py` | how the proxy connects to Discord, and saying why when it can't |
| `http_traffic.py`, `gateway.py` | requests and gateway messages on their way past the plugins |
| `picture_lane.py` | passes Discord's small pictures on quickly, many at once |
| `plugin_loader.py`, `own_plugins.py`, `own_guard.py` | loading and calling oncord's plugins, and the user's own |
| `oncord_api.py`, `discord_api.py` | what plugins import, and the only way to ask Discord for something |
| `logins.py` | which connection and login is whose, for two Discords or two accounts at once |
| `oncord_guilds.py` | one shared picture of your servers, channels, roles and voice states |
| `slash_commands.py` | plugins' "/" commands: adds them to the list Phoenix gets, and answers them on this PC |
| `oncord_native.py`, `settings_page.py` | the files shared with Phoenix ([native-ipc.md](native-ipc.md)), and the pages in Settings |
| `launcher.py`, `updater.py`, `git_update.py` | taking over Discord's shortcuts, and new versions |
| `install_folder.py` | Linux: oncord in a folder the user chose |

The modules are loaded as top-level names (`import paths`), so a new one can't be called like a standard library module, an
installed package or a file in a plugin's folder. `tests/test_core_layout.py` checks that. `launcher.py`,
`install_folder.py` and `proxy_args.py` run on their own, with the standard library only.

## oncord in Settings

`preload/oncord_native.c` and `preload/ui/` draw the pages inside Phoenix, with Discord's own UI code. The rows are put in above
Log Out. A click on one opens a page of Phoenix that has no row, and oncord draws its own page there. A switch adds a line to
`native-requests.txt`; the proxy applies it and writes `native-state.txt`, which the page reads.

## Pictures

Discord's avatars, emojis and small pictures go through `core/picture_lane.py`, which is quicker than mitmproxy's own way. If
pictures are missing, put `"fast_pictures": false` in `~/.config/oncord/settings.json` and restart Discord: then mitmproxy passes
them on. In `oncord.log`, `pictures: the fast way works` comes with the first picture. A line that says `mitmproxy passes them on`
means that oncord went back to that by itself.

## Accounts without Phoenix

Discord gives Phoenix to accounts bit by bit. An account that isn't in yet can sign in, but sees "No Access". Phoenix decides
this from two of Discord's experiments. `core/phoenix_access.py` answers yes to the one for app access when Discord's own answer
is no or missing. It changes nothing for an account that Discord let in, and nothing about what an account may do in Discord.

It's on by default, since an account without access can't reach oncord's settings. To turn it off, put `"phoenix_access": false`
in `~/.config/oncord/settings.json` or start oncord with `ONCORD_PHOENIX_ACCESS=0`, then restart Discord. In `oncord.log`, the
line starting with `phoenix access:` says what Discord answered and what oncord did.

If you only have the normal Discord, the installer shows **Get Phoenix**, a download of about 300 MB. It needs an up-to-date
Discord from discord.com. On Linux that is the `.deb` or `.tar.gz`, or a package made from them, not Flatpak or Snap. Discord's
own updater does the download; oncord never unpacks or writes Discord's files.

## Discord PTB and Canary

oncord uses the normal Discord. If that one has no Phoenix, it takes Discord PTB, one of Discord's test versions, and goes back
when the normal one gets Phoenix. Only the shortcuts and processes of the Discord it uses are touched.

oncord doesn't work with Discord Canary yet: its Phoenix is a new build almost every day, and too much in it is different.

## Installing and updating

- Each release has a `SHA256SUMS` file, and a download that isn't on it or differs is refused. This finds damaged and swapped
  files, not a release made by someone who got into the GitHub account: the list isn't signed.
- oncord looks for a new version when you open Discord, but at most every 10 minutes, and every 6 hours while it stays open.
- On Linux and macOS a release brings its own Python and all packages, in `python/`: a build of
  [python-build-standalone](https://github.com/astral-sh/python-build-standalone), pinned in `tools/ci/python-standalone.txt`.
  If it doesn't run on a PC, `install.sh` makes a `.venv` with the system's Python, as in a git checkout. The files without a
  processor in their name have no Python: oncord up to v0.2.5 downloads those.
- On Linux and macOS an update is all or nothing: it's set up in a folder beside the old one, then the two change places. If
  anything fails, you have the version you had. `oncord update` in a terminal does the same.
- On Linux oncord is in `~/.local/share/oncord/app`. **Change** in the installer puts it elsewhere, and so does the terminal:
  `curl -fsSL https://oncord.dev/install.sh | bash -s -- --folder /mnt/games`. It gets a folder `oncord` in the one you choose.
  Updates and later installs find it there, and choosing another folder moves it. Choose `~/.local/share` to go back. Only the
  program moves: the logs and the proxy's key stay in `~/.local/share/oncord`, your settings in `~/.config/oncord`.
- What oncord put into a chosen folder is listed in its `.oncord-files`. An update keeps everything else there, and so does
  uninstalling. While the folder's disk isn't connected, Discord opens without oncord.
- `~/.local/share/oncord/app` itself is oncord's own folder: installing again replaces all of it. Only a git checkout there is never
  replaced.
- A move is noted in `~/.local/share/oncord/install-moving` first, so the next install finishes one that was cut short. If something
  is mounted inside oncord's folder, nothing is installed, updated or removed until it's unmounted.
- Releases before v0.2.9 only work in the default folder. In a chosen one, a beta stays until a newer normal version is out.
- On Windows the new setup is downloaded, and runs at the next start before Discord opens.
- A git checkout on Linux is updated when you click **Update Now** or run `oncord update`, and only if no changed file and no
  commit of yours would be lost. `git log -1 refs/oncord/before` is the commit you had. On Windows and macOS it needs `git pull`.
- If `oncord.exe` finds a damaged file, it runs its setup once more. If oncord can't start at all, it says why and opens Discord
  without oncord. The proxy ends 30 seconds after Discord was closed.
- Uninstalling removes the logs and the proxy's private key. Your settings stay (the Windows uninstaller asks), and so do your own
  plugins and petpet's GIFs. On Linux and macOS your streaks and the pictures you chose are deleted too. On Windows the
  pictures stay, and the streaks go together with your settings.

### Betas and releases

- `beta.yml` is started by hand on `dev` (`gh workflow run beta.yml --ref dev`): the checks, then a pre-release
  `v<VERSION>-beta.<N>`. The older betas are deleted. Nothing is built if only docs changed. Only an oncord with **Get beta versions** on looks at pre-releases.
- A release comes from a tag such as `v0.2.3`, which must equal `VERSION`.
- The Mac files are added when GitHub has a Mac free. `mac-again.yml` asks again for up to 5 hours.
- With **Get beta versions** switched off again, a beta installs the newest normal release. If Discord doesn't start any more, run
  the installer or, on Linux and macOS, `curl -fsSL https://oncord.dev/install.sh | bash`. Both install the normal version.
- Release builds use pinned versions (`tools/ci/`). After changing a requirements file, run `tools/ci/lock.sh`.

### The Windows installer

`oncord-installer.exe` puts its window's files into `%LOCALAPPDATA%\oncord-installer`, opens the window and removes that folder
when you close it. It needs no admin rights. If it was ended in Task Manager the folder stays until the installer is opened
again or oncord is uninstalled.

### Windows blocks the installer (error 4551 or 4556)

That is Smart App Control, a part of Windows Security that stops programs without a paid signature. oncord isn't signed, so it
can't be installed or updated on a PC where Smart App Control is on. An oncord you already have keeps working on its version.
4556, "Malicious binary reputation", means that Microsoft's servers take the file for harmful. Tell us if you see it, so that
we can report it to Microsoft.

## Discord's copy on macOS

macOS lets nothing load a library into Phoenix as Discord signed it. So `macos/oncord` makes a copy in
`~/.local/share/oncord/phoenix/` and signs that one itself. Discord's own app isn't changed. The copy has less protection:

- another program running as you could load code into it, as oncord does
- macOS can't tell you that it comes from Discord, or notice if a file in it was replaced and signed again
- it can't read what Discord's own app saved in the keychain, so you sign in once more

## The connection to Discord

The proxy always checks Discord's certificate, and no setting turns that off. It trusts two lists: the public certificate
authorities that come with mitmproxy (certifi), and those your own system trusts for websites. Discord alone and your other
programs go by the system's list too.

The second one is for PCs where an antivirus or a company's network opens encrypted connections. These put a certificate
authority of their own in the system's list, and without it oncord stayed on Discord's loading screen. It also means that:

- whoever runs such a program or network can read what you do in Discord. They could already do that without oncord.
- a program that may change the system's list decides what oncord trusts. It decides that for Discord alone too.
- the first list always counts, also for an authority that you removed from your system's. On Windows a main authority that you
  put under "Untrusted Certificates" isn't taken over, but one below it isn't noticed.
- oncord changes nothing in the system's list. It's read when the proxy starts, so after a change quit Discord,
  wait 30 seconds and open it again.

`core/upstream.py` does this, and two things more, because Discord alone does them:

- Discord often has an IPv6 and an IPv4 address. If one doesn't answer within a quarter of a second, the other is tried as well.
- The first message to Discord has no post-quantum key, because with one it takes two packets and some filters and VPNs lose the
  second. The connection is encrypted as strongly as Discord's own, but no stronger.

The updater and what plugins ask for themselves work the same way. There Python can only offer one kind of key, so a server
without it is asked again with all kinds, and that message is a big one. IPv4 gets its turn after a second and a half.

If Discord still can't be reached, `oncord.log` says `can't reach discord.com:` and the reason, and a desktop notification says it
once. If a proxy is set on your PC, Discord goes through that one and not through oncord, so most plugins can't work. The log says
that too.

## Backups from other people

A backup is a file, and it can come from somebody else. So before a restore changes anything, oncord asks and says what would
change. A second click on Restore a Backup within a minute is the yes. The old settings, colours and themes go into
`before-import-<date>.json` in the settings folder first, which can be restored in the same way. Whatever the file says:

- A plugin marked RISKY that isn't on and agreed to on this PC stays off. NoTrack is on by default, so it stays on if it was.
- These stay as they are on this PC: Update automatically, Get beta versions, Debug logging, `phoenix_access` and `fast_pictures`,
  and the settings in `STAYS_IN_PLUGINS` in `core/backup.py`, such as addresses that oncord contacts. New picture links in
  EditUsers are left out, as oncord would load them.
- The question names the plugins it would switch on, first those in `USES_OTHERS`, which use other services. Then come the plugins
  whose privacy settings change, and those that change what you send or who somebody seems to be, such as TextReplace and EditUsers.

## Private data

- `~/.local/share/oncord/mitmproxy/` holds the proxy's private key. Keep it private. On Linux and macOS only you can open oncord's
  folders.
- The proxy only passes requests on to the hosts in `preload/core/hosts.h`. `core/http_traffic.py` has the same ones, so a host
  added in one has to be added in the other.
- People paste `oncord.log` into bug reports, so log a request with `logs.where()` and an error with `logs.what()`, and never
  what someone wrote.
- NoTrack blocks the crash reports Phoenix sends through discord.com. Any that go straight to a `sentry.io` host don't pass the
  proxy.
