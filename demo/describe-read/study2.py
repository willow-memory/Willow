"""study2.py: freeze 2 of describe-read. The same items, material, readers,
score and rules as study.py; only the two questions are shorter.

    python demo/describe-read/study2.py run --url URL --models A,B,... --out FILE [--dry]
    python demo/describe-read/study2.py score --run FILE [--box BOX] [--dry]

Freeze 1's describe question, "What is the line X, written on N different
days?", was taken as a question about counting ("It is 5 lines."), so the
readers had nothing to read. Here neither question names the days: one
plain question, so a small model has room to say what the line is.
Verdict rows are named study-2:... (study-2:dry:... for a dry run).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import study  # noqa: E402

CHOOSE = (
    'THIS IS YOUR QUESTION. Is "{line}" a note about the person\'s own day?'
    "\n\n{lines}\n\nAnswer yes or no."
)
DESCRIBE = (
    'THIS IS YOUR QUESTION. What is "{line}"?'
    '\n\n{lines}\n\nAnswer in a few words, starting "It is", and nothing else.'
)
study.CHOOSE, study.DESCRIBE = CHOOSE, DESCRIBE


def score(run_file: Path, box: Path | None, dry: bool) -> int:
    rows = [
        json.loads(x) for x in run_file.read_text(encoding="utf-8").splitlines() if x
    ]
    s = study.scored(rows)
    passes = study.rules(s)
    print(json.dumps({"scores": s, "passes": passes}, indent=1, ensure_ascii=False))
    if box is not None:
        if not (box / "record.jsonl").exists():
            print(
                f"refused: {box} is not a box: kernel.py init makes one",
                file=sys.stderr,
            )
            return 2
        answers = hashlib.sha256(run_file.read_bytes()).hexdigest()
        tools = {
            p: hashlib.sha256((study.ROOT / p).read_bytes()).hexdigest()
            for p in (
                "kernel.py",
                "adapters/stdlib/habits/habits.py",
                "demo/describe-read/study.py",
                "demo/describe-read/study2.py",
                "demo/describe-read/items.json",
                "demo/describe-read/questions.json",
            )
        }
        for rule, ok in passes.items():
            study.kernel.append(
                box,
                study.NOW,
                "verdict",
                who="describe-read",
                gate=("study-2:dry:" if dry else "study-2:") + rule,
                state="satisfied" if ok else "failing",
                answers_sha256=answers,
                tools=tools,
            )
    return 0 if all(passes.values()) else 42


def main(argv: list[str]) -> int:
    if argv[:1] == ["score"]:
        rest = [a for a in argv[1:] if a != "--dry"]
        opts = dict(zip(rest[::2], rest[1::2]))
        if len(rest) % 2 == 0 and set(opts) in ({"--run"}, {"--run", "--box"}):
            box = Path(opts["--box"]) if "--box" in opts else None
            return score(Path(opts["--run"]), box, "--dry" in argv)
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    if argv[:1] == ["run"]:
        return study.main(argv)
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
