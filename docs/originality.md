# Originality

We read Vencord (GPL), phoecord (GPL) and Sunbird (EUPL) to learn facts: which endpoint, which setting, what Discord sends. We
don't take their code, comments, regexes, tables, strings, keys or pictures.

Ports keep Vencord's plugin names and setting keys on purpose, so a setting means the same in both. The texts are our own.

`tests/test_originality.py` runs `tools/originality.py` and fails on a near-copy:

- Python strings of 3 or more words (descriptions, messages, docstrings): the same words, half of the 3-word groups of one of
  their strings, or a sentence of theirs inside ours
- regexes of 18 or more characters: the same one, or 70% of its 5-character groups
- lists and tables: 6 numbers or 5 strings in the same order. Lists of names, and ones that only count, don't matter
- comments, Markdown and the files in `.github`: ten words in a row. Links, code blocks and lists of numbers don't count

The repository has only salted hashes of the three projects (`tests/data/originality-*`). To rebuild them, put the sources in
`vencord`, `phoecord` and `sunbird` in the folder named by `ONCORD_REF_SRC` and run `python tools/originality.py build`.
`python tools/originality.py scan` lists what it finds.

What has to match because it's a fact (Discord's field names, endpoint paths, a product's name) is listed in the test with its
reason.
