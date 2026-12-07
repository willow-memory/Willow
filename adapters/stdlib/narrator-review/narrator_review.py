"""narrator_review.py: a narrator's corrections to their own transcript,
each proposed against the line it fixes and sealed by them; the original
stays. Python 3.9+.

    python adapters/stdlib/narrator-review/narrator_review.py fix    --box DIR --file PATH --line N --was TEXT --to TEXT --by WHO [--why TEXT] [--now TS]
    python adapters/stdlib/narrator-review/narrator_review.py list   --box DIR [--json]
    python adapters/stdlib/narrator-review/narrator_review.py mirror --box DIR --from FOLDER --to MIRROR
    python adapters/stdlib/narrator-review/narrator_review.py forget --box DIR --file PATH [--json]

`fix` proposes one correction: in the file PATH (as the box names its
passages, `narrators/ada/tape-1.txt`), line N, the words TEXT given to
`--was` become those given to `--to` (empty takes them out). The line must
hold `--was` once, so a correction names exactly what it changes. It asks
the kernel about the file (`review narrators/ada/tape-1.txt`), never the
line's words, and hands the kernel the correction, with a random `Salt:`
line, which waits on the seal of the box's keeper. Lay the box over the narrator's own folder and
the keeper is the narrator: each correction stands only by their seal.
Who asked for it (`--by`: the narrator, or the volunteer who read it back
to them) and why are kept with it. A correction already waiting, sealed
or declined is offered once, as the kernel offers everything: the same
file, line and words, whoever asks.

`list` prints every correction: sealed, waiting on the seal, or declined.

`mirror` writes each file under FOLDER to MIRROR with the sealed
corrections made, in the order they were sealed, and FOLDER is never
written: the original stays where it was, and the record keeps what each
line said before. A sealed correction is made where its line still says
`--was` once; when the line has moved (the transcript made again), where
one line in the file says it once; otherwise it is not made, and said.
Corrections to files not under FOLDER are left for their own mirror.
A reader that follows (turns) reads MIRROR.

`forget` lists the files to delete so the record no longer holds a
narrator's corrections: each correction's proposal, and where the seal
wrote it, for every file PATH names (a file, or a folder and all under
it). The chain keeps each correction's hash, never its words; one with a
salt can't be matched to guessed words once its files are gone, and one
made before salts were can, and is counted. The transcript itself, and
any mirror made from it, are the keeper's to delete as well. It writes
nothing and deletes nothing.

Exit codes, the kernel's: `fix` 42, a correction waits on the seal; `list`
0, or 42 when one waits; `mirror` 0, or 42 when a sealed correction could
not be made; `forget` 0; 2 refused. It writes the record only through the kernel (a
bite and a proposal), and MIRROR; it never seals, and never reads the key.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "narrator-review"
USAGE = (
    "usage: narrator_review.py fix --box DIR --file PATH --line N --was TEXT --to TEXT --by WHO [--why TEXT] [--now TS]\n"
    "       narrator_review.py list --box DIR [--json]\n"
    "       narrator_review.py mirror --box DIR --from FOLDER --to MIRROR\n"
    "       narrator_review.py forget --box DIR --file PATH [--json]"
)
#: a correction as the record keeps it; Why only when given, and Salt on
#: each made since salts were, so its hash can't be matched to guessed words
SALT = "Salt"
FIELDS = ("File", "Line", "Was", "Now", "By", "Why", SALT)
ROOT = "review/"
TAKES = {
    "fix": ({"--file", "--line", "--was", "--to", "--by", "--why", "--now"},
            {"--file", "--line", "--was", "--to", "--by"}),
    "list": (set(), set()),
    "mirror": ({"--from", "--to"}, {"--from", "--to"}),
    "forget": ({"--file"}, {"--file"}),
}  # fmt: skip


# ── the report: the shape every report add-on prints (ci/README.md) ─────────
def report(addon: str, state: str, said: str, groups: list) -> dict:
    """A report: its state, one line said, and each group's rows (where,
    what); a group named None comes first and has no heading."""
    return {"addon": addon, "state": state, "said": said,
            "groups": [{"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
                       for g, rows in groups if rows]}  # fmt: skip


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(r["where"]) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {doc['said']}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {g['name']}")
        out += [f"  {r['where']:<{w}}  {r['what']}".rstrip() for r in g["rows"]]
    return "\n".join(out)


# ── a correction, as text and back ──────────────────────────────────────────
def text_of(c: dict) -> str:
    return "".join(f"{k}: {c[k]}\n" for k in FIELDS if k in c)


def parse(text: str) -> dict | None:
    """A correction's fields, or None when TEXT isn't one."""
    c = {}
    for line in text.splitlines():
        k, sep, v = line.partition(": ")
        if not sep and line.endswith(":"):
            k, sep, v = line[:-1], ":", ""
        if sep and k in FIELDS and k not in c:
            c[k] = v
    if not {"File", "Line", "Was", "Now", "By"} <= set(c) or not c["Line"].isdigit():
        return None
    return {**c, "Line": int(c["Line"])}


def change(c: dict) -> str:
    if not c["Now"]:
        return f"“{c['Was']}” taken out"
    return f"“{c['Was']}” → “{c['Now']}”"


def corrections(box: Path, rows: list[dict]) -> list[dict]:
    """Every correction proposed that passed the door, in the order
    proposed: its fields, its subject, and its state: sealed (with the seal
    row, while the file still hashes to what was sealed), declined, or
    waiting on your seal."""
    good, no = kernel.sealed(box, rows), kernel.declined(box, rows)
    out, seen = [], set()
    for r in rows:
        subj = r.get("subject")
        if r["kind"] != "proposal" or r.get("verdict") != "pass" or subj in seen:
            continue
        seen.add(subj)
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(prop, dict) or not str(prop.get("path", "")).startswith(ROOT):
            continue
        if kernel.subject_of(prop) != subj or (c := parse(prop["data"])) is None:
            continue
        seal = good.get(subj)
        if seal is not None and kernel.standing(box, rows, subj, seal)[2] is not None:
            seal = None
        state = (
            "sealed" if seal else "declined" if subj in no else "waiting on your seal"
        )
        out.append({**c, "subject": subj, "state": state, "seal": seal,
                    "path": prop["path"]})  # fmt: skip
    return out


# ── the kernel, quietly ─────────────────────────────────────────────────────
def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def slug(text: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())) or "file"


def lines_of(p: Path) -> list[str] | None:
    try:
        return p.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None


def fix(box: Path, cfg: dict, o: dict, ts: str) -> int:
    rel = o["--file"].strip()
    if not rel or rel.startswith(("/", "\\")) or ".." in Path(rel).parts:
        return refuse("--file is a file as the box names it: plain and relative")
    if not o["--line"].isdigit() or int(o["--line"]) < 1:
        return refuse("--line is a line's number, from 1")
    n, was, now, by = int(o["--line"]), o["--was"], o["--to"], o["--by"].strip()
    if not was.strip() or not by:
        return refuse("a correction names the words it changes, and who asked for it")
    if was == now:
        return refuse("--was and --to are the same words")
    lines = lines_of(kernel.place(cfg, rel))
    if lines is None:
        return refuse(f"the box has no text file {rel}")
    if n > len(lines):
        return refuse(f"{rel} has {len(lines)} lines")
    held = lines[n - 1].count(was)
    if held != 1:
        said = (
            "doesn't say it"
            if not held
            else f"says it {held} times: give more of the line"
        )
        return refuse(f"line {n} {said}; it reads: {lines[n - 1]}")
    rows, _ = kernel.read(box / "record.jsonl")
    for c in corrections(box, rows):
        if (c["File"], c["Line"], c["Was"], c["Now"]) == (rel, n, was, now):
            return refuse(f"this correction is already {c['state']}: {c['subject']}")
    # the file, never the line's words: the chain keeps the question's hash
    got, said = quiet(kernel.bite, box, f"review {rel}", ts)
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    c = {"File": rel, "Line": str(n), "Was": was, "Now": now, "By": by}
    if o.get("--why", "").strip():
        c["Why"] = o["--why"].strip()
    c[SALT] = secrets.token_hex(16)
    prop = {
        "path": f"{ROOT}{slug(rel)}/{n}-{c[SALT][:12]}.md",
        "data": text_of(c),
        "cites": [],
        "claim": f"{by}'s correction to {rel}, line {n}: {change(parse(text_of(c)))}",
    }
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(
            f"the kernel's door: {said.strip().removeprefix('refused  line 0: ')}"
        )
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def listing(cs: list[dict], as_json: bool) -> int:
    if not cs:
        doc = report(NAME, "empty", "no correction proposed yet", [])
    else:
        groups: dict[str, list] = {
            "sealed": [],
            "waiting on your seal": [],
            "declined": [],
        }
        for c in cs:
            what = f"{change(c)}, asked by {c['By']}" + (
                f": {c['Why']}" if "Why" in c else ""
            )
            if c["state"] == "sealed":
                what += f" (sealed at row {c['seal']['n']})"
            groups[c["state"]].append((f"{c['File']}:{c['Line']}", what))
        said = ", ".join(f"{len(v)} {k}" for k, v in groups.items())
        doc = report(NAME, "populated", said, list(groups.items()))
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))
    waits = any(c["state"] == "waiting on your seal" for c in cs)
    return kernel.ESCALATE if waits else kernel.ALIVE


def made(lines: list[str], c: dict) -> tuple[int | None, str]:
    """Where C is made in LINES (an index), or None and why not; LINES is
    changed in place."""
    i = c["Line"] - 1
    if not (i < len(lines) and lines[i].count(c["Was"]) == 1):
        at = [j for j, ln in enumerate(lines) if c["Was"] in ln]
        if len(at) != 1 or lines[at[0]].count(c["Was"]) != 1:
            return None, (
                f"no line says “{c['Was']}” now"
                if not at
                else f"“{c['Was']}” is in {len(at)} lines now"  # fmt: skip
            )
        i = at[0]
    lines[i] = lines[i].replace(c["Was"], c["Now"])
    return i, ""


def within(a: Path, b: Path) -> bool:
    return a == b or b in a.parents


def mirror(box: Path, cfg: dict, cs: list[dict], o: dict) -> int:
    if not Path(o["--from"]).is_dir():
        return refuse(f"not a folder: {o['--from']}")
    src, dst = Path(o["--from"]).resolve(), Path(o["--to"]).resolve()
    if within(dst, src) or within(src, dst):
        return refuse("MIRROR and FOLDER must not be inside one another")
    if not dst.is_dir():
        return refuse(f"not a folder: {o['--to']}; make it first")
    sealed = sorted(
        (c for c in cs if c["state"] == "sealed"), key=lambda c: c["seal"]["n"]
    )
    by_file: dict[Path, list[dict]] = {}
    for c in sealed:
        by_file.setdefault(kernel.place(cfg, c["File"]).resolve(), []).append(c)
    wrote = fixed = 0
    missed = []
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if not p.is_file() or any(part.startswith(".") for part in rel.parts):
            continue
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        mine = by_file.pop(p, [])
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = None
            missed += [f"not made  {rel} line {c['Line']}: not text" for c in mine]
        if not mine or text is None:
            out.write_bytes(raw)
            wrote += 1
            continue
        lines = text.split("\n")
        for c in mine:
            i, why = made(lines, c)
            where = f"{rel} line {c['Line']}"
            if i is None:
                missed.append(f"not made  {where}: {why}")
                continue
            fixed += 1
            moved = "" if i == c["Line"] - 1 else f" (now line {i + 1})"
            print(f"made  {where}{moved}: {change(c)}, asked by {c['By']}")
        out.write_text("\n".join(lines), encoding="utf-8")
        wrote += 1
    for m in missed:
        print(m)
    print(
        f"wrote {wrote} files to {o['--to']}; made {fixed} corrections; {len(missed)} not made"
    )
    return kernel.ESCALATE if missed else kernel.ALIVE


def forget(box: Path, cs: list[dict], o: dict, as_json: bool) -> int:
    """What to delete so the record no longer holds the corrections to the
    files PATH names, for the keeper to do: each one's proposal, and where
    the seal wrote it. Writes nothing, deletes nothing."""
    at = o["--file"].strip().strip("/")
    if not at or ".." in Path(at).parts:
        return refuse(
            "--file is a file or folder as the box names it: plain and relative"
        )
    rows, salt_n = [], 0
    for c in cs:
        if c["File"] != at and not c["File"].startswith(at + "/"):
            continue
        files = [f"proposals/{c['subject'][9:]}.json", f"written/{c['path']}"]
        files = [f for f in files if (box / f).is_file()]
        rows += [
            (f, f"delete: {c['File']} line {c['Line']}, {c['state']}") for f in files
        ]
        salt_n += SALT not in c
    if not rows:
        doc = report(NAME, "empty", f"the record holds no correction to {at}", [])
    else:
        said = f"{at}: {len(rows)} files to delete"
        if salt_n:
            said += (f"; {salt_n} corrections made before salts, whose hash could "
                     "still be matched to guessed words")  # fmt: skip
        doc = report(NAME, "populated", said, [(None, rows)])
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))
    return kernel.ALIVE


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in TAKES:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    verb, rest = argv[0], argv[1:]
    takes, needs = TAKES[verb]
    takes = takes | {"--box"}
    o: dict[str, str] = {}
    as_json, i = False, 0
    while i < len(rest):
        a = rest[i]
        if a == "--json" and verb in ("list", "forget") and not as_json:
            as_json, i = True, i + 1
        elif a in takes and a not in o and i + 1 < len(rest):
            o[a], i = rest[i + 1], i + 2
        else:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
    if "--box" not in o or not needs <= set(o):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if any("\n" in v or "\r" in v for v in o.values()):
        return refuse("a value is one line")
    box = Path(o["--box"])
    if not (box / "kernel.json").is_file():
        return refuse(f"not a box: {box}")
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return refuse("the record doesn't verify: " + "; ".join(breaks))
    cfg = kernel.config(box)
    if verb == "fix":
        return fix(box, cfg, o, o.get("--now") or kernel.now())
    cs = corrections(box, rows)
    if verb == "list":
        return listing(cs, as_json)
    if verb == "forget":
        return forget(box, cs, o, as_json)
    try:
        return mirror(box, cfg, cs, o)
    except OSError as e:  # a disk full or a file in the way: said, never a skip
        return refuse(f"the mirror stopped: {e.strerror or e} ({e.filename})")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
