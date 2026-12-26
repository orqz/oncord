# How it works

```
Phoenix ──► oncord's library ──► mitmproxy + core/oncord.py ──► Discord
            (loaded into it)       plugins/*/plugin.py edit requests
                                   and gateway events here
```

1. A library is loaded into Phoenix (`preload/oncord_preload.c`, `windows/oncord_win.c` or `macos/oncord_mac.c`). It sends
   Phoenix's connections to discord.com and its pictures to the oncord proxy. Voice and Discord's updater are left alone.
2. The proxy (mitmproxy in reverse mode) decrypts the traffic. Only Phoenix trusts its certificate, your system's trust store
   isn't changed.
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
| `http_traffic.py`, `gateway.py` | requests and gateway messages on their way past the plugins |
| `plugin_loader.py`, `own_plugins.py`, `own_guard.py` | loading and calling oncord's plugins, and the user's own |
| `oncord_api.py`, `discord_api.py` | what plugins import, and the only way to ask Discord for something |
| `oncord_guilds.py` | one shared picture of your servers, channels, roles and voice states |
| `slash_commands.py` | plugins' "/" commands: adds them to the list Phoenix gets, and answers them on this PC |
| `oncord_native.py`, `settings_page.py` | the files shared with Phoenix ([native-ipc.md](native-ipc.md)), and the pages in Settings |
| `launcher.py`, `updater.py`, `git_update.py` | taking over Discord's shortcuts, and new versions |

The modules are loaded as top-level names (`import paths`), so a new one can't be called like a standard library module, an
installed package or a file in a plugin's folder. `tests/test_core_layout.py` checks that. `launcher.py` and `proxy_args.py`
run on their own, with the standard library only.

## oncord in Settings

`preload/oncord_native.c` and `preload/ui/` draw the pages inside Phoenix, with Discord's own UI code. The rows are put in above
Log Out. A click on one opens a page of Phoenix that has no row, and oncord draws its own page there. A switch adds a line to
`native-requests.txt`; the proxy applies it and writes `native-state.txt`, which the page reads.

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
- On Windows the new setup is downloaded, and runs at the next start before Discord opens.
- A git checkout on Linux is updated when you click **Update Now** or run `oncord update`, and only if no changed file and no
  commit of yours would be lost. `git log -1 refs/oncord/before` is the commit you had. On Windows and macOS it needs `git pull`.
- If `oncord.exe` finds a damaged file, it runs its setup once more. If oncord can't start at all, it says why and opens Discord
  without oncord. The proxy ends 30 seconds after Discord was closed.
- Uninstalling removes the logs and the proxy's private key. Your settings stay (the Windows uninstaller asks), and so do your own
  plugins and petpet's GIFs.

### Betas and releases

- A push to `dev` runs `beta.yml`: the checks, then a pre-release `v<VERSION>-beta.<N>`. The older betas are deleted. Nothing is
  built if only docs changed. Only an oncord with **Get beta versions** on looks at pre-releases.
- A release comes from a tag such as `v0.2.3`, which must equal `VERSION`.
- The Mac files are added when GitHub has a Mac free. `mac-again.yml` asks again for up to 5 hours.
- With **Get beta versions** switched off again, a beta installs the newest normal release. If Discord doesn't start any more, run
  the installer or, on Linux and macOS, `curl -fsSL https://oncord.dev/install.sh | bash`. Both install the normal version.
- Release builds use pinned versions (`tools/ci/`). After changing a requirements file, run `tools/ci/lock.sh`.

### Windows blocks the installer (error 4551)

That is Smart App Control, a part of Windows Security that stops programs without a paid signature. oncord isn't signed, so it
can't be installed or updated on a PC where Smart App Control is on. An oncord you already have keeps working on its version.

## Discord's copy on macOS

macOS lets nothing load a library into Phoenix as Discord signed it. So `macos/oncord` makes a copy in
`~/.local/share/oncord/phoenix/` and signs that one itself. Discord's own app isn't changed. The copy has less protection:

- another program running as you could load code into it, as oncord does
- macOS can't tell you that it comes from Discord, or notice if a file in it was replaced and signed again
- it can't read what Discord's own app saved in the keychain, so you sign in once more

## Private data

- `~/.local/share/oncord/mitmproxy/` holds the proxy's private key. Keep it private. On Linux and macOS only you can open oncord's
  folders.
- The proxy only passes requests on to the hosts in `preload/core/hosts.h`. `core/http_traffic.py` has the same ones, so a host
  added in one has to be added in the other.
- People paste `oncord.log` into bug reports, so log a request with `logs.where()` and an error with `logs.what()`, and never
  what someone wrote.
- NoTrack blocks the crash reports Phoenix sends through discord.com. Any that go straight to a `sentry.io` host don't pass the
  proxy.
