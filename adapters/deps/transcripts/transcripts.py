"""transcripts.py: Recordings transcribed on this machine into lines by time, a track per speaker when each had their own mic. Python 3.9+.

    python adapters/deps/transcripts/transcripts.py mirror --from FOLDER --to MIRROR --model DIR [--channels "NAME=left; NAME=right"] [--words FILE] [--language CODE]

Each recording under FOLDER is transcribed by faster-whisper, with a model
folder already on this machine (`--model`; nothing is ever fetched), and
written to MIRROR as one line a stretch of speech, its time first. With
`--channels`, a stereo recording with a speaker on each side is split, each
side transcribed apart, and the lines merged by time under each speaker's
name: no model guesses who spoke. `--words` gives the names the folder
already knows, so they are spelled as the papers spell them.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = (
    "usage: transcripts.py mirror --from FOLDER --to MIRROR --model DIR "
    '[--channels "NAME=left; NAME=right"] [--words FILE] [--language CODE]'
)
INSTALL = "pip install -r adapters/deps/transcripts/requirements.txt"
SOUND = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".opus", ".aac")
SIDES = ("left", "right")
#: a sentence's end: its stop, and any quote or bracket closing after it
END = re.compile(r"[.?!][\"”’)\]]*$")
#: a title or an initial, whose full stop ends no sentence: "Mr.", "E", ".W."
ABBREVIATED = re.compile(
    r"^[(\"“‘]?(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|Mt|Gen|Col|Capt|Lt|Sgt|Adm|Gov|Sen|Rep|Prof|Rev|No|vs|\.?[A-Z])\.$"
)
TAKES = {"--from", "--to", "--model", "--channels", "--words", "--language"}


def clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02}:{s % 3600 // 60:02}:{s % 60:02}"


def sides_of(spec: str) -> dict[str, str] | None:
    """--channels "Interviewer=left; Narrator=right" as {side: name}; None
    unless it names both sides, each once, and two names."""
    out: dict[str, str] = {}
    for part in [p for p in spec.split(";") if p.strip()]:
        name, sep, side = part.rpartition("=")
        name, side = " ".join(name.split()), side.strip().lower()
        if not sep or not name or side not in SIDES or side in out:
            return None
        out[side] = name
    if set(out) != set(SIDES) or out["left"] == out["right"]:
        return None
    return out


def hints(text: str) -> str:
    """The names a words file gives, as the prompt Whisper is shown: one a
    line or by ';' (fuzzy-people's and consent-register's listing reads so),
    a # line a note."""
    names: list[str] = []
    for ln in text.splitlines():
        if ln.lstrip().startswith("#"):
            continue
        for n in ln.split(";"):
            n = " ".join(n.split())
            if n and n not in names:
                names.append(n)
    return ", ".join(names)


#: two tracks are one copied when what differs between them carries less
#: than this share of their sound: a lossy file's two sides of one tape
#: differ by a thousandth of a percent, two mics by tens of percent
COPIED = 0.01


def differ(a, b) -> bool:
    """Two tracks that aren't one copied: a mono recording split gives the
    same samples twice, and one saved lossy (an MP3 of a tape) the same
    sound with its coding's noise on each side."""
    if len(a) != len(b):
        return True
    try:
        sound, apart = float((a * a).sum()), float(((a - b) ** 2).sum())
    except TypeError:
        try:
            sound = sum(x * x for x in a)
            apart = sum((x - y) ** 2 for x, y in zip(a, b))
        except TypeError:  # tracks that aren't samples: one copied only when equal
            return a != b
    return apart > COPIED * sound if sound else apart > 0


def spoken(model, audio, prompt: str, language: str | None, alone: bool, width: int):
    """(start in seconds, words) for each sentence heard, its time its first
    word's, so a question and the answer after it are lines of their own
    whatever stretch Whisper heard them in; a sentence longer than `width`
    is cut between words. With `alone` (a track of one speaker's mic) speech
    is found first, so the other voice, faint on this mic, isn't heard as
    words; on one track of many voices it isn't, since it takes a quiet
    speaker for silence."""
    segments, _ = model.transcribe(
        audio,
        language=language,
        initial_prompt=prompt or None,
        vad_filter=alone,
        word_timestamps=True,
    )
    out: list[tuple[float, str]] = []
    cur: list[tuple[float, str]] = []

    def flush():
        if cur:
            out.append((cur[0][0], " ".join(w for _, w in cur)))
            cur.clear()

    for s in segments:
        words = s.words or [
            SimpleNamespace(start=s.start, word=w) for w in s.text.split()
        ]
        for w in words:
            word = w.word.strip()
            if not word:
                continue
            if cur and len(" ".join(x for _, x in cur)) + 1 + len(word) > width:
                flush()
            cur.append((float(w.start), word))
            if END.search(word) and not ABBREVIATED.match(word):
                flush()
    flush()
    return out


def lines_of(path: Path, model, decode, sides, prompt, language) -> list[str] | str:
    """The mirror's lines for one recording, or why it was skipped."""
    if sides is None:
        said = spoken(model, decode(str(path)), prompt, language, False,
                      kernel.MAX_CHUNK - len("00:00:00  "))  # fmt: skip
        return [f"{clock(t)}  {w}" for t, w in said] or "no speech in it"
    left, right = decode(str(path), split_stereo=True)
    if not differ(left, right):
        return "one track, not one a speaker"
    merged = []
    for i, (side, audio) in enumerate((("left", left), ("right", right))):
        width = kernel.MAX_CHUNK - len(f"00:00:00  {sides[side]}: ")
        merged += [(t, i, f"{clock(t)}  {sides[side]}: {w}")
                   for t, w in spoken(model, audio, prompt, language, True, width)]  # fmt: skip
    return [line for _, _, line in sorted(merged)] or "no speech in it"


def sources(folder: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if (
                not name.startswith(".")
                and name.lower().endswith(SOUND)
                and p.is_file()
            ):
                found.append(p)
    return sorted(found, key=lambda p: p.relative_to(folder).as_posix())


def within(inner: Path, outer: Path) -> bool:
    return inner == outer or outer in inner.parents


def mirror(src: Path, dst: Path, model, decode, sides, prompt, language) -> tuple:
    wrote = skipped = 0
    for path in sources(src):
        rel = path.relative_to(src).as_posix()
        try:
            got = lines_of(path, model, decode, sides, prompt, language)
        except Exception as exc:  # noqa: BLE001  a file the decoder can't read: say so, go on
            got = f"can't be read: {type(exc).__name__}"
        if isinstance(got, str):
            print(f"skipped {rel}: {got}")
            skipped += 1
            continue
        target = dst / (rel + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(("\n".join(got) + "\n").encode("utf-8"))
        where = dst / ".places" / (rel + ".txt.json")
        where.parent.mkdir(parents=True, exist_ok=True)
        doc = {"source": rel,
               "places": {str(i): f"time {ln[:8]}" for i, ln in enumerate(got, 1)}}  # fmt: skip
        where.write_bytes((json.dumps(doc, ensure_ascii=False) + "\n").encode("utf-8"))
        wrote += 1
    return wrote, skipped


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def load_whisper(folder: Path):
    """faster-whisper's model, from the folder, never fetched; and its decoder."""
    from faster_whisper import WhisperModel, decode_audio

    model = WhisperModel(
        str(folder), device="cpu", compute_type="int8", local_files_only=True
    )
    return model, decode_audio


def main(argv: list[str], load=load_whisper) -> int:
    o = dict(zip(argv[1::2], argv[2::2])) if argv[:1] == ["mirror"] else {}
    if (
        not o
        or len(o) * 2 != len(argv) - 1
        or not {"--from", "--to", "--model"} <= set(o)
        or not set(o) <= TAKES
    ):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if not Path(o["--from"]).is_dir():
        return refuse(f"not a folder: {o['--from']}")
    src, dst = Path(o["--from"]).resolve(), Path(o["--to"]).resolve()
    if within(dst, src) or within(src, dst):
        return refuse("MIRROR and FOLDER must not be inside one another")
    sides = None
    if "--channels" in o and (sides := sides_of(o["--channels"])) is None:
        return refuse('--channels names one speaker a side: "NAME=left; NAME=right"')
    prompt = ""
    if "--words" in o:
        try:
            prompt = hints(Path(o["--words"]).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as e:
            return refuse(f"the words file could not be read: {type(e).__name__}")
    language = o.get("--language") or None
    folder = Path(o["--model"])
    if not (folder / "model.bin").is_file():
        return refuse(
            f"no model at {folder}: a faster-whisper model folder, with its model.bin"
        )
    try:
        model, decode = load(folder)
    except ImportError as exc:
        return refuse(f"transcripts needs {exc.name}: {INSTALL}")
    except Exception as exc:  # noqa: BLE001  a model that won't load: say why
        return refuse(f"the model wouldn't load: {str(exc)[:300]}")
    wrote, skipped = mirror(src, dst, model, decode, sides, prompt, language)
    print(f"wrote {wrote} files to {o['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
