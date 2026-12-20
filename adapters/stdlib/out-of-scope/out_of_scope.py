"""out_of_scope.py: how often the kernel rightly says "not in your files".

    python adapters/stdlib/out-of-scope/out_of_scope.py run --to DIR [--from FILE] [--examples N] [--json]

CLINC150 (Larson et al., 2019, CC BY 3.0) is 150 kinds of request a person
makes of an assistant, each with a hundred ways of asking it, and a
thousand questions that none of them is. This lays the 150 out as a folder,
a file a request holding its hundred ways, and asks the kernel the test
questions through batch-ask's `scan`, which gives the kernel's own answers
from an index in a fraction of the time:

- the 1,000 that no file holds, where the right answer is nothing: how
  many the kernel said nothing to, and how many it served a passage anyway;
- the 4,500 that one file holds: how many found that file first, how many
  another's, and how many nothing.

    out-of-scope: populated, of 1000 questions no request holds, 525 got nothing (52.5%) and 475 a passage anyway; of 4500 a request holds, 2837 found it first (63.0%)
    ## questions no request holds
      nothing served  525 (52.5%)
      served anyway   475 (47.5%)
    ...

The served-anyway count is also given by how many of the question's own
words it has (the common ones left out, as the kernel leaves them out):
the kernel serves a passage holding half of them, and half of two words is
one.

DIR is an empty folder, a new one in a folder that is there (it makes DIR,
never a folder above it), or one an earlier run made, whose files this one
makes again (a download still the pinned file is kept, not fetched again);
anything else in it is refused. Everything goes in it: the data,
`pile/` (the folder), `index/` (scan's), `questions.txt` and `answers.jsonl`
(every answer, as scan gives it). Without `--from` the data is downloaded
once, from the commit of clinc/oos-eval pinned here, and refused unless its
SHA-256 is the one pinned. `--from FILE` reads a copy you have, or any file
of the same shape: an object whose `train`, `test` and `oos_test` are lists
of [question, request] pairs. What would make a count wrong is refused,
never counted: an empty question, one with a control character, a request
named oos, and a file the kernel reads no passage of.

It prints a report (ci/README.md, "The report contract"); `--json` gives
the same as one object. States and exit codes: populated, 0; unreachable,
42, the data couldn't be downloaded, or wasn't the pinned file (give
`--from`); 2 refused.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import kernel  # noqa: E402

NAME = "out-of-scope"
USAGE = "usage: out_of_scope.py run --to DIR [--from FILE] [--examples N] [--json]"
SCAN = ROOT / "adapters" / "stdlib" / "batch-ask" / "scan.py"
COMMIT = "828f8093932c8fe6ca7936c3d2e52903b1c523de"  # clinc/oos-eval
URL = f"https://raw.githubusercontent.com/clinc/oos-eval/{COMMIT}/data/data_full.json"
SHA256 = "36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0"
REQUEST = re.compile(r"[a-z0-9_]{1,100}")  # a request's name, a file's name
SPACE = re.compile(r"\s+")
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")  # after spaces are one space
#: what a run puts in DIR, each a folder or a file: a folder holding only
#: these, each what it should be and none a link, is an earlier run's
OURS = {"answers.jsonl": "file", "data_full.json": "file", "index": "folder",
        "pile": "folder", "questions.txt": "file"}  # fmt: skip


class Refused(Exception):
    pass


class Unreachable(Exception):
    pass


# ── the report: the shape every report add-on prints (ci/README.md) ─────────
def report(addon: str, state: str, said: str, groups: list) -> dict:
    """A report: its state, one line said, and each group's rows (where,
    what); a group named None comes first and has no heading."""
    return {"addon": addon, "state": state, "said": said,
            "groups": [{"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
                       for g, rows in groups if rows]}  # fmt: skip


def escaped(text: str) -> str:
    """Text taken from the person's files, safe to print: each control
    character (C0, DEL, C1) is shown as \\xNN, so a name can't move the cursor,
    set the window title or write the clipboard; the rest is left as it is."""
    out = []
    for c in text:
        n = ord(c)
        if 0xDC80 <= n <= 0xDCFF:  # a byte that isn't UTF-8, kept by the OS
            n -= 0xDC00
        elif not (n < 0x20 or 0x7F <= n < 0xA0):
            out.append(c)
            continue
        out.append(f"\\x{n:02x}")
    return "".join(out)


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(escaped(r["where"])) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {escaped(doc['said'])}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {escaped(g['name'])}")
        out += [
            f"  {escaped(r['where']):<{w}}  {escaped(r['what'])}".rstrip()
            for r in g["rows"]
        ]
    return "\n".join(out)


def say(doc: dict, as_json: bool) -> None:
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))


# ── the data ────────────────────────────────────────────────────────────────
def fetched(to: Path) -> bytes:
    """CLINC150 from the pinned commit, kept in DIR; refused unless it is
    the pinned file."""
    try:
        with urllib.request.urlopen(URL, timeout=60) as r:
            raw = r.read()
    except OSError as e:
        raise Unreachable(f"couldn't download CLINC150 ({e}); give --from a copy")
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise Unreachable(
            "the file downloaded isn't the pinned CLINC150; give --from a copy"
        )
    (to / "data_full.json").write_bytes(raw)
    return raw


def earlier(to: Path) -> str | None:
    """Why DIR can't be run in, or None: it is empty, or holds only what an
    earlier run made, each a file or a folder as it should be and none a link
    (a link would have this delete, or write, what lies past it)."""
    if not to.is_dir():
        return "isn't a folder"
    for p in sorted(to.iterdir()):
        kind = OURS.get(p.name)
        if kind is None:
            return f"holds {p.name}, which an earlier run didn't make"
        if p.is_symlink():
            return f"holds {p.name} as a link"
        if (kind == "folder") != p.is_dir() or (kind == "file") != p.is_file():
            return f"holds {p.name}, which isn't a {kind}"
    return None


def kept(to: Path) -> bool:
    """An earlier run's download, still the pinned file: not fetched again."""
    f = to / "data_full.json"
    return f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() == SHA256


def pairs(data: dict, key: str) -> list[tuple[str, str]]:
    got = data.get(key)
    if not isinstance(got, list) or not got:
        raise Refused(f"the data has no {key}: a list of [question, request] pairs")
    out = []
    for p in got:
        if not (
            isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p)
        ):
            raise Refused(f"{key} holds {str(p)[:60]}, not a [question, request] pair")
        q = SPACE.sub(" ", p[0]).strip()
        if not q:
            raise Refused(f"{key} holds an empty question")
        if CONTROL.search(q):
            raise Refused(
                f"{key} holds a question with a control character: {q[:40]!r}"
            )
        out.append((q, p[1]))
    return out


def read(raw: bytes) -> dict[str, list[tuple[str, str]]]:
    try:
        data = json.loads(raw)
    except ValueError as e:
        raise Refused(f"the data isn't JSON ({e})")
    if not isinstance(data, dict):
        raise Refused("the data isn't an object of train, test and oos_test")
    out = {k: pairs(data, k) for k in ("train", "test", "oos_test")}
    for _, request in out["train"] + out["test"]:
        if not REQUEST.fullmatch(request):
            raise Refused(
                f"a request named {request[:40]!r}: names are a-z, 0-9 and _, "
                "at most 100 of them"
            )
        if request == "oos":
            raise Refused(
                "train or test names a request oos: oos is what no request holds"
            )
    unknown = {r for _, r in out["test"]} - {r for _, r in out["train"]}
    if unknown:
        raise Refused(
            f"test asks for requests train has no file for: {sorted(unknown)[:3]}"
        )
    return out


# ── the run ─────────────────────────────────────────────────────────────────
def lay_out(to: Path, train: list[tuple[str, str]]) -> Path:
    """The folder: a file a request, its ways of asking one a line."""
    pile = to / "pile"
    pile.mkdir()
    by: dict[str, list[str]] = {}
    for q, request in train:
        by.setdefault(request, []).append(q)
    for request, qs in sorted(by.items()):
        (pile / f"{request}.txt").write_text("\n".join(qs) + "\n", encoding="utf-8")
    return pile


def scan(*argv: str) -> str:
    got = subprocess.run(
        [sys.executable, str(SCAN), *argv], capture_output=True, text=True
    )
    if got.returncode != 0:
        raise Refused(
            f"batch-ask's scan {argv[0]}: {(got.stderr or got.stdout).strip()[-200:]}"
        )
    return got.stdout


def asked(to: Path, data: dict) -> list[dict]:
    """Every test question's answer, with what it was: oos (no file holds
    it) or the request whose file does."""
    pile = lay_out(to, data["train"])
    read_by_kernel = {c["path"] for c in kernel.chunks(pile)}
    left = sorted(p.name for p in pile.iterdir() if p.name not in read_by_kernel)
    if left:
        raise Refused(
            f"the kernel reads no passage of pile/{left[0]}, so its request couldn't be found"
        )
    scan("index", "--from", str(pile), "--to", str(to / "index"))
    qs = [("oos", q) for q, _ in data["oos_test"]] + [(r, q) for q, r in data["test"]]
    (to / "questions.txt").write_text(
        "".join(f"{n}\t{q}\n" for n, (_, q) in enumerate(qs)), encoding="utf-8"
    )
    out = scan(
        "scan", "--index", str(to / "index"), "--questions", str(to / "questions.txt")
    )
    (to / "answers.jsonl").write_text(out, encoding="utf-8")
    answers = [json.loads(line) for line in out.splitlines() if line.strip()]
    if len(answers) != len(qs):
        raise Refused(f"scan answered {len(answers)} of {len(qs)} questions")
    return [{"want": w, "question": q, "served": a["served"]}
            for (w, q), a in zip(qs, answers)]  # fmt: skip


def request_of(where: str) -> str:
    return where.rsplit(":", 1)[0].removesuffix(".txt")


def own_words(q: str) -> int:
    return len(set(kernel.words(q)) - kernel.FUNCTION)


def share(n: int, of: int) -> str:
    return f"{n} ({100 * n / of:.1f}%)" if of else "0"


def tally(found: list[dict], examples: int) -> tuple[str, list]:
    oos = [f for f in found if f["want"] == "oos"]
    held = [f for f in found if f["want"] != "oos"]
    anyway = [f for f in oos if f["served"]]
    right = [
        f
        for f in held
        if f["served"] and request_of(f["served"][0]["where"]) == f["want"]
    ]
    none = [f for f in held if not f["served"]]
    said = (f"of {len(oos)} questions no request holds, {len(oos) - len(anyway)} got nothing "
            f"({100 * (len(oos) - len(anyway)) / len(oos):.1f}%) and {len(anyway)} a passage "
            f"anyway; of {len(held)} a request holds, {len(right)} found it first "
            f"({100 * len(right) / len(held):.1f}%)")  # fmt: skip
    by: dict[int, list[int]] = {}
    for f in oos:
        n = min(own_words(f["question"]), 5)
        by.setdefault(n, [0, 0])[0] += 1
        by[n][1] += bool(f["served"])
    words = [(f"{n}{'+' if n == 5 else ''} word{'' if n == 1 else 's'}",
              f"{share(s, t)} of {t} served anyway") for n, (t, s) in sorted(by.items())]  # fmt: skip
    groups = [
        ("questions no request holds", [
            ("nothing served", share(len(oos) - len(anyway), len(oos))),
            ("served anyway", share(len(anyway), len(oos)))]),
        ("questions a request holds", [
            ("its file first", share(len(right), len(held))),
            ("another's first", share(len(held) - len(right) - len(none), len(held))),
            ("nothing served", share(len(none), len(held)))]),
        ("no request holds them, by their own words", words),
        ("served anyway, the first few", [
            (f["served"][0]["where"], f["question"]) for f in anyway[:examples]]),
    ]  # fmt: skip
    return said, groups


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if argv[:1] != ["run"]:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    opts, it = {}, iter(argv[1:])
    for a in it:
        if a not in ("--to", "--from", "--examples") or a in opts:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
        opts[a] = next(it, "")
    examples = opts.get("--examples", "5")
    if (
        not opts.get("--to")
        or not examples.isdigit()
        or "--from" in opts
        and not opts["--from"]
    ):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    to = Path(opts["--to"])
    why = earlier(to) if to.exists() else None
    if why:
        print(
            f"refused: {to} {why}; name a new folder or an empty one", file=sys.stderr
        )
        return kernel.REFUSED
    if not to.exists():
        if not to.parent.is_dir():
            print(
                f"refused: {to.parent} isn't a folder; DIR is made only in one that is",
                file=sys.stderr,
            )
            return kernel.REFUSED
        to.mkdir()
    for name, kind in sorted(OURS.items()):  # an earlier run's, made again
        if name == "data_full.json":
            continue
        if kind == "folder" and (to / name).is_dir():
            shutil.rmtree(to / name)
        elif (to / name).is_file():
            (to / name).unlink()
    try:
        if "--from" in opts:
            try:
                raw = Path(opts["--from"]).read_bytes()
            except OSError as e:
                raise Refused(f"can't read {opts['--from']}: {e.strerror}")
        elif kept(to):
            raw = (to / "data_full.json").read_bytes()
        else:
            raw = fetched(to)
        said, groups = tally(asked(to, read(raw)), int(examples))
    except Unreachable as e:
        say(report(NAME, "unreachable", str(e), []), as_json)
        return kernel.ESCALATE
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return kernel.REFUSED
    say(report(NAME, "populated", said, groups), as_json)
    return kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
