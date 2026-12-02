"""session-seal: a session's rows bundled and proposed through the kernel's own
verbs, waiting on the person's seal; each session read back as sealed,
waiting or broken; nothing ever sealed by this code."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
SCRIPT = HERE / "session_seal.py"
spec = importlib.util.spec_from_file_location("session_seal", SCRIPT)
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)
NOW = ["--now", "2026-10-24T09:00:00Z"]


def run(*argv: str, script: Path = SCRIPT) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *argv],
                          capture_output=True, text=True)  # fmt: skip


def kernel(*argv: str) -> subprocess.CompletedProcess:
    return run(*argv, script=KERNEL)


def make(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "garden.md").write_text("Tomatoes want sun and the beans want water.\n")
    box = tmp_path / "box"
    got = kernel("init", "--box", str(box), "--pile", str(pile),
                 "--key", str(tmp_path / "key"), *NOW)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return box


def rows(box: Path) -> list[dict]:
    got, breaks = ss.kernel.read(box / "record.jsonl")
    assert breaks == []
    return got


def waiting_subject(box: Path) -> str:
    return next(r["subject"] for r in reversed(rows(box)) if r["kind"] == "session")


def test_a_session_is_bundled_and_waits_on_the_persons_seal(tmp_path):
    box = make(tmp_path)
    assert kernel("bite", "--box", str(box), "tomatoes sun", *NOW).returncode == 0
    assert kernel("bite", "--box", str(box), "qqqq zzzz", *NOW).returncode == 42
    got = run("--box", str(box), *NOW)
    assert got.returncode == 42, got.stderr
    assert "session rows 0 to 2: 3 rows" in got.stdout
    assert "1 bite: empty, 1 bite: served, 1 boot" in got.stdout
    subj = waiting_subject(box)
    assert f"kernel.py seal --box {box} {subj}" in got.stdout
    kinds = [r["kind"] for r in rows(box)]
    assert kinds == ["boot", "bite", "bite", "bite", "proposal", "session"]
    s = rows(box)[-1]
    assert (s["from"], s["to"], s["who"]) == (0, 2, "session-seal")
    assert s["standing"] == "unattested", "only the person's seal is sealed"
    prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
    assert prop["cites"] == [] and prop["path"] == "sessions/0-2.json"
    b = json.loads(prop["data"])
    assert b["rows"] == [[r["n"], r["kind"], r["hash"]] for r in rows(box)[:3]]
    assert b["tip"] == rows(box)[2]["hash"]
    assert not (box / "written").exists(), "nothing is written until it's sealed"


def test_the_bundle_keeps_no_words(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    prop = json.loads((box / "proposals" / f"{waiting_subject(box)[9:]}.json")
                      .read_text())  # fmt: skip
    for w in ("tomatoes", "sun", "beans", "water", "garden"):
        assert w not in prop["data"].lower()


def test_check_says_waiting_then_sealed_once_the_person_seals(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    subj = waiting_subject(box)
    got = run("--box", str(box), "check")
    assert got.returncode == 42
    assert got.stdout.splitlines() == [
        "session-seal: populated, 1 sessions: 0 sealed, 1 waiting, 0 broken; "
        "0 rows since, not yet bundled",
        "## waiting on your seal",
        f"  rows 0 to 1  python kernel.py seal --box {box} {subj}",
    ]
    sealed = kernel("seal", "--box", str(box), subj, *NOW)
    assert sealed.returncode == 0, sealed.stderr
    got = run("--box", str(box), "check")
    assert got.returncode == 0
    assert got.stdout.splitlines() == [
        "session-seal: populated, 1 sessions: 1 sealed, 0 waiting, 0 broken; "
        "1 rows since, not yet bundled",
        "## sealed",
        f"  rows 0 to 1  {subj}",
    ]
    assert (box / "written" / "sessions" / "0-1.json").exists()


def test_asking_for_the_session_again_answers_with_the_sealed_bundle(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    kernel("seal", "--box", str(box), waiting_subject(box), *NOW)
    got = kernel("bite", "--box", str(box), "Session 0 to 1", *NOW)
    doc = json.loads(got.stdout)
    assert got.returncode == 0 and doc["state"] == "sealed"
    assert json.loads(doc["answer"])["from"] == 0


def test_the_next_session_starts_after_the_last_and_none_is_empty(tmp_path):
    box = make(tmp_path)
    run("--box", str(box), *NOW)
    got = run("--box", str(box), *NOW)
    assert got.returncode == 0 and got.stdout.startswith("Nothing since")
    kernel("bite", "--box", str(box), "beans water", *NOW)
    got = run("--box", str(box), *NOW)
    assert got.returncode == 42 and "session rows 4 to 4: 1 rows" in got.stdout


def test_a_bundle_edited_in_the_box_is_broken_not_sealed(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    kernel("seal", "--box", str(box), waiting_subject(box), *NOW)
    f = box / "proposals" / f"{waiting_subject(box)[9:]}.json"
    prop = json.loads(f.read_text())
    prop["data"] = prop["data"].replace('"from":0', '"from":1')
    f.write_text(json.dumps(prop))
    got = run("--box", str(box), "check")
    assert got.returncode == 42, "a broken bundle is found, not a refusal"
    head, group, row = got.stdout.splitlines()
    assert head.startswith(
        "session-seal: populated, 1 sessions: 0 sealed, 0 waiting, 1 broken"
    )
    assert group == "## broken" and row.startswith(
        "  rows 0 to 1  its bundle no longer"
    )
    code, said = ss.quiet(ss.check, box, rows(box))  # the function, as one.py calls it
    assert code == 2 and said.startswith("broken   rows 0 to 1")


def test_a_seal_this_code_could_forge_never_counts(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    subj = waiting_subject(box)
    ss.kernel.append(box, "2026-10-24T09:00:00Z", "seal", who="human",
                     subject=subj, proof="0" * 64)  # fmt: skip
    got = run("--box", str(box), "check")
    assert got.returncode == 42 and "\n## waiting on your seal\n" in got.stdout


def test_a_record_that_doesnt_verify_is_refused_and_nothing_is_written(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    rec = box / "record.jsonl"
    rec.write_text(rec.read_text().replace('"bite"', '"bitten"', 1))
    before = rec.read_bytes()
    for argv in ([], ["check"]):
        got = run("--box", str(box), *argv)
        assert got.returncode == 2 and got.stderr.startswith("refused")
    assert rec.read_bytes() == before


def test_a_bad_command_line_or_a_folder_that_isnt_a_box_is_refused(tmp_path):
    for argv in ([], ["--box"], ["--box", str(tmp_path), "seal"]):
        got = run(*argv)
        assert got.returncode == 2 and "session_seal.py" in got.stderr
    got = run("--box", str(tmp_path))
    assert got.returncode == 2 and "not a kernel box" in got.stderr


def test_came_of_says_what_each_row_came_to():
    assert ss.came_of({"kind": "bite", "served": [{"id": "x"}]}) == "bite: served"
    assert ss.came_of({"kind": "bite", "served": []}) == "bite: empty"
    assert ss.came_of({"kind": "bite", "answered_by": "p", "served": []}) == (
        "bite: sealed"
    )
    assert ss.came_of({"kind": "proposal", "verdict": "pass"}) == "proposal: pass"
    assert ss.came_of({"kind": "out", "waiting": 1}) == "out"


def test_check_as_json_is_the_same_report_and_none_yet_is_empty(tmp_path):
    box = make(tmp_path)
    got = run("--box", str(box), "check", "--json")
    assert got.returncode == 0
    assert json.loads(got.stdout) == {
        "addon": "session-seal", "state": "empty", "groups": [],
        "said": "no session bundled yet; 1 rows since, not yet bundled",
    }  # fmt: skip
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    got = run("--box", str(box), "check", "--json")
    doc = json.loads(got.stdout)
    assert got.returncode == 42 and doc["state"] == "populated"
    assert doc["groups"] == [{"name": "waiting on your seal", "rows": [
        {"where": "rows 0 to 1",
         "what": f"python kernel.py seal --box {box} {waiting_subject(box)}"}]}]  # fmt: skip


def test_closing_a_session_as_json_is_its_report(tmp_path):
    """The card says `output: report`, so a stack asks every run for --json:
    closing a session gives the report contract's shape too."""
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    got = run("--box", str(box), "--json", *NOW)
    doc = json.loads(got.stdout)
    assert (
        got.returncode == 42
        and doc["addon"] == "session-seal"
        and doc["state"] == "populated"
    )
    assert doc["said"].startswith("session rows 0 to 1: 2 rows, ")
    [group] = doc["groups"]
    assert group["name"] == "waiting on your seal"
    assert group["rows"][0]["what"] == waiting_subject(box)
    again = run(
        "--box", str(box), "--json", *NOW
    )  # nothing since: empty, and nothing proposed
    assert again.returncode == 0 and json.loads(again.stdout)["state"] == "empty"


def test_check_as_a_function_prints_its_own_lines(tmp_path):
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    run("--box", str(box), *NOW)
    code, said = ss.quiet(ss.check, box, rows(box))
    assert code == 42 and said.splitlines() == [
        f"waiting  rows 0 to 1: {waiting_subject(box)}",
        "1 sessions: 0 sealed, 1 waiting, 0 broken; 0 rows since, not yet bundled",
    ]


def index_of(tmp_path: Path) -> Path:
    """index-cache's index of make()'s folder, current."""
    at = tmp_path / "index"
    cache = HERE.parent / "index-cache" / "index_cache.py"
    if (
        not cache.is_file()
        or not (HERE.parent / "indexed-bite" / "indexed_bite.py").is_file()
    ):
        # session-seal only looks for them: copied out alone, it has no index
        pytest.skip("index-cache and indexed-bite aren't beside this add-on")
    got = run("--from", str(tmp_path / "pile"), "--to", str(at), script=cache)
    assert got.returncode == 0, got.stderr
    return at


def test_with_a_current_index_the_session_is_closed_without_reading_the_folder(
    tmp_path, monkeypatch, capsys
):
    """The same bundle, rows and proposal as without the index; the folder is
    read only when the index isn't current for it."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    box, plain = make(tmp_path / "a"), make(tmp_path / "b")
    for b in (box, plain):
        assert kernel("bite", "--box", str(b), "tomatoes sun", *NOW).returncode == 0
    at = index_of(tmp_path / "a")
    reads = []
    real = ss.kernel.chunks
    monkeypatch.setattr(ss.kernel, "chunks", lambda *a: reads.append(a) or real(*a))
    assert ss.main(["--box", str(box), "--index", str(at), *NOW]) == 42
    assert reads == []
    assert run("--box", str(plain), *NOW).returncode == 42
    keep = ("kind", "bite_key", "from", "to", "verdict", "who")
    what = lambda b: [{k: r.get(k) for k in keep} for r in rows(b)]  # noqa: E731
    assert what(box) == what(plain)  # each row the same; its folder's hashes aside
    assert [r["kind"] for r in rows(box)][-3:] == ["bite", "proposal", "session"]
    # the folder changed since: the kernel reads it, as without an index
    (tmp_path / "a" / "pile" / "garden.md").write_text("The beans want water.\n")
    assert kernel("bite", "--box", str(box), "beans water", *NOW).returncode == 0
    reads.clear()
    assert ss.main(["--box", str(box), "--index", str(at), *NOW]) == 42
    assert reads
    capsys.readouterr()
    assert ss.main(["--box", str(box), "--index", ""]) == 2


def test_with_the_persons_corrections_they_are_sealed_once_with_the_session(tmp_path):
    """--with: what the person said to correct the assistant this session, in
    their words, in the one bundle, so a session and its corrections are
    sealed at once rather than a card each. The bundle's rows are as ever,
    and nothing else of the folder is in it."""
    box = make(tmp_path)
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    said = tmp_path / "said.json"
    said.write_text(json.dumps(["no, the other bed", "I said beans, not peas"]))
    got = run("--box", str(box), "--with", str(said), *NOW)
    assert got.returncode == 42, got.stderr
    prop = json.loads(
        (box / "proposals" / f"{waiting_subject(box)[9:]}.json").read_text()
    )
    b = json.loads(prop["data"])
    assert b["corrections"] == ["no, the other bed", "I said beans, not peas"]
    assert prop["claim"].endswith(", and 2 corrections of yours")
    for w in ("tomatoes", "sun", "water", "garden"):  # still nothing of the folder
        assert w not in prop["data"].lower()
    assert run("--box", str(box), "check").returncode == 42  # waiting, not broken
    for bad in (["no"] * 51, ["x" * 2001], [""], "no", {"a": 1}, [7]):
        said.write_text(json.dumps(bad))
        got = run("--box", str(box), "--with", str(said), *NOW)
        assert got.returncode == 2 and "isn't a list of what you said" in got.stderr, (
            bad
        )
    assert (
        run("--box", str(box), "--with", str(tmp_path / "gone.json"), *NOW).returncode
        == 2
    )


def test_with_a_log_where_it_ended_is_sealed_and_a_cut_there_is_caught(tmp_path):
    """--log: a log beside the box, a line a row. Its last line has nothing
    after it to vouch for it, so where it ended goes in the bundle, pinned by
    the person's seal; check --log holds the log to that, and only to a
    sealed session's word."""
    box = make(tmp_path)
    log = tmp_path / "box.runtime-sent.jsonl"
    log.write_text('{"n": 0}\n{"n": 1}\n{"n": 2}\n')
    kernel("bite", "--box", str(box), "tomatoes sun", *NOW)
    got = run("--box", str(box), "--log", str(log), *NOW)
    assert got.returncode == 42, got.stderr
    subj = waiting_subject(box)
    prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
    tip = ss.hashlib.sha256(b'{"n": 2}').hexdigest()
    assert json.loads(prop["data"])["log"] == {"rows": 3, "tip": tip}
    assert prop["claim"].endswith(", and your log's 3 lines")

    def held() -> tuple[int, dict]:
        got = run("--box", str(box), "check", "--log", str(log), "--json")
        doc = json.loads(got.stdout)
        return got.returncode, doc["groups"][0]["rows"][0]

    assert held()[1]["what"] == "not sealed yet"  # waiting is no one's word yet
    assert kernel("seal", "--box", str(box), subj, *NOW).returncode == 0
    code, row = held()
    assert (code, row) == (
        0,
        {"where": "rows 0 to 1: 3 lines", "what": "holds: 0 lines since"},
    )
    with log.open("a") as f:
        f.write('{"n": 3}\n')
    assert held() == (
        0,
        {"where": "rows 0 to 1: 3 lines", "what": "holds: 1 lines since"},
    )
    log.write_text('{"n": 0}\n{"n": 1}\n')
    assert held() == (
        42,
        {"where": "rows 0 to 1: 3 lines", "what": "cut short: 2 lines now"},
    )
    log.write_text('{"n": 0}\n{"n": 1}\n{"n": 9}\n{"n": 3}\n')
    assert held() == (
        42,
        {"where": "rows 0 to 1: 3 lines", "what": "rewritten at line 2"},
    )
    got = run("--box", str(box), "check", "--log", str(log))
    assert got.returncode == 42
    assert "; your log: rewritten at line 2" in got.stdout.splitlines()[0]
    assert run("--box", str(box), "check").returncode == 0  # no --log: as ever
    assert run("--box", str(box), "--log", str(tmp_path / "gone"), *NOW).returncode == 2
    assert run("--box", str(box), "--log", "", *NOW).returncode == 2
