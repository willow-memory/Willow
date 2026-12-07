"""export: approved answers and the question log, as Markdown or CSV; only
approvals that prove under your key, and counts, never words."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
NOW = ["--now", "2026-10-23T00:00:00Z"]


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def subject(row: dict) -> str:
    canon = json.dumps({k: row[k] for k in ("path", "data", "cites", "claim")},
                       sort_keys=True, separators=(",", ":"), ensure_ascii=False)  # fmt: skip
    return "proposal:" + hashlib.sha256(canon.encode()).hexdigest()


def approved(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "garden.md").write_text("Tomatoes want six hours of sun.\n")
    b = tmp_path / "box"
    run(
        str(KERNEL),
        "init",
        "--box",
        str(b),
        "--pile",
        str(pile),
        "--key",
        str(tmp_path / "k"),
        *NOW,
    )
    got = json.loads(
        run(
            str(KERNEL), "bite", "--box", str(b), *NOW, "how much sun do tomatoes want"
        ).stdout
    )
    row = {"path": "sun.md", "data": "Six hours.", "cites": [got["served"][0]["id"]],
           "claim": "the garden notes"}  # fmt: skip
    (tmp_path / "r.jsonl").write_text(json.dumps(row) + "\n")
    run(
        str(KERNEL),
        "propose",
        "--box",
        str(b),
        "--file",
        str(tmp_path / "r.jsonl"),
        *NOW,
    )
    run(str(KERNEL), "seal", "--box", str(b), subject(row), *NOW)
    run(str(KERNEL), "bite", "--box", str(b), *NOW, "how much sun do tomatoes want")
    run(str(KERNEL), "bite", "--box", str(b), *NOW, "when does the frost come")
    return b


def test_approved_answers_as_markdown_and_csv(tmp_path):
    b = approved(tmp_path)
    md = run(str(HERE / "export_answers.py"), "--box", str(b)).stdout
    assert (
        "## Six hours." in md
        and "reason: the garden notes" in md
        and "cites: garden.md:1" in md
    )
    rows = list(csv.DictReader(io.StringIO(run(str(HERE / "export_answers.py"), "--box", str(b),
                                                "--format", "csv").stdout)))  # fmt: skip
    assert (
        len(rows) == 1
        and rows[0]["answer"] == "Six hours."
        and rows[0]["cites"] == "garden.md:1"
    )


def test_the_log_counts_and_holds_no_words(tmp_path):
    b = approved(tmp_path)
    md = run(str(HERE / "export_answers.py"), "--box", str(b), "--log").stdout
    assert (
        "| 2026-10-23 | 3 | 1 | 1 | 1 |" in md
    )  # asked, by approval, from files, nothing
    assert "frost" not in md and "tomato" not in md.lower()


def test_a_forged_approval_is_never_exported(tmp_path):
    b = approved(tmp_path)
    import importlib.util

    spec = importlib.util.spec_from_file_location("kernel", KERNEL)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    fake = {"path": "x.md", "data": "Forged.", "cites": [], "claim": "nobody"}
    subj = subject(fake)
    (b / "proposals" / f"{subj[9:]}.json").write_text(json.dumps(fake))
    k.append(
        b, "2026-10-23T00:00:00Z", "seal", who="human", subject=subj, proof="0" * 64
    )
    md = run(str(HERE / "export_answers.py"), "--box", str(b)).stdout
    assert "Forged." not in md and "Six hours." in md


def test_an_approval_whose_proposal_file_changed_is_left_out_and_said(tmp_path):
    """The key signed the bytes the person approved; a file that no longer
    holds them is not an approved answer, however the seal reads."""
    b = approved(tmp_path)
    f = next((b / "proposals").glob("*.json"))
    held = f.read_text()
    f.write_text(json.dumps({**json.loads(held), "data": "Never."}))
    got = run(str(HERE / "export_answers.py"), "--box", str(b))
    assert got.returncode == 42
    assert "Never." not in got.stdout and "Six hours." not in got.stdout
    assert "proposal file" in got.stderr and "1 approved answer left out" in got.stderr
    f.unlink()  # gone is the same: said, not a traceback
    got = run(str(HERE / "export_answers.py"), "--box", str(b))
    assert got.returncode == 42 and "Traceback" not in got.stderr
    f.write_text(held)
    assert run(str(HERE / "export_answers.py"), "--box", str(b)).returncode == 0


def test_a_cite_no_bite_served_is_named_by_its_first_twelve(tmp_path):
    """A cite the record never served has no file and line to say, so it is
    named by the first 12 characters of its id."""
    import importlib.util

    b = approved(tmp_path)
    spec = importlib.util.spec_from_file_location("kernel", KERNEL)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    rows, _ = k.read(b / "record.jsonl")
    last = [r for r in rows if r["kind"] == "bite"][-1]
    row = {"path": "far.md", "data": "Far away.", "cites": ["abcdefghijklmnop"],
           "claim": "a passage no bite served"}  # fmt: skip
    subj = subject(row)
    (b / "proposals" / f"{subj[9:]}.json").write_text(json.dumps(row))
    k.append(b, NOW[1], "proposal", subject=subj, verdict="pass", bite_row=last["n"])
    assert run(str(KERNEL), "seal", "--box", str(b), subj, *NOW).returncode == 0
    md = run(str(HERE / "export_answers.py"), "--box", str(b)).stdout
    assert "## Far away." in md and "- cites: abcdefghijkl\n" in md


def test_the_log_leaves_nothing_out_and_waits_on_nothing(tmp_path):
    """The log is counts of days, not approvals, so none is ever left out."""
    b = approved(tmp_path)
    got = run(str(HERE / "export_answers.py"), "--box", str(b), "--log")
    assert got.returncode == 0 and got.stderr == ""


def test_a_cited_passage_whose_file_was_deleted_is_said_to_be_gone(tmp_path):
    """The record keeps a passage's file by mark (#424), named while the box
    reads it; once the file is deleted the cite says so, by its id's start."""
    b = approved(tmp_path)
    cited = json.loads(next((b / "proposals").glob("*.json")).read_text())["cites"][0]
    (tmp_path / "pile" / "garden.md").unlink()
    got = run(str(HERE / "export_answers.py"), "--box", str(b))
    assert got.returncode == 0 and "Traceback" not in got.stderr, got.stderr
    assert f"cites: {cited[:12]} (no longer in the box)" in got.stdout
    assert "garden.md" not in got.stdout
