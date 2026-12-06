"""turns.py: An interview transcript's speaker turns (Interviewer:, Narrator:) as lines cited by speaker and time, the narrator's words apart. Python 3.9+.

    python adapters/stdlib/turns/turns.py mirror --from FOLDER --to MIRROR [--as "LABEL=NAME; ..."] [--questions FILE] [--only NAME]

A recorded interview, transcribed by whatever was to hand (WhisperX,
noScribe, a track per speaker merged, a hand-typed file), comes out as a
.txt of turns: who spoke, maybe when, and what they said. This writes each
turn as one line the kernel reads, its time first when the transcript gave
one, then its speaker, then their words; a turn's later lines are joined to
it. Which label is whom is never guessed: `--as` names them, or
`--questions` takes the list the interview asked from (memoir's form), and
the label whose turns ask those questions is the Interviewer, the other of
two the Narrator. `--only NAME` mirrors that speaker's turns alone, so the
narrator's words can come into a box by their grant, apart from the
questions put to them.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = (
    "usage: turns.py mirror --from FOLDER --to MIRROR "
    '[--as "LABEL=NAME; ..."] [--questions FILE] [--only NAME]'
)
TS = r"(?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d+)?"
#: a speaker's label: one to three words, each starting with a capital or a
#: digit (SPEAKER_00, S01, Speaker 2, Interviewer, Hazel Acorn, Mrs. Fenn)
LABEL = r"[A-Z0-9][\w.'’-]*(?:[ \t][A-Z0-9][\w.'’-]*){0,2}"
#: a turn on one line: [time] Label: words, Label (time): words, [LABEL]: words
TURN = re.compile(
    rf"^\s*(?:\[?(?P<t1>{TS})\]?\s+)?(?:\[(?P<l1>{LABEL})\]|(?P<l2>{LABEL}))"
    rf"(?:\s*\(?(?P<t2>{TS})\)?)?\s*:\s+(?P<said>\S.*)$"
)
#: a turn's header on a line of its own, its words below: "Speaker 1  0:05"
HEAD = re.compile(rf"^\s*(?P<l3>{LABEL})\s{{2,}}(?P<t3>{TS})\s*$")
INTERVIEWER, NARRATOR = "Interviewer", "Narrator"


def clock(t: str | None) -> str:
    """A time as HH:MM:SS, the fraction dropped; '' for none."""
    if not t:
        return ""
    parts = [int(p) for p in re.split(r"[.,]", t)[0].split(":")]
    h, m, s = ([0] * (3 - len(parts)) + parts)[-3:]
    return f"{h:02}:{m:02}:{s:02}"


def read_turns(text: str) -> list[dict] | None:
    """Each turn: its label, time, words and the file's lines it spans; None
    for a file that isn't a transcript (its first line with words no turn,
    or no speaker with two turns)."""
    out: list[dict] = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        m = TURN.match(line) or HEAD.match(line)
        if m:
            g = m.groupdict()
            out.append({
                "label": " ".join((g.get("l1") or g.get("l2") or g.get("l3")).split()),
                "time": clock(g.get("t1") or g.get("t2") or g.get("t3")),
                "said": [g["said"].strip()] if g.get("said") else [],
                "from": n, "to": n,
            })  # fmt: skip
        elif out:
            out[-1]["said"].append(line.strip())
            out[-1]["to"] = n
        else:
            return None
    out = [t for t in out if t["said"]]
    labels = [t["label"] for t in out]
    if not any(labels.count(x) > 1 for x in labels):
        return None
    return out


def asked(text: str) -> list[str]:
    """A question list's questions, as memoir reads them: no blank line, no
    # line, no pace; a then: line is a question too."""
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("every:"):
            continue
        out.append(s[len("then:") :].strip() if s.startswith("then:") else s)
    return out


def content(text: str) -> set[str]:
    return {w for w in kernel.words(text) if w not in kernel.FUNCTION}


def asks(said: str, question: str) -> bool:
    """A turn asks a question when it puts one (a question mark) holding at
    least half the question's content words, the kernel's own half; an
    answer echoing the question's words asks nothing."""
    want = content(question)
    return bool(want) and "?" in said and 2 * len(want & content(said)) >= len(want)


def interviewer(turns: list[dict], questions: list[str]) -> tuple[str, int] | str:
    """(the label that asked the questions, how many it asked), or why none
    is said: no label asked one, or two asked as many."""
    by: dict[str, int] = {}
    for q in questions:
        for t in turns:
            if asks(" ".join(t["said"]), q):
                by[t["label"]] = by.get(t["label"], 0) + 1
                break
    if not by:
        return "no speaker asked a question on the list"
    top = sorted(by.items(), key=lambda x: -x[1])
    if len(top) > 1 and top[0][1] == top[1][1]:
        return f"{top[0][0]} and {top[1][0]} asked as many questions on the list"
    return top[0]


def names_of(spec: str) -> dict[str, str] | None:
    """--as "LABEL=NAME; LABEL=NAME" as a dict; None if a part has no =."""
    out = {}
    for part in [p for p in spec.split(";") if p.strip()]:
        label, sep, name = part.partition("=")
        if not sep or not label.strip() or not name.strip():
            return None
        out[" ".join(label.split())] = " ".join(name.split())
    return out


def named(turns: list[dict], given: dict[str, str], questions: list[str] | None):
    """The turns with their labels named, and what was said of it: --as
    first; then, for a label --as left, the questions' Interviewer, and the
    Narrator when there are two speakers."""
    names = dict(given)
    note = ""
    labels = list(dict.fromkeys(t["label"] for t in turns))
    if questions is not None:
        got = interviewer(turns, questions)
        if isinstance(got, str):
            note = f"left as written: {got}"
        else:
            who, n = got
            names.setdefault(who, INTERVIEWER)
            others = [x for x in labels if x != who]
            if len(others) == 1:
                names.setdefault(others[0], NARRATOR)
            note = f"{who} is {names[who]}, who asked {n} of the {len(questions)} questions"
    return [{**t, "label": names.get(t["label"], t["label"])} for t in turns], note


def line_of(t: dict) -> str:
    said = " ".join(" ".join(t["said"]).split())
    return (
        f"{t['time']}  {t['label']}: {said}" if t["time"] else f"{t['label']}: {said}"
    )


def place(t: dict) -> str:
    return (
        f"line {t['from']}" if t["from"] == t["to"] else f"lines {t['from']}-{t['to']}"
    )


def sources(folder: Path) -> list[Path]:
    """The .txt files under FOLDER, by relative path; hidden ones skipped,
    symlinked folders not followed."""
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if (
                not name.startswith(".")
                and name.lower().endswith(".txt")
                and p.is_file()
            ):
                found.append(p)
    return sorted(found, key=lambda p: p.relative_to(folder).as_posix())


def within(inner: Path, outer: Path) -> bool:
    return inner == outer or outer in inner.parents


def mirror(src: Path, dst: Path, given: dict, questions, only: str | None) -> tuple:
    wrote = skipped = 0
    for path in sources(src):
        rel = path.relative_to(src)
        try:
            turns = read_turns(path.read_bytes().decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError):
            turns = None
        if turns is None:
            skipped += 1
            continue
        turns, note = named(turns, given, questions)
        if only is not None:
            turns = [t for t in turns if t["label"] == only]
            if not turns:
                skipped += 1
                continue
        target = dst.joinpath(rel.parent, rel.name + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(("\n".join(map(line_of, turns)) + "\n").encode("utf-8"))
        where = dst / ".places" / (rel.as_posix() + ".txt.json")
        where.parent.mkdir(parents=True, exist_ok=True)
        doc = {"source": rel.as_posix(),
               "places": {str(i): place(t) for i, t in enumerate(turns, 1)}}  # fmt: skip
        where.write_bytes((json.dumps(doc, ensure_ascii=False) + "\n").encode("utf-8"))
        if note:
            print(f"{rel.as_posix()}: {note}")
        wrote += 1
    return wrote, skipped


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    o = dict(zip(argv[1::2], argv[2::2])) if argv[:1] == ["mirror"] else {}
    if (
        not o
        or len(o) * 2 != len(argv) - 1
        or not {"--from", "--to"} <= set(o)
        or not set(o) <= {"--from", "--to", "--as", "--questions", "--only"}
    ):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if not Path(o["--from"]).is_dir():
        return refuse(f"not a folder: {o['--from']}")
    src, dst = Path(o["--from"]).resolve(), Path(o["--to"]).resolve()
    if within(dst, src) or within(src, dst):
        return refuse("MIRROR and FOLDER must not be inside one another")
    given = names_of(o.get("--as", ""))
    if given is None:
        return refuse('--as names each label as LABEL=NAME, by ";"')
    questions = None
    if "--questions" in o:
        try:
            questions = asked(Path(o["--questions"]).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as e:
            return refuse(f"the question list could not be read: {type(e).__name__}")
        if not questions:
            return refuse("the question list has no question in it")
    only = " ".join(o["--only"].split()) if "--only" in o else None
    if only == "":
        return refuse("--only names a speaker")
    wrote, skipped = mirror(src, dst, given, questions, only)
    print(f"wrote {wrote} files to {o['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
