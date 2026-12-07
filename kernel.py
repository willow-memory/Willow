"""kernel.py: answers questions from your own files. Python 3.9+, stdlib only.
    python kernel.py init    --box DIR --pile FOLDER --key FILE [--words FILE]
    python kernel.py init    --box DIR [--pile FOLDER] --from NAME=FOLDER|NAME=@LIST ... --key FILE
    python kernel.py bite    --box DIR "your question"
    python kernel.py propose --box DIR --file SUGGESTIONS.jsonl
    python kernel.py seal    --box DIR proposal:<sha256>
    python kernel.py decline --box DIR proposal:<sha256>
    python kernel.py verify  --box DIR
    python kernel.py out     --box DIR
    python kernel.py words   --box DIR --words FILE
    python kernel.py pair    --box DIR --key FILE
    python kernel.py rekey   --box DIR
    python kernel.py move    --box DIR [--pile FOLDER] [--from NAME=FOLDER|NAME=@LIST ...]
    python kernel.py test

The pile (--pile) is your own folder, and it is only ever read. Your files
may live in several places instead, or as well: each --from is a source,
a folder or a list of files (one path a line), read where it is, never
copied; its passages are named under NAME. The box
(--box) is a folder this script keeps its record in, never inside a folder it
reads (what is kept beside a box would be read as your files). The key (--key)
is a file of 32 random bytes, readable only by you and kept outside the box: it
is what approves an answer.

    init     makes the box and your key, and links your folder. --words names
             your own words list, kept like the key: a line `due = next, later`
             reads your word "due" as any of the words your files use
    bite     a question against your files. An answer you approved for these
             words comes first (exit 0). Else up to three passages of your
             files that hold the question's words (exit 0: your files say it);
             a passage that only asks the question back is marked `echo` and
             answers nothing. Else nothing (exit 42). Web pages are read as
             the text they show
    propose  suggested answers (from a model, say), one JSON object a line:
             {path, data, cites, claim}. Each needs a plain relative path, a
             claim that says why, and cites only from what the last bite
             returned. One that passes waits for you (exit 42); nothing is
             written yet
    seal     your approval of one suggestion: an HMAC-SHA-256 over its exact
             hash, made with your key. Only then is it written, and given as
             the answer to its question
    decline  your No to one suggestion, proved with your key the same way:
             it is never offered again, and can't be sealed after
    verify   re-checks every row of the record and every approval and No: a
             forged one is never accepted, whatever it claims
    out      what is waiting for your approval (exit 42 while anything is)
    pair     gives the box a key pair: a private half made in the new file
             you name, which signs your approvals from then on, and a public
             half kept in the box, which checks them with no secret. The key
             can then live where nothing that asks questions can read it
    rekey    after pair, once: checks every approval and No made with the
             old key a last time and signs for them all in one row. From
             then on the old key is not read, and can be put away
    move     your folders, moved: the box reads the pile and sources you name
             from now on, and a row proved with your key says so. The record
             pins the folders and the key a box was made with; settings
             edited to name others are refused until you move them
    test     runs every step once in a temporary folder and checks eight
             properties

The record is one JSON line per step. Each row holds the SHA-256 of the row
before it, starting from 64 zeros, so editing any past row breaks the chain.
It keeps hashes and places (a file's mark under the box's own secret, and
the line), never the words of a question or of your files, nor a file's name. Writes take a file lock and are fsynced; a half-written last
line is refused, not repaired.

Exit codes:
    0   a person said it: your files hold it, or you approved it
    42  not enough to say a person said it is true
    2   refused: a bad command line, a box that isn't yours, a record that
        doesn't verify. Nothing is written past a break.
"""

from __future__ import annotations

# Python's own library and nothing else, never an add-on: the core reaches
# nothing that extends it, and runs the same with every add-on gone (CONST-III-6)
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import stat
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: msvcrt locks a byte of the record instead
    fcntl = None  # type: ignore[assignment]
try:
    import msvcrt
except ImportError:
    msvcrt = None  # type: ignore[assignment]

GENESIS = "0" * 64
ALIVE, ESCALATE, REFUSED = 0, 42, 2  # 42: silence escalates to the person (CONST-0-6)
ROW_KEYS = {"n", "kind", "who", "family", "standing", "version", "ts", "prev", "hash"}
VERSION = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
WORD = re.compile(r"[^\W_]+")  # a word: letters and digits, no underscore
TOP = 3  # chunks served for a bite
HOLD = 0.5  # the share of a bite's words a chunk must hold
#: Words that never count toward holding a bite: "how do I bake sourdough
#: bread" is not held by a chunk that says "how" and "do". English; a bite in
#: another language keeps every word. "anything", "someone" and their kin name
#: no topic either: "did i promise siobhan anything" is held by the promise.
FUNCTION = frozenset(
    "a an the and or but if of to in on at by for from with about as into than"
    " then so is are was were be been being am do does did done have has had i"
    " me my we our you your he she it its they them their this that these those"
    " what which who whom whose when where why how much many can could would"
    " should will shall may might must not no yes there here s t"
    " anything something nothing everything anyone someone everyone anybody"
    " somebody everybody nobody anywhere somewhere everywhere nowhere".split()
)
SNIFF = 8192  # bytes looked at to tell text from binary: a NUL byte means binary
MAX_FILE = 1_000_000  # bytes read from one file of the pile
MAX_CHUNK = 500  # characters in one chunk


# ── the record ──────────────────────────────────────────────────────────────
def canon(row: dict) -> str:
    """Canonical JSON: keys sorted, no spaces, UTF-8 kept as is."""
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def h256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# What this process has read whole and found holding, by the record's path:
# how many bytes, their SHA-256 (and the hash object, to go on from), how
# many rows, and the last row's hash. In
# this process's memory only, never on disk: `append` reads the record again
# under its lock, and while the file still starts with exactly those bytes
# (the record only grows), only the rows after them need reading and checking.
CHECKED: dict[str, tuple] = {}


def read(path: Path) -> tuple[list[dict], list[str]]:
    """(rows, breaks). Every break is said; an empty list means the chain holds.
    The bytes this process already read whole and found holding are held
    to them by their SHA-256 and parsed again into rows of their own (never
    rows handed out before, which a caller may have changed); only the rows
    after them are checked again. Anything else, and every row is checked."""
    if not path.exists():
        return [], []
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        # append-only; repairing it is a person's act, never this code's (CONST-0-5)
        return [], ["torn tail: the last line is unterminated; a human looks first"]
    held = _since(path, raw)
    if held is not None:
        size, rows = held
        before = [
            json.loads(line) for line in raw[:size].decode("utf-8").split("\n")[:-1]
        ]
        return before + rows, []
    rows, breaks = _chained(raw.decode("utf-8"), 0, GENESIS)
    if not breaks:
        last = rows[-1]["hash"] if rows else GENESIS
        seen = hashlib.sha256(raw)
        CHECKED[str(path)] = (len(raw), seen.hexdigest(), seen, len(rows), last)
    return rows, breaks


def _since(path: Path, raw: bytes) -> tuple[int, list[dict]] | None:
    """When `raw` starts with exactly the bytes this process checked whole
    (compared by their SHA-256) and every row after them holds: (how many
    bytes were checked before, the rows after them), CHECKED brought up to
    the whole of `raw`. Otherwise None, and nothing is kept from it."""
    kept = CHECKED.get(str(path))
    if kept is None or len(raw) < kept[0] or not raw.endswith(b"\n"):
        return None
    size, sha, _, n, last = kept
    seen = hashlib.sha256(raw[:size])
    if seen.hexdigest() != sha:
        return None
    rows, breaks = _chained(raw[size:].decode("utf-8"), n, last)
    if breaks:
        return None
    n, last = n + len(rows), rows[-1]["hash"] if rows else last
    seen.update(raw[size:])
    CHECKED[str(path)] = (len(raw), seen.hexdigest(), seen, n, last)
    return size, rows


def tail(path: Path) -> tuple[int, str, list[str]]:
    """(how many rows, the last row's hash, breaks): what `append` needs,
    with every byte of the record held to what was checked. The bytes this
    process already read whole and found holding are only compared, by
    their SHA-256; the rows after them are read and checked as `read` does.
    Anything else, and the whole record is read again."""
    raw = path.read_bytes() if path.exists() else b""
    if _since(path, raw) is not None:
        _, _, _, n, last = CHECKED[str(path)]
        return n, last, []
    rows, breaks = read(path)
    return len(rows), rows[-1]["hash"] if rows else GENESIS, breaks


def _wrote(path: Path, line: bytes, row: dict) -> None:
    """The row `append` just wrote, under its lock, after a `tail` that held:
    what this process has checked now ends with it."""
    kept = CHECKED.get(str(path))
    if kept is None or kept[3] != row["n"] or kept[4] != row["prev"]:
        return
    seen = kept[2].copy()
    seen.update(line)
    n = row["n"] + 1
    CHECKED[str(path)] = (kept[0] + len(line), seen.hexdigest(), seen, n, row["hash"])


def _chained(data: str, n: int, prev: str) -> tuple[list[dict], list[str]]:
    """The rows in `data`, the first of them row `n` after `prev`, each held
    to the one before it, and every break said."""
    rows: list[dict] = []
    breaks: list[str] = []
    # "\n" only: canon keeps a raw U+2028,
    # U+2029 or U+0085 in a string (a file name in a served `where`), and
    # str.splitlines() would cut the row there and brick the box
    lines = data.split("\n")[:-1] if data else []
    for i, line in enumerate(lines, n):
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict) or not ROW_KEYS <= row.keys():
            breaks.append(f"line {i}: garbled, not a record row")
            continue
        body = {k: v for k, v in row.items() if k != "hash"}
        if row["prev"] != prev or h256(canon(body)) != row["hash"]:
            breaks.append(f"row {row['n']}: chain broken")
        if isinstance(row["n"], bool) or row["n"] != n + len(rows):
            breaks.append(f"row {row['n']!r}: out of place, it is row {n + len(rows)}")
        rows.append(row)
        prev = row["hash"]
    return rows, breaks


def append(box: Path, ts: str, kind: str, who: str = "kernel", **fields) -> dict:
    """One row on the chain, under a lock, fsynced with its directory."""
    path = box / "record.jsonl"
    with path.open("a+", encoding="utf-8", newline="") as f:
        lock(f)
        n, last, breaks = tail(path)  # the true tail, read under the lock
        if breaks:
            raise RuntimeError("; ".join(breaks))
        # only the person ratifies (CONST-0-2)
        sealed = kind == "seal" and who == "human"
        row = {"n": n, "kind": kind, "who": who, "family": "kernel"}
        row.update(standing="sealed" if sealed else "unattested", version=VERSION)
        row.update(ts=ts, where=fields.pop("where", None), **fields)
        row["prev"] = last
        row["hash"] = h256(canon(row))
        f.write(canon(row) + "\n")
        f.flush()
        os.fsync(f.fileno())
        _wrote(path, (canon(row) + "\n").encode("utf-8"), row)
    if row["n"] == 0 and hasattr(os, "O_DIRECTORY"):  # the new name survives a crash
        d = os.open(box, os.O_DIRECTORY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    return row


def lock(f) -> None:
    """One writer at a time: flock where there is one; on Windows, msvcrt's
    lock on the record's first byte, tried until it is free (its own retry
    gives up after ten seconds)."""
    if fcntl is not None:
        fcntl.flock(f, fcntl.LOCK_EX)
    elif msvcrt is not None:
        f.seek(0)
        while True:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                return
            except OSError:
                continue


# ── the seal and the bite key ───────────────────────────────────────────────
def said(subject: str, act: str = "seal", asked: str | None = None) -> bytes:
    """What a seal or a No is made over: the act ("seal", or "decline"), a
    unit separator, the subject; and, for a seal that names the question it
    answers, another separator and that question's key."""
    parts = (act, subject) if asked is None else (act, subject, asked)
    return "\x1f".join(parts).encode()


def proof(key: bytes, subject: str, act: str = "seal", asked: str | None = None) -> str:
    """HMAC-SHA-256 under their key, over what is said (`said`)."""
    return hmac.new(key, said(subject, act, asked), hashlib.sha256).hexdigest()


# ── a place, kept by the record without its name ────────────────────────────
# A file's path is often words about a person (narrators/rosa-delgado/...),
# and a row on the chain is kept for good. So a bite row keeps where it
# served a passage as `place`: HMAC-SHA-256 of the path under the box's own
# place secret (kernel.json's `place_key`, never in the record), then the
# line. The box names it again while the file is there (`places`); a copy
# of the record alone can't be matched to a guessed path, and once the file
# is gone nothing in the record names it. Rows from before keep `where`.
def place_mark(cfg: dict, path: str) -> str:
    """The mark a bite row keeps for a file in place of its name: HMAC-SHA256
    of the path under the box's own secret, so the record alone names no
    file, and the box, while it reads that file, names it again (#424)."""
    return hmac.new(
        bytes.fromhex(cfg["place_key"]), path.encode(), hashlib.sha256
    ).hexdigest()


def placed(box: Path, cfg: dict) -> dict:
    """CFG with a place secret: a box made before places were kept this way
    gets one, written once under the record's lock, so two bites at once
    keep the same secret."""
    if "place_key" in cfg:
        return cfg
    with (box / "record.jsonl").open("a+", encoding="utf-8") as f:
        lock(f)
        cfg = config(box)
        if "place_key" not in cfg:
            cfg["place_key"] = secrets.token_hex(32)
            new = box / "kernel.json.new"
            new.write_text(json.dumps(cfg, sort_keys=True) + "\n")
            os.replace(new, box / "kernel.json")
    return cfg


def places(box: Path) -> dict[str, str]:
    """Each file the box reads now, by its place mark: what a bite row's
    `place` names, while the file is there. A part that can't be read now
    (a source moved away) names nothing, and the rest still do."""
    cfg = config(box)
    if "place_key" not in cfg:
        return {}
    parts = [("", Path(cfg["pile"]), False)] if "pile" in cfg else []
    for name, at in sorted(sources(cfg).items()):
        parts.append((f"{name}/", at, cfg["sources"][name].startswith("@")))
    paths = set()
    for under, at, is_list in parts:
        try:
            paths |= {
                under + c["path"] for c in (list_chunks if is_list else chunks)(at)
            }
        except OSError:
            continue
    return {place_mark(cfg, p): p for p in sorted(paths)}


def where_of(ref: dict, marks: dict[str, str]) -> str | None:
    """Where a served passage was, as `path:line`, from a bite row's entry:
    its `where` on a row from before places were marked, else its `place`
    named by MARKS (from `places`); None once the file isn't in the box."""
    if "where" in ref:
        return ref["where"]
    mark, _, line = str(ref.get("place", "")).rpartition(":")
    return f"{marks[mark]}:{line}" if mark in marks else None


# ── what the box was made with, pinned on its record ────────────────────────
# kernel.json is a file in the box, and whoever can write the box can write
# it: point it at a key of their own, a public half of their own, or another
# folder (~/.ssh), and every row still chains (#436). So the record pins what
# it was made with: the boot row holds the folders' hashes and the key's id,
# an HMAC under the key that names it without saying it. A box from before
# is pinned at its first use (a bite pins its folders, a seal or No its key),
# and is only as safe as it was then. A key pair is pinned by the first
# `pair` row, proved with the key it replaces (or by `rekey`, where `pair`
# couldn't read it); folders move only by `move`, proved with the person's
# key. A record rewritten whole is a new record: a pin of its tip kept
# outside the box (tip-pin) is what catches that. Nor can a symmetric key
# vouch once it is put away: a crossing to a key pair stands on its rekey
# row, so one appended whole by someone with a key pair of their own is
# caught by the public half written down outside the box, not by this.
KEY_ID = b"willow key id"
FOLDERS = ("pile_sha256", "sources_sha256")


def key_id(secret: bytes) -> str:
    """What the record keeps of a key: an HMAC under it of a fixed text,
    which only that key makes and from which the key can't be had."""
    return hmac.new(secret, KEY_ID, hashlib.sha256).hexdigest()


def folders_of(cfg: dict) -> dict[str, str | None]:
    """The hashes of the folders a box's settings read, as its boot row
    keeps them: the pile folder's path, the sources' names and paths."""
    return {
        "pile_sha256": h256(pin_text(cfg["pile"])) if "pile" in cfg else None,
        "sources_sha256": h256(canon(cfg["sources"])) if cfg.get("sources") else None,
    }


def pin_text(v: object) -> str:
    """A pile's path as its hash is taken: the text itself, and anything an
    edit put in its place as its canon, so it differs and never raises."""
    return v if isinstance(v, str) else canon({"not a path": v})


def moved(r: dict) -> str:
    """What a `move` row is proved over: the folders it moves the box to."""
    return "folders:" + h256(canon({f: r.get(f) for f in FOLDERS}))


def hmac_at(cfg: dict) -> Path | None:
    """The file of the secret that proves HMAC seals: the key, or with a
    key pair the one from before it, while the box names it."""
    at = cfg.get("old_key") if "pub" in cfg else cfg.get("key")
    return Path(at) if isinstance(at, str) and at else None


def pins(box: Path, rows: list[dict], cfg: dict) -> tuple[dict, str | None]:
    """(what the record pins, why it can't be told): `key_id`, `folders`
    (with `folders_at`, its row) and `pub` (with `pub_at`), each only once
    pinned. A `pair` or `move` row that doesn't prove is passed over; one
    that can't be checked, since the key that proves it can't be read now,
    is the why."""
    pin: dict = {}
    got: list = []  # the HMAC secret, read once and only if a row needs it

    def under(r: dict, subj: str, act: str, field: str = "proof") -> bool | None:
        if not got:
            at = hmac_at(cfg)
            got.extend(read_key(at, box) if at else (None, "the box names no key"))
        if got[0] is not None and "key_id" in pin and key_id(got[0]) != pin["key_id"]:
            got[:] = [None, "kernel.json names another key than the one this box was made with"]  # fmt: skip
        if got[0] is None:
            return None
        return hmac.compare_digest(proof(got[0], subj, act).encode(), str(r.get(field)).encode())  # fmt: skip

    for r in rows:
        kind = r["kind"]
        if kind in ("boot", "pin") and (kind == "pin" or r["n"] == 0):
            if "key_id" not in pin and isinstance(r.get("key_id"), str):
                pin["key_id"] = r["key_id"]
            if "folders" not in pin and any(f in r for f in FOLDERS):
                pin["folders"] = {f: r.get(f) for f in FOLDERS}
                pin["folders_at"] = r["n"]
        elif kind == "pair" and "pub" not in pin and isinstance(r.get("pub"), str):
            if "proof" not in r and "key_id" not in pin:
                good: bool | None = True  # paired before keys were pinned
            elif "proof" in r:
                good = under(r, r["pub"], "pair")
            else:  # paired where the old key couldn't be read: rekey proves it
                later = [x for x in rows if x["kind"] == "rekey" and x["n"] > r["n"]]
                good = (
                    under(later[0], r["pub"], "pair", "pair_proof") if later else False
                )
            if good is None:  # its key is put away: the crossing stands for it
                pub = pub_of({"pub": r["pub"]})
                at = crossing(pub, rows)[0] if pub else None
                good = at is not None and at > r["n"]
            if good:
                pin["pub"], pin["pub_at"] = r["pub"], r["n"]
        elif kind == "move":
            if "sig" in r:
                pub = pub_of({"pub": pin["pub"]}) if "pub" in pin else None
                good = pub is not None and ed_holds(
                    pub, said(moved(r), "move"), r["sig"]
                )
            else:
                good = under(r, moved(r), "move")
            if good is None:
                return pin, (
                    f"the box's folders were moved at row {r['n']}, and that is "
                    f"checked with your key: {got[1]}"
                )
            if good:
                pin["folders"] = {f: r.get(f) for f in FOLDERS}
                pin["folders_at"] = r["n"]
    return pin, None


def drift(box: Path, rows: list[dict], cfg: dict, key: bool = False) -> str | None:
    """Why the box's settings aren't what its record pins, or None: other
    folders, another public half, or with `key` (when the person's key is
    read anyway) another key. A key that can't be read is not drift: what
    reads it says why. Without `key` the key is read only to check a `move`
    proved by HMAC (a key pair's is checked with its public half): a box
    whose folders were moved reads its key to know they were its person's."""
    pin, why = pins(box, rows, cfg)
    if why is not None:
        return why
    if "folders" in pin and pin["folders"] != folders_of(cfg):
        return (
            f"kernel.json names other folders than the record holds "
            f"(row {pin['folders_at']}); if you moved them, run: kernel.py move"
        )
    return key_drift(box, cfg, pin, key)


def key_drift(box: Path, cfg: dict, pin: dict, key: bool) -> str | None:
    """`drift`'s keys: with `key` the secret, then the public half (a pair
    the wrong secret can't prove is never pinned, so the secret says why)."""
    at = hmac_at(cfg) if key and "key_id" in pin else None
    secret = read_key(at, box)[0] if at else None
    if secret is not None and key_id(secret) != pin["key_id"]:
        return "kernel.json names another key than the one this box was made with"
    if "pub" in pin and cfg.get("pub") != pin["pub"]:
        return f"kernel.json names another public key than the one paired at row {pin['pub_at']}"  # fmt: skip
    if "pub" not in pin and "pub" in cfg:
        return "kernel.json names a public key the record never paired"
    return None


def pin_first(box: Path, rows: list[dict], cfg: dict, ts: str, key: bool) -> None:
    """A box from before keys and folders were pinned: what it reads now, and
    with `key` the key that is proving an act, pinned once, at first use."""
    pin, _ = pins(box, rows, cfg)
    more: dict = {}
    if "folders" not in pin:
        more.update({f: v for f, v in folders_of(cfg).items() if v is not None})
    at = hmac_at(cfg) if key and "key_id" not in pin and "pub" not in cfg else None
    secret = read_key(at, box)[0] if at else None
    if secret is not None:
        more["key_id"] = key_id(secret)
    if more:
        append(box, ts, "pin", **more)


# ── the key pair: Ed25519 (RFC 8032), checked by one rule ───────────────────
# A seal by a key pair is signed with the private half and checked with the
# public one, which is no secret: whoever reads the record can check it, and
# only the holder of the private half can make it (docs/design/key-pair.md).
# Plain Python: correct, not constant-time; it signs at a person's click.
ED_P = 2**255 - 19
ED_L = 2**252 + 27742317777372353535851937790883648493
ED_D = -121665 * pow(121666, ED_P - 2, ED_P) % ED_P
ED_I = pow(2, (ED_P - 1) // 4, ED_P)
ED_ZERO = (0, 1, 1, 0)  # the neutral point, as (X, Y, Z, T)


def ed_add(a: tuple, b: tuple) -> tuple:
    x = (a[1] - a[0]) * (b[1] - b[0]) % ED_P
    y = (a[1] + a[0]) * (b[1] + b[0]) % ED_P
    c = 2 * a[3] * b[3] * ED_D % ED_P
    d = 2 * a[2] * b[2] % ED_P
    e, f, g, h = y - x, d - c, d + c, y + x
    return (e * f % ED_P, g * h % ED_P, f * g % ED_P, e * h % ED_P)


def ed_times(n: int, p: tuple) -> tuple:
    q = ED_ZERO
    while n > 0:
        if n & 1:
            q = ed_add(q, p)
        p = ed_add(p, p)
        n >>= 1
    return q


def ed_same(a: tuple, b: tuple) -> bool:
    return (a[0] * b[2] - b[0] * a[2]) % ED_P == 0 and (
        a[1] * b[2] - b[1] * a[2]
    ) % ED_P == 0


def ed_point(s: bytes) -> tuple | None:
    """The point 32 bytes name, or None: a y of p or more, an x that is no
    square root, a zero x written as negative, or one of the eight points of
    small order (the rule's second and third lines)."""
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    if y >= ED_P:
        return None
    x2 = (y * y - 1) * pow(ED_D * y * y + 1, ED_P - 2, ED_P) % ED_P
    x = pow(x2, (ED_P + 3) // 8, ED_P)
    if (x * x - x2) % ED_P:
        x = x * ED_I % ED_P
    if (x * x - x2) % ED_P or (x == 0 and sign):
        return None
    if (x & 1) != sign:
        x = ED_P - x
    pt = (x, y, 1, x * y % ED_P)
    return None if ed_same(ed_times(8, pt), ED_ZERO) else pt


ED_BASE = ed_point((4 * pow(5, ED_P - 2, ED_P) % ED_P).to_bytes(32, "little"))


def ed_packed(p: tuple) -> bytes:
    zi = pow(p[2], ED_P - 2, ED_P)
    x, y = p[0] * zi % ED_P, p[1] * zi % ED_P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def ed_h(data: bytes) -> int:
    return int.from_bytes(hashlib.sha512(data).digest(), "little")


def ed_half(seed: bytes) -> tuple[int, bytes]:
    h = hashlib.sha512(seed).digest()
    return (int.from_bytes(h[:32], "little") & ((1 << 254) - 8)) | (1 << 254), h[32:]


def ed_public(seed: bytes) -> bytes:
    """The public half of a 32-byte private half."""
    return ed_packed(ed_times(ed_half(seed)[0], ED_BASE))


def ed_sign(seed: bytes, message: bytes) -> bytes:
    a, prefix = ed_half(seed)
    pub = ed_packed(ed_times(a, ED_BASE))
    r = ed_h(prefix + message) % ED_L
    big_r = ed_packed(ed_times(r, ED_BASE))
    k = ed_h(big_r + pub + message) % ED_L
    return big_r + ((r + k * a) % ED_L).to_bytes(32, "little")


def ed_check(pub: bytes, message: bytes, sig: bytes) -> bool:
    """True only for a signature the rule takes: S below L, A and R each a
    point by `ed_point`, and [S]B = R + [k]A with no cofactor. Every port
    checks by this rule and no other, so no port takes what another refuses."""
    if len(pub) != 32 or len(sig) != 64:
        return False
    a, r = ed_point(pub), ed_point(sig[:32])
    s = int.from_bytes(sig[32:], "little")
    if a is None or r is None or s >= ED_L:
        return False
    k = ed_h(sig[:32] + pub + message) % ED_L
    return ed_same(ed_times(s, ED_BASE), ed_add(r, ed_times(k, a)))


#: what was checked in this run, by the public half and what it was asked:
#: a check is 2.5 ms, and a question reads the record's seals each time.
#: Never kept on disk: a file of checked rows is one a forgery could be
#: written into
ED_CHECKED: dict[tuple, bool] = {}


def ed_holds(pub: bytes, message: bytes, sig_hex: object) -> bool:
    try:
        sig = bytes.fromhex(sig_hex) if isinstance(sig_hex, str) else b""
    except ValueError:
        return False
    at = (pub, message, sig)
    if at not in ED_CHECKED:
        ED_CHECKED[at] = ed_check(pub, message, sig)
    return ED_CHECKED[at]


def pub_of(cfg: dict) -> bytes | None:
    """The box's public half, or None when it has none or it is no key: 32
    bytes that name a point of prime order (the rule's last line)."""
    try:
        pub = bytes.fromhex(cfg.get("pub") or "")
    except (ValueError, TypeError):
        return None
    at = ("pub", pub)
    if at not in ED_CHECKED:
        pt = ed_point(pub) if len(pub) == 32 else None
        ED_CHECKED[at] = pt is not None and ed_same(ed_times(ED_L, pt), ED_ZERO)
    return pub if ED_CHECKED[at] else None


def words(text: str) -> list[str]:
    """A text's words, lowercased and composed (NFC): a file that spells é as
    e and a combining accent, as macOS often saves it, holds the é you type."""
    return WORD.findall(unicodedata.normalize("NFC", text.lower()))


def bite_key(text: str) -> str | None:
    """The SHA-256 of the words in order, one space between: the same question
    retyped in another case or punctuation has the same key."""
    ws = words(text)
    return h256(" ".join(ws)) if ws else None


def subject_of(prop: dict) -> str:
    keys = ("path", "data", "cites", "claim")
    return "proposal:" + h256(canon({k: prop[k] for k in keys}))


# ── the box: theirs ─────────────────────────────────────────────────────────
def config(box: Path) -> dict:
    return json.loads((box / "kernel.json").read_text(encoding="utf-8"))


def in_reach(key: Path, pile: str | None, srcs: dict[str, str]) -> bool:
    """Whether a box reading `pile` and `srcs` (NAME -> folder or @list, as
    kernel.json holds them) would read `key` as a passage: it lies in the pile
    folder or a source folder, or a source list names it. Where it lies is
    judged by where it really is, so a link or a `..` doesn't hide it. A
    hidden folder is not read, but a key kept there is refused all the same:
    the folder is theirs, and that rule of reading is not a place to hide."""
    k = key.resolve()
    for at in ([pile] if pile else []) + list(srcs.values()):
        if at.startswith("@"):
            if k in listed(Path(at[1:])):
                return True
        elif k.is_relative_to(Path(at).resolve()):
            return True
    return False


def identities(paths: tuple[Path, ...]) -> set[tuple[int, int]]:
    """Each file's (device, inode), taken once before a folder is read: a file
    there with one of these is that file, by any name, link or hard link.
    One not there is left out."""
    out = set()
    for k in paths:
        try:
            st = os.stat(k)
        except (OSError, ValueError):
            continue
        out.add((st.st_dev, st.st_ino))
    return out


def one_of(p: Path, ids: set[tuple[int, int]]) -> bool:
    """Whether `p` is one of the files `ids` names; no stat when there are none."""
    if not ids:
        return False
    try:
        st = p.stat()
    except (OSError, ValueError):
        return False
    return (st.st_dev, st.st_ino) in ids


def regular(p: Path, ids: set[tuple[int, int]]) -> bool:
    """Whether `p` is a regular file (through a link) and none of `ids`, by
    the one stat `is_file` would have made."""
    try:
        st = p.stat()
    except (OSError, ValueError):
        return False
    return stat.S_ISREG(st.st_mode) and (st.st_dev, st.st_ino) not in ids


def read_key(path: Path, box: Path) -> tuple[bytes | None, str | None]:
    """Their key: hex in a file outside the box and outside every folder the
    box reads, readable only by them. It is the human key the constitution
    requires (CONST-0-4)."""
    if path.resolve().is_relative_to(box.resolve()):
        return None, "the key can't live inside the box"
    try:  # a box whose settings can't be read has no key to hide in it
        cfg = config(box)
        reach = in_reach(path, cfg.get("pile"), cfg.get("sources", {}))
    except (OSError, ValueError, AttributeError):
        reach = False
    if reach:
        return None, "the key can't live inside a folder the box reads"
    try:
        if os.name == "posix" and path.stat().st_mode & 0o077:
            return None, f"{path} is readable beyond its owner; chmod 600 it"
        return bytes.fromhex(path.read_text(encoding="utf-8").strip()), None
    except (OSError, ValueError) as e:
        return None, f"the key could not be read: {type(e).__name__}"


def parse_words(text: str) -> tuple[dict[str, list[str]], str | None]:
    """Their words list: a line `due = next, overdue` reads their word "due"
    as any of their folder's words after the `=`. Blank lines and `#` lines
    are skipped; one word on the left, one word between each comma."""
    out: dict[str, list[str]] = {}
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        left, eq, right = s.partition("=")
        theirs = [words(x) for x in right.split(",")]
        if not eq or len(words(left)) != 1 or any(len(t) != 1 for t in theirs):
            return (
                {},
                f"words list line {n}: one word = one or more words, a comma between",
            )
        mine = out.setdefault(words(left)[0], [])
        for [t] in theirs:
            if t != words(left)[0] and t not in mine:
                mine.append(t)
    return {w: sorted(ts) for w, ts in out.items() if ts}, None


def read_words(path: Path, box: Path) -> tuple[dict | None, str, str | None]:
    """Their words list, kept like their key: outside the box, readable only
    by them. Returns (the list, its SHA-256, why not)."""
    if path.resolve().is_relative_to(box.resolve()):
        return None, "", "the words list can't live inside the box"
    try:
        if os.name == "posix" and path.stat().st_mode & 0o077:
            return None, "", f"{path} is readable beyond its owner; chmod 600 it"
        raw = path.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, ValueError) as e:
        return None, "", f"the words list could not be read: {type(e).__name__}"
    alias, why = parse_words(text)
    return (None, "", why) if why else (alias, hashlib.sha256(raw).hexdigest(), None)


def source_of(given: str) -> tuple[str, str] | str:
    """(name, folder or @list) from NAME=FOLDER or NAME=@LIST, or why not."""
    name, eq, at = given.partition("=")
    if not eq or not name or at in ("", "@"):
        return f"{given}: a source is NAME=FOLDER or NAME=@LIST"
    if "/" in name or "\\" in name or name.startswith("."):
        return f"{name}: a source's name is plain, no / and not starting with ."
    where = Path(at[1:] if at.startswith("@") else at)
    if at.startswith("@"):
        if not where.is_file():
            return f"{where}: a list of files is a file, and isn't there"
        gone = [f for f in listed(where) if not f.is_file()]
        if gone:
            return f"{where} names {len(gone)} file{'' if len(gone) == 1 else 's'} that aren't there, the first {gone[0]}"
        return name, "@" + str(where.resolve())
    if not where.is_dir():
        return f"{where} is not a folder"
    return name, str(where.resolve())


def given_sources(pile: Path | None, froms: list[str]) -> dict[str, str] | str:
    """The sources a command line names (NAME=FOLDER or NAME=@LIST), or why
    not: each name once, none a name at the top of the pile, and a box reads
    a pile folder, sources, or both."""
    found: dict[str, str] = {}
    for given in froms:
        got = source_of(given)
        if isinstance(got, str):
            return got
        if got[0] in found:
            return f"{got[0]}: a source's name is given once"
        if pile is not None and (pile / got[0]).exists():
            return f"{got[0]}: the pile already holds that name at its top"
        found[got[0]] = got[1]
    if pile is None and not found:
        return "a box reads a pile folder, sources, or both"
    return found


def box_reads(box: Path, pile: str | None, sources_: dict[str, str]) -> str | None:
    """Which folder the box and what it reads overlap, or None. A box inside
    its pile or a source folder is read as the person's passages, with
    whatever is kept beside it (a runtime's `BOX.runtime/`); a folder it
    reads that lies inside the box would serve the box's own files. A list
    source overlaps when a file it names lies inside the box."""
    mine = box.resolve()
    here = [pile] if pile is not None else []
    for at in [*here, *sources_.values()]:
        if at.startswith("@"):
            try:
                files = listed(Path(at[1:]))
            except (OSError, UnicodeDecodeError):
                continue  # a list not readable now is read as nothing
            hit = next((f for f in files if f.is_relative_to(mine)), None)
            if hit is not None:
                return str(hit)
        else:
            there = Path(at).resolve()
            if mine.is_relative_to(there) or there.is_relative_to(mine):
                return str(there)
    return None


def init(
    box: Path,
    pile: Path | None,
    key: Path,
    ts: str,
    wl: Path | None = None,
    froms: list[str] | None = None,
) -> int:
    if (box / "record.jsonl").exists():
        print("refused: this box already has a record", file=sys.stderr)
        return REFUSED
    if pile is not None and not pile.is_dir():
        print(f"refused: {pile} is not a folder", file=sys.stderr)
        return REFUSED
    found = given_sources(pile, froms or [])
    if isinstance(found, str):
        print(f"refused: {found}", file=sys.stderr)
        return REFUSED
    if key.resolve().is_relative_to(box.resolve()):
        print("refused: the key can't live inside the box", file=sys.stderr)
        return REFUSED
    if in_reach(key, str(pile.resolve()) if pile is not None else None, found):
        print("refused: the key can't live inside a folder the box reads", file=sys.stderr)  # fmt: skip
        return REFUSED
    if box_reads(box, str(pile.resolve()) if pile is not None else None, found):
        print("refused: the box can't live inside a folder it reads", file=sys.stderr)
        return REFUSED
    if wl is not None and (why := read_words(wl, box)[2]) is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    if not key.exists():
        key.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32) + "\n")
    box.mkdir(parents=True, exist_ok=True)
    cfg = {"key": str(key.resolve()), "place_key": secrets.token_hex(32)}
    placed = {}
    # the key it is made with, by its id (#436); one that can't be read here
    # is pinned by the first act it proves
    if (secret := read_key(key, box)[0]) is not None:
        placed["key_id"] = key_id(secret)
    if pile is not None:
        cfg["pile"] = str(pile.resolve())
        placed["pile_sha256"] = h256(cfg["pile"])
    if found:  # where each source is read, never a copy of it (CONST-VI-9)
        cfg["sources"] = found
        placed["sources_sha256"] = h256(canon(found))
    if wl is not None:
        cfg["words"] = str(wl.resolve())
    (box / "kernel.json").write_text(json.dumps(cfg, sort_keys=True) + "\n")
    row = append(box, ts, "boot", loop="open", **placed)
    print(f"ready: record started, row {row['n']} {row['hash'][:16]}")
    return ALIVE


def relist(box: Path, wl: Path, ts: str) -> int:
    """Their words list, named after the box was made: the box reads `wl` from
    now on, and a row says so. The words a person uses for their own things
    change, and a box made without a list, or with an early one, is not held
    to that. What was asked and sealed before stays as it was: each ask's row
    already names the list it was read through, and nothing is rewritten."""
    alias, sha, why = read_words(wl, box)
    if why is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print(
            "refused: the record doesn't verify; nothing was changed", file=sys.stderr
        )
        return REFUSED
    cfg = config(box)
    was = cfg.get("words")
    # the list it replaced is the one the record last read through, not the
    # file as it is now: that file may have moved, or changed since
    named = [r["words_sha256"] for r in rows if r.get("words_sha256")]
    same = was == str(wl.resolve())
    if same and (not named or named[-1] == sha):
        print(f"ready: this box already reads {was}")
        return ALIVE
    before = named[-1] if named else read_words(Path(was), box)[1] if was else ""
    # the row first: a box that names a list its record never heard of would
    # be the kernel's own settings saying more than the record does. The same
    # file edited since the record last read it is a new list too, and the
    # row says so; its settings already name it.
    row = append(box, ts, "words", words_sha256=sha, was_sha256=before)
    if not same:
        cfg["words"] = str(wl.resolve())
        new = box / "kernel.json.new"
        new.write_text(json.dumps(cfg, sort_keys=True) + "\n")
        os.replace(new, box / "kernel.json")
    print(
        f"ready: this box reads {wl} "
        + ("as it is now, edited since it was last read" if same else "from now on")
        + f" ({len(alias)} words), row {row['n']} {row['hash'][:16]}"
    )
    return ALIVE


# ── the pile: their own folder, chunked by paragraph ────────────────────────
_HIDDEN = re.compile(r"<(script|style)\b.*?</\1\s*>|<!--.*?-->", re.S | re.I)
_TAG = re.compile(r"<[^>]*>", re.S)


def move(box: Path, pile: Path | None, froms: list[str], ts: str) -> int:
    """Their folders, moved: the box reads `pile` and the sources named from
    now on, in place of what it read before, and a row proved with their key
    says so, as `seal` proves an approval (#436). Settings edited to name
    other folders are drift, and bite refuses them; this is the move that is
    theirs. Moving back to the folders the record holds needs no key: it
    only puts the settings right."""
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    if pile is not None and not pile.is_dir():
        print(f"refused: {pile} is not a folder", file=sys.stderr)
        return REFUSED
    found = given_sources(pile, froms)
    if isinstance(found, str):
        print(f"refused: {found}", file=sys.stderr)
        return REFUSED
    cfg = config(box)
    new = {k: v for k, v in cfg.items() if k not in ("pile", "sources")}
    if pile is not None:
        new["pile"] = str(pile.resolve())
    if found:
        new["sources"] = found
    srcs = new.get("sources", {})
    if any(in_reach(Path(cfg[k]), new.get("pile"), srcs) for k in ("key", "old_key") if k in cfg):  # fmt: skip
        print("refused: the key can't live inside a folder the box reads", file=sys.stderr)  # fmt: skip
        return REFUSED
    if box_reads(box, new.get("pile"), srcs):
        print("refused: the box can't live inside a folder it reads", file=sys.stderr)
        return REFUSED
    target = folders_of(new)
    pin, why = pins(box, rows, cfg)
    if why is None and pin.get("folders") == target:
        if new != cfg:
            write_config(box, new)
            print("ready: this box reads the folders its record holds again")
        else:
            print("ready: this box already reads these folders")
        return ALIVE
    why = why or key_drift(box, cfg, pin, key=True)
    row = {f: v for f, v in target.items() if v is not None}
    subj = moved(row)
    how, why = (None, why) if why else proves(box, subj, "move")
    if how is None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    pin_first(box, rows, cfg, ts, key=True)
    # the row first, as `words` does: settings never say more than the record
    got = append(box, ts, "move", who="human", **row, **how)
    write_config(box, new)
    print(f"moved: this box reads its new folders from now on, row {got['n']} {got['hash'][:16]}")  # fmt: skip
    return ALIVE


def write_config(box: Path, cfg: dict) -> None:
    """kernel.json, replaced whole, never half written."""
    new = box / "kernel.json.new"
    new.write_text(json.dumps(cfg, sort_keys=True) + "\n")
    os.replace(new, box / "kernel.json")


def _lines_kept(m: re.Match) -> str:
    return " " + "\n" * m.group(0).count("\n")  # line numbers still point home


def html_text(text: str) -> str:
    """The words a page shows: scripts, styles, comments and tags out, entities
    read, every line where it was. A first bite on a page is never served
    `<button>` and `<!doctype>`."""
    return html.unescape(_TAG.sub(_lines_kept, _HIDDEN.sub(_lines_kept, text)))


def _stem(w: str) -> str:
    """An English word's plain form, by a few suffix rules, so owe, owes, owed
    and owing are one word (Hollis's "who still owes me money", Teodora's "how
    much do I still owe dev"). Only words of ASCII letters: another language,
    or a serial, is left as written; "eed" stays, so feed is never fee (bug
    #308). Irregular forms (paid) are her words list's job."""
    if len(w) < 3 or not (w.isascii() and w.isalpha()):
        return w
    s = w
    if len(s) > 4 and s[-3:] in ("ies", "ied"):
        s = s[:-3] + "y"
    elif len(s) > 4 and s.endswith("ing"):
        s = s[:-3]
    elif len(s) > 3 and s.endswith("ed") and not s.endswith("eed"):
        s = s[:-2]
    elif len(s) > 3 and s.endswith("s") and not s.endswith("ss"):
        s = s[:-1]
    if len(s) > 3 and s[-1] == s[-2] and s[-1] not in "aeiouls":
        s = s[:-1]  # running, planned
    if len(s) > 2 and s.endswith("e"):
        s = s[:-1]
    return s


#: `_stem` remembered: a folder of thousands of files says the same few
#: hundred thousand words millions of times, and a word's plain form is the
#: same every time it is asked. Bounded, so a long run can't grow it forever.
_STEMS: dict[str, str] = {}
_STEMS_MOST = 1 << 18


def stem(w: str) -> str:
    """`_stem`, each word's answer kept once it is worked out."""
    got = _STEMS.get(w)
    if got is None:
        got = _stem(w)
        if len(_STEMS) >= _STEMS_MOST:
            _STEMS.clear()
        _STEMS[w] = got
    return got


def forms(ws) -> set[str]:
    """Words, and each one's plain form (`stem`)."""
    out = set(ws)
    return out | {stem(w) for w in out}


def holds(w: str, toks: set[str]) -> bool:
    """A word holds where it is a token, or its plain form is (`toks` built
    by `forms`); one with a digit in it (a VIN, a serial, a case number) also
    holds where a token starts or ends with it: "that one ending 672841"
    finds 1HGEJ6672841."""
    if w in toks or stem(w) in toks:
        return True
    return (
        len(w) >= 4
        and any(c.isdigit() for c in w)
        and any(t.endswith(w) or t.startswith(w) for t in toks)
    )


ECHO_RUN = 8  # words in a row, in the bite's order, that make a chunk an echo


def echo(bite: str, text: str) -> bool:
    """Whether `text` holds the bite's own words in its own order: the whole
    bite, or `ECHO_RUN` of its words in a row (a long opener never fits in one
    chunk whole). The question asked back is not its answer."""
    ws, ts = words(bite), words(text)
    n = min(len(ws), ECHO_RUN)
    if n < 3:
        return False
    runs = {tuple(ts[i : i + n]) for i in range(len(ts) - n + 1)}
    return any(tuple(ws[i : i + n]) in runs for i in range(len(ws) - n + 1))


def _chunked(p: Path, rel: str) -> list[dict]:
    """One file's paragraphs, as `chunks` cuts them; none when it is not text
    the kernel reads (too big, a binary, not UTF-8, not there)."""
    try:  # text by what it holds, not by its name: a newcomer's TODO,
        # deploy.bat and login.php are theirs to ask about
        if p.stat().st_size > MAX_FILE or b"\0" in (raw := p.read_bytes())[:SNIFF]:
            return []
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    if p.suffix.lower() in (".html", ".htm"):
        text = html_text(text)
    out, para, start, size = [], [], 1, 0
    for i, line in enumerate(text.splitlines() + [""], 1):
        if para and (not line.strip() or size + len(line) > MAX_CHUNK):
            body = "\n".join(para)  # a paragraph, or a run of one under the cap
            out.append({"path": rel, "line": start, "text": body, "id": h256(body)})
            para, size = [], 0
        if line.strip():
            if not para:
                start = i
            para.append(line[:MAX_CHUNK])
            size += len(para[-1]) + 1
    return out


def walk(top: Path):
    """Every file under `top` that isn't in a hidden folder or hidden itself,
    as (path, its name from `top`, whether it is a link): a folder is entered,
    a link to one is not and is not a file. The kind of each name comes with
    the listing, so telling a link from a file costs no stat."""
    stack = [(top, "")]
    while stack:
        here, up = stack.pop()
        try:
            with os.scandir(here) as it:
                found = list(it)
        except OSError:
            continue
        for e in found:
            if e.name.startswith("."):
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    stack.append((here / e.name, up + e.name + os.sep))
                else:
                    yield here / e.name, up + e.name, e.is_symlink()
            except OSError:
                continue


def lies_in(p: Path, roots: tuple[Path, ...]) -> bool:
    """Whether `p` really is under one of `roots`, links followed to the end."""
    real = Path(os.path.realpath(p))
    return any(real.is_relative_to(r) for r in roots)


def chunks(
    pile: Path,
    skip: tuple[Path, ...] = (),
    inside: tuple[Path, ...] = (),
    left: list[str] | None = None,
) -> list[dict]:
    """Every paragraph of every text file under `pile` (any name; UTF-8 with no
    NUL byte in its first `SNIFF` bytes), cut into runs of at most
    `MAX_CHUNK` characters (a file with no blank lines would otherwise be one
    chunk holding every word, served for any bite): where it starts, its text,
    its SHA-256. Hidden folders, binaries and anything not UTF-8 are left out,
    and so is any file `skip` names (their keys, read by no one).
    A link to a file is read only when the file it comes to lies under `pile`
    or one of the folders `inside` names (the others the box reads): a clone
    or an unpacked archive can hold a link to anywhere, to a key or a
    history, and that is never a passage of the pile. One that goes out is
    left out, and its name, never its target, is added to `left` when given."""
    out, ids = [], identities(skip)
    roots = tuple(Path(os.path.realpath(r)) for r in (pile, *inside))
    for p, rel, link in sorted(walk(pile), key=lambda w: w[0]):
        if not regular(p, ids):
            continue
        if link and not lies_in(p, roots):
            if left is not None:
                left.append(rel)
            continue
        out += _chunked(p, rel)
    return out


# ── sources: the person's files, read where they are kept (CONST-VI-9) ─────
def entries(lst: Path) -> list[tuple[str, Path, Path]]:
    """The files a list names, in its order: one path a line, a blank line or
    a # line skipped, a relative path from the list's folder. Each is (the
    line, the path as written made whole with no link followed, the file it
    comes to)."""
    out: list[tuple[str, Path, Path]] = []
    for line in lst.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            f = Path(line)
            f = f if f.is_absolute() else lst.parent / f
            out.append((line, Path(os.path.abspath(f)), f.resolve()))
    return out


def listed(lst: Path) -> list[Path]:
    """The files a list names, each where it really is, each once."""
    return list(dict.fromkeys(real for _, _, real in entries(lst)))


def list_chunks(
    lst: Path,
    skip: tuple[Path, ...] = (),
    inside: tuple[Path, ...] = (),
    left: list[str] | None = None,
) -> list[dict]:
    """A list's files read where they are, each named by its path from the
    folder the listed files share, in that name's order, as `chunks` orders a
    folder's; a file not there now is read as nothing, as a deleted one is.
    A file the list names by a link, or by a path through one, is read only
    when it really lies under the folder that holds the name or one of the
    folders `inside` names; one that goes out is left out, and the line that
    named it is added to `left` when given, as `chunks` does."""
    out, ids, files = [], identities(skip), {}  # the files, each once, in order
    for line, lex, real in entries(lst):
        if real != lex and not one_of(real, ids):
            roots = tuple(Path(os.path.realpath(r)) for r in (lex.parent, *inside))
            if not lies_in(real, roots):
                if left is not None and regular(real, ids):
                    left.append(line)
                continue
        files[real] = None
    if not files:
        return []
    root = Path(os.path.commonpath([str(f.parent) for f in files]))
    for rel, f in sorted((f.relative_to(root), f) for f in files):
        if not any(part.startswith(".") for part in rel.parts) and not one_of(f, ids):
            out += _chunked(f, str(rel))
    return out


def sources(cfg: dict) -> dict[str, Path]:
    """The box's sources, {name: folder or list}, a list as its file."""
    return {
        k: Path(v[1:] if v.startswith("@") else v)
        for k, v in cfg.get("sources", {}).items()
    }


def pile_of_box(cfg: dict, left: list[str] | None = None) -> list[dict]:
    """Everything the box reads: its pile folder's passages, as `chunks` reads
    them, then each source's in name order, each named NAME/ and its path.
    ValueError when a source's name is a name at the top of the pile folder,
    since their passages could not be told apart. A link is read only where
    the file it comes to lies in a folder the box reads (the pile folder or a
    source folder); one that goes out is left out and named in `left`, as
    `chunks` does, a source's under its name."""
    key = tuple(Path(cfg[k]) for k in ("key", "old_key") if k in cfg)  # never passages
    dirs = tuple(Path(v) for v in cfg.get("sources", {}).values() if v[:1] != "@")
    here = (*([Path(cfg["pile"])] if "pile" in cfg else []), *dirs)  # the folders read
    out = chunks(Path(cfg["pile"]), key, here, left) if "pile" in cfg else []
    tops = {Path(c["path"]).parts[0] for c in out}
    for name, at in sorted(sources(cfg).items()):
        if name in tops:
            raise ValueError(
                f"the source {name} has the name of a file or folder at the top of the pile"
            )
        listy = cfg["sources"][name].startswith("@")
        gone: list[str] = []
        read = list_chunks if listy else chunks
        part = read(at, key, here, gone)
        if left is not None:
            left += [f"{name}/{n}" for n in gone]
        out += [{**c, "path": f"{name}/{c['path']}", "source": name} for c in part]
    return out


def place(cfg: dict, rel: str) -> Path:
    """Where a passage's file is: a path the pile names (`law/charter.md`)
    as the file it was read from, in its source or the pile folder."""
    name, _, rest = rel.partition("/")
    at = cfg.get("sources", {}).get(name)
    if at is None or not rest:
        return Path(cfg["pile"]) / rel
    if not at.startswith("@"):
        return Path(at) / rest
    files = listed(Path(at[1:]))
    return Path(os.path.commonpath([str(f.parent) for f in files])) / rest


def folder(cfg: dict) -> Path:
    """The box's one pile folder, for a reader that walks a folder itself;
    ValueError when the box reads sources, which such a reader would miss."""
    if cfg.get("sources") or "pile" not in cfg:
        raise ValueError(
            "this box reads its files where they are kept, from several places; this reads one folder (CONST-VI-9)"
        )
    return Path(cfg["pile"])


def _digits(text: str, i: int) -> int:
    """How many ASCII digits run from `i`."""
    j = i
    while j < len(text) and "0" <= text[j] <= "9":
        j += 1
    return j - i


def _date(y: str, m: str, d: str) -> str:
    """YYYYMMDD when it reads as a date (years 1900-2099), else "": a day
    the month has, so 1984-06-31 and 2023-02-29 are no date and 2024-02-29
    is (a year divisible by 4 leaps, a century only when divisible by 400)."""
    ok = y[:2] in ("19", "20") and "01" <= m <= "12" and "01" <= d <= "31"
    if ok and m == "02":
        n = int(y)
        ok = d <= ("29" if n % 4 == 0 and (n % 100 != 0 or n % 400 == 0) else "28")
    elif ok and m in ("04", "06", "09", "11"):
        ok = d <= "30"
    return y + m + d if ok else ""


def _day_month(a: str, b: str, y: str) -> str:
    """A date written a/b/y or a.b.y, as YYYYMMDD, only when it can't be
    misread: one of a and b over 12 says which is the day, or they're equal.
    11/03/2023 could be either, and the kernel never guesses."""
    x, z = int(a), int(b)
    if x == z or x > 12 >= z:  # 5/5 reads the same either way
        return _date(y, f"{z:02d}", f"{x:02d}")
    if z > 12 >= x:
        return _date(y, f"{x:02d}", f"{z:02d}")
    return ""


def _web_address(text: str, i: int) -> int:
    """How many characters from `i` are an http(s) address, or 0."""
    for scheme in ("http://", "https://"):
        if text.startswith(scheme, i):
            j = i + len(scheme)
            while j < len(text) and not text[j].isspace():
                j += 1
            return j - i
    return 0


#: where a date or a web address could start: `newest` reads from each
_LOOK = re.compile(r"[0-9]|https?://")


def newest(text: str) -> str:
    """The latest date written in `text`, as YYYYMMDD, or "" for none: an ISO
    date (2026-10-14), a compact one (20261014, a calendar's), or a day and a
    month either way round with a four-digit year (21/10/2026, 10.21.2026),
    read only when one part is over 12. Each a whole run of ASCII digits, never
    part of a longer number, and not inside a web address. Read by hand, not
    by a regex, so a port reads the same dates; a regex only finds where to
    look next (the next ASCII digit, or a web address starting), since every
    character before it is passed over with nothing found."""
    best, i = "", 0
    while i < len(text):
        if (nxt := _LOOK.search(text, i)) is None:
            break
        i = nxt.start()
        if url := _web_address(text, i):
            i += url
            continue
        n = _digits(text, i)
        if n == 0:
            i += 1
            continue
        got = ""
        if n == 8:
            got = _date(text[i : i + 4], text[i + 4 : i + 6], text[i + 6 : i + 8])
        elif n == 4 and text[i + 4 : i + 5] == "-" and _digits(text, i + 5) == 2:
            if text[i + 7 : i + 8] == "-" and _digits(text, i + 8) == 2:
                got = _date(text[i : i + 4], text[i + 5 : i + 7], text[i + 8 : i + 10])
                if got:
                    n = 10
        elif n <= 2 and (sep := text[i + n : i + n + 1]) in ("/", "."):
            m = _digits(text, i + n + 1)
            j = i + n + 1 + m
            if 1 <= m <= 2 and text[j : j + 1] == sep and _digits(text, j + 1) == 4:
                got = _day_month(
                    text[i : i + n], text[i + n + 1 : j], text[j + 1 : j + 5]
                )
                if got:
                    n = j + 5 - i
        best = max(best, got)
        i += n
    return best


def own_path(c: dict) -> str:
    """A chunk's path as its own folder names it: a source's name places a
    passage and is no word of it (CONST-VI-9), or a source named "recipes"
    would hand every passage in it the word for free (#366)."""
    return c["path"][len(c["source"]) + 1 :] if c.get("source") else c["path"]


def toks(c: dict) -> set[str]:
    """A chunk's words: its text's and its path's. A folder's name is the
    person's word too: Laszlo's care log never says "Dad", its folder does."""
    return forms(words(c["text"]) + words(own_path(c)))


def held_by(w: str, toks: set[str], alias: dict) -> bool:
    """Their word holds where it, or a word their list reads it as, does."""
    return any(holds(x, toks) for x in [w, *alias.get(w, [])])


def _held(pile: list[dict], want: set[str], alias: dict, days: list[int]) -> list:
    """(chunk, date, the words it holds) for each chunk holding `HOLD` of
    `want`, in pile order."""
    held = [
        (c, d, {w for w in want if held_by(w, toks(c), alias)})
        for c, d in zip(pile, days)
    ]
    return [(c, d, h) for c, d, h in held if len(h) >= HOLD * len(want)]


def holding(pile: list[dict], bite: str, alias: dict | None = None) -> list[dict]:
    """Every chunk `rank` would weigh for the bite, in pile order, none left
    out for `TOP` and none for a copy: the passages that hold it."""
    want = set(words(bite)) - FUNCTION
    if not want:
        return []
    return [c for c, *_ in _held(pile, want, alias or {}, [0] * len(pile))]


def rank(
    pile: list[dict],
    bite: str,
    alias: dict | None = None,
    top: int | None = None,
    dated=None,
) -> list[dict]:
    """The chunks holding at least `HOLD` of the bite's content words (not
    `FUNCTION`) in their text or their path (`toks`), rarest words weighing
    most; among equal scores, the newest
    first (`dates`), then by path, and in one file a dated chunk's later line
    first (a log grows downward). A chunk sharing only "the" or
    "how" and "do" doesn't hold "when does the frost come" or "how do I bake
    sourdough bread": an answer it doesn't have is never improvised (beat 1).
    A bite of function words alone is held by nothing: say more. `alias` is
    their words list (`parse_words`). `top` serves more than `TOP` (an
    add-on listing every match); `dated` gives each chunk's date in place of
    `dates` (an index that has them already). Neither changes the order."""
    want = set(words(bite)) - FUNCTION
    if not want:
        return []
    held = _held(pile, want, alias or {}, (dated or dates)(pile))
    df = {w: sum(w in h for *_, h in held) for w in want}
    # the same question, the same answer (CONST-IV-10). Exact, not float: a float sum's last bit depends on the order the set is
    # walked in, which is the process's hash seed, so on Python 3.9-3.11 the
    # same folder and bite ranked differently from run to run (13 runs in 400
    # on one pile); 3.12's compensated sum hides it, and a port can't copy that
    scored = [
        (sum(Fraction(1, df[w]) for w in h), d, c["path"], c["line"], c)
        for c, d, h in held
        if h
    ]
    # a log grows downward: on one date, the later line is the newer one
    # among equal scores, what was said once before what is said every week
    # (the same text, one id, many places), then the newest
    copies: dict[str, int] = {}
    for c in pile:
        copies[c["id"]] = copies.get(c["id"], 0) + 1
    order = sorted(
        scored,
        key=lambda s: (-s[0], copies[s[4]["id"]], -s[1], s[2], -s[3] if s[1] else s[3]),
    )
    # a place is for something not yet shown: a memo she dictates every month
    # is one text, one id, and served once (Odile's jar order, twice, pushed
    # out the van memo she still has to act on)
    out: list[dict] = []
    for *_, c in order:
        if len(out) == (TOP if top is None else top):
            break
        if all(c["id"] != x["id"] for x in out):
            out.append(c)
    return out


def dates(pile: list[dict]) -> list[int]:
    """Each chunk's date as a number to sort by (0 for none): the latest date
    in its path or text, or above it in its file, since a log's date heading
    covers the lines under it. `pile` is in `chunks` order."""
    out, path, cur = [], None, ""
    for c in pile:
        if c["path"] != path:
            path, cur = c["path"], newest(own_path(c))
        cur = max(cur, newest(c["text"]))
        out.append(int(cur or 0))
    return out


# ── where to look: what a 42 (or a served definition) can still say ─────────
# Facts about their folder first; then, at most, which kind of tool does the
# rest. A newcomer is told where the answer could be, never handed a guess.
DEFINES = re.compile(r"\b(?:def|function|sub|class|func|fn)\s+([A-Za-z_][A-Za-z0-9_]*)")
MAKE = {"make", "build", "write", "create", "generate"}
NEXT = {
    "other words": "add it to your words list, or use a search that matches by meaning",
    "unused": "a code search or call graph can say what calls it",
    "made": "this reads what your files hold; making something needs another tool",
}


def look(
    pile: list[dict],
    bite: str,
    served: list[dict],
    alias: dict | None = None,
) -> list[dict]:
    """Where to look, from what the folder holds: the bite's words no file
    has; each function a served chunk defines, and whether anything else in
    the folder names it (text can show a definition, not that nothing calls
    it); a bite of common words only; a request to make something. Anything
    more is built on top, never in here."""
    out = []
    ws = words(bite)
    want = [w for w in dict.fromkeys(ws) if w not in FUNCTION]
    if not want:
        out.append({"why": "every word is a common one: name the thing you mean"})
    every = set()
    for c in pile:
        every |= toks(c)
    alias = alias or {}
    absent = [w for w in want if not held_by(w, every, alias)]
    for w in want:  # said, so a match their list made is never taken for theirs
        if not holds(w, every) and (
            read := [x for x in alias.get(w, []) if holds(x, every)]
        ):
            out.append({"why": f"read {w} as {', '.join(read)}, from your words list"})
    if absent:
        out.append(
            {
                "why": "no file in your folder has " + ", ".join(absent),
                "where": "it may be called something else there",
                "next": NEXT["other words"],
            }
        )
    for c in served:
        for name in dict.fromkeys(DEFINES.findall(c["text"])):
            named = re.compile(rf"\b{re.escape(name)}\b")
            uses = sorted(
                {d["path"] for d in pile if d is not c and named.search(d["text"])}
                | ({c["path"]} if len(named.findall(c["text"])) > 1 else set())
            )
            out.append(
                {
                    "why": f"{name} is defined at {c['path']}:{c['line']}",
                    "where": "also named in " + ", ".join(uses)
                    if uses
                    else "nothing else in your folder names it",
                    "next": NEXT["unused"],
                }
            )
    if ws and ws[0] in MAKE:
        out.append({"why": "this asks for something made", "next": NEXT["made"]})
    return out


# ── the loop ────────────────────────────────────────────────────────────────
def proved(
    box: Path, rows: list[dict], act: str = "seal", only: str | None = None
) -> list[dict]:
    """The seal rows (or, with act "decline", the rows of a No) that hold, in
    the record's order: an HMAC under the person's secret, a signature under
    the box's public half, or a row the crossing vouches for. With `only`, a
    question's key, a seal that names another question is passed over
    unchecked: it could not answer this one, and a check takes time."""
    cfg = config(box)
    pin, _ = pins(box, rows, cfg)
    # only the key the record pins proves anything: a public half or a key
    # kernel.json names in its place proves nothing (#436)
    pub = pub_of(cfg) if "pub" in cfg and cfg["pub"] == pin.get("pub") else None
    at, held = crossing(pub, rows) if pub else (None, {})
    # the secret an HMAC is checked with: the box's key, or with a key pair
    # the one from before it, for as long as the box still names it
    where = Path(cfg.get("old_key") or cfg["key"])  # a box always names a key
    secret, read = None, "pub" not in cfg or "old_key" in cfg
    out = []
    for r in rows:
        if r["kind"] != act:
            continue
        asked = r.get("bite_key") if act == "seal" and "bite_key" in r else None
        if "bite_key" in r and act == "seal" and not isinstance(asked, str):
            continue
        if only is not None and asked is not None and asked != only:
            continue
        subj = r.get("subject", "")
        if "sig" in r:  # signed: checked with the public half, and no secret
            good = pub is not None and "proof" not in r
            good = good and ed_holds(pub, said(subj, act, asked), r["sig"])
        elif at is not None and r["n"] < at:  # crossed: the rekey row vouches
            good = r["n"] in held.get(act, ())
        else:
            if read:
                read = False
                secret, _ = read_key(where, box)
                if secret is not None and key_id(secret) != pin.get("key_id", key_id(secret)):  # fmt: skip
                    secret = None
            good = secret is not None and hmac.compare_digest(
                proof(secret, subj, act, asked).encode(), str(r.get("proof")).encode()
            )
        if good:
            out.append(r)
    return out


def sealed(
    box: Path, rows: list[dict], act: str = "seal", only: str | None = None
) -> dict[str, dict]:
    """Each proposal a seal row holds, by subject, only while its proof holds
    under the person's key. A forged seal is in neither: it is reported by
    `verify`, and never served (CONST-0-2, CONST-0-4). A seal row that names
    a question (`bite_key`) is proved over it too, so the question is the
    person's to name; one from before that has no such field and is proved
    the old way. With act "decline", the same for the person's No."""
    return {r["subject"]: r for r in proved(box, rows, act, only)}


def vouch(tip: str, seals: list, declines: list) -> bytes:
    """What a rekey row signs: the chain as it stood, and the rows it found
    proved under the old secret, by number."""
    return (
        b"rekey\x1f" + canon({"tip": tip, "seal": seals, "decline": declines}).encode()
    )


def crossing(pub: bytes, rows: list[dict]) -> tuple[int | None, dict]:
    """(the row where the record crossed to the key pair, the seal and decline
    rows before it that it vouches for), from the last rekey row that names
    the row before it and whose signature holds. The chain's hashes fix what
    those rows say, so they need no secret after it."""
    for i in range(len(rows) - 1, 0, -1):
        r = rows[i]
        if r["kind"] != "rekey" or r.get("tip") != rows[i - 1]["hash"]:
            continue
        seals, nos = r.get("seal"), r.get("decline")
        if not isinstance(seals, list) or not isinstance(nos, list):
            continue
        if ed_holds(pub, vouch(r["tip"], seals, nos), r.get("sig")):
            return r["n"], {"seal": set(seals), "decline": set(nos)}
    return None, {}


def proves(box: Path, subj: str, act: str, asked: str | None = None):
    """(the field that proves this seal or No, why not): `sig`, signed with
    the private half, where the box has a key pair; else `proof`, the HMAC."""
    cfg = config(box)
    key, why = read_key(Path(cfg["key"]), box)
    if key is None:
        return None, why
    if "pub" not in cfg:
        return {"proof": proof(key, subj, act, asked)}, None
    if len(key) != 32 or ed_public(key).hex() != cfg["pub"]:
        return None, "the key is not the private half of this box's public key"
    return {"sig": ed_sign(key, said(subj, act, asked)).hex()}, None


def proposed_under(
    rows: list[dict], subj: str, before: int | None = None
) -> str | None:
    """The question a proposal was last made under, from the record: the
    bite its last passing proposal row names (before row `before`, if given).
    None when the record names none."""
    last = None
    for r in rows:
        if before is not None and r["n"] >= before:
            break
        if r["kind"] == "proposal" and r.get("subject") == subj:
            if r.get("verdict") == "pass":
                last = r
    i = last.get("bite_row") if last else None
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(rows):
        return None
    key = rows[i].get("bite_key") if rows[i]["kind"] == "bite" else None
    return key if isinstance(key, str) else None


def standing(
    box: Path, rows: list[dict], subj: str, seal: dict
) -> tuple[dict | None, str | None, str | None]:
    """What a seal stands on: (the proposal, the question it was sealed for,
    None), or (None, None, why not). The key signed the subject, the hash of
    the proposal's bytes, so the file is served only while it still hashes to
    that (CONST-0-4); and the question is the one the seal names, which its
    proof covers. A seal from before that names none, and takes the record's:
    the bite the proposal was made under before the seal. Never a field of
    the file."""
    try:
        prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        same = subject_of(prop) == subj
    except (OSError, ValueError, KeyError, TypeError):
        return None, None, "is missing or can't be read"
    if not same:
        return None, None, "is not the bytes that were sealed"
    key = (
        seal["bite_key"]
        if "bite_key" in seal
        else proposed_under(rows, subj, seal["n"])
    )
    if key is None:
        return None, None, "was made under no question the record names"
    return prop, key, None


def declined(box: Path, rows: list[dict]) -> dict[str, dict]:
    """Each proposal the person declined, by subject, while its proof holds."""
    return sealed(box, rows, "decline")


def waiting(box: Path, rows: list[dict]) -> dict[str, dict]:
    """What waits on the person: each proposal that passed the door and that
    they neither sealed nor declined, by subject, its first passing row, in
    the order first proposed. Counted once a thing to decide (CONST-V-11)."""
    good, no = sealed(box, rows), declined(box, rows)
    out: dict[str, dict] = {}
    for r in rows:
        if r["kind"] == "proposal" and r.get("verdict") == "pass":
            s = r.get("subject")
            if s not in good and s not in no and s not in out:
                out[s] = r
    return out


def offered(box: Path, rows: list[dict], subj: str) -> str | None:
    """Why a suggestion that passed the door isn't offered again, or None:
    what waits, was sealed or was declined is offered once (CONST-V-11)."""
    for why, held in (
        ("you approved it at row", sealed(box, rows)),
        ("you declined it at row", declined(box, rows)),
        ("already waiting on your seal, row", waiting(box, rows)),
    ):
        if subj in held:
            return f"{why} {held[subj]['n']}"
    return None


def bite(box: Path, text: str, ts: str) -> int:
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    k = bite_key(text)
    if k is None:
        print("refused: a bite with no words", file=sys.stderr)
        return REFUSED
    # the folders it reads are the ones its record pins (#436)
    if (why := drift(box, rows, config(box))) is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    pin_first(box, rows, config(box), ts, key=False)
    # a sealed answer for these words, first; of the seals that name a
    # question, only those naming this one are checked
    for subj, row in sealed(box, rows, only=k).items():
        prop, asked, why = standing(box, rows, subj, row)
        if why is None and asked == k:
            append(box, ts, "bite", bite_key=k, answered_by=subj, served=[])
            print(json.dumps({"state": "sealed", "answer": prop["data"], "by": subj}))
            return ALIVE
    alias, listed = {}, {}
    if "words" in (cfg := placed(box, config(box))):
        alias, sha, why = read_words(Path(cfg["words"]), box)
        if why is not None:
            print(f"refused: {why}", file=sys.stderr)
            return REFUSED
        listed = {"words_sha256": sha}
    if box_reads(box, cfg.get("pile"), cfg.get("sources", {})):
        # a box laid before init refused this: its folder's own files, and a
        # runtime's beside it, would be served as the person's. Skipping the
        # box would not cover what is beside it, so nothing is served.
        print(
            "refused: the box lives inside a folder it reads; lay it again outside",
            file=sys.stderr,
        )
        return REFUSED
    left: list[str] = []
    try:
        passages = pile_of_box(cfg, left)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return REFUSED
    served = rank(passages, text, alias)
    refs = [
        {
            "id": c["id"],
            "place": f"{place_mark(cfg, c['path'])}:{c['line']}",
            "echo": echo(text, c["text"]),
        }
        for c in served
    ]
    # hashes and marked places, never the words asked or served, nor the
    # name of a file they came from (CONST-VI-8)
    append(box, ts, "bite", bite_key=k, served=refs, **listed)
    answers = [r for r in refs if not r["echo"]]
    state = "populated" if answers else "echo" if refs else "empty"
    doc = {"state": state, "bite_key": k}
    if left:  # links out of what the box reads, named; their targets never read
        doc["left_out"] = left
    doc["served"] = [
        {"id": r["id"], "where": f"{c['path']}:{c['line']}", "echo": r["echo"],
         "text": c["text"]}
        for r, c in zip(refs, served)
    ]  # fmt: skip
    if hints := look(passages, text, served if answers else [], alias):
        doc["look"] = hints  # printed for them; the record keeps no words
    print(json.dumps(doc, ensure_ascii=False))
    return ALIVE if answers else ESCALATE


def door(prop: object, served: set[str]) -> str | None:
    """Why a proposed row doesn't pass, or None. A suggestion reaches no
    further than the box and what the last bite served (CONST-0-3)."""
    keys = {"path", "data", "cites", "claim"}
    if not isinstance(prop, dict) or set(prop) != keys:
        return "a row is exactly {path, data, cites, claim}"
    p = prop["path"]
    if (
        not isinstance(p, str)
        or not p
        or p.startswith(("/", "\\"))
        or ".." in Path(p).parts
    ):
        return "a path is plain and relative, inside the box"
    if not isinstance(prop["data"], str) or not isinstance(prop["cites"], list):
        return "data is text and cites a list"
    if not isinstance(prop["claim"], str) or not prop["claim"].strip():
        return "a claim says why"
    if not set(prop["cites"]) <= served:
        return "a cite that the last bite didn't serve"
    return None


def propose(box: Path, lines: list[str], ts: str) -> int:
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    last = next((r for r in reversed(rows) if r["kind"] == "bite"), None)
    if last is None:
        print("refused: propose answers a bite; bite first", file=sys.stderr)
        return REFUSED
    served = {s["id"] for s in last.get("served", [])}
    for i, line in enumerate(lines):
        try:
            prop = json.loads(line)
        except ValueError:
            prop = None
        why = door(prop, served)
        if why is None:
            why = offered(box, read(box / "record.jsonl")[0], subject_of(prop))
        if why is None:
            subj = subject_of(prop)
            (box / "proposals").mkdir(exist_ok=True)
            kept = {**prop, "bite_key": last["bite_key"]}
            (box / "proposals" / f"{subj[9:]}.json").write_text(json.dumps(kept))
            append(
                box, ts, "proposal", subject=subj, verdict="pass", bite_row=last["n"]
            )
            print(f"pass  {subj}  waiting on your seal")
        else:
            append(box, ts, "proposal", verdict="refused", line=i, why=why)
            print(f"refused  line {i}: {why}")
    # Passing the door is not acceptance: nothing `propose` reads is an answer
    # until the person seals it (CONST-0-1).
    return ESCALATE


def seal(box: Path, subj: str, ts: str) -> int:
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    if not any(r["kind"] == "proposal" and r.get("subject") == subj for r in rows):
        print(f"refused: {subj} is not a proposal in this box", file=sys.stderr)
        return REFUSED
    if subj in (no := declined(box, rows)):  # a no is final (CONST-V-10)
        print(f"refused: you declined {subj} at row {no[subj]['n']}", file=sys.stderr)
        return REFUSED
    if (why := drift(box, rows, config(box), key=True)) is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    if (why := proves(box, subj, "seal")[1]) is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
    if subject_of(prop) != subj:  # approved bytes are proposed bytes (CONST-0-4)
        print(
            "refused: the proposal's bytes changed since it was proposed",
            file=sys.stderr,
        )
        return REFUSED
    asked = proposed_under(rows, subj)  # the question this is the answer to
    if asked is None:
        print(
            f"refused: the record names no question {subj} was made under",
            file=sys.stderr,
        )
        return REFUSED
    how, _ = proves(box, subj, "seal", asked)
    pin_first(box, rows, config(box), ts, key=True)
    append(box, ts, "seal", who="human", subject=subj, bite_key=asked, **how)
    out = box / "written" / prop["path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(prop["data"], encoding="utf-8")
    print(f"sealed {subj}; written to {out.relative_to(box)}")
    return ALIVE


def decline(box: Path, subj: str, ts: str) -> int:
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    if not any(r["kind"] == "proposal" and r.get("subject") == subj for r in rows):
        print(f"refused: {subj} is not a proposal in this box", file=sys.stderr)
        return REFUSED
    for done, said in (
        (sealed(box, rows), "sealed"),
        (declined(box, rows), "declined"),
    ):
        if subj in done:
            print(
                f"refused: you {said} {subj} at row {done[subj]['n']}", file=sys.stderr
            )
            return REFUSED
    why = drift(box, rows, config(box), key=True)
    how, why = (None, why) if why else proves(box, subj, "decline")
    if how is None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    pin_first(box, rows, config(box), ts, key=True)
    append(box, ts, "decline", who="human", subject=subj, **how)
    print(f"declined {subj}; it won't be offered again")
    return ALIVE


def pair(box: Path, key: Path, ts: str) -> int:
    """A key pair for a box that has none: the private half made in a new
    file, readable by its owner alone; the public half in the box, and on the
    record by a row the old key proves. From here `seal` and `decline` sign.
    The seals from before keep their HMAC, checked with the old secret the
    box still names, until `rekey`."""
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    cfg = config(box)
    if "pub" in cfg:
        print("refused: this box already has a key pair", file=sys.stderr)
        return REFUSED
    if key.resolve().is_relative_to(box.resolve()):
        print("refused: the key can't live inside the box", file=sys.stderr)
        return REFUSED
    if in_reach(key, cfg.get("pile"), cfg.get("sources", {})):
        print("refused: the key can't live inside a folder the box reads", file=sys.stderr)  # fmt: skip
        return REFUSED
    if key.exists():
        print(f"refused: {key} is already there; a private half is made new", file=sys.stderr)  # fmt: skip
        return REFUSED
    # the key it replaces proves the pairing, so the record holds to it
    # (#436); made where that key can't be read (an account of its own),
    # `rekey`, which reads both, proves it
    old = read_key(Path(cfg["key"]), box)[0]
    if (why := drift(box, rows, cfg, key=True)) is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    pin_first(box, rows, cfg, ts, key=True)
    seed = secrets.token_bytes(32)
    key.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(seed.hex() + "\n")
    pub = ed_public(seed).hex()
    cfg.update(pub=pub, key=str(key.resolve()), old_key=cfg["key"])
    (box / "kernel.json").write_text(json.dumps(cfg, sort_keys=True) + "\n")
    how = {"proof": proof(old, pub, "pair")} if old is not None else {}
    append(box, ts, "pair", who="human", pub=pub, **how)
    print(f"paired: seals are signed from here; the public half is {pub[:16]}…")
    print("the seals before this keep the old key until you run: rekey")
    if old is None:
        print("your old key couldn't be read here: rekey proves this pairing with it")
    return ALIVE


def rekey(box: Path, ts: str) -> int:
    """The crossing: every seal and No proved under the old secret is checked
    one last time and vouched for by one signed row, and the box forgets the
    old secret. After it nothing that reads the record needs a secret."""
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    cfg = config(box)
    if "pub" not in cfg or "old_key" not in cfg:
        print("refused: a box crosses once, after `pair` and before any rekey", file=sys.stderr)  # fmt: skip
        return REFUSED
    seed, why = read_key(Path(cfg["key"]), box)
    if seed is not None and (len(seed) != 32 or ed_public(seed).hex() != cfg["pub"]):
        why = "the key is not the private half of this box's public key"
    if why is None:
        why = read_key(Path(cfg["old_key"]), box)[1]
    paired = next((r for r in rows if r["kind"] == "pair"), None)
    pp = {}  # a pairing made where the old key couldn't be read, proved now
    if why is None and paired is not None and "proof" not in paired:
        old_secret = read_key(Path(cfg["old_key"]), box)[0]
        pp = {"pair_proof": proof(old_secret, paired["pub"], "pair")}
    if why is None:  # the pair it crosses to is the one the old key proves
        why = drift(
            box, [*rows, {"kind": "rekey", "n": len(rows), **pp}], cfg, key=True
        )
    if why is not None:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    held = {}
    for act in ("seal", "decline"):
        good = {r["n"] for r in proved(box, rows, act)}
        mine = [r for r in rows if r["kind"] == act and "sig" not in r]
        held[act] = sorted(r["n"] for r in mine if r["n"] in good)
        if len(held[act]) != len(mine):  # a forgery is never vouched for
            lost = [r["n"] for r in mine if r["n"] not in good]
            print(f"refused: {act} rows {lost} don't prove under your old key, "
                  "or were replaced; see verify", file=sys.stderr)  # fmt: skip
            return REFUSED
    tip = rows[-1]["hash"]
    sig = ed_sign(seed, vouch(tip, held["seal"], held["decline"])).hex()
    append(box, ts, "rekey", who="human", tip=tip, seal=held["seal"],
           decline=held["decline"], sig=sig, **pp)  # fmt: skip
    old = cfg.pop("old_key")
    (box / "kernel.json").write_text(json.dumps(cfg, sort_keys=True) + "\n")
    print(f"crossed: {len(held['seal'])} seals and {len(held['decline'])} declines "
          "stand on this row's signature")  # fmt: skip
    print(f"the old key is no longer read: {old} can be put away")
    return ALIVE


def verify(box: Path) -> int:
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("\n".join(breaks))
        return REFUSED
    good = sealed(box, rows)
    forged = [
        r["n"] for r in rows if r["kind"] == "seal" and r.get("subject") not in good
    ]
    no = declined(box, rows)
    nos = [
        r["n"] for r in rows if r["kind"] == "decline" and r.get("subject") not in no
    ]
    drifted = []
    for subj, row in good.items():
        prop, _, why = standing(box, rows, subj, row)
        if why is None and prop.get("bite_key") != proposed_under(rows, subj):
            why = "names another question than the record"
        if why is not None:
            drifted.append((subj, why))
    if (unpinned := drift(box, rows, config(box), key=True)) is not None:
        print(f"the chain holds; but {unpinned}")
    for subj, why in drifted:
        print(f"the chain holds; {subj} is sealed, but its proposal file {why}")
    if forged:
        print(f"the chain holds; seal rows {forged} don't prove under your key")
    if nos:
        print(f"the chain holds; decline rows {nos} don't prove under your key")
    if forged or nos or drifted or unpinned:
        return ESCALATE
    print(f"the chain holds: {len(rows)} rows, {len(good)} sealed")
    return ALIVE


def out(box: Path, ts: str) -> int:
    rows, breaks = read(box / "record.jsonl")
    if breaks:
        print("refused:", *breaks, sep="\n  ", file=sys.stderr)
        return REFUSED
    good = sealed(box, rows)
    # what they declined is not offered again (CONST-V-10), and what waits is
    # counted once (CONST-V-11)
    owed = waiting(box, rows)
    append(box, ts, "out", waiting=len(owed), tip=rows[-1]["hash"] if rows else GENESIS)
    for s in owed:
        print(f"waiting on your seal: {s}")
    print(f"{len(rows) + 1} rows; {len(good)} sealed; {len(owed)} waiting")
    return ESCALATE if owed else ALIVE


# ── the thirteen beats, as the test ─────────────────────────────────────────
def test() -> None:
    """Runs in a temporary directory, never in a box of yours."""
    import ast
    import contextlib
    import importlib.util
    import io
    import subprocess
    import sysconfig

    def quiet(fn, *a):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            with contextlib.redirect_stderr(io.StringIO()):
                return fn(*a), o.getvalue()

    def foreign(source: str) -> set[str]:
        """What a source imports that isn't Python's own: built in, frozen,
        or under its lib folder. fcntl and msvcrt are each the other
        system's; a relative import is never the standard library's."""
        lib = Path(sysconfig.get_paths()["stdlib"]).resolve()
        found = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add("." * node.level + (node.module or "").split(".")[0])
        out = set()
        for name in found - {"__future__", "fcntl", "msvcrt"}:
            if name in sys.builtin_module_names:
                continue
            spec = None if name.startswith(".") else importlib.util.find_spec(name)
            origin = spec.origin if spec else None
            if origin in ("built-in", "frozen"):
                continue
            if not origin or lib not in Path(origin).resolve().parents:
                out.add(name)
            elif "site-packages" in origin:
                out.add(name)
        return out

    def kept(v) -> list[str]:
        """Every string a row holds but its places (`where`)."""
        if isinstance(v, dict):
            return [s for k, x in v.items() if k != "where" for s in kept(x)]
        if isinstance(v, list):
            return [s for x in v for s in kept(x)]
        return [] if v is None else [str(v)]

    #: the record's own labels: the kernel's words, never a person's
    LABELS = ("kind", "who", "family", "standing", "loop", "verdict")
    #: a pile where a float sum's last bit, and so the order of two chunks,
    #: followed the hash seed on Python 3.11 (found by search, 2026-10-21)
    SEED_PILE = (
        "w1 w6|w3 w1 w0 w2|w4 w2 w0 w5 w3|w2 w3 w0 w4 w1|w4 w1 w3 w5|"
        "w2 w6 w1 w3 w0|w5 w0 w2 w1|w5 w1 w0|w2 w4 w1|w3 w6 w1 w4 w5 w2|"
        "w5 w3 w6|w1 w2 w3 w6 w0 w4|w5 w2 w4"
    )

    with tempfile.TemporaryDirectory() as tmp:
        t, ts = Path(tmp), "2026-10-22T00:00:00Z"
        pile, box, key = t / "pile", t / "box", t / "keys" / "me.key"
        pile.mkdir()
        (pile / "garden.md").write_text(
            "Tomatoes want six hours of sun.\n\nWater at the root.\n"
        )
        assert quiet(init, box, pile, key, ts)[0] == ALIVE
        (pile / "big.json").write_text(
            "\n".join(f'"k{i}": "word{i} of {i}"' for i in range(400))
        )
        # 1. asked what nobody here has said: it says so, it doesn't improvise,
        #    and a long file with no blank line doesn't answer everything
        assert quiet(bite, box, "when does the frost come", ts)[0] == ESCALATE
        assert quiet(bite, box, "how do I bake sourdough bread", ts)[0] == ESCALATE
        assert quiet(bite, box, "what does this do", ts)[0] == ESCALATE  # say more
        # what the demos' characters needed: a page read as text, a serial by
        # its ending, and a question asked back not taken for its answer
        (pile / "lot.html").write_text(
            "<html><script>var lot = 1;</script>\n<p>The blue Civic,"
            " VIN 1HGEJ6672841, one owner.</p></html>\n"
        )
        code, said = quiet(bite, box, "the one ending 672841", ts)
        hit = json.loads(said)["served"][0]
        assert (
            code == ALIVE and hit["where"] == "lot.html:2" and "<p>" not in hit["text"]
        )
        (pile / "faq.md").write_text("Has the shed been painted this year?\n")
        code, said = quiet(bite, box, "has the shed been painted this year", ts)
        assert code == ESCALATE and json.loads(said)["state"] == "echo"
        (pile / "shed.md").write_text(
            "Has the shed out back been painted this year or not, and by whom?\n"
        )
        long = "so I was out back this morning and wondered: has the shed out back been painted this year"
        code, said = quiet(bite, box, long, ts)  # a long opener holding the question
        assert code == ESCALATE and json.loads(said)["state"] == "echo"
        assert all(len(c["text"]) <= MAX_CHUNK for c in chunks(pile))
        # their own pile answers what it holds (things they already said yes to)
        code, said = quiet(bite, box, "how much sun do tomatoes want", ts)
        assert code == ALIVE and "six hours" in said
        cite = json.loads(said)["served"][0]["id"]
        row = {
            "path": "notes/sun.md",
            "data": "Six hours.",
            "cites": [cite],
            "claim": "from garden.md",
        }
        f = t / "rows.jsonl"
        f.write_text(
            json.dumps(row) + "\n" + json.dumps({**row, "cites": ["nope"]}) + "\n"
        )
        code, said = quiet(propose, box, f.read_text().splitlines(), ts)
        assert code == ESCALATE and "refused  line 1" in said  # a cite not served
        subj = subject_of(row)
        # 2. the person verifies it, once, with their own key
        assert quiet(seal, box, subj, ts)[0] == ALIVE
        assert (box / "written" / "notes/sun.md").read_text() == "Six hours."
        # 3. the same question, retyped differently, is served as sealed
        code, said = quiet(bite, box, "How much SUN do tomatoes want?!", ts)
        assert code == ALIVE and json.loads(said)["by"] == subj
        # 4. a rewrite with other words is not served as sealed
        code, said = quiet(bite, box, "tomatoes want how much sun", ts)
        assert "sealed" not in json.loads(said)["state"]
        # 5. an unsealed proposal is not an answer: out says it waits
        code, said = quiet(bite, box, "water them at the root?", ts)
        water = json.loads(said)["served"][0]["id"]
        unsealed = {
            **row,
            "path": "notes/water.md",
            "data": "At the root.",
            "cites": [water],
        }
        f.write_text(json.dumps(unsealed) + "\n")
        assert quiet(propose, box, f.read_text().splitlines(), ts)[0] == ESCALATE
        code, said = quiet(out, box, ts)
        assert code == ESCALATE and subject_of(unsealed) in said
        # 6. a forged seal (the right shape, the chain re-hashed) is never served
        fake = subject_of(unsealed)
        append(box, ts, "seal", who="human", subject=fake, proof="0" * 64)
        assert fake not in sealed(box, read(box / "record.jsonl")[0])
        assert quiet(verify, box)[0] == ESCALATE
        # 7. a no is final (CONST-V-10): a No that doesn't prove counts for
        #    nothing, and one that does ends the offer and bars the seal
        append(box, ts, "decline", who="human", subject=fake, proof="0" * 64)
        assert fake in quiet(out, box, ts)[1]
        assert quiet(decline, box, fake, ts)[0] == ALIVE
        code, said = quiet(out, box, ts)
        assert code == ALIVE and fake not in said
        assert quiet(seal, box, fake, ts)[0] == REFUSED
        # 8. the same question, the same answer, under every hash seed
        #    (CONST-IV-10): a pile where a float sum once followed the seed
        (pile / "seed").mkdir()
        for i, text in enumerate(SEED_PILE.split("|")):
            (pile / "seed" / f"f{i:02d}.md").write_text(text + "\n")
        runs = {
            subprocess.run(
                [sys.executable, __file__, "bite", "--box", str(box), "--now", ts]
                + ["w4 w2 w6 w1 w3 w0"],
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONHASHSEED": seed},
            ).stdout
            for seed in ("0", "101", "156")
        }
        assert len(runs) == 1
        got = [s["where"] for s in json.loads(runs.pop())["served"]]
        assert got == ["seed/f11.md:1", "seed/f05.md:1", "seed/f09.md:1"]
        # 9. the core reaches nothing that extends it (CONST-III-6): every
        #    module this file imports is Python's own, and none is an add-on
        # (a stand-in name, never an add-on's: this file names none)
        planted = "import json\nfrom extends_me.part import thing\nfrom . import near\n"
        assert foreign(planted) == {"extends_me", "."}
        assert foreign(Path(__file__).read_text(encoding="utf-8")) == set()
        # 10. the record keeps acts, not words (CONST-VI-8): after the whole
        #     cycle, no word it holds is one a question or a suggestion said
        asked = [
            "when does the frost come",
            "how do I bake sourdough bread",
            "the one ending 672841",
            "has the shed been painted this year",
            long,
            "how much sun do tomatoes want",
            "water them at the root?",
            "Six hours. At the root.",
        ]
        said = {w for q in asked for w in words(q)} - FUNCTION
        held = set()
        for r in read(box / "record.jsonl")[0]:
            held |= set(words(" ".join(kept({**r, **dict.fromkeys(LABELS)}))))
        assert "tomatoes" in said and not said & held, said & held
        #     nor the name of a file a passage it served came from: a bite
        #     keeps its place marked, and the box alone names it (#424)
        named = {c["path"] for c in pile_of_box(config(box))}
        bites = [r for r in read(box / "record.jsonl")[0] if r["kind"] == "bite"]
        assert named and any(r["served"] for r in bites)
        assert not [p for p in named for r in bites if p in json.dumps(r)]
        marks = places(box)
        for s in (s for r in bites for s in r["served"]):
            assert where_of(s, marks).rsplit(":", 1)[0] in named, s
        # 11. offered once, counted once (CONST-V-11): what was sealed, was
        #     declined or waits is refused at the door, and counted once
        quiet(bite, box, "tomatoes want how much sun", ts)
        f.write_text(json.dumps(row) + "\n")
        said = quiet(propose, box, f.read_text().splitlines(), ts)[1]
        assert said.startswith("refused  line 0: you approved it at row"), said
        quiet(bite, box, "water them at the root?", ts)
        deep = {**unsealed, "data": "Deep."}
        f.write_text("".join(json.dumps(x) + "\n" for x in (unsealed, deep, deep)))
        said = quiet(propose, box, f.read_text().splitlines(), ts)[1].splitlines()
        assert said[0].startswith("refused  line 0: you declined it at row"), said
        assert said[1] == f"pass  {subject_of(deep)}  waiting on your seal", said
        assert said[2].startswith("refused  line 2: already waiting on your seal, row")
        # a record from before the door: one subject passed twice, still once
        rows = read(box / "record.jsonl")[0]
        held = next(r for r in rows if r.get("subject") == subject_of(deep))
        append(box, ts, "proposal", subject=held["subject"], verdict="pass",
               bite_row=held["bite_row"])  # fmt: skip
        code, said = quiet(out, box, ts)
        assert code == ESCALATE and said.count("waiting on your seal") == 1
        # 12. the chain verifies, every step on it
        rows, breaks = read(box / "record.jsonl")
        assert not breaks and [r["n"] for r in rows] == list(range(len(rows)))
        # 13. one field of one past row edited: the chain refuses, and so does the next bite
        path = box / "record.jsonl"
        path.write_bytes(
            path.read_bytes().replace(b'"verdict":"pass"', b'"verdict":"fail"', 1)
        )
        assert quiet(verify, box)[0] == REFUSED
        assert quiet(bite, box, "how much sun do tomatoes want", ts)[0] == REFUSED
        # 14. read where they are kept (CONST-VI-9): a box of its pile and two
        #     sources, a folder and a list, answers from each where it is,
        #     each passage named under its source, and an edit to the original
        #     after the box was made is what the next bite reads
        law, notes, both = t / "law", t / "notes", t / "both"
        law.mkdir()
        notes.mkdir()
        (law / "charter.md").write_text("The shed is painted every fourth spring.\n")
        (notes / "roof.md").write_text("The roof estimate was 4200.\n")
        (notes / "not-listed.md").write_text("The roof estimate was 9999.\n")
        lst = t / "chosen.txt"
        lst.write_text("# the one asked for\nnotes/roof.md\n")
        froms = [f"law={law}", f"chosen=@{lst}"]
        assert (
            quiet(init, both, pile, t / "keys" / "two.key", ts, None, froms)[0] == ALIVE
        )
        cfg = config(both)
        got = [(c["path"], c["text"]) for c in pile_of_box(cfg)]
        assert ("law/charter.md", "The shed is painted every fourth spring.") in got
        assert ("chosen/roof.md", "The roof estimate was 4200.") in got
        assert not any("9999" in x for _, x in got)
        mine = [c for c in pile_of_box(cfg) if c["path"].startswith("law/")]
        assert [(c["line"], c["text"], c["id"]) for c in mine] == [
            (c["line"], c["text"], c["id"]) for c in chunks(law)
        ]
        # a source's name places a passage and is no word of it (#366)
        assert "law" not in toks(mine[0]) and "charter" in toks(mine[0])
        (notes / "roof.md").write_text("The roof estimate is now 4300.\n")
        said = json.loads(quiet(bite, both, "the roof estimate", ts)[1])
        assert [x["where"] for x in said["served"]] == ["chosen/roof.md:1"]
        assert "4300" in said["served"][0]["text"]
    print("kernel: the fourteen beats held")


# ── the command line ────────────────────────────────────────────────────────
def main(argv: list[str]) -> int:
    if argv[:1] == ["test"]:
        test()
        return ALIVE
    verb, rest = (argv[0], argv[1:]) if argv else ("", [])
    opts: dict[str, str] = {}
    args: list[str] = []
    froms: list[str] = []
    it = iter(rest)
    for a in it:
        if a in ("--box", "--pile", "--key", "--file", "--now", "--words"):
            opts[a] = next(it, "")
        elif a == "--from":
            froms.append(next(it, ""))
        else:
            args.append(a)
    if "--box" not in opts or not opts["--box"]:
        print(__doc__.split("\n\n")[0], file=sys.stderr)
        return REFUSED
    box, ts = Path(opts["--box"]), opts.get("--now") or now()
    if (
        verb == "init"
        and (opts.get("--pile") or froms)
        and "" not in froms
        and ("--pile" not in opts or opts["--pile"])
        and opts.get("--key")
        and not args
    ):
        wl = Path(opts["--words"]) if opts.get("--words") else None
        pile_at = Path(opts["--pile"]) if opts.get("--pile") else None
        return init(box, pile_at, Path(opts["--key"]), ts, wl, froms)
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return REFUSED
    if verb == "move" and not args and "" not in froms and opts.get("--pile", "-"):
        pile_at = Path(opts["--pile"]) if opts.get("--pile") else None
        return move(box, pile_at, froms, ts)
    if froms:  # a source is named when the box is made, or moved, only
        print(__doc__.split("\n\n")[0], file=sys.stderr)
        return REFUSED
    if verb == "words" and opts.get("--words") and not args:
        return relist(box, Path(opts["--words"]), ts)
    if verb == "bite" and len(args) == 1:
        return bite(box, args[0], ts)
    if verb == "propose" and opts.get("--file") and not args:
        return propose(
            box, Path(opts["--file"]).read_text(encoding="utf-8").splitlines(), ts
        )
    if verb == "seal" and len(args) == 1 and args[0].startswith("proposal:"):
        return seal(box, args[0], ts)
    if verb == "decline" and len(args) == 1 and args[0].startswith("proposal:"):
        return decline(box, args[0], ts)
    if verb == "verify" and not args:
        return verify(box)
    if verb == "pair" and opts.get("--key") and not args:
        return pair(box, Path(opts["--key"]), ts)
    if verb == "rekey" and not args:
        return rekey(box, ts)
    if verb == "out" and not args:
        return out(box, ts)
    print(__doc__.split("\n\n")[0], file=sys.stderr)
    return REFUSED


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
