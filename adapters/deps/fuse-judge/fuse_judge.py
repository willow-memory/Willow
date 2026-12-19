"""fuse_judge.py: find a scan index's passages by words and meaning together, and serve none a reader scores too low. Python 3.9+.

    python adapters/deps/fuse-judge/fuse_judge.py ask --index INDEX
        [--judge loose|strict|strictest|N] [--settings FILE] [--top N]
        ("your question" | --questions FILE)

Word match (SQLite's BM25) and a small embedding model (Model2Vec's
`potion-retrieval-32M`) each rank the index's passages; their lists are fused
by reciprocal rank, the best five go to a cross-encoder (`ms-marco-MiniLM-L-6-v2`,
through fastembed) that reads each with the question, and only passages
scoring at least the cut-off are served, best first. When none does, the
answer is empty and says the best score it saw and the cut-off, so a person
sees how near it was. It reads an index that [batch-ask](../../stdlib/batch-ask/)
built, never a folder, and writes nothing.

The cut-off is the person's setting, `--judge`, else the `judge` key of the
`--settings` JSON file, else `loose`:

    loose      -7   a question that may be off-topic (the default)
    strict      1   a person's own notes, where a near-miss on the same topic
                    is the danger
    strictest   3   fewer wrong answers still
    a number        the score itself

Measured (docs/RETRIEVAL.md in the osier repository): on 60 questions of
rat's boxes labelled by hand, 15 answerable and 37 not, `loose` served 15 and
35, `strict` 12 and 7, `strictest` 11 and 2; on the public SciFact, NFCorpus
and FiQA sets `loose` kept 109 of 120 answerable questions and `strict` 53.

Each answer is a JSON line like latent's: `question` (with `--questions`),
`state`, `setting`, `cut`, and `served`, each passage with its rank, `where`,
`id`, the reader's `score`, the kernel's `echo` and its text; when empty,
`best` too. Nothing it prints is the kernel's answer, so none can be cited
into an approval: it points at where to look. The two models come from
huggingface.co the first time and are kept; the first run also embeds every
passage, about 30 seconds for a million.

Exit codes, the kernel's: 0 something was served (for one question of FILE,
at least), 42 nothing was, 2 refused (a bad command line, a `--judge` that is
none of the above, a `--settings` that is not a JSON object or has a bad
`judge`, not an index, or numpy, model2vec or fastembed missing).
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "adapters" / "stdlib" / "batch-ask"))
import kernel  # noqa: E402
import scan  # noqa: E402

EMBEDDER = "minishlab/potion-retrieval-32M"
READER = "Xenova/ms-marco-MiniLM-L-6-v2"
PRESETS = {"loose": -7.0, "strict": 1.0, "strictest": 3.0}
DEFAULT = "loose"
WINDOW = 10  # each ranker's list, before they are fused
FUSED = 5  # what the reader is given
RRF_K = 60
READ = 1500  # characters of a passage the reader sees

#: The two models, made when first asked for. A test puts stand-ins here, so
#: no test goes online; these are the only places a model is touched.
MODELS: dict = {}


def embed():
    """(passages -> vectors, question -> vector) of the embedding model."""
    if "embed" not in MODELS:
        from model2vec import StaticModel

        m = StaticModel.from_pretrained(EMBEDDER)
        MODELS["embed"] = (lambda texts: m.encode(texts), lambda q: m.encode([q])[0])
    return MODELS["embed"]


def read():
    """(question, passages) -> a score each, of the reading model."""
    if "read" not in MODELS:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        m = TextCrossEncoder(READER)
        MODELS["read"] = lambda q, texts: [float(s) for s in m.rerank(q, texts)]
    return MODELS["read"]


def missing() -> list[str]:
    """What isn't installed, and no stand-in covers."""
    out = []
    for module, standin in (
        ("numpy", None),
        ("model2vec", "embed"),
        ("fastembed", "read"),
    ):
        if standin in MODELS:
            continue
        try:
            __import__(module)
        except ImportError:
            out.append(module)
    return out


def cut_of(value) -> float:
    """A preset's name or a number as the cut-off; ValueError if it is neither."""
    if isinstance(value, bool):
        raise ValueError(f"not a cut-off: {value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        if value in PRESETS:
            return PRESETS[value]
        try:
            return float(value)
        except ValueError:
            pass
    raise ValueError(
        f"not a cut-off: {value!r} (one of {', '.join(PRESETS)}, or a number)"
    )


def setting(flag, settings: Path | None) -> tuple[str, float]:
    """(what was said, the cut-off): the flag, else the file's `judge`, else the default."""
    if flag is not None:
        return str(flag), cut_of(flag)
    if settings is not None:
        try:
            doc = json.loads(settings.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ValueError(f"{settings}: {e}") from e
        if not isinstance(doc, dict):
            raise ValueError(f"{settings} is not a JSON object")
        if "judge" in doc:
            return str(doc["judge"]), cut_of(doc["judge"])
    return DEFAULT, PRESETS[DEFAULT]


def match_query(question: str) -> str:
    """The question's content words, each quoted, for FTS5's MATCH."""
    want = sorted(set(kernel.words(question)) - kernel.FUNCTION)
    clean = [re.sub(r"\W", "", w) for w in want]
    return " OR ".join(f'"{w}"' for w in clean if w)


class Finder:
    """An index's passages, searched by words and by meaning, built once for
    all the questions asked of it."""

    def __init__(self, ix: "scan.Index"):
        import numpy as np

        self.np = np
        self.pile = ix.pile
        self.db = sqlite3.connect(":memory:")
        try:
            self.db.execute(
                "create virtual table t using fts5(x, tokenize='porter unicode61')"
            )
        except sqlite3.OperationalError as e:
            raise ValueError(f"this Python's SQLite has no FTS5 ({e})") from e
        self.db.executemany(
            "insert into t(rowid, x) values (?, ?)",
            [(i + 1, c["text"]) for i, c in enumerate(self.pile)],
        )
        self.vectors = None

    def by_words(self, question: str) -> list[int]:
        q = match_query(question)
        if not q:
            return []
        cur = self.db.execute(
            "select rowid from t where t match ? order by bm25(t) limit ?", (q, WINDOW)
        )
        return [r[0] - 1 for r in cur]

    def by_meaning(self, question: str) -> list[int]:
        np = self.np
        enc, encq = embed()
        if self.vectors is None:
            mat = np.asarray(enc([c["text"] for c in self.pile]), dtype=np.float32)
            norm = np.linalg.norm(mat, axis=1)
            norm[norm == 0] = 1
            self.vectors = mat / norm[:, None]
        q = np.asarray(encq(question), dtype=np.float32)
        n = np.linalg.norm(q)
        if n == 0:
            return []
        return [
            int(i)
            for i in np.argsort(-(self.vectors @ (q / n)), kind="stable")[:WINDOW]
        ]

    def scored(self, question: str) -> list[tuple[float, int]]:
        """The fused top few, each with the reader's score, best first."""
        fused: dict[int, float] = {}
        for lst in (self.by_words(question), self.by_meaning(question)):
            for rank, i in enumerate(lst):
                fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + rank)
        top = sorted(fused, key=lambda i: (-fused[i], i))[:FUSED]
        if not top:
            return []
        got = read()(question, [self.pile[i]["text"][:READ] for i in top])
        return sorted(zip(got, top), key=lambda p: (-p[0], p[1]))


def answer(f: Finder, question: str, name: str, cut: float, top: int) -> dict:
    scored = f.scored(question)
    served = []
    for s, i in scored:
        if s < cut or len(served) == top:
            continue
        c = f.pile[i]
        served.append({"rank": len(served) + 1, "where": f"{c['path']}:{c['line']}",
                       "id": c["id"], "score": round(s, 2),
                       "echo": kernel.echo(question, c["text"]), "text": c["text"]})  # fmt: skip
    doc = {"state": "populated" if served else "empty", "setting": name, "cut": cut,
           "served": served}  # fmt: skip
    if not served:
        doc["best"] = round(scored[0][0], 2) if scored else None
    return doc


def usage() -> int:
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "ask":
        return usage()
    opts, args, it = {}, [], iter(argv[1:])
    for a in it:
        if a in ("--index", "--judge", "--settings", "--top", "--questions"):
            opts[a] = next(it, "")
            if not opts[a]:
                return usage()
        elif a.startswith("--"):
            return usage()
        else:
            args.append(a)
    top = opts.get("--top", "3")
    if "--index" not in opts or len(args) != ("--questions" not in opts):
        return usage()
    if not top.isdigit() or int(top) < 1:
        return usage()
    try:
        file = Path(opts["--settings"]) if "--settings" in opts else None
        name, cut = setting(opts.get("--judge"), file)
    except ValueError as e:
        print(f"refused: {e}", file=sys.stderr)
        return kernel.REFUSED
    lacking = missing()
    if lacking:
        print(f"refused: fuse-judge needs {', '.join(lacking)} (pip install {' '.join(lacking)})",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    try:
        ix = scan.Index(Path(opts["--index"]))
        if "--questions" in opts:
            qs = scan.questions(Path(opts["--questions"]).read_text(encoding="utf-8"))
        else:
            qs = [("", args[0])]
        finder = Finder(ix)
    except (OSError, ValueError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return kernel.REFUSED
    held = False
    for qname, q in qs:
        doc = answer(finder, q, name, cut, int(top))
        held = held or bool(doc["served"])
        row = {"question": qname} if "--questions" in opts else {}
        row.update(doc)
        print(json.dumps(row, ensure_ascii=False))
    return kernel.ALIVE if held else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
