"""interview_prep.py: Questions for an interview from a curator's folder (its photos, places, people, disagreements), sealed by the curator before they're asked. Python 3.9+.

    python adapters/stdlib/interview-prep/interview_prep.py draft   --box DIR --narrator NAME [--to FILE]
    python adapters/stdlib/interview-prep/interview_prep.py propose --box DIR --narrator NAME [--from FILE] [--now TS]
    python adapters/stdlib/interview-prep/interview_prep.py list    --box DIR
    python adapters/stdlib/interview-prep/interview_prep.py sheet   --box DIR --narrator NAME --to FILE

A curator lays a box over what they gathered before an interview: letters,
clippings, photos, a family's papers. `draft` reads it and writes questions,
one a line, in memoir's list form, each under a `# from:` line naming the
file it came from:

- a photo or recording nothing here can read: who is in it, when, where;
- a photo the photos reader dated: who is in it, what was happening;
- each place the folder names most: what they remember of it;
- each person it names most, the narrator aside: who they are to them;
- names that may be one person (fuzzy-people): are they, or which is meant;
- two lines that give one thing a different date or amount: which is right.

`propose` puts the list, or the curator's own edit of it (`--from FILE`), to
the curator's seal; nothing is asked until they seal it, and a list waiting,
sealed or declined is not offered again. The sealed list is written to the
box's `written/interview-prep/<narrator>/questions.txt`, a list osier's
interview and memoir take as it is. `sheet` writes the interviewer's page
from the sealed list only: the questions, then who, where and what the
folder holds that they may want in front of them.

The folder is the curator's, not the narrator's testimony: nothing here
files a word as said by anyone. Exit codes, the kernel's: 0 done; 42
nothing to ask, or a list waiting on the seal; 2 refused.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
for _dep in ("people", "place-names", "contradictions", "fuzzy-people"):
    sys.path.insert(0, str(HERE.parent / _dep))
import contradictions  # noqa: E402
import fuzzy_people  # noqa: E402
import kernel  # noqa: E402
import people  # noqa: E402
import place_names  # noqa: E402

USAGE = (
    "usage: interview_prep.py draft --box DIR --narrator NAME [--to FILE] | "
    "propose --box DIR --narrator NAME [--from FILE] [--now TS] | list --box DIR | "
    "sheet --box DIR --narrator NAME --to FILE"
)
ROOT = "interview-prep/"
LIST = "questions.txt"
#: how many places and people are asked about, the most named first
TOP = 8
PHOTO = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".gif", ".bmp"}
SOUND = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma", ".aif", ".aiff"}
FILM = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".wmv", ".3gp"}
#: the photos reader's first line: when it was taken, then the photo's path
TAKEN = re.compile(
    r"^(\d{4}-\d\d-\d\d) \d\d:\d\d:\d\d (\S.*\.(?:jpe?g|png|tiff?|webp))$", re.I
)


def slug(text: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())) or "narrator"


def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def files_of(cfg: dict) -> list[str]:
    """Every file the box's folders hold, as the pile names them (NAME/path
    for a source), hidden ones left out as the kernel leaves them out."""
    roots: list[tuple[str, list[Path], Path]] = []
    if "pile" in cfg:
        p = Path(cfg["pile"])
        roots.append(("", sorted(p.rglob("*")), p))
    for name, at in sorted(kernel.sources(cfg).items()):
        if cfg["sources"][name].startswith("@"):
            got = kernel.listed(at)
            base = Path(os.path.commonpath([str(f.parent) for f in got])) if got else at
            roots.append((f"{name}/", got, base))
        else:
            roots.append((f"{name}/", sorted(at.rglob("*")), at))
    out = []
    for pre, found, base in roots:
        for f in found:
            rel = f.relative_to(base)
            if f.is_file() and not any(x.startswith(".") for x in rel.parts):
                out.append(pre + rel.as_posix())
    return out


def unread(cfg: dict) -> list[str]:
    """The photos, recordings and films in the box's folders, by their
    names: what the kernel can't read, and only the narrator can say
    anything about. A file named so is one, whatever its bytes."""
    kinds = PHOTO | SOUND | FILM
    return [f for f in files_of(cfg) if Path(f).suffix.lower() in kinds]


def kind(path: str) -> str:
    s = Path(path).suffix.lower()
    return "photo" if s in PHOTO else "recording" if s in SOUND else "film"


def taken(pile: list[dict]) -> list[tuple[str, str, str]]:
    """Each photo the photos reader dated: (day, photo, where its passage is)."""
    out = []
    for c in pile:
        if got := TAKEN.match(c["text"].splitlines()[0]):
            out.append((got[1], got[2], f"{c['path']}:{c['line']}"))
    return out


def ranked(found: dict[str, list[dict]], but: set[str]) -> list[tuple[str, list]]:
    """The names with their mentions, the most mentioned first, then by name;
    none whose words are all the narrator's own."""
    keep = [(w, ms) for w, ms in found.items() if ms and not set(w.split()) <= but]
    return sorted(keep, key=lambda x: (-len(x[1]), x[0]))[:TOP]


def mine(names: list[str], but: set[str]) -> bool:
    """A name of these is the narrator's own: all its words are theirs."""
    return any(set(kernel.words(n)) <= but for n in names)


def findings(box: Path, cfg: dict, rows: list, pile: list[dict], narrator: str) -> dict:
    """What the folder holds that the narrator could speak to."""
    but = set(kernel.words(narrator))
    found, _, _ = contradictions.disagreements(contradictions.passages(pile)[0])
    where = place_names.places(pile)
    same = fuzzy_people.suggested(box, rows, pile)
    return {
        "same": [g for g in same["groups"] if not mine(g["names"], but)][:TOP],
        "which": [w for w in same["which"] if not mine([w[0], *w[1]], but)][:TOP],
        "unread": unread(cfg),
        "taken": taken(pile),
        "places": ranked(people.mentions(pile, where), but),
        "people": ranked(people.mentions(pile, people.persons(pile) - where), but),
        "disagree": found,
    }


def at(m: dict) -> str:
    return f"{m['path']}:{m['line']}"


def short(text: str, n: int = 100) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def questions(f: dict) -> list[tuple[str, str]]:
    """(where it came from, the question), in the order they're asked: what
    is in front of them first, then places, people, names that may be one
    person, and last what the papers disagree on."""
    out = []
    for p in f["unread"]:
        who = "who is speaking" if kind(p) == "recording" else "who is in it"
        out.append((p, f"Tell me about this {kind(p)}, {p}: {who}, where, and when?"))
    for day, photo, where in f["taken"]:
        out.append(
            (
                where,
                f"This photo, {photo}, was taken {day}: who is in it, and what was happening?",
            )  # fmt: skip
        )
    for w, ms in f["places"]:
        out.append((at(ms[0]), f"What do you remember of {people.shown(w)}?"))
    for w, ms in f["people"]:
        out.append((at(ms[0]), f"What can you tell me about {people.shown(w)}?"))  # fmt: skip
    for g in f["same"]:
        names = g["names"]
        both = ", ".join(names[:-1]) + f" and {names[-1]}"
        out.append((", ".join(dict.fromkeys(g["at"])),
                    f"Are {both} one person, or more than one?"))  # fmt: skip
    for w, opts, where in f["which"]:
        out.append(
            (where, f"Where the papers say only {w}, is it {' or '.join(opts)}?")
        )
    for x in f["disagree"]:
        (a, va), (b, vb) = x["sides"]
        out.append(
            (
                f"{at(a)}, {at(b)}",
                f"One paper gives {va} and another {vb} ({short(a['text'], 60)}): "
                "which is right, or are both?",
            )
        )
    return out


def text_of(narrator: str, qs: list[tuple[str, str]]) -> str:
    head = [
        f"# Questions for {narrator}'s interview, drawn from the curator's folder.",
        "# Each comes from the file on the line above it. Edit, cut or add before",
        "# sealing: the sealed list is what is asked, in this order.",
        "every: 0",
    ]
    body = [f"\n# from: {where}\n{q}" for where, q in qs]
    return "\n".join(head) + "\n" + "\n".join(body) + "\n"


def asked(text: str) -> list[str]:
    """A list's questions, as memoir reads them: every line but a blank one,
    a # line, or its pace."""
    return [
        ln.strip()
        for ln in text.splitlines()
        if ln.strip()
        and not ln.lstrip().startswith("#")
        and not ln.strip().startswith("every:")
    ]


def lists(box: Path, rows: list[dict]) -> list[dict]:
    """Every question list proposed that passed the door, oldest first: its
    narrator's slug, its text, its subject and its state."""
    good, no = kernel.sealed(box, rows), kernel.declined(box, rows)
    out, seen = [], set()
    for r in rows:
        if r["kind"] != "proposal" or r.get("verdict") != "pass":
            continue
        subj = r["subject"]
        if subj in seen:
            continue
        seen.add(subj)
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        except (OSError, ValueError):
            continue
        path = str(prop.get("path", "")) if isinstance(prop, dict) else ""
        if not path.startswith(ROOT) or kernel.subject_of(prop) != subj:
            continue
        seal = good.get(subj)
        if seal is not None and kernel.standing(box, rows, subj, seal)[2] is not None:
            seal = None
        state = "sealed" if seal else "declined" if subj in no else "waiting"
        out.append({"who": path[len(ROOT) :].split("/")[0], "text": prop["data"],
                    "subject": subj, "state": state, "n": seal["n"] if seal else -1})  # fmt: skip
    return out


def approved(box: Path, rows: list[dict], who: str) -> dict | None:
    """The narrator's list sealed last, or None."""
    mine = [x for x in lists(box, rows) if x["who"] == who and x["state"] == "sealed"]
    return max(mine, key=lambda x: x["n"]) if mine else None


def opened(o: dict) -> tuple[Path, dict, list[dict]] | str:
    box = Path(o["--box"]).resolve()
    if not (box / "kernel.json").is_file():
        return f"{box} is not a box"
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return "the box's record is broken: " + "; ".join(breaks)
    return box, kernel.config(box), rows


def draft(box: Path, cfg: dict, rows: list, narrator: str, to: str | None) -> int:
    qs = questions(findings(box, cfg, rows, kernel.pile_of_box(cfg), narrator))
    if not qs:
        print("nothing in this folder to ask about yet", file=sys.stderr)
        return kernel.ESCALATE
    text = text_of(narrator, qs)
    if to is None:
        print(text, end="")
        return kernel.ALIVE
    out = Path(to)
    if not out.parent.is_dir():
        return refuse(f"{out.parent} is not a folder")
    out.write_text(text, encoding="utf-8")
    print(f"{len(qs)} questions for {narrator}: {out}")
    return kernel.ALIVE


def propose(box: Path, cfg: dict, rows: list, narrator: str, o: dict) -> int:
    if o.get("--from"):
        try:
            text = Path(o["--from"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return refuse(f"the list could not be read: {type(e).__name__}")
    else:
        qs = questions(findings(box, cfg, rows, kernel.pile_of_box(cfg), narrator))
        text = text_of(narrator, qs) if qs else ""
    n = len(asked(text))
    if not n:
        return refuse("a list with no question in it")
    ts = o.get("--now") or kernel.now()
    got, said = quiet(kernel.bite, box, "interview questions", ts)  # never the name
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    prop = {
        "path": f"{ROOT}{slug(narrator)}/{LIST}",
        "data": text,
        "cites": [],
        "claim": f"{n} questions for {narrator}'s interview, for the curator to approve",
    }
    rows, _ = kernel.read(box / "record.jsonl")
    if why := kernel.offered(box, rows, kernel.subject_of(prop)):
        return refuse(f"this list was offered before: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def listing(box: Path, rows: list) -> int:
    got = lists(box, rows)
    if not got:
        print("no question list proposed yet", file=sys.stderr)
        return kernel.ESCALATE
    for x in got:
        line = f"{x['state']:<9} {x['who']:<20} {len(asked(x['text']))} questions"
        if x["state"] == "waiting":
            line += f"  python kernel.py seal --box {box} {x['subject']}"
        print(line)
    return kernel.ALIVE


def sheet(box: Path, cfg: dict, rows: list, narrator: str, to: str) -> int:
    ok = approved(box, rows, slug(narrator))
    if ok is None:
        return refuse(
            f"no list for {narrator} is sealed yet: the curator seals it before it's used"
        )
    out = Path(to)
    if not out.parent.is_dir():
        return refuse(f"{out.parent} is not a folder")
    f = findings(box, cfg, rows, kernel.pile_of_box(cfg), narrator)
    lines = [
        f"# Interview prep: {narrator}",
        "",
        "For the interviewer only. It is drawn from the curator's folder, not from",
        "anything the narrator has said, and it is never exported. Read the consent",
        "script before the first question.",
        "",
        "## The questions the curator approved",
        "",
    ]
    lines += [f"{i}. {q}" for i, q in enumerate(asked(ok["text"]), 1)]
    if f["unread"] or f["taken"]:
        lines += ["", "## Photos and recordings to have in front of you", ""]
        lines += [f"- {p} ({kind(p)})" for p in f["unread"]]
        lines += [f"- {photo} (taken {day})" for day, photo, _ in f["taken"]]
    for title, got in (("Places the folder names", f["places"]),
                       ("People the folder names", f["people"])):  # fmt: skip
        if got:
            lines += ["", f"## {title}", ""]
            lines += [
                f"- {people.shown(w)}: {len(ms)} mention{'s' * (len(ms) > 1)}, "
                f"first {at(ms[0])}: {short(ms[0]['text'])}"
                for w, ms in got
            ]
    if f["same"] or f["which"]:
        lines += ["", "## Names that may be one person", ""]
        for g in f["same"]:
            lines += [f"- {'; '.join(g['names'])}:"]
            lines += [f"  - {w}" for w in g["why"] + g["fits"]]
        lines += [
            f"- {w}: {' or '.join(opts)} ({where})" for w, opts, where in f["which"]
        ]
    if f["disagree"]:
        lines += ["", "## Where the papers disagree", ""]
        for x in f["disagree"]:
            lines += [f"- {x['kind'].lower()}, {', '.join(x['about'])}:"]
            lines += [f"  - {v} at {at(p)}: {short(p['text'])}" for p, v in x["sides"]]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"the sheet for {narrator}: {out}")
    return kernel.ALIVE


def main(argv: list[str]) -> int:
    verbs = ("draft", "propose", "list", "sheet")
    if not argv or argv[0] not in verbs or len(argv[1:]) % 2:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    verb, o = argv[0], dict(zip(argv[1::2], argv[2::2]))
    allowed = {
        "draft": {"--box", "--narrator", "--to"},
        "propose": {"--box", "--narrator", "--from", "--now"},
        "list": {"--box"},
        "sheet": {"--box", "--narrator", "--to"},
    }[verb]
    need = {"--box"} | ({"--narrator"} if verb != "list" else set())
    need |= {"--to"} if verb == "sheet" else set()
    if not set(o) <= allowed or not need <= set(o) or len(o) * 2 != len(argv) - 1:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    got = opened(o)
    if isinstance(got, str):
        return refuse(got)
    box, cfg, rows = got
    narrator = " ".join(o.get("--narrator", "").split())
    if verb != "list" and not narrator:
        return refuse("--narrator names who the interview is with")
    try:
        if verb == "draft":
            return draft(box, cfg, rows, narrator, o.get("--to"))
        if verb == "propose":
            return propose(box, cfg, rows, narrator, o)
        if verb == "list":
            return listing(box, rows)
        return sheet(box, cfg, rows, narrator, o["--to"])
    except ValueError as e:
        return refuse(str(e))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
