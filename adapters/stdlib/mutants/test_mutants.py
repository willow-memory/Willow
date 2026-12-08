"""mutants: a break the tests miss fails the add-on; an accepted one doesn't;
a stale acceptance does; ids don't move with the lines; the repo is never
touched. A check that can't fail is no check (CONST-IV-9)."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("willow_mutants", HERE / "mutants.py")
mu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mu)

TOY = """import sys


def big(n):
    return n > 10
"""
CAUGHT = """import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import toy


def test_big():
    assert toy.big(11) and not toy.big(10)
"""
MISSED = """import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import toy


def test_big():
    assert toy.big(100)
"""


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repo with one add-on, toy, its code one comparison and one number."""
    root = tmp_path / "repo"
    here = root / "adapters" / "stdlib" / "toy"
    here.mkdir(parents=True)
    shutil.copy(HERE.parents[2] / "kernel.py", root / "kernel.py")
    (here / "toy.py").write_text(TOY)
    accepted = tmp_path / "accepted.json"
    accepted.write_text("{}")
    monkeypatch.setattr(mu, "ROOT", root)
    monkeypatch.setattr(mu, "STDLIB", root / "adapters" / "stdlib")
    monkeypatch.setattr(mu, "ACCEPTED", accepted)
    return here, accepted


def test_breaks_the_tests_catch_pass(repo, capsys):
    here, _ = repo
    (here / "test_toy.py").write_text(CAUGHT)
    assert mu.run(["toy"], 6) == 0
    assert "toy: 2 of 2 killed" in capsys.readouterr().out


def test_a_break_the_tests_miss_fails_until_accepted_with_a_reason(repo, capsys):
    here, accepted = repo
    (here / "test_toy.py").write_text(MISSED)
    assert mu.run(["toy"], 6) == 2
    out = capsys.readouterr().out
    survivors = [ln.split()[1] for ln in out.splitlines() if "survived" in ln]
    assert survivors and "toy.py:5" in out
    accepted.write_text(json.dumps({"toy": {s: "a reason" for s in survivors}}))
    assert mu.run(["toy"], 6) == 0
    (here / "test_toy.py").write_text(CAUGHT)  # the tests got better
    assert mu.run(["toy"], 6) == 2
    assert "stale" in capsys.readouterr().out


#: two breaks the same size: A = 1 to 2, B = 2 to 3
TWO = "A = 1\nB = 2\n"
#: imports toy through `python -I`, which ignores PYTHONDONTWRITEBYTECODE and
#: writes toy's .pyc anyway. It sets toy.py's mtime to one fixed second first,
#: as two breaks written in the same second would have it, so a cached break
#: is mistaken for the next one every time, not only when the clock allows.
ISOLATED = """import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def test_a_is_one():
    os.utime(HERE / "toy.py", (1_000_000_000, 1_000_000_000))
    code = f"import sys; sys.path.insert(0, {str(HERE)!r}); import toy; assert toy.A == 1"
    assert subprocess.run([sys.executable, "-I", "-c", code]).returncode == 0
"""


def test_a_break_cached_by_a_python_dash_i_test_is_not_run_as_the_next(repo, capsys):
    """Without the copy's __pycache__ cleared after each write, whichever
    break runs second imports the first one's .pyc: B's break would be killed
    by A's, or A's survive as B's."""
    here, _ = repo
    (here / "toy.py").write_text(TWO)
    (here / "test_toy.py").write_text(ISOLATED)
    assert mu.run(["toy"], 6) == 2
    out = capsys.readouterr().out
    assert "toy: 1 of 2 killed" in out
    survivors = [ln for ln in out.splitlines() if "survived" in ln]
    assert len(survivors) == 1 and "toy.py:2  number: 2" in survivors[0]


#: cut into pieces of at most w; its one break, `>` made `<=`, never leaves the
#: loop once the line is empty, and the list grows each pass
ENDLESS = """def wrap(s, w):
    out = []
    while len(s) > w:
        out.append(s[:w])
        s = s[w:]
    return out + [s]
"""
ENDLESS_TEST = """import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import toy


def test_wrap():
    # a line shorter than w first: under the break it is cut to "", which is
    # never long enough to leave the loop
    assert toy.wrap("a", 2) == ["a"]
    assert toy.wrap("abcde", 2) == ["ab", "cd", "e"]
"""


@pytest.mark.skipif(mu.capped(1) is None, reason="no memory limit on this system")
def test_a_break_that_grows_memory_without_end_is_stopped_and_killed(
    repo, capsys, monkeypatch
):
    """Held to MEMORY, the endless break ends at a MemoryError and is killed,
    long before its time is up; unheld, it would fill the machine."""
    here, _ = repo
    (here / "toy.py").write_text(ENDLESS)
    (here / "test_toy.py").write_text(ENDLESS_TEST)
    # a small hold and the usual time: a loaded runner filling a large one
    # slowly would have the break called too slow for CI, and the run fail
    monkeypatch.setattr(mu, "MEMORY", 256 * 1024**2)
    assert mu.run(["toy"], 6) == 0
    assert "toy: 1 of 1 killed" in capsys.readouterr().out


def test_tests_that_cant_run_kill_nothing(repo, capsys):
    here, _ = repo
    (here / "test_toy.py").write_text("import no_such_module\n")
    assert mu.run(["toy"], 6) == 2
    assert "couldn't run" in capsys.readouterr().out


def test_ids_stay_when_lines_move_and_the_repo_is_never_touched(repo):
    here, _ = repo
    (here / "test_toy.py").write_text(CAUGHT)
    before = {m["id"] for m in mu.mutants("toy")}
    (here / "toy.py").write_text("# a comment above\n\n" + TOY)
    assert {m["id"] for m in mu.mutants("toy")} == before
    source = (here / "toy.py").read_text()
    mu.run(["toy"], 6)
    assert (here / "toy.py").read_text() == source


def test_each_kind_of_break():
    src = "x = a == b and c in d\ny = 3\n"
    kinds = {k for k, _ in mu.points(__import__("ast").parse(src))}
    assert kinds == {"compare", "and-or", "number"}
    made = {
        mu.broken(src, i) for i in range(len(mu.points(__import__("ast").parse(src))))
    }
    assert "x = a != b and c in d\ny = 3\n" in made
    assert "x = a == b or c in d\ny = 3\n" in made
    assert "x = a == b and c not in d\ny = 3\n" in made
    assert "x = a == b and c in d\ny = 4\n" in made


TWINS = """def a():
    return 1


def b():
    return 1
"""
ONLY_B = """import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import toy


def test_b():
    assert toy.b() == 1
"""


def test_a_mutant_never_runs_the_last_ones_cached_code(repo, capsys):
    """Breaking a's 1 and then b's 1 makes two files of the same size, often
    in the same second. Python's bytecode cache would serve the second the
    first's code, b's break would pass as a survivor, and the count would
    depend on the clock. Only a's break survives."""
    here, _ = repo
    (here / "toy.py").write_text(TWINS)
    (here / "test_toy.py").write_text(ONLY_B)
    assert mu.run(["toy"], 6) == 2
    out = capsys.readouterr().out
    assert "toy: 1 of 2 killed" in out
    assert out.count("survived") == 1 and "toy.py:2" in out


def test_the_entry_guard_is_never_broken():
    src = 'if __name__ == "__main__":\n    x = a == b\n'
    compares = [n for k, n in mu.points(__import__("ast").parse(src)) if k == "compare"]
    assert len(compares) == 1 and compares[0].left.id == "a"


def test_the_copy_leaves_out_a_demos_life_but_not_an_add_on_named_life():
    demo = mu.ROOT / "demo" / "odile"
    assert mu.skipped(str(demo), ["life", "make_life.py"]) == {"life"}
    assert mu.skipped(str(mu.ROOT / "adapters" / "stdlib"), ["life", "dice"]) == set()
    assert mu.skipped(str(mu.ROOT / "ports"), ["bin", "obj", "src"]) == {"bin", "obj"}


def test_the_path_insert_index_is_never_broken_and_other_ids_keep_theirs(repo):
    here, _ = repo
    code = "import sys\nsys.path.insert(0, 'x')\nA = 0\nB = 0\nC = 0\n"
    (here / "toy.py").write_text(code)
    got = mu.mutants("toy")
    assert [m["code"] for m in got] == ["0", "0", "0"] and {m["line"] for m in got} == {
        3, 4, 5
    }  # fmt: skip
    # the second and third zero are the same ids they had before the insert was skipped
    (here / "toy.py").write_text(code.replace("sys.path.insert(0, 'x')", "pass"))
    assert {m["id"] for m in mu.mutants("toy")} == {m["id"] for m in got} | {
        m["id"] for m in mu.mutants("toy") if m["line"] == 3
    }  # fmt: skip


def test_tests_that_would_pass_the_limit_in_ci_are_too_slow_here():
    """restack's took 257 s here and 549 s in CI, and every pull request's
    mutants-reach timed out on them: that pace is caught here."""
    assert mu.too_slow(257) and not mu.too_slow(65)
    assert mu.too_slow(241) and not mu.too_slow(240)


def test_the_path_insert_index_is_inert_as_scripts_write_it():
    """sys.path.insert(0, str(ROOT)), its second argument no constant: the 0
    is the one left unbroken, read from the call's first argument."""
    tree = mu.ast.parse("import sys\nsys.path.insert(0, str(ROOT))\n")
    (zero,) = mu.inert(tree)
    assert zero.value == 0 and zero.col_offset == 16


@pytest.mark.parametrize("argv", [["list"], ["list", "a", "b"], ["lst", "a"]])
def test_list_takes_one_add_on_and_nothing_else_is_listed(argv):
    got = subprocess.run([sys.executable, str(HERE / "mutants.py"), *argv],
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 2 and "usage" in got.stderr


def test_list_from_the_command_line_names_each_break():
    got = subprocess.run([sys.executable, str(HERE / "mutants.py"), "list", "mutants"],
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0 and "adapters/stdlib/mutants/mutants.py:" in got.stdout
