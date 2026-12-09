"""study3.py: freeze 3 of describe-read. Freeze 2's questions, readers,
score and rules, asked of new items: each person's habits ranked 21 to 40,
none of them asked of a model before. Two rules are added, written from
what run 2 showed when its read answers were counted: a model that says
what a line is is mostly right when code can read it.

    python demo/describe-read/study3.py questions --work DIR
    python demo/describe-read/study3.py run --url URL --models A,B,... --out FILE [--dry]
    python demo/describe-read/study3.py score --run FILE [--box BOX] [--dry]

The items are items3.json, their questions questions3.json. Verdict rows
are named study-3:... (study-3:dry:... for a dry run).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import study  # noqa: E402
import study2  # noqa: E402,F401  (sets freeze 2's two questions)

FILES = {"items.json": "items3.json", "questions.json": "questions3.json"}
_load = study.load


def load(name: str):
    return _load(FILES.get(name, name))


study.load = load


def questions(work: Path) -> int:
    """Each person's files made in WORK, a box laid over them, and each
    item's question written to questions3.json."""
    items = load("items.json")
    out = []
    for person in sorted({i["person"] for i in items}):
        src = study.ROOT / "demo" / person
        dst = work / person
        if dst.exists():
            print(f"refused: {dst} is there already", file=sys.stderr)
            return 2
        dst.mkdir(parents=True)
        (dst / "make_life.py").write_bytes((src / "make_life.py").read_bytes())
        study.subprocess.run([sys.executable, "make_life.py"], cwd=dst, check=True,
                             capture_output=True)  # fmt: skip
        box = work / f"box-{person}"
        study.subprocess.run([sys.executable, str(study.ROOT / "kernel.py"), "init",
                              "--box", str(box), "--pile", str(dst / "life"),
                              "--key", str(work / f"key-{person}"), "--now", study.NOW],
                             check=True, capture_output=True)  # fmt: skip
        pile = study.kernel.pile_of_box(study.kernel.config(box))
        for it in (i for i in items if i["person"] == person):
            line, lines = study.material(pile, it["habit"])
            out.append({"person": person, "habit": it["habit"], "days": it["days"],
                        "line": line, "lines": lines})  # fmt: skip
    (HERE / "questions3.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"{len(out)} questions written")
    return 0


def read_right(c: dict) -> float:
    """Of the answers code could read (habit or not), the share right."""
    read = c["n"] - c["unsure"]
    return round((read - c["wrong"]) / read, 3) if read else 0.0


def rules(s: dict) -> dict[str, bool]:
    """Freeze 2's rules, and the two FROZEN-3.json adds."""
    out = study.rules(s)
    right = {m: read_right(s[m]["describe"]) for m in s}
    out["R5-1.5b-read-answers-right"] = right.get("coder1.5b", 0) >= 0.85
    out["R6-read-answers-right"] = sum(v >= 0.80 for v in right.values()) >= 3
    return out


def score(run_file: Path, box: Path | None, dry: bool) -> int:
    rows = [
        json.loads(x) for x in run_file.read_text(encoding="utf-8").splitlines() if x
    ]
    s = study.scored(rows)
    for ways in s.values():
        ways["describe"]["read_right"] = read_right(ways["describe"])
    passes = rules(s)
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
                "demo/describe-read/study3.py",
                "demo/describe-read/items3.json",
                "demo/describe-read/questions3.json",
            )
        }
        for rule, ok in passes.items():
            study.kernel.append(
                box,
                study.NOW,
                "verdict",
                who="describe-read",
                gate=("study-3:dry:" if dry else "study-3:") + rule,
                state="satisfied" if ok else "failing",
                answers_sha256=answers,
                tools=tools,
            )
    return 0 if all(passes.values()) else 42


def main(argv: list[str]) -> int:
    rest = [a for a in argv[1:] if a != "--dry"]
    opts = dict(zip(rest[::2], rest[1::2])) if len(rest) % 2 == 0 else {}
    if argv[:1] == ["questions"] and set(opts) == {"--work"}:
        return questions(Path(opts["--work"]))
    if argv[:1] == ["score"] and set(opts) in ({"--run"}, {"--run", "--box"}):
        box = Path(opts["--box"]) if "--box" in opts else None
        return score(Path(opts["--run"]), box, "--dry" in argv)
    if argv[:1] == ["run"]:
        return study.main(argv)
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
