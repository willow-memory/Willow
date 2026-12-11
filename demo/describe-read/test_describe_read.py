"""The describe-read study's freeze holds, and its readers read as it says."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import study  # noqa: E402

#: the commit each freeze was made in. The tools it records (the kernel, the
#: habits add-on, the people's generators) move with main, so each is held to
#: its hash as that commit has it, not as the checkout does. CI's tests job
#: fetches these commits where it checks out only one (ci.yml).
FREEZES = {
    "FROZEN.json": "030f9d52dbce2dd2182b0f97d074a0d4c8ce7b80",
    "FROZEN-2.json": "703eb4adb0ca25d68000fbeaea6d3ddb30954493",
    "FROZEN-3.json": "10352ee3f58a51a0b240077d72e24cf044869ee1",
}


def at_freeze(commit: str, path: str) -> str:
    """The SHA-256 of PATH as COMMIT holds it."""
    got = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=HERE,
                         capture_output=True, check=False)  # fmt: skip
    assert got.returncode == 0, (
        f"{commit[:8]} isn't in this checkout: fetch it "
        f"(git fetch --depth=1 origin {commit})"
    )
    return hashlib.sha256(got.stdout).hexdigest()


def test_every_frozen_file_is_as_it_was_frozen():
    frozen = json.loads((HERE / "FROZEN.json").read_text(encoding="utf-8"))
    for name, sha in frozen["files"].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == sha, name
    for name, sha in frozen["tools_at_freeze"].items():
        assert at_freeze(FREEZES["FROZEN.json"], name) == sha, name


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
    for name, sha in frozen["files"].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == sha, name
    for name, sha in frozen["tools_at_freeze"].items():
        assert at_freeze(FREEZES["FROZEN-2.json"], name) == sha, name


def _study3():
    """study3, imported; it points study's loads at freeze 3's files, so
    each test that uses it puts study back after."""
    import importlib

    import study3

    importlib.reload(study)  # study3 wraps the load it finds
    return importlib.reload(study3)


def _put_back():
    import importlib

    importlib.reload(study)
    for name in ("study2", "study3"):  # so the next import sets study again
        sys.modules.pop(name, None)


def test_freeze_3_is_held_too():
    frozen = json.loads((HERE / "FROZEN-3.json").read_text(encoding="utf-8"))
    for name, sha in frozen["files"].items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == sha, name
    for name, sha in frozen["tools_at_freeze"].items():
        assert at_freeze(FREEZES["FROZEN-3.json"], name) == sha, name


def test_freeze_3s_items_are_new_and_each_has_a_question():
    old = {(i["person"], i["habit"]) for i in study.load("items.json")}
    try:
        s3 = _study3()
        items = s3.load("items.json")
        qs = {(q["person"], q["habit"]) for q in s3.load("questions.json")}
    finally:
        _put_back()
    keys = {(i["person"], i["habit"]) for i in items}
    assert len(items) == 86 and qs == keys and not keys & old


def test_freeze_3s_rules_are_the_ones_scored():
    frozen = json.loads((HERE / "FROZEN-3.json").read_text(encoding="utf-8"))
    try:
        s3 = _study3()
        s = _scores(0.5, 0.9)
        for ways in s.values():
            ways["describe"].update(n=10, unsure=2, wrong=1)
        got = s3.rules(s)
        assert s3.read_right({"n": 10, "unsure": 2, "wrong": 1}) == 0.875
        assert s3.read_right({"n": 3, "unsure": 3, "wrong": 0}) == 0.0
    finally:
        _put_back()
    assert sorted(frozen["pass_rules"]) == sorted(got)
    assert got["R5-1.5b-read-answers-right"] and got["R6-read-answers-right"]
