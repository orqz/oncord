# Contributing

Open an issue first for anything bigger than a small fix. Someone may be on it already, or Phoenix may make it impossible.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
make -C preload     # Linux: the native part
```

Plugins in Python change the data between Phoenix and Discord. They survive most Phoenix updates, so start there:
[writing-plugins.md](docs/writing-plugins.md). Native plugins, in C, change Phoenix's code, for what the data can't do:
[native-plugins.md](docs/native-plugins.md). [how-it-works.md](docs/how-it-works.md) has the big picture.

## Tests

```bash
for t in tests/test_*.py plugins/*/test*.py; do .venv/bin/python "$t" || echo "FAIL $t"; done
```

or `.venv/bin/python -m pytest`, if you have it. One plugin's: `.venv/bin/python plugins/my_plugin/test.py`. They need no network
and no account. Only `tests/test_live_gateway.py` uses a proxy on `ONCORD_PORT`, if one runs there.

- `tests/check_native.py` says whether the native part fits the Phoenix you have installed.
- `make -C preload` builds the Linux library. `make -C windows` builds the DLL, on Linux with clang, lld and Wine's headers.
- `tools/lint.sh` is CI's lint job, with the same versions of ruff and clang-format. `--fix` formats the C files. For Python:
  `ruff check --fix FILE`, then `ruff format FILE`.

`tests/helpers.py` has a fake Discord API and temporary folders, and `tests/parity_common.py` runs a plugin the way the proxy
does. Write checks as `def test_<name>()`, called under `if __name__ == "__main__"`. The files share state, so each runs in its own
process.

Test what a plugin does, not what its code says. What only shows with real messages, people and calls, try in a signed-in
Discord, on an account and in a server where that's fine.

Follow the style of the file you are in. Comments say why, not what. `.clang-format-ignore` lists the address tables, which
are lined up by hand: keep their columns.

## Rules for plugins

- Off until you switch it on, except NoTrack, the badges and what other plugins need. While off, it makes no requests.
- Act only on what the user does. No automatic messages, reactions, status cycling, mass deletes or anything else that makes
  an account behave like a bot.
- Nothing that unlocks a paid Discord feature or makes Discord believe an account has one. Sending an ordinary link to a
  picture anyone can open is fine.
- Nothing that hides your voice state from others while you still listen.
- A plugin about looks never changes your profile for other people.
- Data goes to another service only when that's the point of the plugin, and its description says so.
- No API key or application id of someone else. If a service needs one, make it a setting and stay idle until it's filled in.
- Write it yourself. Reading another client to learn how Discord or Phoenix behaves is fine, copying from it isn't
  ([originality.md](docs/originality.md)).

## Branches and versions

- `dev` is where changes go first. Each push that passes the checks on Linux and Windows becomes a beta, such as
  `v0.2.3-beta.4`, for people who switched on **Get beta versions**. So push only what you'd run yourself.
- `VERSION` names the coming release (`0.2.3`), also on `dev`. Raise it there right after a release.
- `main` has what is released. A `v0.2.3` tag on it makes the release that everyone gets.

## Before you open a pull request

- The tests and `tools/lint.sh` pass. A new plugin or fix has a test that needs no network.
- After adding a plugin or changing `core/changelog.txt`, run `python tools/gen_docs.py`. A port of a Vencord plugin needs a row
  with a link to the original in [vencord-plugins.md](docs/vencord-plugins.md).
- For C: `make -C preload` and `make -C windows` give no new warnings, and `tests/check_native.py` is OK on the Phoenix builds
  you touched.
- One topic per pull request, with short commit subjects ("ClearURLs: keep the fragment").
- If an AI tool helped, say which one and for what. You are responsible for every line either way.

By contributing you agree that your work is released under the project's license, GPL-3.0-or-later.
