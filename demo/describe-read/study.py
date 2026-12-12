"""study.py: does a small model do better describing a line, read by code,
than choosing its answer? Python 3.9+, standard library only.

    python demo/describe-read/study.py questions --work DIR
    python demo/describe-read/study.py run --url URL --models A,B,... --out FILE --box BOX [--dry]
    python demo/describe-read/study.py score --run FILE [--box BOX] [--dry]

The items are items.json: each of five demo people's twenty most-kept
habits, as the habits add-on finds them, each labelled habit, not or
excluded by where that person's make_life.py writes it (README.md says the
rule). `questions` makes each person's files in DIR, the habits add-on
reads them, and each item's question is written to questions.json: three
of the days the line is written (its first, middle and last), each with the
two lines before it and the one after, labelled with the file.

`run` asks each model both ways, at temperature 0 and seed 7, a row a
question in FILE (JSON lines):

- **choose**: is it a note the person keeps about their own day? Answer
  yes or no. Read by its first word.
- **describe**: what is it? Answer in a few words, starting "It is". Read by
  code: a word for something that isn't a day's note (a message, an
  invoice, a greeting...) is not; else a word for one (a log, a note, an
  errand, the weather...) is habit; else unsure.

`score` counts, for each model and way, the balanced accuracy (the mean of
the share of habits read habit and of the rest read not; unsure is wrong
both ways), the share read wrong, the share unsure, and the share given the
commonest answer; then the pass rules, frozen in FROZEN.json, each a
verdict row in BOX. `--dry` asks every question with its lines replaced by
nonsense, to find wiring faults, and names its verdict rows study:dry:...
so none can read as the study's.

Exit codes: 0 done, and every rule passed; 42 a rule failed; 2 refused.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import kernel  # noqa: E402

HABITS = ROOT / "adapters" / "stdlib" / "habits" / "habits.py"
SEED, MOST = 7, 30
NOW = "2026-12-08T00:00:00Z"
DRY = "qqqq zzzz"

#: the shape every ask here has: the job in capitals and the question plain,
#: the lines labelled with where they are, and what the answer looks like
CHOOSE = ("THIS IS YOUR QUESTION. Is the line \"{line}\", written on {days} different days, "
          "a note the person keeps about their own day: what they did, what happened, "
          "how it was?\n\n{lines}\n\nAnswer with one word, yes or no, and nothing else.")  # fmt: skip
DESCRIBE = ("THIS IS YOUR QUESTION. What is the line \"{line}\", written on {days} different "
            "days?\n\n{lines}\n\nAnswer in a few words, starting \"It is\", and nothing else.")  # fmt: skip

#: words that say a line isn't a note of the person's day; read first
NOT_WORDS = frozenset(
    "message messages chat text texting reply response conversation greeting salutation"
    " sign-off signoff closing farewell signature email e-mail mail letter invoice bill"
    " billing receipt statement bank form label field heading header title template"
    " advertisement advert ad spam offer promotion link item charge price cost total"
    " payment fee account address terms footer sender company business name".split()
)
#: words that say it is one
HABIT_WORDS = frozenset(
    "log logbook note notes entry journal diary record errand errands trip run task"
    " chore chores activity routine habit weather forecast measurement reading visit"
    " job to-do todo reminder feeling mood sleep exercise shopping".split()
)


def load(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


# ── the questions ───────────────────────────────────────────────────────────


def habits_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("willow_habits_for_study", HABITS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def material(pile: list[dict], key: str) -> tuple[str, str]:
    """(the line as first written, its three days' lines, labelled): the
    first, middle and last place the habit is written, each with the two
    lines before it and the one after."""
    h = habits_module()
    at = []
    for path, rows in h.file_lines(pile).items():
        for i, (_, ln) in enumerate(rows):
            if h.key_of(ln) == key:
                at.append((path, rows, i))
    picks = [at[0], at[len(at) // 2], at[-1]]
    parts = []
    for path, rows, i in picks:
        lines = "\n".join(r for _, r in rows[max(i - 2, 0) : i + 2] if r.strip())
        parts.append(f"The lines, from {path}:\n{lines}")
    return picks[0][1][picks[0][2]][1].strip(), "\n\n".join(parts)


def questions(work: Path) -> int:
    """Each person's files made in WORK, a box laid over them, and each
    item's question written to questions.json."""
    items = load("items.json")
    out = []
    for person in sorted({i["person"] for i in items}):
        src = ROOT / "demo" / person
        dst = work / person
        if dst.exists():
            print(f"refused: {dst} is there already", file=sys.stderr)
            return 2
        dst.mkdir(parents=True)
        (dst / "make_life.py").write_bytes((src / "make_life.py").read_bytes())
        subprocess.run([sys.executable, "make_life.py"], cwd=dst, check=True,
                       capture_output=True)  # fmt: skip
        box = work / f"box-{person}"
        subprocess.run([sys.executable, str(ROOT / "kernel.py"), "init", "--box", str(box),
                        "--pile", str(dst / "life"), "--key", str(work / f"key-{person}"),
                        "--now", NOW], check=True, capture_output=True)  # fmt: skip
        pile = kernel.pile_of_box(kernel.config(box))
        for it in (i for i in items if i["person"] == person):
            line, lines = material(pile, it["habit"])
            out.append({"person": person, "habit": it["habit"], "days": it["days"],
                        "line": line, "lines": lines})  # fmt: skip
    (HERE / "questions.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"{len(out)} questions written")
    return 0


def asked(q: dict, way: str, dry: bool = False) -> str:
    line, lines = (
        (DRY, f"The lines, from {DRY}:\n{DRY}") if dry else (q["line"], q["lines"])
    )
    return (CHOOSE if way == "choose" else DESCRIBE).format(
        line=line, days=q["days"], lines=lines
    )


# ── reading what the model said ─────────────────────────────────────────────


def words_of(text: str) -> list[str]:
    return [w.strip(".,;:!?\"'()*`[]") for w in text.lower().split()]


def read_choose(reply: str) -> str:
    """habit for yes, not for no, by the first word; else unsure."""
    ws = [w for w in words_of(reply) if w]
    first = ws[0] if ws else ""
    return {"yes": "habit", "no": "not"}.get(first, "unsure")


def read_describe(reply: str) -> str:
    """not when what it says holds a word for something other than a day's
    note; habit when it holds a word for one; else unsure."""
    said = (reply.strip().splitlines() or [""])[0]
    said = re.sub(
        r"(?i)written on \d+ (different )?days?", " ", said
    )  # the question, said back
    m = re.match(r"(?i)\W*it\s+is\b(.*)", said)
    ws = [w for w in words_of(m.group(1) if m else said) if w]
    forms = {w for w in ws} | {w[:-1] for w in ws if w.endswith("s")}
    if forms & NOT_WORDS:
        return "not"
    if forms & HABIT_WORDS:
        return "habit"
    return "unsure"


def read(way: str, reply: str) -> str:
    return read_choose(reply) if way == "choose" else read_describe(reply)


# ── asking ──────────────────────────────────────────────────────────────────


def ask(url: str, model: str, text: str) -> str:
    body = {"model": model, "messages": [{"role": "user", "content": text}],
            "temperature": 0, "seed": SEED, "max_tokens": MOST}  # fmt: skip
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})  # fmt: skip
    with urllib.request.urlopen(req, timeout=900) as r:
        doc = json.loads(r.read().decode("utf-8"))
    return doc["choices"][0]["message"]["content"] or ""


def run(url: str, models: list[str], out: Path, dry: bool) -> int:
    """Each model, then each way, then each question: one model loaded at
    a time. A row a question, added as it's answered."""
    qs = load("questions.json")
    if out.exists():
        print(f"refused: {out} is there already", file=sys.stderr)
        return 2
    with out.open("a", encoding="utf-8") as f:
        for model in models:
            for way in ("choose", "describe"):
                for q in qs:
                    reply = ask(url, model, asked(q, way, dry))
                    row = {"model": model, "way": way, "person": q["person"],
                           "habit": q["habit"], "reply": reply, "read": read(way, reply)}  # fmt: skip
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
                print(f"{model} {way} done", flush=True)
    return 0


# ── scoring ─────────────────────────────────────────────────────────────────


def scored(rows: list[dict]) -> dict:
    """{model: {way: its counts}}, excluded items left out."""
    label = {(i["person"], i["habit"]): i["label"] for i in load("items.json")}
    out: dict = {}
    for r in rows:
        lab = label[(r["person"], r["habit"])]
        if lab == "excluded":
            continue
        c = out.setdefault(r["model"], {}).setdefault(r["way"], {
            "habit": [0, 0], "not": [0, 0], "wrong": 0, "unsure": 0, "n": 0, "answers": {}})  # fmt: skip
        c[lab][1] += 1
        c[lab][0] += r["read"] == lab
        c["wrong"] += r["read"] not in (lab, "unsure")
        c["unsure"] += r["read"] == "unsure"
        c["n"] += 1
        c["answers"][r["read"]] = c["answers"].get(r["read"], 0) + 1
    for ways in out.values():
        for c in ways.values():
            c["balanced"] = round(
                (c["habit"][0] / c["habit"][1] + c["not"][0] / c["not"][1]) / 2, 3
            )
            c["wrong_share"] = round(c["wrong"] / c["n"], 3)
            c["unsure_share"] = round(c["unsure"] / c["n"], 3)
            c["commonest_share"] = round(max(c["answers"].values()) / c["n"], 3)
    return out


def rules(s: dict) -> dict[str, bool]:
    """The pass rules, as FROZEN.json writes them."""
    models = sorted(s)
    collapsed = [m for m in models if s[m]["choose"]["commonest_share"] >= 0.8]
    better = [m for m in models
              if s[m]["describe"]["balanced"] >= s[m]["choose"]["balanced"] + 0.10]  # fmt: skip
    small = s.get("coder1.5b", {}).get("describe", {})
    return {
        "R1-choosing-collapses": len(collapsed) >= 2,
        "R2-describing-beats-choosing": len(better) >= 3,
        "R3-1.5b-describes-well": small.get("balanced", 0) >= 0.70,
        "R4-1.5b-rarely-wrong": small.get("wrong_share", 1) <= 0.20,
    }


def score(run_file: Path, box: Path | None, dry: bool) -> int:
    rows = [
        json.loads(x) for x in run_file.read_text(encoding="utf-8").splitlines() if x
    ]
    s = scored(rows)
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
        tools = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in (
            "kernel.py", "adapters/stdlib/habits/habits.py", "demo/describe-read/study.py",
            "demo/describe-read/items.json", "demo/describe-read/questions.json")}  # fmt: skip
        for rule, ok in passes.items():
            kernel.append(box, NOW, "verdict", who="describe-read",
                          gate=("study:dry:" if dry else "study:") + rule,
                          state="satisfied" if ok else "failing",
                          answers_sha256=answers, tools=tools)  # fmt: skip
    return 0 if all(passes.values()) else 42


def main(argv: list[str]) -> int:
    verb, rest = (argv[0] if argv else ""), argv[1:]
    dry = "--dry" in rest
    rest = [a for a in rest if a != "--dry"]
    opts = dict(zip(rest[::2], rest[1::2]))
    if len(rest) % 2:
        opts = {}
    if verb == "questions" and set(opts) == {"--work"}:
        return questions(Path(opts["--work"]))
    if verb == "run" and set(opts) == {"--url", "--models", "--out"}:
        return run(opts["--url"], opts["--models"].split(","), Path(opts["--out"]), dry)
    if verb == "score" and set(opts) in ({"--run"}, {"--run", "--box"}):
        return score(
            Path(opts["--run"]), Path(opts["--box"]) if "--box" in opts else None, dry
        )
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
