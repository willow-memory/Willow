"""digest: what waits on the person, what went stale, what's coming up and
what keeps finding nothing, each section in one of three states; and it
writes nothing, not even an `out` row."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("digest", HERE / "digest.py")
dg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dg)
NOW = ["--now", "2026-10-24T00:00:00Z"]
TODAY = date(2026, 10, 24)
#: the add-ons two of its sections are read by: each test holds digest to
#: whichever is true here, so a copy with only some add-ons is checked too
BESIDE = {n: (HERE.parent / n).is_dir() for n in ("stale-answers", "coming-up")}


def gone(name: str) -> dict:
    return {"state": "unreachable", "why": f"the {name} add-on isn't here", "items": []}


def k(*argv: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(KERNEL), *argv], input=stdin,
                          capture_output=True, text=True)  # fmt: skip


def life(tmp_path: Path) -> Path:
    """A folder with a date coming up, an answer approved then stale, one
    waiting, and a question asked twice that nothing holds."""
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "car.txt").write_text("The car insurance renews on 2026-10-30.\n")
    (pile / "bins.txt").write_text("Bins go out on Thursday night.\n")
    b = tmp_path / "box"
    assert k("init", "--box", str(b), "--pile", str(pile), "--key", str(tmp_path / "key"), *NOW).returncode == 0  # fmt: skip
    for q, path, answer in (("when do the bins go out", "bins.md", "Thursday night"),
                            ("when does the car insurance renew", "car.md", "30 October")):  # fmt: skip
        served = json.loads(k("bite", "--box", str(b), *NOW, q).stdout)["served"]
        row = {
            "path": path,
            "data": answer,
            "cites": [served[0]["id"]],
            "claim": "the note",
        }
        sugg = tmp_path / f"{path}.jsonl"
        sugg.write_text(json.dumps(row) + "\n")
        got = k("propose", "--box", str(b), "--file", str(sugg), *NOW)
        assert got.returncode == 42, got.stdout + got.stderr
    first = next(ln.split()[-1] for ln in k("out", "--box", str(b), *NOW).stdout.splitlines() if "waiting" in ln)  # fmt: skip
    assert k("seal", "--box", str(b), first, *NOW).returncode == 0
    (pile / "bins.txt").write_text(
        "Bins go out on Wednesday now.\n"
    )  # its source moved
    for _ in range(2):
        k("bite", "--box", str(b), *NOW, "where is the passport")
    return b


def test_each_section_shows_what_it_found(tmp_path):
    doc = dg.digest(life(tmp_path), TODAY)
    assert [w["answer"] for w in doc["waiting"]["items"]] == ["30 October"]
    if BESIDE["stale-answers"]:
        assert [e["data"] for e in doc["stale"]["items"]] == ["Thursday night"]
    else:
        assert doc["stale"] == gone("stale-answers")
    if BESIDE["coming-up"]:
        assert [(c["date"], c["where"]) for c in doc["coming"]["items"]] == [
            ("2026-10-30", "car.txt:1")
        ]
    else:
        assert doc["coming"] == gone("coming-up")
    assert doc["again"]["items"] == [2]
    assert doc["waiting"]["state"] == doc["again"]["state"] == "populated"
    assert dg.code_of(doc) == 42


def test_a_box_of_sources_is_read_where_each_place_is_kept(tmp_path):
    places = {"a": tmp_path / "a", "b": tmp_path / "b"}
    for at in places.values():
        at.mkdir()
    (places["a"] / "bins.txt").write_text("Bins go out on Thursday night.\n")
    (places["b"] / "car.txt").write_text("The car insurance renews on 2026-10-30.\n")
    b = tmp_path / "box"
    lay = [x for n, at in places.items() for x in ("--from", f"{n}={at}")]
    assert k("init", "--box", str(b), *lay, "--key", str(tmp_path / "key"), *NOW).returncode == 0  # fmt: skip
    doc = dg.digest(b, TODAY)
    if BESIDE["coming-up"]:
        assert [(c["date"], c["where"]) for c in doc["coming"]["items"]] == [
            ("2026-10-30", "b/car.txt:1")
        ]
    if BESIDE["stale-answers"]:
        assert doc["stale"]["items"] == []


def test_it_writes_nothing_not_even_an_out_row(tmp_path, capsys):
    b = life(tmp_path)
    before = {p: p.read_bytes() for p in b.rglob("*") if p.is_file()}
    assert dg.main(["--box", str(b), *NOW]) == 42
    assert {p: p.read_bytes() for p in b.rglob("*") if p.is_file()} == before
    capsys.readouterr()
    out = dg.render(dg.digest(b, TODAY), 14)
    for title in (
        "Waiting for you",
        "Gone stale",
        "Coming up (next 14 days)",
        "Asked again",
    ):
        assert title in out
    assert "2 questions" not in out and "1 question asked more than once" in out
    assert "approve: python kernel.py seal --box BOX proposal:" in out


def test_the_command_line_prints_a_report_of_each_section(tmp_path, capsys):
    b = life(tmp_path)
    doc = dg.digest(b, TODAY)
    assert dg.main(["--box", str(b), *NOW]) == 42
    head, *body = capsys.readouterr().out.splitlines()
    said = ["1 waiting"]
    said += ["1 gone stale"] if BESIDE["stale-answers"] else []
    said += ["1 coming up"] if BESIDE["coming-up"] else []
    blind = [f"couldn't look at {c}: the {n} add-on isn't here"
             for c, n in (("gone stale", "stale-answers"), ("coming up", "coming-up"))
             if not BESIDE[n]]  # fmt: skip
    assert head == "digest: populated, " + "; ".join(
        [", ".join([*said, "1 asked again"]), *blind]
    )
    subj = doc["waiting"]["items"][0]["subject"]
    assert "## Waiting for you" in body and any(
        ln.startswith(f"  {subj}  30 October (why: the note)") for ln in body
    )
    assert body[-2] == "## Asked again" and body[-1].split() == (
        "record.jsonl a question asked 2 times, never answered".split()
    )
    if BESIDE["coming-up"]:
        assert "## Coming up (next 14 days)" in body
    assert dg.main(["--box", str(b), *NOW, "--json"]) == 42
    got = json.loads(capsys.readouterr().out)
    assert got == dg.report_of(doc, 14) and got["addon"] == "digest"
    assert [g["name"] for g in got["groups"]][0] == "Waiting for you"


def test_nothing_is_said_as_nothing(tmp_path, capsys):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "n.txt").write_text("Nothing dated here.\n")
    b = tmp_path / "box"
    k(
        "init",
        "--box",
        str(b),
        "--pile",
        str(pile),
        "--key",
        str(tmp_path / "key"),
        *NOW,
    )
    everything = BESIDE["stale-answers"] and BESIDE["coming-up"]
    assert dg.main(["--box", str(b), *NOW]) == (0 if everything else 42)
    head = capsys.readouterr().out
    if everything:
        assert head == "digest: empty, nothing waits on you\n"
    else:
        assert head.startswith("digest: unreachable, couldn't look at ")
    out = dg.render(dg.digest(b, TODAY), 14)
    assert "Nothing is waiting for your approval." in out
    assert ("Every approved answer's sources still hold." in out) == BESIDE[
        "stale-answers"
    ]
    assert ("Nothing dated in that window." in out) == BESIDE["coming-up"]
    assert ("couldn't look: the coming-up add-on isn't here" in out) != BESIDE[
        "coming-up"
    ]
    assert "No question has gone unanswered twice." in out


def test_couldnt_look_and_nothing_found_is_unreachable_not_empty():
    nothing = {"state": "empty", "items": []}
    doc = {"waiting": nothing, "stale": gone("stale-answers"), "coming": nothing,
           "again": nothing}  # fmt: skip
    rep = dg.report_of(doc, 14)
    assert rep == {"addon": "digest", "state": "unreachable", "groups": [],
                   "said": "couldn't look at gone stale: the stale-answers add-on isn't here"}  # fmt: skip
    assert dg.code_of(doc) == 0  # the page's code holds; the report's is 42
    rep = dg.report_of({**doc, "again": {"state": "populated", "items": [3]}}, 14)
    assert rep["state"] == "populated" and rep["said"] == (
        "1 asked again; couldn't look at gone stale: the stale-answers add-on isn't here"
    )


def test_a_deleted_add_on_is_couldnt_look_and_the_rest_still_show(
    tmp_path, monkeypatch, capsys
):
    b = life(tmp_path)
    fake = tmp_path / "stdlib"
    fake.mkdir()
    if BESIDE["coming-up"]:
        shutil.copytree(HERE.parent / "coming-up", fake / "coming-up")
    monkeypatch.setattr(dg, "STDLIB", fake)
    doc = dg.digest(b, TODAY)
    assert doc["stale"] == gone("stale-answers")
    assert doc["coming"]["state"] == (
        "populated" if BESIDE["coming-up"] else "unreachable"
    )
    assert doc["waiting"]["state"] == "populated"
    assert dg.code_of(doc) == 42
    print(dg.render(doc, 14))
    assert (
        "couldn't look: the stale-answers add-on isn't here" in capsys.readouterr().out
    )


def test_the_window_is_the_days_asked(tmp_path):
    b = life(tmp_path)
    five, six = (dg.digest(b, TODAY, n)["coming"]["state"] for n in (5, 6))
    if BESIDE["coming-up"]:
        assert (five, six) == ("empty", "populated")
    else:
        assert five == six == "unreachable"


def test_an_answered_question_asked_again_is_not_counted(tmp_path):
    b = life(tmp_path)
    for _ in range(3):
        k("bite", "--box", str(b), *NOW, "when does the car insurance renew")
    assert dg.digest(b, TODAY)["again"]["items"] == [2]


def test_a_broken_record_is_refused(tmp_path, capsys):
    b = life(tmp_path)
    rec = b / "record.jsonl"
    rec.write_bytes(rec.read_bytes().replace(b'"bite"', b'"bitE"', 1))
    assert dg.main(["--box", str(b), *NOW]) == 2
    assert "refused" in capsys.readouterr().err


def test_a_bad_command_line_says_how_to_run_it(tmp_path, capsys):
    for argv in (
        [],
        ["--box"],
        ["--box", str(tmp_path), "--days", "x"],
        ["--box", str(tmp_path), "more"],
    ):
        assert dg.main(argv) == 2
    assert dg.main(["--box", str(tmp_path)]) == 2
    assert "not a kernel box" in capsys.readouterr().err
    b = life(tmp_path)
    assert dg.main(["--box", str(b), "--now", "soon"]) == 2


def test_a_suggestion_you_declined_no_longer_waits(tmp_path):
    b = life(tmp_path)
    subj = dg.digest(b, TODAY)["waiting"]["items"][0]["subject"]
    assert k("decline", "--box", str(b), subj, *NOW).returncode == 0
    assert dg.digest(b, TODAY)["waiting"] == {"state": "empty", "items": []}


def test_a_suggestion_passed_twice_in_an_older_record_waits_once(tmp_path):
    """The kernel now refuses a re-proposal (CONST-V-11); a record from
    before that may hold one subject passed twice, and it waits once."""
    b = life(tmp_path)
    rows = dg.kernel.read(b / "record.jsonl")[0]
    held = next(r for r in rows if r.get("subject") in dg.kernel.waiting(b, rows))
    dg.kernel.append(b, NOW[1], "proposal", subject=held["subject"], verdict="pass",
                     bite_row=held["bite_row"])  # fmt: skip
    doc = dg.digest(b, TODAY)
    assert [w["answer"] for w in doc["waiting"]["items"]] == ["30 October"]


def test_a_long_place_is_cut_to_sixty_columns_and_the_rest_line_up_there():
    """A subject is 73 characters; the column it sets is held to 60, so a
    short place beside it is padded to 60, not to the subject."""
    subj = "proposal:" + "a" * 64
    doc = {"addon": "digest", "state": "populated", "said": "1 waiting",
           "groups": [{"name": "Waiting for you",
                       "rows": [{"where": subj, "what": "Six."},
                                {"where": "notes.md:1", "what": "Seven."}]}]}  # fmt: skip
    lines = dg.report_text(doc).splitlines()
    assert lines[2] == f"  {subj}  Six."
    assert lines[3] == "  notes.md:1" + " " * 50 + "  Seven."
