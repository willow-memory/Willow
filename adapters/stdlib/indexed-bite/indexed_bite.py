"""indexed_bite.py: the kernel's bite answered from scan's kept index. Python 3.9+.

    python adapters/stdlib/indexed-bite/indexed_bite.py --box DIR [--index INDEX [--keep]] QUESTION

Prints what `kernel.py bite --box DIR QUESTION` prints, the same JSON and
the same exit code (0 an answer, 42 none, 2 refused), and puts the same row
on the record: from scan's index at INDEX while index-cache's manifest says
it is current for what the box reads (its pile and every source), else by
the kernel reading the folder itself. scan only narrows which passages the
kernel's own `rank` looks at, so the passages served are the same.

With `--keep`, the index is brought current first, in this same program
(index-cache's own check, a rebuild only when a file the box reads moved).

Only the kernel's `look` hints, printed for a person, aren't given from an
index: they are worked out from every passage of the folder.

For another program, the same bite as a function:

    code, out, err = indexed_bite.bite(box, question, index, keep=False)

A passage is served only when its text hashes to its id and the file it
names, cut as the kernel cuts it, still holds it at that line; else the bite
is refused (exit 2, nothing on the record) saying the index was changed or
damaged and how to make it again. It never falls back to serving it.

No model, no assistant, no network: it calls the kernel's public functions,
index-cache's `main` and scan's `Index.rank`, and nothing else.

Exit codes, the kernel's: 0 an answer; 42 none (or only the question's own
words); 2 refused.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

HERE = Path(__file__).resolve()
STDLIB = HERE.parents[1]
USAGE = "usage: indexed_bite.py --box DIR [--index INDEX [--keep]] QUESTION"


class Damaged(Exception):
    """The index would serve a passage that isn't in the file it names, or
    whose text isn't the text its id names: it was changed after it was
    made. Said, never answered from, and never put on the record."""


#: each sibling module once loaded, so a bite doesn't compile one again
SIBLINGS: dict[tuple[str, str], object] = {}


def sibling(folder: str, module: str):
    """Another add-on's module from its source, or None when it isn't here;
    loaded once a program."""
    if (folder, module) in SIBLINGS:
        return SIBLINGS[(folder, module)]
    path = STDLIB / folder / f"{module}.py"
    if not path.is_file():
        return None
    mod = types.ModuleType(f"indexed_bite_{module}")
    mod.__file__ = str(path)
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), mod.__dict__)
    SIBLINGS[(folder, module)] = mod
    return mod


def here() -> bool:
    """Whether scan and index-cache are beside it, so an index can be asked."""
    return (
        sibling("index-cache", "index_cache") is not None
        and sibling("batch-ask", "scan") is not None
    )


def stands(cfg: dict, c: dict) -> bool:
    """Whether passage `c` of the index still stands in the file it names:
    that file, cut as the kernel cuts it, holds a passage at the same line
    with the same text. A few files read a question (what is served)."""
    try:
        got = kernel._chunked(kernel.place(cfg, c["path"]), c["path"])
    except (OSError, ValueError):
        return False
    return any(g["line"] == c["line"] and g["text"] == c["text"] for g in got)


def indexed(
    box: Path, text: str, at: Path, ts: str | None = None, current: bool = False
) -> dict | None:
    """The kernel's bite, answered from scan's index at `at` instead of a
    fresh read of the whole folder: the same row on the record and the same
    passages. None, and nothing on the record, when scan or index-cache
    isn't here, the index isn't current for what the box reads (by
    index-cache's box manifest; `current` when the caller has just checked),
    or the kernel's bite would refuse (it then says why). Damaged, and
    nothing on the record, when a passage it would serve isn't what its id
    names or no longer stands in its file: an index changed after it was made
    is said, not served.

    What it returns is the kernel's document before its states are settled:
    `sealed`, or `populated`/`empty` by whether anything was served."""
    if not here():
        return None
    cache, scan = sibling("index-cache", "index_cache"), sibling("batch-ask", "scan")
    rows, breaks = kernel.read(box / "record.jsonl")
    k = kernel.bite_key(text)
    if breaks or k is None:
        return None  # the kernel's bite says why
    cfg = kernel.placed(box, kernel.config(box))
    alias, listed = {}, {}
    if "words" in cfg:  # asked with their words, as the kernel's bite asks
        alias, sha, why = kernel.read_words(Path(cfg["words"]), box)
        if why is not None:
            return None
        listed = {"words_sha256": sha}
    old = cache.cached(at)
    if old is None:
        return None
    if not current and old != cache.box_manifest(cfg, cache.known(at)):
        return None
    ts = ts or kernel.now()
    for subj, row in kernel.sealed(box, rows, only=k).items():  # a sealed answer first
        prop, asked, why = kernel.standing(box, rows, subj, row)
        if why is None and asked == k:
            kernel.append(box, ts, "bite", bite_key=k, answered_by=subj, served=[])
            return {"state": "sealed", "answer": prop["data"], "by": subj}
    try:
        served = scan.Index(at).rank(text, alias, None)
    except scan.Changed as e:
        raise Damaged(str(e)) from None
    for c in served:
        if not stands(cfg, c):
            raise Damaged(
                f"{at}: {c['path']}:{c['line']} is not in {c['path']} as the "
                "index holds it"
            )
    refs = [{"id": c["id"], "place": f"{kernel.place_mark(cfg, c['path'])}:{c['line']}",
             "echo": kernel.echo(text, c["text"])} for c in served]  # fmt: skip
    # the record keeps a marked place, never the name of a file (as the kernel's bite)
    kernel.append(box, ts, "bite", bite_key=k, served=refs, **listed)
    return {"state": "populated" if refs else "empty", "bite_key": k,
            "served": [{"id": r["id"], "where": f"{c['path']}:{c['line']}", "echo": r["echo"],
                        "text": c["text"]} for r, c in zip(refs, served)]}  # fmt: skip


def kept(box: Path, at: Path) -> bool:
    """The index brought current by index-cache, here in this process rather
    than a program of its own: made again only when a file the box reads
    moved. What it says is kept out of the bite's own output. Whether the
    index is now current for the box; False, and the kernel reads the
    folder, when index-cache isn't here or refused."""
    cache = sibling("index-cache", "index_cache")
    if cache is None:
        return False
    args = ["--box", str(box), "--to", str(at)]
    was = sys.argv
    # its own command line while it runs, as runpy gives one
    sys.argv = [cache.__file__, *args]
    try:
        with (
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return cache.main(args) == kernel.ALIVE
    except (OSError, ValueError):
        return False  # where the index goes can't hold one: the kernel reads
    finally:
        sys.argv = was


def bite(
    box: Path, text: str, index: Path | None = None, keep: bool = False
) -> tuple[int, str, str]:
    """The kernel's bite as `kernel.py bite` gives it: (exit code, the JSON it
    prints, what it says on stderr). From the index when it is current, with
    the kernel's own states (an answer only echoing the question is `echo`),
    else the kernel's bite itself. Refused (2), the index not served from,
    when it holds what its files don't (see `Damaged`)."""
    doc = None
    if index is not None and (box / "kernel.json").exists():
        try:
            current = keep and kept(box, index)
            doc = indexed(box, text, index, current=current)
        except Damaged as e:
            return kernel.REFUSED, "", (
                f"refused: {e}. Nothing was answered from it; delete it and "
                "make it again: "
                f"python {STDLIB / 'index-cache' / 'index_cache.py'} "
                f"--box {box} --to {index}\n"
            )  # fmt: skip
        except (OSError, ValueError):
            doc = None  # an index half there: the kernel reads the folder
    if doc is not None and doc["state"] == "sealed":
        return kernel.ALIVE, json.dumps(doc) + "\n", ""
    if doc is not None:
        answers = [s for s in doc["served"] if not s["echo"]]
        doc["state"] = "populated" if answers else "echo" if doc["served"] else "empty"
        code = kernel.ALIVE if answers else kernel.ESCALATE
        return code, json.dumps(doc, ensure_ascii=False) + "\n", ""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = kernel.main(["bite", "--box", str(box), text])
    return code, out.getvalue(), err.getvalue()


def parse(argv: list[str]) -> tuple[Path, str, Path | None, bool] | None:
    """(box, question, index, keep) from the command line, or None."""
    if len(argv) < 3 or argv[0] != "--box" or not argv[1]:
        return None
    box, rest, question = Path(argv[1]), argv[2:-1], argv[-1]
    index, keep = None, False
    if rest[-1:] == ["--keep"]:
        rest, keep = rest[:-1], True
    if len(rest) == 2 and rest[0] == "--index" and rest[1]:
        rest, index = [], Path(rest[1])
    if rest or (keep and index is None):
        return None
    return box, question, index, keep


def main(argv: list[str]) -> int:
    got = parse(argv)
    if got is None:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    code, out, err = bite(*got)
    print(out, end="")
    print(err, end="", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
