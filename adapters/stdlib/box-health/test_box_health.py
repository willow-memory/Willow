"""box-health: a box's health in one line: the chain, approvals and waiting
suggestions, files the bite can't read with the add-on that reads each kind,
the words list, and when the record last had an out row; broken, needs you or
ok; nothing written; a bad command line refused."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "box_health.py"
KERNEL = HERE.parents[2] / "kernel.py"
NOW = ["--now", "2026-10-24T00:00:00Z"]
spec = importlib.util.spec_from_file_location("kernel_for_box_health", KERNEL)
kernel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kernel)
_bh = importlib.util.spec_from_file_location("box_health_for_test", SCRIPT)
bh = importlib.util.module_from_spec(_bh)
_bh.loader.exec_module(bh)


def k(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *argv], capture_output=True, text=True
    )


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *argv], capture_output=True, text=True
    )


def subject(row: dict) -> str:
    canon = json.dumps(
        {x: row[x] for x in ("path", "data", "cites", "claim")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return "proposal:" + hashlib.sha256(canon.encode()).hexdigest()


def box(
    tmp_path: Path, files: dict[str, bytes] | None = None, words: str | None = None
) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir(exist_ok=True)
    for name, data in (
        files or {"garden.txt": b"Tomatoes want six hours of sun.\n"}
    ).items():
        (pile / name).parent.mkdir(parents=True, exist_ok=True)
        (pile / name).write_bytes(data)
    b = tmp_path / "box"
    argv = [
        "init",
        "--box",
        str(b),
        "--pile",
        str(pile),
        "--key",
        str(tmp_path / "k"),
        *NOW,
    ]
    if words is not None:
        (tmp_path / "w.txt").write_text(words)
        (tmp_path / "w.txt").chmod(0o600)
        argv += ["--words", str(tmp_path / "w.txt")]
    assert k(*argv).returncode == 0
    return b


def propose(tmp_path: Path, b: Path) -> str:
    served = json.loads(
        k("bite", "--box", str(b), *NOW, "how much sun do tomatoes want").stdout
    )["served"]
    row = {
        "path": "sun.md",
        "data": "Six hours.",
        "cites": [served[0]["id"]],
        "claim": "the garden notes",
    }
    (tmp_path / "r.jsonl").write_text(json.dumps(row) + "\n")
    assert (
        k(
            "propose", "--box", str(b), "--file", str(tmp_path / "r.jsonl"), *NOW
        ).returncode
        == 42
    )
    return subject(row)


def test_a_fresh_box_with_an_out_row_is_ok_in_one_line(tmp_path):
    b = box(tmp_path)
    k("out", "--box", str(b), "--now", "2026-10-20T00:00:00Z")
    got = run("--box", str(b), *NOW)
    assert got.returncode == 0, got.stderr
    assert got.stdout.splitlines() == [
        "box-health: empty, nothing needs you; 2 rows hold; 0 approved, 0 waiting; every file readable; last out row 2026-10-20 (4 days ago)"
    ]
    doc = json.loads(run("--box", str(b), "--json", *NOW).stdout)
    assert doc == {"addon": "box-health", "state": "empty", "groups": [], "said": doc["said"]}  # fmt: skip


def test_one_row_holds_in_the_singular(tmp_path):
    b = box(tmp_path)
    assert "  record     1 row holds" in run("--box", str(b), *NOW).stdout.splitlines()


def test_no_out_row_yet_needs_you(tmp_path):
    b = box(tmp_path)
    got = run("--box", str(b), *NOW)
    assert got.returncode == 42 and got.stdout.splitlines() == [
        "box-health: populated, box needs you: 1 thing",
        "## needs you",
        "  out        no out row yet",
        "## fine",
        "  record     1 row holds",
        "  approvals  0 approved, 0 waiting",
        "  files      every file readable",
    ]
    doc = json.loads(run("--box", str(b), "--json", *NOW).stdout)
    assert doc["state"] == "populated" and doc["groups"][0] == {
        "name": "needs you", "rows": [{"where": "out", "what": "no out row yet"}]
    }  # fmt: skip


def test_the_out_row_of_today_and_of_the_future_are_said(tmp_path):
    b = box(tmp_path)
    k("out", "--box", str(b), *NOW)
    assert "last out row 2026-10-24 (today)" in run("--box", str(b), *NOW).stdout
    assert (
        "(in the future)"
        in run("--box", str(b), "--now", "2026-10-01T00:00:00Z").stdout
    )


def test_a_waiting_suggestion_and_an_approval_are_counted(tmp_path):
    b = box(tmp_path)
    subj = propose(tmp_path, b)
    k("out", "--box", str(b), *NOW)
    got = run("--box", str(b), *NOW)
    assert (
        got.returncode == 42
        and "  approvals  1 suggestion waiting for you" in got.stdout
        and "  approvals  0 approved, 1 waiting" in got.stdout
    )
    assert k("seal", "--box", str(b), subj, *NOW).returncode == 0
    k("out", "--box", str(b), *NOW)
    got = run("--box", str(b), *NOW)
    assert got.returncode == 0 and "1 approved, 0 waiting" in got.stdout


def test_a_forged_seal_and_a_changed_proposal_file_need_you(tmp_path):
    b = box(tmp_path)
    subj = propose(tmp_path, b)
    kernel.append(
        b,
        "2026-10-24T00:00:00Z",
        "seal",
        who="human",
        subject="proposal:" + "0" * 64,
        proof="0" * 64,
    )
    k("seal", "--box", str(b), subj, *NOW)
    f = b / "proposals" / f"{subj[9:]}.json"
    f.write_text(f.read_text().replace("Six", "Ten"))
    out = run("--box", str(b), *NOW).stdout
    assert (
        "don't prove under your key" in out
        and "1 approved answer whose proposal file is not what you approved" in out
    )


def test_files_the_bite_cant_read_are_counted_by_extension_with_the_add_on_that_reads_them(
    tmp_path,
):
    files = {"a.pdf": b"%PDF-\0\0", "b.pdf": b"%PDF-\0\0", "c.docx": b"PK\0\0", "d.bin": b"\0\1", "e.txt": b"\xff\xfe not utf8",
             "f": b"\0", ".hidden/x.pdf": b"\0", "ok.txt": b"fine\n"}  # fmt: skip
    got = run("--box", str(box(tmp_path, files)), *NOW)
    assert got.returncode == 42
    # a reader is named only when it's here: all of them in willow
    pdf, office = (", read by " + n if bh.reader_for(e) else "" for n, e in (("pdf", ".pdf"), ("office", ".docx")))  # fmt: skip
    out = got.stdout.splitlines()
    assert (
        out[0]
        == "box-health: populated, box needs you: 2 things, 6 files can't be read"
    )
    i = out.index("## can't be read")
    assert out[i + 1 : i + 6] == [
        f"  .pdf            2 files{pdf}",
        "  (no extension)  1 file",
        "  .bin            1 file",
        f"  .docx           1 file{office}",
        "  .txt            1 file",
    ]
    adapters = HERE.parents[1]
    assert bool(pdf) == (adapters / "deps" / "pdf").is_dir()
    assert bool(office) == any(
        (adapters / k / "office").is_dir() for k in ("stdlib", "deps")
    )


def test_a_file_too_large_is_unreadable(tmp_path):
    big = b"x" * (kernel.MAX_FILE + 1)
    got = run("--box", str(box(tmp_path, {"big.txt": big})), *NOW)
    assert (
        got.stdout.splitlines()[0].endswith("1 files can't be read")
        or "1 file" in got.stdout
    )
    assert "  .txt       1 file" in got.stdout.splitlines()


def test_a_file_too_large_says_so_beside_the_count(tmp_path):
    """2026-10-31: three journal mirrors of 1.3 to 5.9 MB read as "3 files
    can't be read (3 .txt)", the same words as text that isn't UTF-8."""
    big = b"x\n" * (kernel.MAX_FILE // 2 + 1)
    files = {"big.txt": big, "bad.txt": b"\xff\xfe not utf8", "ok.txt": b"fine\n"}
    got = run("--box", str(box(tmp_path, files)), *NOW)
    assert "  .txt       2 files" in got.stdout.splitlines()
    assert "  over 1 MB  1 of them" in got.stdout.splitlines()


def test_the_words_list_changed_since_the_last_question_needs_you(tmp_path):
    b = box(tmp_path, words="sun = sunshine\n")
    k("bite", "--box", str(b), *NOW, "how much sun do tomatoes want")
    k("out", "--box", str(b), *NOW)
    assert "words list as last used" in run("--box", str(b), *NOW).stdout
    (tmp_path / "w.txt").write_text("sun = sunlight\n")
    out = run("--box", str(b), *NOW)
    assert (
        out.returncode == 42
        and "  words list  the words list changed since the last question" in out.stdout
    )


def test_a_words_list_the_box_was_given_since_the_last_question_is_as_last_named(
    tmp_path,
):
    """`kernel.py words` puts a row on the record when the person gives the
    box a new list: that is the list the record last named, not a change
    behind its back, so nothing needs them."""
    b = box(tmp_path, words="sun = sunshine\n")
    k("bite", "--box", str(b), *NOW, "how much sun do tomatoes want")
    k("out", "--box", str(b), *NOW)
    later = tmp_path / "later.txt"
    later.write_text("sun = sunlight\n")
    later.chmod(0o600)
    assert k("words", "--box", str(b), *NOW, "--words", str(later)).returncode == 0
    out = run("--box", str(b), *NOW)
    assert "words list as last used" in out.stdout, out.stdout
    assert "changed since the last question" not in out.stdout


def test_a_words_list_that_does_not_read_needs_you(tmp_path):
    b = box(tmp_path, words="sun = sunshine\n")
    (tmp_path / "w.txt").write_text("not a list line\n")
    assert (
        "  words list  the words list can't be read"
        in run("--box", str(b), *NOW).stdout
    )


def test_a_broken_chain_is_broken_and_nothing_else_is_said(tmp_path):
    b = box(tmp_path)
    rec = b / "record.jsonl"
    rec.write_text(rec.read_text().replace("2026", "2025", 1))
    got = run("--box", str(b), *NOW)
    assert (
        got.returncode == 2
        and got.stdout == ""
        and "box broken: the chain doesn't hold" in got.stderr
    )
    assert "more)" not in got.stderr, "one break is one break"


def test_long_is_still_accepted_and_the_report_already_has_every_part(tmp_path):
    b = box(tmp_path)
    propose(tmp_path, b)
    k("out", "--box", str(b), *NOW)
    out = run("--box", str(b), "--long", *NOW)
    assert out.returncode == 42 and out.stdout == run("--box", str(b), *NOW).stdout
    lines = out.stdout.splitlines()
    assert lines[0] == "box-health: populated, box needs you: 1 thing"
    assert "  approvals  1 suggestion waiting for you" in lines
    assert "  files      every file readable" in lines


def test_it_writes_nothing_not_even_an_out_row(tmp_path):
    b = box(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    run("--box", str(b), *NOW)
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def test_a_bad_command_line_says_how_to_run_it(tmp_path):
    b = box(tmp_path)
    for argv in (
        [],
        ["--box"],
        ["--box", str(b), "stray"],
        ["--box", str(b), "--now", "soon"],
        ["--box", str(tmp_path)],
    ):
        assert run(*argv).returncode == 2, argv
    assert "box_health.py" in run().stderr


def test_several_breaks_are_counted_after_the_first(tmp_path):
    b = box(tmp_path)
    k("bite", "--box", str(b), *NOW, "how much sun do tomatoes want")
    k("out", "--box", str(b), *NOW)
    rec = b / "record.jsonl"
    rec.write_text(rec.read_text().replace("2026-10-24", "2025-10-24"))
    got = run("--box", str(b), *NOW)
    assert got.returncode == 2 and "(and 2 more)" in got.stderr


def test_a_suggestion_passed_twice_in_an_older_record_waits_once(tmp_path):
    """The kernel now refuses a re-proposal (CONST-V-11); a record from
    before that may hold one subject passed twice, and it waits once."""
    b = box(tmp_path)
    subj = propose(tmp_path, b)
    held = next(
        r for r in kernel.read(b / "record.jsonl")[0] if r.get("subject") == subj
    )
    kernel.append(b, NOW[1], "proposal", subject=subj, verdict="pass",
                  bite_row=held["bite_row"])  # fmt: skip
    got = run("--box", str(b), *NOW)
    assert "1 suggestion waiting for you" in got.stdout
    assert "0 approved, 1 waiting" in got.stdout


def test_a_box_of_sources_counts_the_unreadable_files_in_every_place(tmp_path):
    """A box laid with --from reads its files where they are kept: the files
    it can't read are counted in each place, a list's own files only."""
    a, b = tmp_path / "a", tmp_path / "b"
    (a / ".hid").mkdir(parents=True)
    b.mkdir()
    (a / "notes.txt").write_text("Tomatoes want sun.\n")
    (a / "photo.png").write_bytes(b"\x89PNG\0\0")
    (a / ".hid" / "skip.png").write_bytes(b"\0")
    (b / "listed.pdf").write_bytes(b"%PDF\0")
    (b / "unlisted.pdf").write_bytes(b"%PDF\0")
    (b / ".h").mkdir()
    (b / ".h" / "hidden.pdf").write_bytes(b"%PDF\0")
    (tmp_path / "l.txt").write_text(f"{b / 'listed.pdf'}\n{b / '.h' / 'hidden.pdf'}\n")
    bx = tmp_path / "box"
    laid = k("init", "--box", str(bx), "--from", f"a={a}",
             "--from", f"b=@{tmp_path / 'l.txt'}", "--key", str(tmp_path / "k"), *NOW)  # fmt: skip
    assert laid.returncode == 0, laid.stderr
    got = run("--box", str(bx), *NOW)
    assert "Traceback" not in got.stderr
    lines = got.stdout.splitlines()
    assert lines[0].endswith("2 files can't be read")
    pdf = ", read by pdf" if bh.reader_for(".pdf") else ""  # alone, no pdf
    assert "  .pdf       1 file" + pdf in lines
    assert "  .png       1 file" in lines
