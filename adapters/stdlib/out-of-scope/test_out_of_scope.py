"""out-of-scope: CLINC150's requests as a folder, asked questions none of
them hold; what the kernel serves to those, counted, never hidden."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = HERE / "example-data.json"
spec = importlib.util.spec_from_file_location("out_of_scope", HERE / "out_of_scope.py")
oos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oos)

REPORT = [
    "out-of-scope: populated, of 6 questions no request holds, 5 got nothing (83.3%) "
    "and 1 a passage anyway; of 7 a request holds, 4 found it first (57.1%)",
    "## questions no request holds",
    "  nothing served   5 (83.3%)",
    "  served anyway    1 (16.7%)",
    "## questions a request holds",
    "  its file first   4 (57.1%)",
    "  another's first  1 (14.3%)",
    "  nothing served   2 (28.6%)",
    "## no request holds them, by their own words",
    "  2 words          0 (0.0%) of 2 served anyway",
    "  3 words          1 (25.0%) of 4 served anyway",
    "## served anyway, the first few",
    "  recipe.txt:1     how long to cook rice",
]


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "out_of_scope.py"), *argv],
        capture_output=True,
        text=True,
    )


def to(tmp_path: Path, name: str = "run") -> Path:
    d = tmp_path / name
    d.mkdir()
    return d


def test_the_sample_is_counted_both_ways(tmp_path):
    d = to(tmp_path)
    got = run("run", "--to", str(d), "--from", str(SAMPLE))
    assert got.returncode == 0, got.stderr
    assert got.stdout.splitlines() == REPORT
    assert sorted(p.name for p in d.iterdir()) == [
        "answers.jsonl", "index", "pile", "questions.txt"]  # fmt: skip
    assert sorted(p.name for p in (d / "pile").iterdir()) == [
        "recipe.txt", "timer.txt", "weather.txt"]  # fmt: skip
    assert (d / "pile" / "timer.txt").read_text().splitlines()[
        0
    ] == "set a timer for ten minutes"
    assert len((d / "answers.jsonl").read_text().splitlines()) == 13


def test_json_is_the_same_report(tmp_path):
    got = run("run", "--to", str(to(tmp_path)), "--from", str(SAMPLE), "--json")
    doc = json.loads(got.stdout)
    assert doc["addon"] == "out-of-scope" and doc["state"] == "populated"
    assert doc["said"] == REPORT[0].removeprefix("out-of-scope: populated, ")
    assert [g["name"] for g in doc["groups"]] == [
        "questions no request holds", "questions a request holds",
        "no request holds them, by their own words", "served anyway, the first few"]  # fmt: skip
    assert doc["groups"][3]["rows"] == [
        {"where": "recipe.txt:1", "what": "how long to cook rice"}]  # fmt: skip


def test_examples_sets_how_many_are_shown(tmp_path):
    got = run(
        "run", "--to", str(to(tmp_path)), "--from", str(SAMPLE), "--examples", "0"
    )
    assert got.returncode == 0
    assert got.stdout.splitlines() == REPORT[:-2]


def test_own_words_leave_out_the_common_ones_and_five_is_five_or_more(tmp_path):
    assert oos.own_words("what is the capital of peru") == 2
    assert oos.own_words("how do i") == 0
    data = {"train": [("sunny day out", "weather")], "test": [("sunny", "weather")],
            "oos_test": [("one two three four five six seven", "oos"),
                         ("what is", "oos")]}  # fmt: skip
    found = [{"want": "oos", "question": q, "served": []} for q, _ in data["oos_test"]]
    found.append({"want": "weather", "question": "sunny", "served": []})
    said, groups = oos.tally(found, 5)
    assert dict(groups)["no request holds them, by their own words"] == [
        ("0 words", "0 (0.0%) of 1 served anyway"),
        ("5+ words", "0 (0.0%) of 1 served anyway"),
    ]
    assert said.startswith("of 2 questions no request holds, 2 got nothing (100.0%)")


def test_a_question_s_spaces_are_one_space_so_its_line_stays_one():
    got = oos.read(json.dumps({
        "train": [["a\tb  c", "x"]], "test": [["d\ne", "x"]], "oos_test": [["f", "oos"]]
    }).encode())  # fmt: skip
    assert got["train"] == [("a b c", "x")] and got["test"] == [("d e", "x")]


def test_data_of_the_wrong_shape_is_refused(tmp_path):
    cases = {
        "not json": b"{",
        "a list": b"[]",
        "no oos_test": json.dumps(
            {"train": [["a", "x"]], "test": [["a", "x"]]}
        ).encode(),
        "not a pair": json.dumps(
            {"train": [["a"]], "test": [["a", "x"]], "oos_test": [["b", "oos"]]}
        ).encode(),  # fmt: skip
        "a name": json.dumps(
            {
                "train": [["a", "../up"]],
                "test": [["a", "../up"]],
                "oos_test": [["b", "oos"]],
            }
        ).encode(),  # fmt: skip
        "no file": json.dumps(
            {"train": [["a", "x"]], "test": [["a", "y"]], "oos_test": [["b", "oos"]]}
        ).encode(),  # fmt: skip
    }
    for n, (why, raw) in enumerate(cases.items()):
        f = tmp_path / f"d{n}.json"
        f.write_bytes(raw)
        got = run("run", "--to", str(to(tmp_path, f"r{n}")), "--from", str(f))
        assert got.returncode == 2, why
        assert got.stderr.startswith("refused: "), why
        assert got.stdout == "", why


def test_the_folder_is_new_or_empty_and_only_it_is_made(tmp_path):
    got = run("run", "--to", str(tmp_path / "new"), "--from", str(SAMPLE))
    assert got.returncode == 0 and (tmp_path / "new" / "pile").is_dir()
    got = run("run", "--to", str(tmp_path / "up" / "new"), "--from", str(SAMPLE))
    assert got.returncode == 2 and "isn't a folder" in got.stderr
    assert not (tmp_path / "up").exists()
    d = to(tmp_path)
    (d / "kept.txt").write_text("mine\n")
    got = run("run", "--to", str(d), "--from", str(SAMPLE))
    assert (
        got.returncode == 2
        and "holds kept.txt, which an earlier run didn't make" in got.stderr
    )
    assert [p.name for p in d.iterdir()] == ["kept.txt"]
    f = tmp_path / "a-file"
    f.write_text("x\n")
    got = run("run", "--to", str(f), "--from", str(SAMPLE))
    assert got.returncode == 2 and "isn't a folder" in got.stderr


def test_a_folder_an_earlier_run_made_is_run_again(tmp_path):
    d = tmp_path / "run"
    first = run("run", "--to", str(d), "--from", str(SAMPLE))
    (d / "pile" / "stray.txt").write_text("set a timer for ten minutes\n")
    again = run("run", "--to", str(d), "--from", str(SAMPLE))
    assert again.returncode == 0 and again.stdout == first.stdout
    assert not (d / "pile" / "stray.txt").exists()


def test_a_missing_from_file_is_refused(tmp_path):
    got = run("run", "--to", str(to(tmp_path)), "--from", str(tmp_path / "none.json"))
    assert got.returncode == 2 and "can't read" in got.stderr


def test_the_download_is_kept_only_when_it_is_the_pinned_file(tmp_path, monkeypatch):
    raw = SAMPLE.read_bytes()

    class Answer(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    asked = []
    monkeypatch.setattr(
        oos.urllib.request,
        "urlopen",
        lambda url, timeout: asked.append(url) or Answer(raw),
    )
    d = to(tmp_path)
    monkeypatch.setattr(sys, "argv", ["out_of_scope.py", "run", "--to", str(d)])
    assert oos.main(["run", "--to", str(d)]) == 42  # not the pinned file
    assert asked == [oos.URL] and oos.COMMIT in oos.URL
    assert list(d.iterdir()) == []
    monkeypatch.setattr(oos, "SHA256", hashlib.sha256(raw).hexdigest())
    assert oos.main(["run", "--to", str(d)]) == 0
    assert (d / "data_full.json").read_bytes() == raw
    assert oos.main(["run", "--to", str(d)]) == 0
    assert asked == [oos.URL, oos.URL]  # kept, not fetched a third time


def test_a_download_that_fails_is_unreachable(tmp_path, monkeypatch, capsys):
    def down(url, timeout):
        raise OSError("no route")

    monkeypatch.setattr(oos.urllib.request, "urlopen", down)
    d = to(tmp_path)
    monkeypatch.setattr(sys, "argv", ["out_of_scope.py", "run", "--to", str(d)])
    assert oos.main(["run", "--to", str(d), "--json"]) == 42
    doc = json.loads(capsys.readouterr().out)
    assert doc["state"] == "unreachable" and "give --from" in doc["said"]


def test_the_pin_is_the_real_one():
    assert (
        oos.SHA256 == "36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0"
    )
    assert oos.URL == (
        "https://raw.githubusercontent.com/clinc/oos-eval/"
        "828f8093932c8fe6ca7936c3d2e52903b1c523de/data/data_full.json"
    )


def test_a_bad_command_line_is_refused_and_names_the_script(tmp_path):
    d = str(tmp_path)
    for argv in ([], ["go"], ["run"], ["run", "--to"], ["run", "--to", d, "--wat"],
                 ["run", "--to", d, "--examples", "x"], ["run", "--to", d, "--from", ""],
                 ["run", "--to", d, "--to", d]):  # fmt: skip
        got = run(*argv)
        assert got.returncode == 2, argv
        assert "out_of_scope.py" in got.stderr, argv


def test_a_bad_name_is_cut_short_where_it_is_said(tmp_path):
    long = "Bad-" + "x" * 100
    f = tmp_path / "d.json"
    f.write_text(json.dumps({"train": [["a", long]], "test": [["a", long]],
                             "oos_test": [["b", "oos"]]}))  # fmt: skip
    got = run("run", "--to", str(tmp_path / "r"), "--from", str(f))
    assert got.returncode == 2
    assert f"a request named {long[:40]!r}: names are" in got.stderr


def test_a_link_left_in_an_earlier_run_s_folder_is_refused_and_nothing_past_it_goes(
    tmp_path,
):
    for name in ("pile", "answers.jsonl"):
        d = tmp_path / f"run-{name}"
        assert run("run", "--to", str(d), "--from", str(SAMPLE)).returncode == 0
        victim = tmp_path / f"theirs-{name}"
        victim.mkdir()
        (victim / "precious.txt").write_text("mine\n")
        p = d / name
        shutil.rmtree(p) if p.is_dir() else p.unlink()
        p.symlink_to(victim)
        got = run("run", "--to", str(d), "--from", str(SAMPLE))
        assert got.returncode == 2 and f"holds {name} as a link" in got.stderr, name
        assert "Traceback" not in got.stderr
        assert (victim / "precious.txt").read_text() == "mine\n"


def test_an_earlier_run_s_file_that_is_a_folder_is_refused(tmp_path):
    d = tmp_path / "run"
    d.mkdir()
    (d / "data_full.json").mkdir()
    got = run("run", "--to", str(d))
    assert (
        got.returncode == 2 and "holds data_full.json, which isn't a file" in got.stderr
    )
    assert "Traceback" not in got.stderr


def data(tmp_path: Path, **change) -> Path:
    d = json.loads(SAMPLE.read_text())
    d.update(change)
    f = tmp_path / "data.json"
    f.write_text(json.dumps(d))
    return f


def test_names_past_100_characters_are_refused_before_any_file_is_made(tmp_path):
    base = json.loads(SAMPLE.read_text())
    long = "x" * 101
    f = data(tmp_path, train=base["train"] + [["a b c", long]],
             test=base["test"] + [["a b c", long]])  # fmt: skip
    got = run("run", "--to", str(tmp_path / "r"), "--from", str(f))
    assert got.returncode == 2 and "at most 100" in got.stderr
    assert not (tmp_path / "r" / "pile").exists()
    ok = "x" * 100
    f = data(tmp_path, train=base["train"] + [["a b c", ok]],
             test=base["test"] + [["a b c", ok]])  # fmt: skip
    assert run("run", "--to", str(tmp_path / "r2"), "--from", str(f)).returncode == 0


def test_a_control_character_or_an_empty_question_is_refused_not_counted(tmp_path):
    base = json.loads(SAMPLE.read_text())
    cases = {
        "a NUL": dict(train=[["set a timer\u0000 now", "timer"]] + base["train"]),
        "an escape": dict(oos_test=base["oos_test"] + [["\x1b[31mred", "oos"]]),
        "DEL": dict(test=base["test"] + [["timer\x7f", "timer"]]),
        "empty": dict(test=base["test"] + [["   ", "timer"]]),
    }
    for n, (why, change) in enumerate(cases.items()):
        got = run(
            "run",
            "--to",
            str(tmp_path / f"r{n}"),
            "--from",
            str(data(tmp_path, **change)),
        )
        assert got.returncode == 2, why
        assert "control character" in got.stderr or "empty question" in got.stderr, why


def test_a_file_the_kernel_doesn_t_read_is_refused_not_counted_as_missed(
    tmp_path, monkeypatch, capsys
):
    real = oos.kernel.chunks
    monkeypatch.setattr(
        oos.kernel,
        "chunks",
        lambda pile: [c for c in real(pile) if c["path"] != "timer.txt"],
    )
    d = tmp_path / "r"
    monkeypatch.setattr(sys, "argv", ["out_of_scope.py", "run", "--to", str(d)])
    assert oos.main(["run", "--to", str(d), "--from", str(SAMPLE)]) == 2
    assert "the kernel reads no passage of pile/timer.txt" in capsys.readouterr().err


def test_a_request_named_oos_is_refused(tmp_path):
    base = json.loads(SAMPLE.read_text())
    f = data(tmp_path, train=base["train"] + [["play my jazz playlist", "oos"]],
             test=base["test"] + [["play jazz", "oos"]])  # fmt: skip
    got = run("run", "--to", str(tmp_path / "r"), "--from", str(f))
    assert got.returncode == 2 and "oos is what no request holds" in got.stderr


def test_a_question_with_a_control_character_is_cut_short_where_it_is_said(tmp_path):
    base = json.loads(SAMPLE.read_text())
    q = "\x07" + "ring " * 30
    f = data(tmp_path, oos_test=base["oos_test"] + [[q, "oos"]])
    got = run("run", "--to", str(tmp_path / "r"), "--from", str(f))
    assert got.returncode == 2
    assert f"a control character: {q.strip()[:40]!r}\n" in got.stderr
