# SPDX-License-Identifier: GPL-3.0-or-later
"""Does oncord's text read like a copy of Vencord, phoecord or Sunbird?

    python tools/originality.py scan [--refs DIR] [--root DIR]   list findings
    python tools/originality.py build --refs DIR                 rebuild both fingerprint files

DIR holds vencord/, phoecord/ and sunbird/. Findings in strings (plugins/*/plugin.py, core/*.py):
  - prose (3+ words): the same words, or enough shared word 3-grams (half of ours, 60% of theirs)
  - regex (18+ characters): the same pattern, or 70%+ shared character 5-grams
  - table: 6 numbers or 5 strings in the same order
Comments and documents: 10+ words in the same order (three 8-word shingles in a row).

Only salted, truncated hashes of the references are kept: tests/data/originality-refs.json (strings) and the Bloom
filter originality-shingles.bin (comments, about 1% false hits per shingle).
"""

import ast
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINGERPRINTS = ROOT / "tests" / "data" / "originality-refs.json"
SHINGLES = ROOT / "tests" / "data" / "originality-shingles.bin"
DEFAULT_REFS = Path.home() / "Downloads" / "oncord-work-unzip" / "oncord-work" / "src"
PROJECTS = ("vencord", "phoecord", "sunbird")
SALT = b"oncord-originality-1"
SRC_EXT = {".ts", ".tsx", ".js", ".jsx", ".rs", ".mjs"}
SKIP_DIRS = {".git", "node_modules", "target", "dist", "__pycache__"}

PROSE_WORDS = 3  # strings shorter than this are names, not prose
GRAM_SHARE = 0.5  # share of 3-grams that makes prose a near-copy
REGEX_MIN = 18  # shorter patterns (like https?://\S+) are too generic to tell
REGEX_SHARE = 0.7
NUM_RUN = 6
STR_RUN = 5


WHOLE_BYTES, GRAM_BYTES = 4, 3  # hash sizes (bytes): whole strings/runs, 3-grams/5-grams


def h(text, size=WHOLE_BYTES):
    return hashlib.blake2b(SALT + text.encode(), digest_size=size).hexdigest()


def hg(text):
    return h(text, GRAM_BYTES)


# normalising

WORD = re.compile(r"[a-z0-9]+")


PLACEHOLDER = re.compile(r"\$?\{[\w.:]*\}|%[sd]")


def words(text):
    """Lower-case words without format placeholders, so "Deleted {}!" and "Deleted ${name}!" compare equal."""
    return WORD.findall(PLACEHOLDER.sub(" ", text).lower())


def grams(ws, n=3):
    return {" ".join(ws[i : i + n]) for i in range(len(ws) - n + 1)}


def norm_regex(pat):
    """Whitespace dropped, and "\\/" (a slash escaped for a JS literal) as "/"."""
    return re.sub(r"\s+", "", pat).replace("\\/", "/")


def char_grams(text, n=5):
    return {text[i : i + n] for i in range(len(text) - n + 1)}


def counting(run):
    """An even step or ratio (0,1,2,3 or 128,256,512), too common to mean anything."""
    try:
        vals = [float(v) for v in run]
    except ValueError:
        return False
    steps = {round(b - a, 6) for a, b in zip(vals, vals[1:], strict=False)}
    ratios = {round(b / a, 6) if a else None for a, b in zip(vals, vals[1:], strict=False)}
    return len(steps) == 1 or (len(ratios) == 1 and None not in ratios)


def is_prose(text):
    """Three or more words with letters, not a URL, CSS name, format string or identifier."""
    return sum(1 for t in text.split() if re.search(r"[A-Za-z]{2}", t) and "://" not in t) >= PROSE_WORDS


NAME_LIKE = re.compile(r"[a-z0-9_.\-]+|[A-Z0-9_]+|[a-z]+[A-Z][A-Za-z0-9]*")


def names_only(strs):
    """Only names an interface fixes (fields, events, setting keys, file extensions)?"""
    return all(NAME_LIKE.fullmatch(s) for s in strs)


def norm_num(text):
    try:
        v = int(text, 0) if re.fullmatch(r"0[xXbBoO][0-9a-fA-F_]+|\d+", text) else float(text)
    except ValueError:
        return None
    return repr(float(v)).rstrip("0").rstrip(".")


# reference side

STR_LIT = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'|`((?:[^`\\]|\\.)*)`', re.S)
# a JS regex literal: after a token that can't end an expression
RE_LIT = re.compile(
    r"(?:(?<=[(,=:\[!&|?{};])|(?<=return)|(?<=^))\s*/((?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+)/[dgimsuyv]*",
    re.M,
)
NEW_REGEXP = re.compile(r'new RegExp\(\s*["\'`]((?:[^"\'`\\]|\\.)+)["\'`]')
RUST_REGEX = re.compile(r'Regex::new\(\s*r#*"((?:[^"])+)"')
# a bracketed list of numbers only: [1, 2.5, 0x10, -3]
NUM_LIST = re.compile(
    r"[\[{(]\s*-?(?:0[xX][0-9a-fA-F_]+|\d[\d_.]*)(?:\s*,\s*-?(?:0[xX][0-9a-fA-F_]+|\d[\d_.]*))+\s*,?\s*[\]})]"
)
NUM = re.compile(r"(?<![\w.$])(0[xX][0-9a-fA-F_]+|\d+(?:\.\d+)?)(?![\w.])")


def _files(root):
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in SKIP_DIRS]
        for f in fs:
            p = Path(d) / f
            if p.suffix in SRC_EXT and p.stat().st_size < 2_000_000:
                yield p


def _unescape(s):
    return s.replace("\\n", " ").replace('\\"', '"').replace("\\'", "'").replace("\\\\", "\\")


def build(refs_dir, compact=False):
    """Fingerprints of the reference projects under refs_dir. compact: only the plugin folders of phoecord
    and Sunbird."""
    prose_whole, prose = set(), []  # prose: list of [gram hashes] per string
    regex_whole, regexes = set(), []
    num_runs, str_runs = set(), set()
    seen_prose, seen_regex = set(), set()
    for proj in PROJECTS:
        root = Path(refs_dir) / proj
        if not root.is_dir():
            continue
        for p in _files(root):
            rel = p.relative_to(root).as_posix().lower()
            if compact and (not rel.startswith("src/") if proj == "vencord" else "plugin" not in rel):
                continue
            src = p.read_text(encoding="utf-8", errors="replace")
            lits = []
            for m in STR_LIT.finditer(src):
                s = _unescape(next(g for g in m.groups() if g is not None))
                lits.append(s)
                ws = words(s)
                if is_prose(s) and len(ws) >= PROSE_WORDS:
                    key = " ".join(ws)
                    if key not in seen_prose:
                        seen_prose.add(key)
                        prose_whole.add(h(key))
                        gs = grams(ws)
                        if len(gs) >= 2:
                            prose.append(sorted(hg(g) for g in gs))
            pats = [m.group(1) for m in RE_LIT.finditer(src)]
            pats += [m.group(1).replace("\\\\", "\\") for m in NEW_REGEXP.finditer(src)]
            pats += [m.group(1) for m in RUST_REGEX.finditer(src)]
            for pat in pats:
                n = norm_regex(pat)
                if len(n) >= REGEX_MIN and n not in seen_regex:
                    seen_regex.add(n)
                    regex_whole.add(h(n))
                    regexes.append(sorted(hg(g) for g in char_grams(n)))
            for block in NUM_LIST.finditer(src):
                nums = [v for v in (norm_num(m.group(1)) for m in NUM.finditer(block.group(0))) if v is not None]
                for i in range(len(nums) - NUM_RUN + 1):
                    run = nums[i : i + NUM_RUN]
                    if len(set(run)) >= 4 and not counting(run):
                        num_runs.add(h(",".join(run)))
            short = [
                s.strip().lower() for s in lits if 0 < len(s.strip()) <= 60 and not s.startswith(("@", "./", "../"))
            ]  # not import paths
            for i in range(len(short) - STR_RUN + 1):
                run = short[i : i + STR_RUN]
                if len(set(run)) == STR_RUN and not names_only(run):
                    str_runs.add(h("\x1f".join(run)))
    return {
        "prose_whole": sorted(prose_whole),
        "prose": prose,
        "regex_whole": sorted(regex_whole),
        "regexes": regexes,
        "num_runs": sorted(num_runs),
        "str_runs": sorted(str_runs),
    }


def pack(fp):
    """For the file: each hash list as one string of fixed-width hex."""
    out = {}
    for k, v in fp.items():
        out[k] = ["".join(x) for x in v] if k in ("prose", "regexes") else "".join(v)
    return out


def unpack(packed):
    def split(text, size):
        w = 2 * size
        return [text[i : i + w] for i in range(0, len(text), w)]

    fp = {}
    for k, v in packed.items():
        if k in ("prose", "regexes"):
            fp[k] = [split(x, GRAM_BYTES) for x in v]
        else:
            fp[k] = split(v, WHOLE_BYTES)
    return fp


def load_refs(refs_dir=None):
    refs_dir = Path(refs_dir or os.environ.get("ONCORD_REF_SRC") or DEFAULT_REFS)
    if all((refs_dir / p).is_dir() for p in PROJECTS):
        return build(refs_dir), f"sources in {refs_dir}"
    return unpack(
        json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
    ), f"fingerprints in {FINGERPRINTS.relative_to(ROOT)}"


class Index:
    def __init__(self, fp):
        self.prose_whole = set(fp["prose_whole"])
        self.regex_whole = set(fp["regex_whole"])
        self.num_runs = set(fp["num_runs"])
        self.str_runs = set(fp["str_runs"])
        self.prose = [set(x) for x in fp["prose"]]
        self.regexes = [set(x) for x in fp["regexes"]]
        self.by_gram = {}
        for i, gs in enumerate(self.prose):
            for g in gs:
                self.by_gram.setdefault(g, []).append(i)
        self.by_cgram = {}
        for i, gs in enumerate(self.regexes):
            for g in gs:
                self.by_cgram.setdefault(g, []).append(i)

    def prose_copy(self, text):
        ws = words(text)
        if not is_prose(text) or len(ws) < PROSE_WORDS:
            return None
        if h(" ".join(ws)) in self.prose_whole:
            return "identical"
        mine = {hg(g) for g in grams(ws)}
        if len(mine) < 2:
            return None
        counts = {}
        for g in mine:
            for i in self.by_gram.get(g, ()):
                counts[i] = counts.get(i, 0) + 1
        for i, shared in counts.items():
            theirs = len(self.prose[i])
            if shared >= 3 and shared / len(mine) >= GRAM_SHARE:
                return f"{shared} of {len(mine)} word 3-grams shared"
            if shared >= 5 and shared / theirs >= 0.6:
                return f"holds {shared} of the {theirs} word 3-grams of one of theirs"
        return None

    def regex_copy(self, pat):
        n = norm_regex(pat)
        if len(n) < REGEX_MIN:
            return None
        if h(n) in self.regex_whole:
            return "identical"
        mine = {hg(g) for g in char_grams(n)}
        counts = {}
        for g in mine:
            for i in self.by_cgram.get(g, ()):
                counts[i] = counts.get(i, 0) + 1
        for i, shared in counts.items():
            if shared / max(len(mine), len(self.regexes[i])) >= REGEX_SHARE:
                return f"{shared / len(mine):.0%} of 5-grams shared"
        return None

    def table_copy(self, values):
        nums = [norm_num(v) for v in values if isinstance(v, str) and NUM.fullmatch(v)]
        if len(nums) == len(values) and len(nums) >= NUM_RUN:
            for i in range(len(nums) - NUM_RUN + 1):
                run = nums[i : i + NUM_RUN]
                if len(set(run)) >= 4 and not counting(run) and h(",".join(run)) in self.num_runs:
                    return "numbers {} in the same order".format(",".join(run))
        strs = [v.strip().lower() for v in values]
        if len(strs) >= STR_RUN and not names_only([v.strip() for v in values if v.strip()]):
            for i in range(len(strs) - STR_RUN + 1):
                run = strs[i : i + STR_RUN]
                if len(set(run)) == STR_RUN and h("\x1f".join(run)) in self.str_runs:
                    return "strings {} in the same order".format(", ".join(run))
        return None


# oncord side

RE_FUNCS = {"compile", "search", "match", "fullmatch", "sub", "subn", "split", "findall", "finditer"}


def _number(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return str(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _number(node.operand)
        return "-" + inner if inner else None
    return None


def _strings(node):
    """Strings in node, joined where Python joins adjacent literals."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _strings(node.left), _strings(node.right)
        if a is not None and b is not None:
            return a + b
    return None


def extract(path):
    """(kind, line, text or values) for one oncord source file."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out, regex_nodes = [], set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in RE_FUNCS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "re"
            and node.args
        ):
            pat = _strings(node.args[0])
            if pat is not None:
                out.append(("regex", node.lineno, pat))
                regex_nodes.add(id(node.args[0]))
                for sub in ast.walk(node.args[0]):
                    regex_nodes.add(id(sub))
        if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
            elts = node.values if isinstance(node, ast.Dict) else node.elts
            nums = [_number(e) for e in elts]
            if len(elts) >= NUM_RUN and all(nums):
                out.append(("table", node.lineno, nums))
            strs = [e.value for e in elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if len(strs) >= STR_RUN and len(strs) == len(elts):
                out.append(("table", node.lineno, strs))
            if isinstance(node, ast.Dict):
                keys = [k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
                if len(keys) >= STR_RUN and len(keys) == len(node.keys):
                    out.append(("table", node.lineno, keys))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in regex_nodes:
            for part in re.split(r"\n\s*\n", node.value):  # docstrings: paragraph by paragraph
                if is_prose(part):
                    out.append(("prose", node.lineno, " ".join(part.split())))
    return out


def module_name(path):
    """How findings and the allowed list call a file: "show_connections.py", "menus.py"."""
    return path.parent.name + ".py" if path.name == "plugin.py" else path.name


def plugin_files():
    """The files whose strings are checked."""
    return sorted((ROOT / "plugins").glob("*/plugin.py")) + sorted((ROOT / "core").glob("*.py"))


def scan(index, files=None):
    findings = []
    for path in files or plugin_files():
        for kind, line, item in extract(path):
            if kind == "prose":
                why = index.prose_copy(item)
            elif kind == "regex":
                why = index.regex_copy(item)
            else:
                why = index.table_copy(item)
            if why:
                shown = item if isinstance(item, str) else ", ".join(map(str, item[:8]))
                findings.append((module_name(path), line, kind, why, shown[:110]))
    return findings


# comments and documents (shingles)

SHINGLE = 8  # words per shingle
SHINGLE_RUN = 3  # consecutive shared shingles for a finding (3 -> 10 words)
BLOOM_BITS_PER_ITEM = 10  # about 1% false hits per lookup with 7 hashes
BLOOM_K = 7
# other folders beside refs_dir that hold a reference's sources
REF_ALIASES = {"vencord": ("src_ven",), "phoecord": ("src_phoe", "phoecord-src"), "sunbird": ("src_sun",)}
DOC_EXT = {".md", ".txt", ".html"}
REF_SHINGLE_EXT = SRC_EXT | DOC_EXT | {".yml", ".yaml", ".toml", ".sh"}

_FENCE = re.compile(r"^```.*?^```", re.S | re.M)
_TICKS = re.compile(r"`([^`\n]*)`")
_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://\S+|\bwww\.\S+", re.I)
_TOKEN = re.compile(r"[A-Za-z][A-Za-z']+|\d+")
# comments and string literals of C, Rust, JS/TS; `#` comments only where # starts one
_CMT_C = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`[^`]*`', re.S)
_CMT_HASH = re.compile(r'#[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
_HASH_COMMENT_EXT = {".py", ".sh", ".yml", ".yaml", ".toml", ""}


def prose_words(text):
    """Words of prose: code blocks and links taken out, identifiers split at underscores."""
    text = _TICKS.sub(r" \1 ", _FENCE.sub(" ", text))
    text = _URL.sub(" ", text).replace("_", " ")
    return [w.lower().strip("'") for w in _TOKEN.findall(text)]


def text_words(text, suffix, comments_only=False):
    """[(word, line)] of a document, or of a source file's comments and (unless comments_only) strings."""
    if suffix in DOC_EXT:
        pieces = [(0, text)]
    else:
        pat = _CMT_HASH if suffix in _HASH_COMMENT_EXT else _CMT_C
        pieces = []
        for m in pat.finditer(text):
            s = m.group()
            if comments_only and not s.startswith(("#", "//", "/*")):
                continue
            pieces.append((m.start(), s))
    out = []
    for start, piece in pieces:
        line = text.count("\n", 0, start) + 1
        for ln, row in enumerate(piece.split("\n")):
            out += [(w, line + ln) for w in prose_words(row)]
    return out


def shingle_ok(ws):
    """Prose, not a listing: at most 2 numbers and 5+ words of 3+ letters."""
    return sum(w.isdigit() for w in ws) <= 2 and sum(len(w) >= 3 and not w.isdigit() for w in ws) >= 5


def shingles(words):
    """(index, key) for every prose shingle of a word list."""
    ws = [w for w, _ in words]
    for i in range(len(ws) - SHINGLE + 1):
        g = ws[i : i + SHINGLE]
        if shingle_ok(g):
            yield i, " ".join(g)


class Bloom:
    def __init__(self, nbits, k=BLOOM_K, data=None):
        self.m, self.k = nbits, k
        self.bits = bytearray(data) if data is not None else bytearray((nbits + 7) // 8)

    def _pos(self, key):
        d = hashlib.blake2b(SALT + b"shingle" + key.encode(), digest_size=16).digest()
        a, b = int.from_bytes(d[:8], "little"), int.from_bytes(d[8:], "little") | 1
        return [(a + i * b) % self.m for i in range(self.k)]

    def add(self, key):
        for p in self._pos(key):
            self.bits[p >> 3] |= 1 << (p & 7)

    def __contains__(self, key):
        return all(self.bits[p >> 3] >> (p & 7) & 1 for p in self._pos(key))

    def dump(self):
        return b"ONCSHG1\0" + self.m.to_bytes(8, "little") + bytes([self.k]) + bytes(self.bits)

    @classmethod
    def load(cls, raw):
        if raw[:8] != b"ONCSHG1\0":
            raise ValueError("not an oncord shingle file")
        return cls(int.from_bytes(raw[8:16], "little"), raw[16], raw[17:])


def ref_shingle_keys(refs_dir):
    keys = set()
    refs_dir = Path(refs_dir)
    for proj in PROJECTS:
        roots = [refs_dir / proj] + [refs_dir.parent / a for a in REF_ALIASES.get(proj, ())]
        for root in roots:
            if not root.is_dir():
                continue
            for d, ds, fs in os.walk(root):
                ds[:] = [x for x in ds if x not in SKIP_DIRS]
                for f in fs:
                    p = Path(d) / f
                    if p.suffix not in REF_SHINGLE_EXT or p.stat().st_size >= 2_000_000:
                        continue
                    words = text_words(p.read_text(encoding="utf-8", errors="replace"), p.suffix)
                    keys.update(k for _, k in shingles(words))
    return keys


def build_shingles(refs_dir):
    keys = ref_shingle_keys(refs_dir)
    bloom = Bloom(max(8, len(keys) * BLOOM_BITS_PER_ITEM))
    for k in keys:
        bloom.add(k)
    return bloom, len(keys)


def load_shingles(refs_dir=None):
    """From the sources when ONCORD_REF_SRC (or refs_dir) names them, else the Bloom filter file."""
    refs_dir = refs_dir or os.environ.get("ONCORD_REF_SRC")
    if refs_dir and all((Path(refs_dir) / p).is_dir() for p in PROJECTS):
        return ref_shingle_keys(refs_dir), f"sources in {refs_dir}"
    return Bloom.load(SHINGLES.read_bytes()), f"shingles in {SHINGLES.relative_to(ROOT)}"


DOC_DIRS = ("docs",)
COMMENT_DIRS = ("core", "plugins", "preload", "windows", "macos", "installer", "settings", "tools", "tests")
REPO_FILES = (
    "README.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "oncord",
    "install.sh",
)
COMMENT_EXT = {".c", ".h", ".py", ".sh"}
# generated or third-party data, not prose anyone wrote here
SKIP_FILES = {"quick_css_tokens.txt", "clear_urls_rules.json"}


def comment_files(root=None):
    """(path, comments_only) for every file the shingle channel reads."""
    root = Path(root or ROOT)
    out = []
    for name in REPO_FILES:
        p = root / name
        if p.is_file():
            out.append(
                (p, name not in ("README.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md", "CHANGELOG.md"))
            )
    gh = root / ".github"
    if gh.is_dir():
        out += [(p, False) for p in sorted(gh.rglob("*")) if p.is_file() and p.suffix in (".md", ".yml", ".yaml")]
    for d in DOC_DIRS:
        out += [(p, False) for p in sorted((root / d).rglob("*.md"))]
    for d in COMMENT_DIRS:
        base = root / d
        if not base.is_dir():
            continue
        for dp, ds, fs in os.walk(base):
            ds[:] = sorted(x for x in ds if x not in SKIP_DIRS and x != "data")
            for f in sorted(fs):
                p = Path(dp) / f
                if p.suffix in COMMENT_EXT and f not in SKIP_FILES:
                    out.append((p, True))
                elif p.suffix == ".md":
                    out.append((p, False))
    return out


def shingle_spans(ref, path, comments_only):
    """[(first line, last line, words, text)] of 10+ word runs shared with the references."""
    text = path.read_text(encoding="utf-8", errors="replace")
    # issue forms and workflows: read whole, like a document
    words = text_words(text, ".md" if path.suffix in (".yml", ".yaml") else path.suffix, comments_only)
    hits = sorted(i for i, k in shingles(words) if k in ref)
    spans, run = [], []
    for i in hits + [None]:
        if run and (i is None or i != run[-1] + 1):
            if len(run) >= SHINGLE_RUN:
                a, b = run[0], run[-1] + SHINGLE - 1
                spans.append((words[a][1], words[b][1], b - a + 1, " ".join(w for w, _ in words[a : b + 1])))
            run = []
        if i is not None:
            run.append(i)
    return spans


def scan_comments(ref, root=None):
    root = Path(root or ROOT)
    found = []
    for path, comments_only in comment_files(root):
        for first, last, n, text in shingle_spans(ref, path, comments_only):
            found.append((path.relative_to(root).as_posix(), first, last, n, text))
    return found


def main(argv):
    refs = argv[argv.index("--refs") + 1] if "--refs" in argv else None
    root = Path(argv[argv.index("--root") + 1]).resolve() if "--root" in argv else ROOT
    if argv[:1] == ["build"]:
        fp = build(refs or DEFAULT_REFS, compact=True)
        FINGERPRINTS.parent.mkdir(parents=True, exist_ok=True)
        FINGERPRINTS.write_text(json.dumps(pack(fp), separators=(",", ":")) + "\n")
        print("wrote", FINGERPRINTS, {k: len(v) for k, v in fp.items()})
        bloom, n = build_shingles(refs or DEFAULT_REFS)
        SHINGLES.write_bytes(bloom.dump())
        print("wrote", SHINGLES, n, "shingles,", len(bloom.bits), "bytes")
        return 0
    fp, where = load_refs(refs)
    files = None
    if root != ROOT:
        files = sorted((root / "plugins").glob("*/plugin.py")) + sorted((root / "core").glob("*.py"))
    found = scan(Index(fp), files)
    for f in found:
        print("{}:{}: {} ({}): {}".format(*f))
    ref, swhere = load_shingles(refs)
    spans = scan_comments(ref, root)
    for name, first, last, n, text in spans:
        print(f"{name}:{first}-{last}: comment/doc ({n} words in a row): {text[:110]}")
    print(
        f"{len(found)} findings in strings, compared with {where}; {len(spans)} in comments and docs, compared with {swhere}"
    )
    return 1 if found or spans else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
