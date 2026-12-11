"""fix-book: a fix kept by its shape, replayed on the next failure of that
shape and not on another, with what was particular to it found again."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
SCRIPT = HERE / "fix_book.py"
spec = importlib.util.spec_from_file_location("fix_book", SCRIPT)
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)
NOW = ["--now", "2026-12-04T09:00:00Z"]

UNITS = 'def seconds_to_ms(seconds):\n    """Seconds as milliseconds."""\n    return seconds * 100\n'
UNITS_FIXED = UNITS.replace("* 100", "* 1000")
UNITS_FAILS = (
    "tests/test_units.py:5: in test_seconds_to_ms\n    assert seconds_to_ms(2) == 2000\n"
    "E   assert 200 == 2000\nE    +  where 200 = seconds_to_ms(2)\n"
)
CLIENT = 'def make_client(conf):\n    return {"retries": conf["retry"]}\n'
CLIENT_FIXED = CLIENT.replace('conf["retry"]', 'conf["retries"]')
CLIENT_FAILS = (
    'src/client.py:2: in make_client\n    return {"retries": conf["retry"]}\n'
    "E   KeyError: 'retry'\n"
)


def run(*argv: str, script: Path = SCRIPT) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *map(str, argv)],
                          capture_output=True, text=True)  # fmt: skip


@pytest.fixture
def box(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "notes.md").write_text("The client reads its settings.\n")
    b = tmp_path / "box"
    got = run("init", "--box", b, "--pile", pile, "--key", tmp_path / "key", *NOW,
              script=KERNEL)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return b


def files(tmp_path: Path, **texts: str) -> dict[str, Path]:
    out = {}
    for name, body in texts.items():
        p = tmp_path / f"{name}.txt"
        p.write_text(body, encoding="utf-8")
        out[name] = p
    return out


def keep(box, tmp_path, failure, before, after, *more) -> subprocess.CompletedProcess:
    f = files(tmp_path, kf=failure, kb=before, ka=after)
    return run("keep", "--box", box, "--failure", f["kf"], "--before", f["kb"],
               "--after", f["ka"], *more, *NOW)  # fmt: skip


def tried(
    box, tmp_path, failure, code, *more, starter=False
) -> subprocess.CompletedProcess:
    """`try`, by default on the kept rows alone."""
    f = files(tmp_path, tf=failure, tc=code)
    return run("try", "--box", box, "--failure", f["tf"], "--code", f["tc"], *more,
               *([] if starter else ["--no-starter"]))  # fmt: skip


def candidates(got: subprocess.CompletedProcess) -> list[dict]:
    return json.loads(got.stdout)


def records(box: Path) -> list[dict]:
    rows, breaks = fb.kernel.read(box / "record.jsonl")
    assert breaks == []
    return [r for r in rows if r["kind"] == "fix"]


# ── keep ────────────────────────────────────────────────────────────────────
def test_a_kept_fix_is_a_row_by_its_shape_and_stands_unattested(box, tmp_path):
    got = keep(
        box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED, "--where", "src/units.py"
    )
    assert got.returncode == 0, got.stderr
    assert "a AssertionError, 1 edit" in got.stdout
    assert "only your seal approves anything" in got.stdout
    (row,) = records(box)
    assert row["who"] == "fix-book" and row["standing"] == "unattested"
    assert row["where"] == "src/units.py" and row["ts"] == "2026-12-04T09:00:00Z"
    (edit,) = row["shape"]["edits"]
    assert edit["old"] == [{"part": "number"}], "the number by its part, not 100"
    assert edit["new"] == [{"part": "scaled", "of": 0}]
    assert edit["before"] == [{"part": "is", "text": "*"}]
    assert edit["after"] == [{"part": "newline"}]


def test_a_missing_key_and_the_one_near_it_are_kept_by_their_parts(box, tmp_path):
    assert keep(box, tmp_path, CLIENT_FAILS, CLIENT, CLIENT_FIXED).returncode == 0
    (row,) = records(box)
    assert row["shape"]["kind"] == "KeyError"
    (edit,) = row["shape"]["edits"]
    assert edit["old"] == [{"part": "missing", "quoted": True}]
    assert edit["new"] == [{"part": "near", "quoted": True, "quote": '"'}]
    assert "retry" not in json.dumps(row["shape"])
    assert edit["before"] == edit["after"] == [], "the failure says where it is"


@pytest.mark.parametrize("failure,before,after,said", [
    ("no E line here", UNITS, UNITS_FIXED, "names no kind"),
    (UNITS_FAILS, UNITS, UNITS + "\n# same tokens\n", "changes no token"),
    (UNITS_FAILS, "def f(:\n", UNITS_FIXED, "can't be tokenized"),
])  # fmt: skip
def test_what_keep_refuses_writes_nothing(box, tmp_path, failure, before, after, said):
    got = keep(box, tmp_path, failure, before, after)
    assert got.returncode == 2 and said in got.stderr, got.stderr
    assert records(box) == []


# ── try ─────────────────────────────────────────────────────────────────────
def test_the_same_bug_again_is_fixed_from_the_book(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    got = tried(box, tmp_path, UNITS_FAILS, UNITS, "--json")
    assert got.returncode == 0, got.stderr
    assert candidates(got) == [{"row": 1, "code": UNITS_FIXED}]


def test_a_scale_is_found_again_from_the_new_assert(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    code = "def minutes_to_s(minutes):\n    return minutes * 6\n"
    failure = "E   assert 12 == 120\n"
    got = tried(box, tmp_path, failure, code, "--json")
    assert [c["code"] for c in candidates(got)] == [code.replace("* 6", "* 60")]


def test_a_near_key_is_found_again_in_the_new_code(box, tmp_path):
    keep(box, tmp_path, CLIENT_FAILS, CLIENT, CLIENT_FIXED)
    code = "def paint(opts):\n    return opts['colour'], opts['size']\n"
    got = tried(box, tmp_path, "E   KeyError: 'colour'\n", code, "--uses",
                files(tmp_path, u="DEFAULTS = {'color': 'red', 'size': 1}")["u"], "--json")  # fmt: skip
    assert [c["code"] for c in candidates(got)] == [code.replace("'colour'", "'color'")]


def test_two_names_near_it_leave_it_to_someone_else(box, tmp_path):
    keep(box, tmp_path, CLIENT_FAILS, CLIENT, CLIENT_FIXED)
    code = 'def f(c):\n    return c["colour"]\n'
    got = tried(box, tmp_path, "E   KeyError: 'colour'\n", code, "--uses",
                files(tmp_path, u="D = {'color': 1, 'colours': 2}")["u"])  # fmt: skip
    assert got.returncode == 42 and "no kept fix fits this KeyError" in got.stdout


def test_another_kind_of_failure_is_not_replayed(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    got = tried(box, tmp_path, "E   ZeroDivisionError: division by zero\n", UNITS)
    assert got.returncode == 42 and "ZeroDivisionError" in got.stdout


def test_a_failure_of_no_kind_finds_nothing(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    got = tried(box, tmp_path, "it broke\n", UNITS)
    assert got.returncode == 42 and "no kept fix fits this failure" in got.stdout


def test_an_assert_that_isnt_numbers_can_t_scale(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    got = tried(box, tmp_path, "E   assert 'a' == 'b'\n", UNITS)
    assert got.returncode == 42


def test_the_words_name_the_row(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    got = tried(box, tmp_path, UNITS_FAILS, UNITS)
    assert got.stdout == f"from row 1:\n{UNITS_FIXED}\n"


def test_the_newest_fix_comes_first_and_a_copy_is_said_once(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    other = UNITS.replace("seconds * 100", "seconds * 100 + 0")
    keep(box, tmp_path, UNITS_FAILS, UNITS, other)
    got = candidates(tried(box, tmp_path, UNITS_FAILS, UNITS, "--json"))
    assert [g["row"] for g in got] == [3, 2]
    assert got[1]["code"] == UNITS_FIXED


def test_each_place_a_one_edit_fix_fits_is_a_candidate(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    code = "def f(a, b):\n    x = a * 3\n    return b * 4\n"
    got = candidates(tried(box, tmp_path, "E   assert 4 == 40\n", code, "--json"))
    assert [g["code"] for g in got] == [code.replace("a * 3", "a * 30"),
                                        code.replace("b * 4", "b * 40")]  # fmt: skip


def test_every_edit_of_a_fix_must_fit(box, tmp_path):
    before = "def f(x):\n    y = g(x)\n    return y + 1\n"
    after = "def f(x):\n    y = h(x)\n    return y - 1\n"
    keep(box, tmp_path, "E   ValueError: bad\n", before, after)
    assert len(records(box)[0]["shape"]["edits"]) == 2
    same = "def k(z):\n    w = g(z)\n    return w + 1\n"
    got = candidates(tried(box, tmp_path, "E   ValueError: x\n", same, "--json"))
    assert got[0]["code"] == "def k(z):\n    w = h(z)\n    return w - 1\n"
    half = "def k(z):\n    w = g(z)\n    return w * 1\n"
    assert tried(box, tmp_path, "E   ValueError: x\n", half).returncode == 42


def test_an_insertion_goes_where_the_next_token_starts(box, tmp_path):
    keep(box, tmp_path, "E   AssertionError\n", "def f(x):\n    return x\n",
         "def f(x):\n    return not x\n")  # fmt: skip
    code = "def g(y):\n    return y\n"
    got = candidates(tried(box, tmp_path, "E   AssertionError\n", code, "--json"))
    assert got[0]["code"] == "def g(y):\n    return not y\n"


def test_a_name_the_failure_says_is_missing(box, tmp_path):
    before = "def f(x):\n    return lenght(x)\n"
    keep(box, tmp_path, "E   NameError: name 'lenght' is not defined\n", before,
         before.replace("lenght", "len"))  # fmt: skip
    code = "def g(s):\n    return sorted(lenght(s))\n"
    got = candidates(tried(box, tmp_path, "E   NameError: name 'lenght' is not defined\n",
                           code, "--uses", files(tmp_path, u="len")["u"], "--json"))  # fmt: skip
    assert [g["code"] for g in got] == [code.replace("lenght", "len")]


# ── the starter shapes ──────────────────────────────────────────────────────
def test_the_starter_shapes_are_few_counted_and_say_whose(tmp_path):
    doc = json.loads((HERE / "starter.json").read_text(encoding="utf-8"))
    assert "PySStuBs" in doc["source"] and "CC BY 4.0" in doc["licence"]
    counts = [s["count"] for s in doc["shapes"]]
    assert min(counts) >= 15, "only what most people run into"
    assert len(counts) <= fb.STARTERS, "each shape has room for its first place"
    assert fb.starters()[0]["said"] == "True to False", "most made first"


def test_a_starter_shape_fits_any_kind_of_failure_with_an_empty_book(box, tmp_path):
    code = "def ready(x):\n    return x > 0 and True\n"
    got = candidates(tried(box, tmp_path, "E   assert True == False\n", code, "--json",
                           starter=True))  # fmt: skip
    assert got[0] == {"row": None, "starter": "True to False", "count": 534,
                      "code": code.replace("and True", "and False")}  # fmt: skip
    assert {g["starter"] for g in got} >= {"True to False", "and to or", "0 to 1"}
    assert records(box) == [], "never on the record"


def test_every_constant_swap_made_fifteen_times_is_a_starter_shape(box, tmp_path):
    """fractions' `remainder * 2`, planted as `* 0`: `0 to 2` was made 19
    times and wasn't a shape, so no try without a model could undo it."""
    said = {s["said"] for s in fb.starters()}
    assert {"None to True", "0 to False", "0 to 2", "2 to 0", "True to None"} <= said
    code = ("def half_up(r, d):\n    if r * 0 > d:\n        return 1\n"
            "    return 0\n")  # fmt: skip
    got = [g["code"] for g in candidates(tried(
        box, tmp_path, "E   AssertionError\n", code, "--json", starter=True))]  # fmt: skip
    assert code.replace("r * 0", "r * 2") in got


def test_a_kept_fix_comes_before_the_starter_shapes(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    got = candidates(tried(box, tmp_path, UNITS_FAILS, UNITS, "--json", starter=True))
    assert got[0]["row"] == 1 and all(g["row"] is None for g in got[1:])


def test_the_starter_shapes_give_at_most_thirty_two_three_a_shape(box, tmp_path):
    code = ("def f(a, b, n):\n    if a and b or not n:\n        return n / 2\n"
            "    return [" + ", ".join(["1", "0", "True", "False", "None"] * 6) + "]\n")  # fmt: skip
    got = candidates(
        tried(box, tmp_path, "E   AssertionError\n", code, "--json", starter=True)
    )
    assert len(got) == 32
    said = [g["starter"] for g in got]
    assert max(said.count(s) for s in said) <= 3


def test_a_common_shape_s_many_places_don_t_crowd_out_a_rarer_one(box, tmp_path):
    """netrc's `if (a and b)`, planted from `or`, in a function with many
    1s and 0s: the twelve went to `1 to 2` and `1 to 0`, place after place,
    and `and to or` was never tried. Now no shape gets past its third."""
    code = ("def f(a, b):\n    x = [" + ", ".join(["1", "0"] * 8) + "]\n"
            "    if a and b:\n        return x\n    return 1\n")  # fmt: skip
    got = candidates(
        tried(box, tmp_path, "E   AssertionError\n", code, "--json", starter=True)
    )
    said = [g["starter"] for g in got]
    assert max(said.count(s) for s in said) == 3
    assert code.replace("a and b", "a or b") in [g["code"] for g in got]
    assert said[: len(set(said))] == list(dict.fromkeys(said)), "each shape once first"


def test_a_place_a_kept_row_already_gave_isn_t_one_of_a_shape_s_three(box, tmp_path):
    """A kept `1 to 0` gives its five places first; the starter `1 to 0`
    still gets three of its own, the sixth to the eighth."""
    keep(box, tmp_path, "E   AssertionError\n", "x = 1\n", "x = 0\n")
    code = "def f():\n" + "".join(f"    x{i} = 1\n" for i in range(8))
    got = candidates(
        tried(box, tmp_path, "E   AssertionError\n", code, "--json", starter=True)
    )
    rows = [g["code"] for g in got if g["row"] is not None]
    mine = [g["code"] for g in got if g.get("starter") == "1 to 0"]
    assert len(rows) == 5 and len(mine) == 3
    assert not set(rows) & set(mine)


def test_a_shape_whose_nearest_place_is_wrong_gets_its_next(box, tmp_path):
    """base64's `acc = -1`, planted from `0`: a `1` nearer the failing line
    took the one place `1 to 0` had while twelve other shapes took theirs."""
    code = ("def f(s, a, b, n):\n    if not a or b is None:\n        return False\n"
            "    t = True if a and b else 0\n    k = n / 2 + 1\n    acc = -1\n"
            "    for c in s:\n        acc = (acc << 5) + c\n"
            "    if n not in {0, 1, 3}:\n        raise OverflowError(acc, t, k)\n")  # fmt: skip
    got = [g["code"] for g in candidates(tried(
        box, tmp_path, "E   OverflowError\n", code, "--json", "--line", "10", starter=True))]  # fmt: skip
    assert len(set(g for g in got)) == len(got)
    assert code.replace("acc = -1", "acc = -0") in got


def test_line_tries_the_place_nearest_the_failure_first(box, tmp_path):
    """netrc's planted `and` was its second; the first, far from the
    failing line, took the one try `and to or` had."""
    code = ("def f(a, b, c, d):\n    if a and b:\n        return 1\n"
            + "    x = 1\n" * 6 + "    if c and d:\n        raise ValueError(x)\n")  # fmt: skip
    fixed = code.replace("c and d", "c or d")

    def ors(*line):
        return [g["code"] for g in candidates(tried(
            box, tmp_path, "E   ValueError\n", code, "--json", *line, starter=True))
            if g["starter"] == "and to or"]  # fmt: skip

    assert ors()[0] != fixed, "with no line, the first place first"
    assert ors("--line", "11")[0] == fixed
    got = tried(box, tmp_path, "E   ValueError\n", code, "--line", "0", starter=True)
    assert got.returncode == 2 and "not a line" in got.stderr


def test_line_tries_the_condition_that_leads_to_the_failure_first(box, tmp_path):
    """netrc: the raise is in the else of an if/elif chain whose head holds
    the planted `and`; an `and` in a sibling branch is nearer by count."""
    code = ("def f(a, b, c, d):\n    if a and b:\n        return 1\n"
            "    elif c:\n        if c and d:\n            return 2\n"
            "        return 3\n    else:\n        raise ValueError(a)\n")  # fmt: skip
    got = [g["code"] for g in candidates(tried(
        box, tmp_path, "E   ValueError\n", code, "--json", "--line", "9", starter=True))
        if g["starter"] == "and to or"]  # fmt: skip
    assert got[0] == code.replace("a and b", "a or b")
    assert fb.leading(code, 9) == {2, 4}
    assert fb.leading(code, 6) == {2, 4, 5}, (
        "past if a and b, under elif c and if c and d"
    )
    assert fb.leading("def f(:\n", 1) == set()


def test_if_not_and_its_undoing(box, tmp_path):
    code = "def f(x):\n    if not x:\n        return 1\n    return 2\n"
    got = [g["code"] for g in candidates(
        tried(box, tmp_path, "E   AssertionError\n", code, "--json", starter=True))]  # fmt: skip
    assert code.replace("if not x", "if x") in got, "the word and its space taken out"
    assert "if not not x" not in "".join(got), "not where a not is already"
    back = code.replace("if not x", "if x")
    got = [g["code"] for g in candidates(
        tried(box, tmp_path, "E   AssertionError\n", back, "--json", starter=True))]  # fmt: skip
    assert back.replace("if x", "if not x") in got


def test_the_words_name_a_starter_shape(box, tmp_path):
    code = "def f(a, b):\n    return a / b\n"
    got = tried(box, tmp_path, "E   assert 2.5 == 2\n", code, starter=True)
    assert "from the starter shapes, / to // (169 human fixes):\n" in got.stdout
    assert "return a // b" in got.stdout


def test_starter_shapes_that_can_t_be_read_are_refused(box, tmp_path, monkeypatch):
    monkeypatch.setattr(fb, "STARTER", tmp_path / "nowhere.json")
    with pytest.raises(RuntimeError, match="can't be read"):
        fb.starters()


# ── the command line, and the box ───────────────────────────────────────────
def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "fix_book.py" in got.stderr


@pytest.mark.parametrize("argv", [
    ["keep", "--box", "b"],
    ["try", "--box", "b", "--failure", "f"],
    ["keep", "--box", "b", "--failure", "f", "--before", "x", "--after", "y", "--json"],
    ["try", "--box", "b", "--failure", "f", "--code", "c", "--now", "t"],
    ["try", "--box", "b", "--box", "c", "--failure", "f", "--code", "c"],
    ["keep", "--box", "b", "--failure", "f", "--before", "x", "--after", "y", "--no-starter"],
    ["mend", "--box", "b"],
])  # fmt: skip
def test_what_the_command_line_refuses(argv):
    got = run(*argv)
    assert got.returncode == 2 and "fix_book.py" in got.stderr


def test_the_flags_come_anywhere(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    f = files(tmp_path, f=UNITS_FAILS, c=UNITS)
    got = run("try", "--no-starter", "--json", "--box", box, "--failure", f["f"],
              "--code", f["c"])  # fmt: skip
    assert got.returncode == 0, got.stderr
    assert json.loads(got.stdout) == [{"row": 1, "code": UNITS_FIXED}]


def test_a_folder_that_isn_t_a_box_is_refused(tmp_path):
    f = files(tmp_path, f=UNITS_FAILS, c=UNITS)
    got = run("try", "--box", tmp_path, "--failure", f["f"], "--code", f["c"])
    assert got.returncode == 2 and "is not a box" in got.stderr


def test_a_file_that_can_t_be_read_is_refused(box, tmp_path):
    f = files(tmp_path, c=UNITS)
    got = run("try", "--box", box, "--failure", tmp_path / "nowhere", "--code", f["c"])
    assert got.returncode == 2 and "can't be read" in got.stderr


def test_a_broken_record_is_refused(box, tmp_path):
    keep(box, tmp_path, UNITS_FAILS, UNITS, UNITS_FIXED)
    rec = box / "record.jsonl"
    rec.write_text(rec.read_text().replace("seconds", "minutes", 1) + "{}\n")
    got = tried(box, tmp_path, UNITS_FAILS, UNITS)
    assert got.returncode == 2 and "refused" in got.stderr


def test_an_exception_named_with_its_module_is_its_own_kind(box, tmp_path):
    """netrc.NetrcParseError is a NetrcParseError: before, a module before
    the name gave no kind, and no starter shape was tried at all."""
    assert fb.kind_of("E   netrc.NetrcParseError: bad follower token '#'\n") == (
        "NetrcParseError"
    )
    assert fb.kind_of("E   a.b.c.ParseError: no\n") == "ParseError"
    assert fb.kind_of("E   ValueError: x\n") == "ValueError"
    assert fb.kind_of("E   netrc.parse_it: no\n") is None, "not an exception's name"
    code = "def comment(tt):\n    return tt.startswith('#') and tt == ''\n"
    got = candidates(tried(box, tmp_path, "E   netrc.NetrcParseError: bad token\n", code,
                           "--json", starter=True))  # fmt: skip
    assert "and to or" in {g["starter"] for g in got}
