"""narrator-review's tests: a correction names the words of one line and
waits on the seal; only a sealed one is made, in the mirror, never in the
original; one whose line moved is found, one whose words are gone is said;
the chain holds none of its words, and forget lists its files to delete.
The keys here are the tests' own."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
sys.path.insert(0, str(KERNEL.parent))
import kernel as kernel_mod  # noqa: E402

TAPE = (
    "00:00:01  I was born in Seward in 1931.\n"
    "00:00:05  We farmed north of Utica, near the river.\n"
    "00:00:09  Then I joined an 80 in 1950.\n"
    "00:00:14  I went to boot camp at Great Lakes.\n"
)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "narrator_review.py"), *args],
        capture_output=True,
        text=True,
    )


def kernel(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *args], capture_output=True, text=True
    )


def setup(tmp: Path) -> tuple[Path, Path]:
    n = tmp / "n"
    (n / "ada").mkdir(parents=True)
    (n / "ada" / "tape-1.txt").write_text(TAPE)
    box = tmp / "box"
    got = kernel(
        "init",
        "--box",
        str(box),
        "--from",
        f"narrators={n}",
        "--key",
        str(tmp / "t.key"),
    )
    assert got.returncode == 0, got.stderr
    return box, n


def fix(
    box: Path, line: str, was: str, to: str, *more: str
) -> subprocess.CompletedProcess:
    return run(
        "fix", "--box", str(box), "--file", "narrators/ada/tape-1.txt",
        "--line", line, "--was", was, "--to", to, "--by", "Ada Okafor", *more,
    )  # fmt: skip


def proposed(box: Path, *args: str) -> str:
    got = fix(box, *args)
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def listed(box: Path) -> tuple[dict, int]:
    got = run("list", "--box", str(box), "--json")
    return json.loads(got.stdout), got.returncode


def mirror(box: Path, frm: Path, to: Path) -> subprocess.CompletedProcess:
    to.mkdir(exist_ok=True)
    return run("mirror", "--box", str(box), "--from", str(frm), "--to", str(to))


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "narrator_review.py" in got.stderr
    assert run("fix", "--box", "x").returncode == 2
    assert run("list", "--box", "x", "--json", "--json").returncode == 2
    assert run("forget", "--box", "x").returncode == 2


def test_a_correction_waits_on_the_seal_and_the_chain_holds_no_words(tmp_path):
    box, _ = setup(tmp_path)
    got = fix(box, "3", "joined an 80", "joined the Navy", "--why", "misheard")
    assert got.returncode == 42, got.stderr
    assert "Ada Okafor's correction to narrators/ada/tape-1.txt, line 3" in got.stdout
    assert "“joined an 80” → “joined the Navy”" in got.stdout
    assert "kernel.py seal --box" in got.stdout
    subj = re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]
    prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
    data, salt = prop["data"].rsplit("Salt: ", 1)
    assert data == (
        "File: narrators/ada/tape-1.txt\nLine: 3\nWas: joined an 80\n"
        "Now: joined the Navy\nBy: Ada Okafor\nWhy: misheard\n"
    )
    assert re.fullmatch(r"[0-9a-f]{32}\n", salt)
    assert prop["path"] == f"review/narrators-ada-tape-1-txt/3-{salt[:12]}.md"
    assert prop["cites"] == []
    record = (box / "record.jsonl").read_text()
    for words in ("Then I joined an 80 in 1950.", "joined an 80", "joined the Navy"):
        assert kernel_mod.bite_key(words) not in record
    assert kernel_mod.bite_key("review narrators/ada/tape-1.txt") in record
    doc, code = listed(box)
    assert code == 42 and doc["said"] == "0 sealed, 1 waiting on your seal, 0 declined"
    row = doc["groups"][0]["rows"][0]
    assert row["where"] == "narrators/ada/tape-1.txt:3"
    assert (
        row["what"]
        == "“joined an 80” → “joined the Navy”, asked by Ada Okafor: misheard"
    )


def test_a_correction_names_words_the_line_holds_once(tmp_path):
    box, _ = setup(tmp_path)
    got = fix(box, "3", "joined a ship", "joined the Navy")
    assert got.returncode == 2 and "line 3 doesn't say it" in got.stderr
    assert "Then I joined an 80 in 1950." in got.stderr
    got = fix(box, "2", "r", "R")
    assert got.returncode == 2 and "says it 5 times" in got.stderr
    assert fix(box, "9", "Seward", "Milford").returncode == 2
    assert fix(box, "0", "Seward", "Milford").returncode == 2
    assert fix(box, "1", "Seward", "Seward").returncode == 2
    assert fix(box, "1", " ", "Milford").returncode == 2
    got = run(
        "fix", "--box", str(box), "--file", "../tape-1.txt", "--line", "1",
        "--was", "Seward", "--to", "Milford", "--by", "Ada",
    )  # fmt: skip
    assert got.returncode == 2 and "plain and relative" in got.stderr
    got = run(
        "fix", "--box", str(box), "--file", "narrators/ada/gone.txt", "--line", "1",
        "--was", "Seward", "--to", "Milford", "--by", "Ada",
    )  # fmt: skip
    assert got.returncode == 2 and "no text file" in got.stderr
    doc, code = listed(box)
    assert code == 0 and doc["state"] == "empty"


def test_the_same_correction_is_offered_once(tmp_path):
    box, _ = setup(tmp_path)
    navy = proposed(box, "3", "joined an 80", "joined the Navy")
    got = fix(box, "3", "joined an 80", "joined the Navy")
    assert got.returncode == 2 and "already waiting on your seal" in got.stderr
    utica = proposed(box, "2", "north of Utica", "south of Utica")
    assert kernel("seal", "--box", str(box), navy).returncode == 0
    assert kernel("decline", "--box", str(box), utica).returncode == 0
    got = run(
        "fix", "--box", str(box), "--file", "narrators/ada/tape-1.txt", "--line", "3",
        "--was", "joined an 80", "--to", "joined the Navy", "--by", "a volunteer",
    )  # fmt: skip
    assert got.returncode == 2 and "already sealed" in got.stderr
    got = fix(box, "2", "north of Utica", "south of Utica")
    assert got.returncode == 2 and "already declined" in got.stderr
    proposed(box, "2", "north of Utica", "east of Utica")


def test_forget_lists_the_files_to_delete_and_deletes_none(tmp_path):
    box, n = setup(tmp_path)
    (n / "bo").mkdir()
    (n / "bo" / "tape-1.txt").write_text(TAPE)
    navy = proposed(box, "3", "joined an 80", "joined the Navy")
    proposed(box, "2", "north of Utica", "south of Utica")
    assert kernel("seal", "--box", str(box), navy).returncode == 0
    got = run(
        "fix", "--box", str(box), "--file", "narrators/bo/tape-1.txt", "--line", "1",
        "--was", "Seward", "--to", "Milford", "--by", "Bo",
    )  # fmt: skip
    assert got.returncode == 42
    before = sorted(str(p) for p in box.rglob("*"))
    got = run("forget", "--box", str(box), "--file", "narrators/ada", "--json")
    assert got.returncode == 0, got.stderr
    doc = json.loads(got.stdout)
    assert doc["said"] == "narrators/ada: 3 files to delete"
    files = [r["where"] for r in doc["groups"][0]["rows"]]
    assert len([f for f in files if f.startswith("proposals/")]) == 2
    assert [f for f in files if f.startswith("written/")] == [
        f for f in files if f.startswith("written/review/narrators-ada-tape-1-txt/3-")
    ]
    assert sorted(str(p) for p in box.rglob("*")) == before
    for f in files:
        (box / f).unlink()
    doc, _ = listed(box)
    assert doc["said"] == "0 sealed, 1 waiting on your seal, 0 declined"
    assert doc["groups"][0]["rows"][0]["where"] == "narrators/bo/tape-1.txt:1"
    got = run("forget", "--box", str(box), "--file", "narrators/ada")
    assert got.returncode == 0
    assert "empty, the record holds no correction to narrators/ada" in got.stdout
    proposed(box, "3", "joined an 80", "joined the Navy")
    assert run("forget", "--box", str(box), "--file", "../x").returncode == 2


def test_forget_counts_corrections_made_before_salts(tmp_path):
    box, _ = setup(tmp_path)
    assert kernel("bite", "--box", str(box), "review it").returncode in (0, 42)
    old = {
        "path": "review/narrators-ada-tape-1-txt/3-old.md",
        "data": "File: narrators/ada/tape-1.txt\nLine: 3\nWas: joined an 80\n"
        "Now: joined the Navy\nBy: Ada Okafor\n",
        "cites": [],
        "claim": "Ada Okafor's correction",
    }
    (tmp_path / "old.jsonl").write_text(json.dumps(old) + "\n")
    got = kernel("propose", "--box", str(box), "--file", str(tmp_path / "old.jsonl"))
    assert "pass  proposal:" in got.stdout, got.stdout + got.stderr
    got = run("forget", "--box", str(box), "--file", "narrators/ada/tape-1.txt")
    assert got.returncode == 0
    assert (
        "1 files to delete; 1 corrections made before salts, whose hash could "
        "still be matched to guessed words" in got.stdout
    )


def test_only_a_sealed_correction_is_made_and_the_original_stays(tmp_path):
    box, n = setup(tmp_path)
    navy = proposed(box, "3", "joined an 80", "joined the Navy")
    utica = proposed(box, "2", "north of Utica", "south of Utica")
    gone = proposed(box, "1", " in 1931", "")
    assert kernel("seal", "--box", str(box), navy).returncode == 0
    assert kernel("decline", "--box", str(box), utica).returncode == 0
    assert kernel("seal", "--box", str(box), gone).returncode == 0
    got = mirror(box, n, tmp_path / "m")
    assert got.returncode == 0, got.stdout + got.stderr
    assert (
        "made  ada/tape-1.txt line 3: “joined an 80” → “joined the Navy”, asked by Ada Okafor"
        in got.stdout
    )
    assert "made  ada/tape-1.txt line 1: “ in 1931” taken out" in got.stdout
    assert got.stdout.endswith(
        "wrote 1 files to " + str(tmp_path / "m") + "; made 2 corrections; 0 not made\n"
    )
    out = (tmp_path / "m" / "ada" / "tape-1.txt").read_text()
    assert out == (
        "00:00:01  I was born in Seward.\n"
        "00:00:05  We farmed north of Utica, near the river.\n"
        "00:00:09  Then I joined the Navy in 1950.\n"
        "00:00:14  I went to boot camp at Great Lakes.\n"
    )
    assert (n / "ada" / "tape-1.txt").read_text() == TAPE
    doc, code = listed(box)
    assert code == 0 and doc["said"] == "2 sealed, 0 waiting on your seal, 1 declined"
    assert "(sealed at row" in doc["groups"][0]["rows"][0]["what"]


def test_a_moved_line_is_found_and_words_gone_are_said(tmp_path):
    box, n = setup(tmp_path)
    navy = proposed(box, "3", "joined an 80", "joined the Navy")
    lakes = proposed(box, "4", "Great Lakes", "Great Lakes, Illinois")
    for s in (navy, lakes):
        assert kernel("seal", "--box", str(box), s).returncode == 0
    (n / "ada" / "tape-1.txt").write_text(
        "00:00:00  Tape one.\n" + TAPE.replace("Great Lakes", "Farragut")
    )
    got = mirror(box, n, tmp_path / "m")
    assert got.returncode == 42
    assert (
        "made  ada/tape-1.txt line 3 (now line 4): “joined an 80” → “joined the Navy”"
        in got.stdout
    )
    assert (
        "not made  ada/tape-1.txt line 4: no line says “Great Lakes” now" in got.stdout
    )
    assert (
        "Then I joined the Navy in 1950."
        in (tmp_path / "m" / "ada" / "tape-1.txt").read_text()
    )


def test_the_mirror_is_kept_apart_from_the_original(tmp_path):
    box, n = setup(tmp_path)
    got = run("mirror", "--box", str(box), "--from", str(n), "--to", str(n / "m"))
    assert got.returncode == 2 and "inside one another" in got.stderr
    got = run(
        "mirror", "--box", str(box), "--from", str(n), "--to", str(tmp_path / "none")
    )
    assert got.returncode == 2 and "make it first" in got.stderr
    (n / "ada" / "photo.bin").write_bytes(b"\xff\x00\xfe")
    got = mirror(box, n, tmp_path / "m")
    assert got.returncode == 0 and "wrote 2 files" in got.stdout
    assert (tmp_path / "m" / "ada" / "photo.bin").read_bytes() == b"\xff\x00\xfe"


def test_a_mirror_that_cant_be_written_is_refused_and_said(tmp_path):
    box, n = setup(tmp_path)
    (tmp_path / "m" / "ada" / "tape-1.txt").mkdir(parents=True)  # in the way
    got = run(
        "mirror", "--box", str(box), "--from", str(n), "--to", str(tmp_path / "m")
    )
    assert got.returncode == 2 and "Traceback" not in got.stderr
    assert "refused: the mirror stopped" in got.stderr and "tape-1.txt" in got.stderr
