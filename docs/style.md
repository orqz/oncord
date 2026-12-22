# Code style

Follow the file you are in and run `tools/lint.sh` before you commit. It's CI's whole lint job, with the same versions of ruff
and clang-format. `--fix` formats the C files. For Python: `ruff check --fix FILE`, then `ruff format FILE`.

`.clang-format-ignore` lists the address tables, which are lined up by hand. Keep the columns when you add a row.

Comments say why, not what. Keep the facts someone needs later: offsets, units, limits, thread rules, the reason for a
workaround.
