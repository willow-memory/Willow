"""consent-register's tests: a grant waits on the seal, the newest sealed
stands, an ended or taken-back grant lets nothing out, and an export
refuses every passage without one. The keys here are the tests' own."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "consent_register.py"), *args],
        capture_output=True,
        text=True,
    )


def kernel(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *args], capture_output=True, text=True
    )


def setup(tmp: Path) -> Path:
    n = tmp / "n"
    (n / "ada").mkdir(parents=True)
    (n / "ben").mkdir()
    (n / "ada" / "first.md").write_text(
        "Amerivespa 2004 in Washington.\n\nWe rode in the rain.\n"
    )
    (n / "ben" / "first.md").write_text("Gotham, under the bridge.\n")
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
    return box


def grant(
    box: Path, may: str, now: str, *more: str, files: str = "narrators/ada"
) -> str:
    got = run(
        "grant", "--box", str(box), "--narrator", "Ada Okafor", "--files", files,
        "--may", may, "--held-by", "NASA archive", "--now", now, *more,
    )  # fmt: skip
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def seal(box: Path, subj: str) -> None:
    got = kernel("seal", "--box", str(box), subj)
    assert got.returncode == 0, got.stderr


def export(box: Path, files: str, as_: str, now: str) -> subprocess.CompletedProcess:
    return run("export", "--box", str(box), "--files", files, "--as", as_, "--now", now)


def listed(box: Path, now: str) -> tuple[dict, int]:
    got = run("list", "--box", str(box), "--now", now, "--json")
    return json.loads(got.stdout), got.returncode


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "consent_register.py" in got.stderr


def test_a_grant_waits_on_the_seal_and_lets_nothing_out_until_then(tmp_path):
    box = setup(tmp_path)
    subj = grant(box, "named", "2026-12-02", "--until", "2031-12-31")
    doc, code = listed(box, "2026-12-02")
    assert code == 42
    assert doc["said"] == "0 standing, 1 waiting on your seal, 0 ended, 0 replaced"
    assert doc["groups"][0]["rows"] == [{
        "where": subj[:21] + "…",
        "what": "Ada Okafor: narrators/ada shown with their name, held by NASA archive, given 2026-12-02, until 2031-12-31",
    }]  # fmt: skip
    got = export(box, "narrators/ada", "publish", "2026-12-02")
    assert got.returncode == 42 and got.stdout == ""
    assert "refused  narrators/ada/first.md: no standing grant" in got.stderr
    assert not (box / "written").exists()  # it never seals


def test_sealed_it_is_written_and_lets_out_only_its_files(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "named", "2026-12-02", "--until", "2031-12-31"))
    assert (
        box / "written" / "consent" / "ada-okafor" / "2026-12-02-named.md"
    ).read_text() == (
        "Narrator: Ada Okafor\nFiles: narrators/ada\nMay: named\n"
        "Held by: NASA archive\nGiven: 2026-12-02\nUntil: 2031-12-31\n"
    )
    got = export(box, "narrators", "named", "2026-12-03")
    assert got.returncode == 42
    assert got.stdout == (
        "## narrators/ada/first.md:1\n\nAmerivespa 2004 in Washington.\n\n— Ada Okafor\n\n"
        "## narrators/ada/first.md:3\n\nWe rode in the rain.\n\n— Ada Okafor\n\n"
    )
    assert got.stderr == (
        "refused  narrators/ben/first.md: no standing grant\n"
        "exported 2 of 3 passages; refused 1\n"
    )
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 0 and "— Ada" not in got.stdout
    assert got.stderr == "exported 2 of 2 passages; refused 0\n"
    doc, code = listed(box, "2026-12-03")
    assert code == 0 and doc["said"].startswith("1 standing, 0 waiting")


def test_keep_and_publish_let_out_only_as_much_as_they_say(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "keep", "2026-12-02"))
    got = export(box, "narrators/ada", "publish", "2026-12-02")
    assert got.returncode == 42 and got.stdout == ""
    assert "Ada Okafor's grant says kept, not shown" in got.stderr
    seal(box, grant(box, "publish", "2026-12-03"))
    assert export(box, "narrators/ada", "publish", "2026-12-03").returncode == 0
    got = export(box, "narrators/ada", "named", "2026-12-03")
    assert got.returncode == 42 and "grant says shown without their name" in got.stderr


def test_taken_back_the_newest_stands_and_the_old_is_replaced(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, grant(box, "none", "2026-12-05"))
    got = export(box, "narrators/ada", "publish", "2026-12-06")
    assert got.returncode == 42 and got.stdout == ""
    assert "grant says taken back" in got.stderr
    doc, _ = listed(box, "2026-12-06")
    groups = {g["name"]: [r["where"] for r in g["rows"]] for g in doc["groups"]}
    assert groups == {
        "standing": ["consent/ada-okafor/2026-12-05-none.md"],
        "replaced": ["consent/ada-okafor/2026-12-02-named.md"],
    }


def test_an_ended_grant_lets_nothing_out_and_no_older_one_stands_in(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, grant(box, "publish", "2026-12-03", "--until", "2026-12-31"))
    assert export(box, "narrators/ada", "publish", "2026-12-31").returncode == 0
    got = export(box, "narrators/ada", "publish", "2027-01-01")
    assert got.returncode == 42 and "no standing grant" in got.stderr
    doc, _ = listed(box, "2027-01-01")
    names = [g["name"] for g in doc["groups"]]
    assert names == ["ended", "replaced"]


def test_a_folder_grant_covers_its_files_not_a_name_that_starts_the_same(tmp_path):
    box = setup(tmp_path)
    n = tmp_path / "n"
    (n / "ada-two").mkdir()
    (n / "ada-two" / "x.md").write_text("Someone else entirely.\n")
    seal(box, grant(box, "publish", "2026-12-02"))
    got = export(box, "narrators", "publish", "2026-12-02")
    assert "refused  narrators/ada-two/x.md: no standing grant" in got.stderr
    assert "Someone else" not in got.stdout


def test_an_empty_register(tmp_path):
    box = setup(tmp_path)
    doc, code = listed(box, "2026-12-02")
    assert (code, doc["state"], doc["said"]) == (0, "empty", "no grant proposed yet")


def test_refusals(tmp_path):
    box = setup(tmp_path)
    base = [
        "--box",
        str(box),
        "--narrator",
        "Ada",
        "--files",
        "narrators/ada",
        "--held-by",
        "NASA",
    ]
    for args, why in [
        (["grant", *base, "--may", "maybe"], "--may is"),
        (["grant", *base, "--may", "keep", "--until", "soon"], "--until is a date"),
        (
            [
                "grant",
                *base,
                "--may",
                "keep",
                "--until",
                "2020-01-01",
                "--now",
                "2026-12-02",
            ],
            "already passed",
        ),
        (
            [
                "grant",
                "--box",
                str(box),
                "--narrator",
                " ",
                "--files",
                "a",
                "--held-by",
                "N",
                "--may",
                "keep",
            ],
            "names its narrator",
        ),
        (
            [
                "grant",
                "--box",
                str(box),
                "--narrator",
                "A",
                "--files",
                "../x",
                "--held-by",
                "N",
                "--may",
                "keep",
            ],
            "plain and relative",
        ),
        (
            [
                "grant",
                "--box",
                str(box),
                "--narrator",
                "A\nB",
                "--files",
                "a",
                "--held-by",
                "N",
                "--may",
                "keep",
            ],
            "one line",
        ),
        (["grant", *base], "usage"),
        (["list", "--box", str(tmp_path)], "not a box"),
        (["list", "--box", str(box), "--now", "soon"], "--now"),
        (
            ["export", "--box", str(box), "--files", "narrators", "--as", "keep"],
            "publish or named",
        ),
        (
            ["export", "--box", str(box), "--files", "nowhere", "--as", "publish"],
            "no passage under nowhere",
        ),
        (
            [
                "export",
                "--box",
                str(box),
                "--files",
                "narrators",
                "--as",
                "publish",
                "--json",
            ],
            "usage",
        ),
        (["list"], "usage"),
    ]:
        got = run(*args)
        assert got.returncode == 2 and why in got.stderr, args
    grant(box, "keep", "2026-12-02")
    again = [
        "--narrator",
        "Ada Okafor",
        "--files",
        "narrators/ada",
        "--held-by",
        "NASA archive",
    ]
    got = run(
        "grant", "--box", str(box), *again, "--may", "keep", "--now", "2026-12-02"
    )
    assert got.returncode == 2 and "already waiting" in got.stderr


def test_a_record_that_doesnt_verify_is_refused(tmp_path):
    box = setup(tmp_path)
    grant(box, "keep", "2026-12-02")
    rec = box / "record.jsonl"
    rec.write_text(rec.read_text().replace("proposal", "proposa1", 1))
    got = run("list", "--box", str(box))
    assert got.returncode == 2 and "doesn't verify" in got.stderr
