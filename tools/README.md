# tools/

Scripts for working on oncord. Releases don't have them. Run the Python ones with the venv:
`.venv/bin/python -I tools/re/phx.py str "Log Out"`.

- `lint.sh`: CI's lint job. `--fix` formats the C files
- `gen_docs.py`: writes `CHANGELOG.md` (from `core/changelog.txt`), the tables in `docs/plugins.md`, the plugin counts and the
  plugin texts on the website. `--check` only looks
- `originality.py`: looks for near-copies of other clients ([originality.md](../docs/originality.md))
- `re/`: finding functions in Phoenix. `phx.py` (Linux), `macho.py` (macOS), `native_fn.py` (rows for a plugin's
  `native.addr.h`), `port.py` (moves all tables to a new build), `debug_fields.py` (struct offsets). They need capstone and numpy
- `phoenix-test/`: a second, hidden Phoenix with oncord, on copies of your data
- `dev/same_code.sh`: is the compiled native code still the same as before? For changes that should only touch comments or names
- `make-images.py`: draws the icons and badges from `assets/logo.svg`
- `deploy-site.sh`: uploads `site/` to oncord.dev (`ONCORD_DEPLOY_HOST`)
- `ci/`: the pinned packages CI uses, updated by `lock.sh`. `beta.py` numbers the betas and deletes old ones,
  `tests.sh` runs all tests, `mac_again.py` asks GitHub again for a Mac, `licences.py` collects the licences for Windows
