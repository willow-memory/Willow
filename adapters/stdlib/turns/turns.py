"""turns.py: An interview transcript's speaker turns (Interviewer:, Narrator:) as lines cited by speaker and time, the narrator's words apart. Python 3.9+.

    python adapters/stdlib/turns/turns.py mirror --from FOLDER --to MIRROR [--as "LABEL=NAME; ..."] [--questions FILE] [--only NAME]

A recorded interview, transcribed by whatever was to hand (WhisperX,
noScribe, a track per speaker merged, a hand-typed file, an archive's
typed transcript), comes out as a .txt of turns: who spoke, maybe when, and
what they said. This writes each turn as lines the kernel reads, its time
first when the transcript gave one, then its speaker, then their words; a
long turn is cut at its sentences into lines the kernel reads whole. A
title block before the first turn, page numbers and a page's running head
are passed over. Which label is whom is never guessed: `--as` names them,
or `--questions` takes the list the interview asked from (memoir's form),
and the label whose turns ask those questions is the Interviewer, the other
of two the Narrator. `--only NAME` mirrors that speaker's turns alone, so
the narrator's words can come into a box by their grant, apart from the
questions put to them.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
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
#: an editor's number for a turn, before it: "[2.] Q. Mr. President"
ITEM = r"(?:\[\d+\.?\]\s*)?"
#: a turn on one line: [time] Label: words, Label (time): words, [LABEL]: words
TURN = re.compile(
    rf"^\s*{ITEM}(?:\[?(?P<t1>{TS})\]?\s+)?(?:\[(?P<l1>{LABEL})\]|(?P<l2>{LABEL}))"
    rf"(?:\s*\(?(?P<t2>{TS})\)?)?\s*:\s+(?P<said>\S.*)$"
)
#: a turn's header on a line of its own, its words below: "Speaker 1  0:05"
HEAD = re.compile(rf"^\s*(?P<l3>{LABEL})\s{{2,}}(?P<t3>{TS})\s*$")
#: a turn a press conference or a hearing writes, its label ending in a full
#: stop and its last word in capitals, no other word of it but a title with
#: a stop of its own: "Q. Mr. President", "THE PRESIDENT. I haven't",
#: "Mr. SMITH. Thank you"; read only in a file written so, more of
#: its lines turns this way than with a colon, so "OK. Then" is no speaker
STOP = re.compile(
    rf"^\s*{ITEM}(?P<l4>(?:(?:Mr|Mrs|Ms|Dr)\.[ \t]+|[A-Z][\w'’-]*[ \t]+){{0,2}}[A-Z][A-Z'’-]*)\.\s+(?P<said>\S.*)$"
)
#: what a page leaves between the words: its number alone or in brackets
#: (an archive's "[12]"), or a reader's page line ("== page 3")
PAGE = re.compile(r"^\s*(?:\[\d+\]|== page \d+|\d+)\s*$")
#: a line met this often, its numbers aside, and ending in no sentence, is
#: a page's running head or foot ("Oral History Project  Mary L. Cleave")
RUNNING = 3
#: a title or an initial, whose full stop ends no sentence ("Mr.", "S.")
ABBREVIATED = re.compile(
    r"^[(\"“‘]?(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|Mt|Gen|Col|Capt|Lt|Sgt|Adm|Gov|Sen|Rep|Prof|Rev|No|vs|[A-Z])\.$"
)
#: the most lines with words a title block may hold before the first turn
HEADER = 20
#: a label met this few times may be a typo of one met more ("OHNSON")
FEW = 2
INTERVIEWER, NARRATOR = "Interviewer", "Narrator"


def clock(t: str | None) -> str:
    """A time as HH:MM:SS, the fraction dropped; '' for none."""
    if not t:
        return ""
    parts = [int(p) for p in re.split(r"[.,]", t)[0].split(":")]
    h, m, s = ([0] * (3 - len(parts)) + parts)[-3:]
    return f"{h:02}:{m:02}:{s:02}"


def furniture(lines: list[str], form) -> set[str]:
    """The running heads and feet: a line that is no turn, met RUNNING times
    or more once its numbers are set aside, and that ends no sentence (so an
    answer's "Yes." is never one) nor is a note in brackets ("[Laughter]")."""
    keys = Counter(key(ln) for ln in lines if ln.strip() and not form(ln))
    return {
        k
        for k, n in keys.items()
        if n >= RUNNING and not re.search(r"[.?!:;\"”’)\]]$", k) and k[0] != "["
    }


def key(line: str) -> str:
    return re.sub(r"\d+", "#", " ".join(line.split()))


def is_turn(line: str):
    return TURN.match(line) or HEAD.match(line)


def is_stop_turn(line: str):
    return STOP.match(line)


def form_of(lines: list[str]):
    """How this file writes a turn: with a colon, or, where more of its
    lines are turns that way, with a full stop."""
    colon = sum(bool(is_turn(ln)) for ln in lines)
    stop = sum(bool(is_stop_turn(ln)) for ln in lines)
    return is_stop_turn if stop > colon else is_turn


def index_line(line: str) -> bool:
    """A back-of-book index's line, a third or more of it page references
    ("[3]", "50:3", "45:16,18,"), or a count and a page together ("super-rich
    [1] 57:22"): "actus [1] 50:3 add [3] 6:21 7:16 97:9". A year or a number
    alone is no reference, so an answer's dates stay."""
    toks = line.split()
    refs = sum(bool(re.fullmatch(r"\[\d+\]|\d+:(?:\d+[,;]?)*", w)) for w in toks)
    return bool(re.search(r"\[\d+\]\s+\d+:\d", line)) or (
        len(toks) >= 4 and 3 * refs >= len(toks)
    )


def heading(line: str) -> bool:
    """A line in capitals alone, two words or more ("ORAL ARGUMENT OF LISA S.
    BLATT", "P R O C E E D I N G S"): a section's heading."""
    return not re.search(r"[a-z]", line) and len(re.findall(r"[A-Z]", line)) >= 4


def read_turns(text: str) -> tuple[list[dict], list[str]] | str:
    """Each turn: its label, time, and its words a line at a time with each
    line's number, and the labels of the opening passed over; or why the file
    isn't a transcript. Before the first turn a title block of up to HEADER
    lines is passed over, and so are the turns before the first of a speaker
    met more than FEW times whose labels are never met again after it, nor
    like a speaker's (a cover page's "Date:", "Place:"); with either, two speakers must each have two turns, and
    without, one must. Between turns, page numbers, running heads, an
    index's lines and, in a file not all in capitals, a heading in capitals
    are passed over."""
    lines = text.splitlines()
    form = form_of(lines)
    heads = furniture(lines, form)
    worded = [ln for ln in lines if re.search(r"[A-Za-z]", ln)]
    mixed = 2 * sum(bool(re.search(r"[a-z]", ln)) for ln in worded) >= len(worded)
    out: list[dict] = []
    header = 0
    for n, line in enumerate(lines, 1):
        if not line.strip() or PAGE.match(line) or key(line) in heads:
            continue
        m = form(line)
        if m:
            g = m.groupdict()
            label = g.get("l1") or g.get("l2") or g.get("l3") or g.get("l4")
            out.append({
                "label": " ".join(label.split()),
                "time": clock(g.get("t1") or g.get("t2") or g.get("t3")),
                "said": [(n, g["said"].strip())] if g.get("said") else [],
            })  # fmt: skip
        elif out:
            if index_line(line) or (mixed and heading(line)):
                continue
            out[-1]["said"].append((n, line.strip()))
        else:
            header += 1
            if header > HEADER:
                return "its first lines aren't speaker turns"
    out = [t for t in out if t["said"]]
    if not out:
        return "no speaker turns in it"
    counts = Counter(t["label"] for t in out)
    opening: list[str] = []
    first = next((i for i, t in enumerate(out) if counts[t["label"]] > FEW), 0)
    later = {t["label"] for t in out[first:]}
    while out and out[0]["label"] not in later and not like(out[0]["label"], counts):
        opening.append(out.pop(0)["label"])
    if sum(n > 1 for n in Counter(t["label"] for t in out).values()) < (
        2 if header or opening else 1
    ):
        return (
            "no two speakers with two turns each"
            if header or opening
            else "no speaker with two turns"
        )
    return out, list(dict.fromkeys(opening))


def words_of(t: dict) -> str:
    return " ".join(" ".join(s for _, s in t["said"]).split())


def pieces(t: dict, width: int) -> list[tuple[str, int, int]]:
    """A turn's words as pieces of at most `width` characters, cut between
    sentences (or, for a sentence longer than that, between words), each
    with the first and last line of the transcript it came from."""
    toks = [(w, n) for n, s in t["said"] for w in s.split()]
    out: list[tuple[str, int, int]] = []
    cur: list[tuple[str, int]] = []
    sent: list[tuple[str, int]] = []

    def size(ws):
        return sum(len(w) for w, _ in ws) + max(len(ws) - 1, 0)

    def flush():
        if cur:
            out.append((" ".join(w for w, _ in cur), cur[0][1], cur[-1][1]))
            cur.clear()

    def place(ws):
        for w in ws:
            if cur and size(cur + [w]) > width:
                flush()
            cur.append(w)

    for tok in toks:
        sent.append(tok)
        if re.search(r"[.?!][\"”’)\]]*$", tok[0]) and not ABBREVIATED.match(tok[0]):
            if cur and size(cur + sent) > width:
                flush()
            place(sent)
            sent = []
    place(sent)
    flush()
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
    """A turn asks a question when one of its sentences puts one (ends in a
    question mark) holding at least half the question's content words, the
    kernel's own half. An answer echoing the question's words asks nothing,
    and nor does a long answer whose words are spread over many sentences,
    one of them a question it quotes."""
    want = content(question)
    return bool(want) and any(
        2 * len(want & content(s)) >= len(want) for s in re.findall(r"[^.?!]*\?", said)
    )


def interviewer(turns: list[dict], questions: list[str]) -> tuple[str, int] | str:
    """(the label that asked the questions, how many it asked), or why none
    is said: no label asked one, or two asked as many."""
    by: dict[str, int] = {}
    for q in questions:
        for t in turns:
            if asks(words_of(t), q):
                by[t["label"]] = by.get(t["label"], 0) + 1
                break
    if not by:
        return "no speaker asked a question on the list"
    top = sorted(by.items(), key=lambda x: -x[1])
    if len(top) > 1 and top[0][1] == top[1][1]:
        return f"{top[0][0]} and {top[1][0]} asked as many questions on the list"
    return top[0]


def apart(a: str, b: str) -> int:
    """How many letters apart two labels are (an edit's distance)."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def like(rare: str, counts: Counter) -> str | None:
    """The label met more than FEW times that `rare` may be a typo or a
    longer form of: a letter apart (two, past five letters) or its last word
    the other's ("WILLIS C. ARMSTRONG", "ARMSTRONG"); the one met most. A
    label with a digit in it is a tool's (SPEAKER_01, Speaker 2) and is
    never one."""
    if re.search(r"\d", rare):
        return None
    r = rare.lower()
    found = [
        (m, other)
        for other, m in counts.items()
        if m > FEW
        and other != rare
        and not re.search(r"\d", other)
        and (
            apart(r, other.lower()) <= (2 if len(r) > 5 else 1)
            or r.split()[-1] == other.lower().split()[-1]
        )
    ]
    return max(found)[1] if found else None


def typos(turns: list[dict]) -> list[tuple[str, str]]:
    """(label, the label it may be a typo of): one met FEW times or fewer,
    like one met more. Never joined here: said, for --as to join."""
    counts = Counter(t["label"] for t in turns)
    out = []
    for rare, n in counts.items():
        if n <= FEW and (other := like(rare, counts)):
            out.append((rare, other))
    return sorted(out)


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
    first (a label --as gives another label is joined to it: "OHNSON=JOHNSON");
    then, for a label --as left, the questions' Interviewer, and the Narrator
    when there are two speakers."""
    labels = set(t["label"] for t in turns)
    joined = {k: v for k, v in given.items() if v in labels and v != k}
    turns = [{**t, "label": joined.get(t["label"], t["label"])} for t in turns]
    names = {k: v for k, v in given.items() if k not in joined}
    notes = [f'{a} may be {b}: --as "{a}={b}"' for a, b in typos(turns)]
    labels_ = list(dict.fromkeys(t["label"] for t in turns))
    if questions is not None:
        got = interviewer(turns, questions)
        if isinstance(got, str):
            notes.insert(0, f"left as written: {got}")
        else:
            who, n = got
            names.setdefault(who, INTERVIEWER)
            others = [x for x in labels_ if x != who]
            if len(others) == 1:
                names.setdefault(others[0], NARRATOR)
            notes.insert(
                0,
                f"{who} is {names[who]}, who asked {n} of the {len(questions)} questions",
            )
    return [{**t, "label": names.get(t["label"], t["label"])} for t in turns], notes


def head_of(t: dict) -> str:
    return f"{t['time']}  {t['label']}: " if t["time"] else f"{t['label']}: "


def place(a: int, b: int) -> str:
    return f"line {a}" if a == b else f"lines {a}-{b}"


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
    found.sort(key=lambda p: p.relative_to(folder).as_posix())
    return [p for p in found if not _goes_out(p, folder)]


def _goes_out(p: Path, folder: Path) -> bool:
    """Whether `p` is a link to a file outside `folder`: a clone or an unpacked
    archive can hold one to a key or a history. It is named on stderr and left
    unread; a link that stays inside is read as a file is."""
    if not p.is_symlink():
        return False
    if Path(os.path.realpath(p)).is_relative_to(Path(os.path.realpath(folder))):
        return False
    rel = p.relative_to(folder).as_posix()
    print(f"skipped {rel}: a link to a file outside the folder", file=sys.stderr)
    return True


def within(inner: Path, outer: Path) -> bool:
    return inner == outer or outer in inner.parents


def wrap(line: str, width: int = kernel.MAX_CHUNK) -> list[str]:
    """`line` broken at spaces into pieces of at most `width` characters; a
    run with no space that long is cut where it reaches it."""
    out = []
    while len(line) > width:
        cut = line.rfind(" ", 1, width + 1)
        if cut <= 0:
            cut = width
        out.append(line[:cut].rstrip())
        line = line[cut:].lstrip(" ")
    return out + [line]


def fit(
    text: str, places: dict[str, str] | None = None, limit: int = kernel.MAX_FILE
) -> list[tuple[str, dict[str, str]]]:
    """`text` as the files the kernel reads whole: each line broken at spaces
    to the kernel's chunk (`wrap`), and the lines cut into parts of at most
    `limit` bytes as UTF-8, where a passage ends (a blank line, or a line the
    map places) in the second half of a part, else between two lines. Each
    part comes with its own map of places, by its own line numbers: a line's
    place goes with its first piece, and a part that opens inside a passage
    says the place that passage is at."""
    found = places or {}
    ends = text.endswith("\n")
    rows = [(w, k, j) for k, ln in enumerate((text[:-1] if ends else text).split("\n"), 1)
            for j, w in enumerate(wrap(ln))]  # fmt: skip
    out: list[list[tuple[str, int, int]]] = []
    piece: list[tuple[str, int, int]] = []
    size = cut = 0
    for row in rows:
        raw = len(row[0].encode("utf-8")) + 1
        if piece and size >= limit // 2 and (not piece[-1][0].strip() or (row[2] == 0 and str(row[1]) in found)):  # fmt: skip
            cut = len(piece)
        if piece and size + raw > limit:
            out.append(piece[: cut or len(piece)])
            piece = piece[cut or len(piece) :]
            size = sum(len(r[0].encode("utf-8")) + 1 for r in piece)
            cut = 0
        piece.append(row)
        size += raw
    out.append(piece)
    done = []
    for i, part in enumerate(out):
        while i and part and not part[0][0].strip():
            part = part[1:]
        while i < len(out) - 1 and part and not part[-1][0].strip():
            part = part[:-1]
        mine = {}
        for n, (line, k, j) in enumerate(part, 1):
            if j == 0 and str(k) in found:
                mine[str(n)] = found[str(k)]
            elif line.strip() and (n == 1 or not part[n - 2][0].strip()):
                before = [int(x) for x in found if int(x) <= k]
                if before:
                    at = max(before)
                    mine[str(n)] = found[str(at)]
                    if mine[str(n)] == f"line {at}":  # a line its own place
                        mine[str(n)] = f"line {k}"
        body = "\n".join(line for line, _, _ in part)
        done.append((body + ("\n" if ends or i < len(out) - 1 else ""), mine))
    return done


def write_parts(
    dst: Path, rel: str, text: str, places: dict[str, str] | None = None
) -> None:
    """Write `text` as `MIRROR/<rel>.txt` and, when the kernel would not read
    it whole, as its parts, `<rel>.part2.txt` and on; with `places`, each
    file's map in `MIRROR/.places/`, as the mirror contract says. Parts an
    earlier, longer run left behind are removed."""
    pieces = fit(text, places)
    for n, (piece, found) in enumerate(pieces, 1):
        name = f"{rel}.txt" if n == 1 else f"{rel}.part{n}.txt"
        (dst / name).parent.mkdir(parents=True, exist_ok=True)
        (dst / name).write_bytes(piece.encode("utf-8", "replace"))
        if places is not None:
            doc = {"source": rel, "places": found}
            (dst / ".places" / (name + ".json")).parent.mkdir(
                parents=True, exist_ok=True
            )
            (dst / ".places" / (name + ".json")).write_bytes(
                (json.dumps(doc, ensure_ascii=False) + "\n").encode("utf-8")
            )
    n = len(pieces) + 1
    while (dst / f"{rel}.part{n}.txt").is_file():
        (dst / f"{rel}.part{n}.txt").unlink()
        (dst / ".places" / f"{rel}.part{n}.txt.json").unlink(missing_ok=True)
        n += 1


def mirror(src: Path, dst: Path, given: dict, questions, only: str | None) -> tuple:
    wrote = skipped = 0
    for path in sources(src):
        rel = path.relative_to(src).as_posix()
        try:
            got = read_turns(path.read_bytes().decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError):
            got = "it can't be read as UTF-8 text"
        if isinstance(got, str):
            print(f"skipped {escaped(rel)}: {got}")
            skipped += 1
            continue
        turns, opening = got
        turns, notes = named(turns, given, questions)
        if opening:
            notes.insert(0, "passed over the opening: " + ", ".join(opening))
        if only is not None:
            turns = [t for t in turns if t["label"] == only]
            if not turns:
                print(f"skipped {escaped(rel)}: {escaped(only)} never speaks in it")
                skipped += 1
                continue
        lines, places = [], []
        for t in turns:
            head = head_of(t)
            for text, a, b in pieces(t, kernel.MAX_CHUNK - len(head)):
                lines.append(head + text)
                places.append(place(a, b))
        # in parts the kernel reads whole, each with its own map of places
        write_parts(dst, rel, "\n".join(lines) + "\n",
                    {str(i): p for i, p in enumerate(places, 1)})  # fmt: skip
        for note in notes:
            print(f"{escaped(rel)}: {escaped(note)}")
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
    try:
        wrote, skipped = mirror(src, dst, given, questions, only)
    except OSError as e:  # the disk, not the transcript: never a skip (#434)
        return refuse(
            f"the mirror could not be written: {e.strerror or e} ({e.filename})"
        )
    print(f"wrote {wrote} files to {o['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
