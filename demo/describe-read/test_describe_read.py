"""The describe-read study's freeze holds, and its readers read as it says."""

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import study  # noqa: E402


def test_every_frozen_file_is_as_it_was_frozen():
    frozen = json.loads((HERE / "FROZEN.json").read_text(encoding="utf-8"))
    root = HERE.parents[1]
    for name, sha in frozen["files"].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == sha, name
    for name, sha in frozen["tools_at_freeze"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name


def test_the_frozen_rules_are_the_ones_scored():
    frozen = json.loads((HERE / "FROZEN.json").read_text(encoding="utf-8"))
    assert sorted(frozen["pass_rules"]) == sorted(study.rules(_scores(0.5, 0.9)))


def test_every_item_has_a_question_and_a_label():
    items = study.load("items.json")
    qs = {(q["person"], q["habit"]) for q in study.load("questions.json")}
    assert len(items) == 100 and qs == {(i["person"], i["habit"]) for i in items}
    assert {i["label"] for i in items} == {"habit", "not", "excluded"}


def test_choosing_is_read_by_its_first_word():
    assert study.read_choose("Yes.") == "habit"
    assert study.read_choose("no, it is mail") == "not"
    assert study.read_choose("It is a note") == "unsure"
    assert study.read_choose("") == "unsure"


def test_describing_reads_not_before_habit():
    assert study.read_describe("It is a log entry for errands.") == "habit"
    assert study.read_describe("It is a closing statement.") == "not"
    assert study.read_describe("It is a greeting in an email.") == "not"
    assert study.read_describe("It is an errand.") == "habit"
    assert study.read_describe("It is Tuesday.") == "unsure"
    assert study.read_describe("") == "unsure"


def test_the_question_said_back_is_not_read():
    said = "It is a random line written on 15 different days."
    assert study.read_describe(said) == "unsure"


def test_describing_reads_only_its_first_line():
    assert study.read_describe("It is a diary entry.\nNot an email.") == "habit"


def test_a_dry_question_holds_none_of_the_lines():
    q = {
        "line": "supply run",
        "lines": "The lines, from van.txt:\nsupply run",
        "days": 9,
    }
    for way in ("choose", "describe"):
        text = study.asked(q, way, dry=True)
        assert "supply" not in text and "van.txt" not in text
        assert text.startswith("THIS IS YOUR QUESTION.")


def _scores(choose_bal, describe_bal):
    def way(b):
        return {"balanced": b, "commonest_share": 0.9, "wrong_share": 0.1}

    return {m: {"choose": way(choose_bal), "describe": way(describe_bal)}
            for m in ("qwen0.5b", "coder1.5b", "coder3b", "qwen3b-instruct")}  # fmt: skip


def test_the_rules_pass_when_describing_wins_and_fail_when_it_doesnt():
    assert all(study.rules(_scores(0.5, 0.9)).values())
    lost = study.rules(_scores(0.9, 0.5))
    assert (
        not lost["R2-describing-beats-choosing"] and not lost["R3-1.5b-describes-well"]
    )


def test_balanced_accuracy_counts_unsure_wrong():
    rows = [{"model": "m", "way": "describe", "person": p, "habit": h, "read": r}
            for p, h, r in (("a", "x", "habit"), ("a", "y", "unsure"))]  # fmt: skip
    items = [{"person": "a", "habit": "x", "label": "habit"},
             {"person": "a", "habit": "y", "label": "not"}]  # fmt: skip
    orig = study.load
    study.load = lambda name: items
    try:
        c = study.scored(rows)["m"]["describe"]
    finally:
        study.load = orig
    assert c["balanced"] == 0.5 and c["unsure_share"] == 0.5 and c["wrong_share"] == 0


def test_freeze_2s_questions_name_no_days_and_hold_their_lines():
    import study2  # noqa: F401  (it sets study's two questions)

    q = {
        "line": "supply run",
        "lines": "The lines, from van.txt:\nsupply run",
        "days": 9,
    }
    try:
        for way in ("choose", "describe"):
            text = study.asked(q, way)
            assert "9" not in text and "days" not in text
            assert '"supply run"' in text and "van.txt" in text
            assert text.startswith("THIS IS YOUR QUESTION.")
    finally:
        import importlib

        importlib.reload(study)


def test_freeze_2_is_held_too():
    frozen = json.loads((HERE / "FROZEN-2.json").read_text(encoding="utf-8"))
    root = HERE.parents[1]
    for name, sha in frozen["files"].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == sha, name
    for name, sha in frozen["tools_at_freeze"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == sha, name
