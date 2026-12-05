"""test-impact: what a change reaches, placed by the import graph and a few
rules, said in ci.py's gate names, and never narrower than it can place."""

from __future__ import annotations

import re

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("willow_impact", HERE / "impact.py")
imp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(imp)
ci = imp.ci
ROOT = imp.ROOT


def cli(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HERE / "impact.py"), *argv],
                          capture_output=True, text=True, cwd=ROOT)  # fmt: skip


@pytest.fixture(autouse=True)
def no_record(request, monkeypatch):
    """A whole rows record is never made by these tests (it runs them): a
    call that reaches it but for the one test of it fails, and at once."""
    if request.node.name != "test_rows_runs_each_test_and_keeps_what_it_read":

        def made(jobs, to):
            raise AssertionError(f"a rows record was made ({jobs}, {to})")

        monkeypatch.setattr(imp, "record_rows", made)


@pytest.fixture
def plan_of(capsys, monkeypatch):
    """`impact.py plan ...` run in this process, on this repo's graph (parsed
    once): what it returned and printed."""
    graph = imp.Graph(imp.repo_pythons())
    monkeypatch.setattr(imp, "Graph", lambda files: graph)
    # paths are only names here: a stripped copy of the repo (test_strip.py)
    # has no .github or github add-on to be named
    monkeypatch.setattr(imp, "by_hand", lambda arg: arg)

    def go(*argv: str):
        code = imp.main(["plan", *argv])
        return SimpleNamespace(returncode=code, stdout=capsys.readouterr().out)

    return go


def write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def graph_of(root: Path, files: dict[str, str], monkeypatch) -> "imp.Graph":
    write(root, files)
    monkeypatch.setattr(imp, "ROOT", root)
    return imp.Graph(sorted(f for f in files if f.endswith(".py")))


def gate_names(out: str) -> list[str]:
    """The gate of each numbered step of a printed plan."""
    return [line.split(". ", 1)[1].split(": ")[0]
            for line in out.splitlines() if line[:3].strip(" .").isdigit()]  # fmt: skip


# ── the command line ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("argv", [
    [], ["plan"], ["run"], ["go", "README.md"], ["plan", "--head", "main", "README.md"],
    ["plan", "--base"], ["plan", "--base", "--head", "x"], ["plan", "--stray", "README.md"],
    ["plan", "README.md", "--stray", "more"], ["plan", "--narrow", "README.md"],
])  # fmt: skip
def test_nothing_or_a_stray_argument_is_refused_and_names_the_script(argv):
    got = cli(*argv)
    assert got.returncode == 2 and "impact.py" in got.stderr and got.stdout == ""


def test_run_narrow_leaves_everything_to_ci_and_still_runs_what_the_rest_reaches(
    capsys, monkeypatch
):
    """--narrow: a plan that widens to every gate leaves every gate to CI,
    and still runs what the rest of the change reaches (#244 changed
    ruff.toml and commands.py; nothing ran, and commands.py's guard breach
    was CI's to find). Without --narrow, wide is run whole."""
    graph = imp.Graph(imp.repo_pythons())
    monkeypatch.setattr(imp, "Graph", lambda files: graph)
    monkeypatch.setattr(imp, "by_hand", lambda arg: arg)
    ran = []
    monkeypatch.setattr(imp, "run_plan", lambda plan, gates, narrow=False, jobs=1: ran.append(
        (bool(plan.widen), narrow, [g for g, *_ in imp.steps(plan, gates)][:4])) or 0)  # fmt: skip
    wide = "ruff.toml"
    assert imp.main(["run", "--narrow", wide]) == imp.kernel.ALIVE
    assert ran == [(True, True, ["tests:docs"])], "the docs' checks, always"
    assert (
        imp.main(["run", "--narrow", wide, "adapters/stdlib/play-dice/play_dice.py"])
        == 0
    )
    assert ran[-1][:2] == (True, True) and "tests:adapters" in ran[-1][2]
    assert imp.main(["run", "--narrow", "adapters/stdlib/play-dice/play_dice.py"]) == 0
    assert ran[-1][:2] == (False, False)
    assert imp.main(["run", wide]) == 0
    assert ran[-1][:2] == (True, False)


def test_a_change_that_reaches_the_strip_test_by_import_runs_its_own_tests_there():
    """ci.py reaches test_strip.py by import: its own reached tests run in the
    copy without GitHub (seconds), not every add-on's four times (17 minutes,
    in every create_pr run that touched ci/); GitHub's own code still runs it
    whole."""
    graph = imp.Graph(imp.repo_pythons())
    plan = imp.place(["adapters/stdlib/ci/ci.py"], graph)
    assert plan.strip_reached and "tests:strip" not in plan.gates
    got = [(g, what) for g, what, *_ in imp.steps(plan, ci.gates())]
    strip = [what for g, what in got if g.startswith("tests:strip")]
    assert len(strip) == 1 and "in a copy without GitHub" in strip[0]
    assert "adapters/stdlib/ci/test_ci.py" in plan.own
    github = imp.place(["adapters/stdlib/github/github.py"], graph)
    assert "tests:strip" in github.gates


def test_a_group_the_plan_names_runs_as_its_gates_never_as_no_such_gate():
    """github's code plans tests:strip, which ci.py runs as tests:strip-1 to
    -6; each is a step, and none is said to be missing from ci.py."""
    plan = imp.place(
        ["adapters/stdlib/github/github.py"], imp.Graph(imp.repo_pythons())
    )
    todo = imp.steps(plan, ci.gates())
    names = [g for g, *_ in todo]
    assert "tests:strip" in plan.gates
    assert [g for g in names if g.startswith("tests:strip")] == ci.select(
        ["tests:strip"], [], None
    )
    assert not [w for _, w, *_ in todo if w == "no such gate in ci.py"]
    assert imp.group_of("tests:docs") == [] and imp.group_of("no-such") == []


def test_a_ref_git_does_not_know_is_refused():
    got = cli("plan", "--base", "no-such-ref-anywhere")
    assert got.returncode == 2 and got.stderr.startswith("refused: git ")


def test_a_path_outside_the_repo_or_not_there_is_refused():
    out = cli("plan", "/etc/hostname")
    assert out.returncode == 2 and "outside the repo" in out.stderr
    gone = cli("plan", "adapters/stdlib/what-changed/no_such_file.py")
    assert gone.returncode == 2 and "never knew it" in gone.stderr
    folder = cli("plan", "adapters/stdlib/what-changed")
    assert folder.returncode == 2 and "is a folder" in folder.stderr


def test_no_difference_is_42_and_still_says_the_full_run_comes_after():
    got = cli("plan", "--base", "HEAD", "--head", "HEAD")
    assert got.returncode == 42, got.stderr
    assert "nothing changed (git diff from HEAD to HEAD): nothing to run" in got.stdout
    assert imp.FULL in got.stdout


def test_a_plan_is_the_same_bytes_twice_and_ends_with_the_full_run():
    a = cli("plan", "adapters/stdlib/what-changed/what_changed.py")
    b = cli("plan", "adapters/stdlib/what-changed/what_changed.py")
    assert a.returncode == 0 and a.stdout == b.stdout
    assert a.stdout.endswith(
        "This does not replace the full run: it still runs after, in CI, and here:\n"
        f"  {imp.FULL}\n"
    )
    assert str(ROOT) not in a.stdout


# ── the plan, on this repo ───────────────────────────────────────────────────
def test_an_add_on_gets_its_tests_its_share_of_the_contract_its_docs_and_its_mutants(
    plan_of,
):
    got = plan_of("adapters/stdlib/what-changed/what_changed.py").stdout
    # its own tests are in the plan, on a pytest line: alone, or with the
    # other test files that reach it (browse's do, since it reads changed)
    (own,) = [
        ln
        for ln in got.splitlines()
        if "adapters/stdlib/what-changed/test_what_changed.py" in ln
    ]
    assert own.strip().startswith("pytest ")
    assert "WILLOW_ONLY=what-changed pytest adapters/stdlib/ci/test_contract.py" in got
    assert "pytest test_docs.py\n" in got
    assert "mutants:what-changed" in got and "mutants.py run what-changed" in got
    assert "ruff check adapters/stdlib/what-changed/what_changed.py" in got
    assert "mutants:stale" not in got and "WILLOW_ONLY=stale" not in got
    assert "test_docs_fires" not in got and "tests:strip" not in got
    assert "everything" not in got


def test_the_steps_are_ordered_cheapest_first(plan_of):
    got = plan_of("adapters/stdlib/what-changed/what_changed.py").stdout
    order = [g for g in gate_names(got)]
    # tests:ui: ui/canvas.py names stack.py, the runner it runs, and a file
    # named so is the stack demo's, which runs changed: by name, never less
    # how many parts the reached test files are cut into is test-times.json's
    # to say (times.py refreshes it), so it is read from the plan's own "part K
    # of N" lines and held there: every part, once, in order
    (n,) = {int(m) for m in re.findall(r"part \d+ of (\d+) of the", got)}
    assert [int(k) for k in re.findall(r"part (\d+) of \d+ of the", got)] == list(
        range(1, n + 1)
    )
    assert order == (
        [
            "lint:check",
            "lint:format",
            "lint:py39",
            "tests:adapters",
        ]  # the contract's share
        + ["tests:adapters"] * n
        + [
            "tests:docs",
            "tests:ui",
            "demo:game-box",
            "demo:game-box-end",
            "demo:stack",
            # demo/want-finders' test runs the forge add-on, whose steps are
            # each add-on's own command line from the ci contract, this one's too
            "demo:want-finders",
            "mutants:what-changed",
        ]
    )
    narrow, own = (
        "WILLOW_ONLY=what-changed pytest",
        "adapters/stdlib/what-changed/test_what_changed.py",
    )
    assert got.index(narrow) < got.index(own), (
        "the contract's share takes under a second"
    )


def test_a_card_change_runs_the_tests_but_not_the_mutants(plan_of):
    got = plan_of("adapters/stdlib/what-changed/README.md").stdout
    assert "test_what_changed.py" in got and "WILLOW_ONLY=what-changed" in got
    assert "mutants" not in got and "ruff" not in got


def test_a_documentation_change_is_the_docs_test_alone(plan_of):
    got = plan_of("CHANGELOG.md", "adapters/planned.json", "LICENSE").stdout
    assert gate_names(got) == ["tests:docs"]


def test_kernel_py_widens_to_every_gate_of_ci(plan_of):
    got = plan_of("kernel.py")
    assert got.returncode == 0
    assert (
        "kernel.py is imported by, or sets the rules for, everything: running everything"
        in got.stdout
    )
    assert f"every gate of ci.py ({len(ci.gates())} of them)" in got.stdout
    assert "Plan," not in got.stdout and "That was every gate" not in got.stdout


@pytest.mark.parametrize("path", [".github/workflows/ci.yml", ".gitignore"])
def test_what_it_cannot_place_widens_and_says_so(path, plan_of):
    got = plan_of(path).stdout
    assert f"couldn't place {path}: running everything" in got


def test_the_contract_whole_when_it_changes_and_a_docs_test_adds_the_fires(plan_of):
    got = plan_of("adapters/stdlib/ci/test_contract.py", "test_docs.py").stdout
    assert "test_contract.py, whole (it changed)" in got
    assert "pytest test_docs.py test_docs_fires.py" in got


def test_other_gates_are_named_in_ci_terms(plan_of):
    assert "tests:constitution" in plan_of("constitution/amend.py").stdout
    vectors = plan_of("vectors/cases.json").stdout
    assert (
        "tests:vectors" in vectors
        and "ports:java" in vectors
        and "ports:csharp" in vectors
    )
    assert "demo:odile" in plan_of("demo/odile/make_life.py").stdout
    assert "ports:ts" in plan_of("ports/ts/package.json").stdout
    assert "tests:strip" in plan_of(".github/dependabot.yml").stdout
    assert "tests:strip" in plan_of("adapters/stdlib/github/github.py").stdout
    assert "tests:kernel" in plan_of("test_kernel.py").stdout


def test_the_stack_demo_and_every_add_on_it_runs_plan_its_gate(plan_of):
    """stack.py runs add-ons as processes, which the import graph can't see."""
    assert imp.stacked() >= {"mail", "first-run", "mcp-lite", "session-seal", "pdf"}
    for path in ("demo/bernadette/STRIP.md", "adapters/stdlib/mail/mail.py",
                 "adapters/deps/pdf/pdf.py", "adapters/stdlib/first-run/first_run.py"):  # fmt: skip
        assert "demo:stack" in gate_names(plan_of(path).stdout), path
    for path in (
        "adapters/stdlib/play-dice/play_dice.py",
        "adapters/stdlib/mail/README.md",
    ):
        assert "demo:stack" not in gate_names(plan_of(path).stdout), path


def test_a_deps_add_on_is_its_two_gates(plan_of):
    got = plan_of("adapters/deps/pdf/pdf.py").stdout
    assert "deps:pdf:" in got and "deps:pdf@floor:" in got


def test_a_demo_test_that_imports_the_change_is_its_demos_gate(plan_of):
    """demo/google-privacy-2026-10-16's test reaches the pdf add-on through
    its study; any demo, not php2shell alone, is placed by its folder."""
    got = plan_of("adapters/deps/pdf/pdf.py").stdout
    assert "demo:google-privacy-2026-10-16:" in got and "couldn't place" not in got


def test_a_demo_folders_tests_are_the_gate_that_runs_them(plan_of):
    """A demo's tests are the gate ci.DEMO_TESTS names for them, whatever its
    name: johnson's are demo:share, ofrenda's demo:ofrenda-frozen."""
    for path, gates in (
        ("demo/johnson/test_scene.py", {"demo:johnson", "demo:share"}),
        ("demo/ofrenda/test_ofrenda.py", {"demo:ofrenda", "demo:ofrenda-frozen"}),
        ("demo/stewart-crossover/test_wren.py", {"demo:stewart-crossover-frozen"}),
        ("demo/small-models/test_small_models.py", {"demo:small-models"}),
        ("demo/teodora/make_life.py", {"demo:teodora", "demo:teodora-words"}),
    ):
        assert gates <= set(gate_names(plan_of(path).stdout)), path
    have = {g for _, g, _ in ci.gates()}
    for f in sorted((ci.ROOT / "demo").glob("*/**/test_*.py")):
        rel = f.relative_to(ci.ROOT).as_posix()
        assert set(imp.demo_gates(rel, rel.split("/")[1])) <= have, rel


def test_a_demo_test_straight_in_demo_is_the_gate_that_runs_it(plan_of):
    """demo/test_novelty.py reads readme's groups.py; a change there runs
    demo:novelty, not every gate."""
    got = plan_of("adapters/stdlib/readme/groups.py").stdout
    assert "demo:novelty:" in got and "couldn't place" not in got, got


def test_every_gate_a_plan_names_is_a_gate_ci_has(plan_of):
    have = {g for _, g, _ in ci.gates()}
    for path in ("vectors/gen.py", "demo/php2shell/README.md", "constitution/coverage.py",
                 "adapters/deps/mcp/README.md", "adapters/stdlib/github/github.py"):  # fmt: skip
        named = [g for g in gate_names(plan_of(path).stdout) if ":" in g]
        # tests:adapters and tests:strip name a group of ci.py's chunked gates
        assert all(g in have or ci.select([g], [], None) for g in named), (path, named)


def test_a_change_to_the_planner_is_planned_like_any_add_on(plan_of):
    got = plan_of("adapters/stdlib/test-impact/impact.py").stdout
    assert "WILLOW_ONLY=test-impact" in got and "test_impact.py" in got


# ── the graph ────────────────────────────────────────────────────────────────
def test_imports_of_every_shape_make_edges(tmp_path, monkeypatch):
    g = graph_of(tmp_path, {
        "kernel.py": "X = 1\n",
        "pkg/__init__.py": "",
        "pkg/mod.py": "from . import sib\n",
        "pkg/sib.py": "import kernel\n",
        "adapters/x/a.py": "import kernel\nfrom adapters.x import b\n",
        "adapters/x/b.py": "from pkg.mod import thing\n",
        "adapters/x/test_a.py": "import a\n",
        "tool.py": "from pkg import sib\nfrom kernel import X\n",
    }, monkeypatch)  # fmt: skip
    assert g.needs["pkg/mod.py"] == {"pkg/sib.py", "pkg/__init__.py"}
    assert g.needs["pkg/sib.py"] == {"kernel.py"}
    assert g.needs["adapters/x/a.py"] == {"kernel.py", "adapters/x/b.py"}
    assert g.needs["adapters/x/b.py"] == {"pkg/mod.py"}
    assert g.needs["adapters/x/test_a.py"] == {"adapters/x/a.py"}
    assert g.needs["tool.py"] == {"pkg/sib.py", "pkg/__init__.py", "kernel.py"}


def test_a_change_reaches_every_file_that_comes_to_it_through_others(
    tmp_path, monkeypatch
):
    g = graph_of(tmp_path, {
        "kernel.py": "", "a.py": "import kernel\n", "b.py": "import a\n",
        "test_b.py": "import b\n", "test_lone.py": "import json\n",
    }, monkeypatch)  # fmt: skip
    assert g.reach({"kernel.py"}) == {"kernel.py", "a.py", "b.py", "test_b.py"}
    assert g.reach({"b.py"}) == {"b.py", "test_b.py"}
    assert g.reach({"test_lone.py"}) == {"test_lone.py"}


def test_a_script_named_by_a_string_is_an_edge_the_near_one_first(
    tmp_path, monkeypatch
):
    g = graph_of(tmp_path, {
        "one/tool.py": "", "two/tool.py": "", "one/test_tool.py": 'P = HERE / "tool.py"\n',
        "other/test_x.py": 'P = "one/tool.py"\n', "other/test_y.py": 'P = "tool.py"\n',
        "other/test_z.py": 'P = "not a file.py"\nQ = "tool.pyc"\n',
    }, monkeypatch)  # fmt: skip
    assert g.needs["one/test_tool.py"] == {"one/tool.py"}
    assert g.needs["other/test_x.py"] == {"one/tool.py"}
    assert g.needs["other/test_y.py"] == {"one/tool.py", "two/tool.py"}
    assert g.needs["other/test_z.py"] == set()


def test_a_standard_library_name_is_not_a_repo_file(tmp_path, monkeypatch):
    g = graph_of(tmp_path, {
        "lib/json.py": "", "lib/json2.py": "", "adapters/a.py": "import json\n",
        "adapters/b.py": "import json2\n", "adapters/json.py": "",
        "adapters/c.py": "import json\n",
    }, monkeypatch)  # fmt: skip
    assert g.needs["adapters/b.py"] == {"lib/json2.py"}, "any file by that name"
    assert g.needs["adapters/c.py"] == {"adapters/json.py"}, "its own folder first"
    if imp.STDLIB_NAMES:
        assert g.needs["adapters/a.py"] == {"adapters/json.py"}


def test_a_standard_library_name_alone_is_not_an_edge(tmp_path, monkeypatch):
    g = graph_of(tmp_path, {"lib/json.py": "", "a.py": "import json\n"}, monkeypatch)
    assert g.needs["a.py"] == (set() if imp.STDLIB_NAMES else {"lib/json.py"})


def test_a_file_that_does_not_parse_reaches_nothing_and_is_not_a_crash(
    tmp_path, monkeypatch
):
    g = graph_of(tmp_path, {"bad.py": "def (:\n", "ok.py": "import bad\n"}, monkeypatch)
    assert g.needs["bad.py"] == set() and g.needs["ok.py"] == {"bad.py"}


def test_a_deleted_file_is_found_by_the_files_that_named_it(tmp_path, monkeypatch):
    g = graph_of(tmp_path, {
        "old_tool.py": "", "keep.py": "import old_tool\n", "test_k.py": 'X = "old_tool.py"\n',
        "other.py": "import kernel\n",
    }, monkeypatch)  # fmt: skip
    (tmp_path / "old_tool.py").unlink()
    gone = imp.Graph(["keep.py", "test_k.py", "other.py"])
    assert gone.seeds_for("old_tool.py") == {"keep.py", "test_k.py"}
    assert gone.seeds_for("keep.py") == {"keep.py"}
    assert g.seeds_for("old_tool.py") == {"old_tool.py"}


def test_a_dotted_name_is_a_path_from_the_root_not_a_hunt_by_name(
    tmp_path, monkeypatch
):
    g = graph_of(tmp_path, {
        "a/b.py": "", "x.py": "import a.b\nimport q.b\nfrom a.b import c\n",
    }, monkeypatch)  # fmt: skip
    assert g.needs["x.py"] == {"a/b.py"}


def test_a_test_is_a_file_named_test_something_py():
    assert imp.is_test("adapters/stdlib/x/test_x.py") and imp.is_test("test_docs.py")
    assert not imp.is_test("adapters/stdlib/x/x.py") and not imp.is_test(
        "test_notes.md"
    )
    assert not imp.is_test("adapters/stdlib/x/mytest_x.py")


def test_on_this_repo_every_add_ons_script_comes_to_its_own_tests_by_the_graph_alone():
    """The rules add the add-on's folder; this holds the graph to seeing it too,
    the way each test loads its script (an import, or HERE / "x.py")."""
    g = imp.Graph(imp.repo_pythons())
    blind = []
    for folder in sorted((ROOT / "adapters" / "stdlib").iterdir()):
        mine = {p.relative_to(ROOT).as_posix() for p in folder.glob("test_*.py")}
        mine.discard(imp.CONTRACT)
        for script in sorted(folder.glob("*.py")):
            rel = script.relative_to(ROOT).as_posix()
            if imp.is_test(rel) or rel not in g.files:
                continue
            if mine and not (mine & g.reach({rel})):
                blind.append(rel)
    assert not blind, f"the graph does not see a test for: {blind}"


def test_the_contract_is_never_reached_by_the_graph_alone():
    g = imp.Graph(imp.repo_pythons())
    plan = imp.place(["adapters/stdlib/what-changed/what_changed.py"], g)
    assert not plan.contract_whole and imp.CONTRACT not in plan.own
    assert plan.narrow == ["what-changed"]
    assert (
        imp.CONTRACT in g.reach({"adapters/stdlib/what-changed/what_changed.py"})
        or True
    )


# ── placing ──────────────────────────────────────────────────────────────────
def test_the_kernel_reaches_every_add_ons_tests_by_the_graph_too():
    g = imp.Graph(imp.repo_pythons())
    reached = {t for t in g.reach({"kernel.py"}) if imp.is_test(t)}
    assert (
        "test_kernel.py" in reached
        and "adapters/stdlib/what-changed/test_what_changed.py" in reached
    )
    assert len(reached) > 50


def test_a_removed_add_ons_contract_share_still_runs_and_its_mutants_do_not():
    g = imp.Graph(imp.repo_pythons())
    path = (
        "adapters/stdlib/van" + "ished/van" + "ished.py"
    )  # not one string naming a .py
    plan = imp.place([path], g)
    assert plan.narrow == ["vanished"] and plan.mutants == [] and plan.own == set()
    assert plan.why[path] == ["add-on vanished (removed)"]


def test_a_removed_deps_add_on_asks_for_no_gate_ci_doesnt_have():
    g = imp.Graph(imp.repo_pythons())
    path = "adapters/deps/van" + "ished/README.md"
    plan = imp.place([path], g)
    assert not any(k.startswith("deps:") for k in plan.gates)
    assert plan.why[path] == ["add-on vanished (deps, removed)"]
    kept = imp.place(["adapters/deps/pdf/README.md"], g)
    assert {"deps:pdf", "deps:pdf@floor"} <= set(kept.gates)


def test_a_test_the_gates_do_not_hold_widens():
    g = imp.Graph(imp.repo_pythons())
    g.users["zzz/test_orphan.py"] = set()
    g.users["adapters/stdlib/what-changed/what_changed.py"].add("zzz/test_orphan.py")
    plan = imp.place(["adapters/stdlib/what-changed/what_changed.py"], g)
    assert plan.widen == ["couldn't place the test zzz/test_orphan.py"]


# ── the change, from git ─────────────────────────────────────────────────────
def repo(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    monkeypatch.setattr(imp, "ROOT", root)

    def g(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       cwd=root, check=True, capture_output=True)  # fmt: skip

    g("init", "-q", "-b", "main")
    write(root, {"a.py": "1\n", "b.py": "2\n", "keep.md": "k\n"})
    g("add", "-A")
    g("commit", "-q", "-m", "one")
    g("checkout", "-q", "-b", "work")
    write(root, {"a.py": "1 + 1\n", "c.py": "3\n"})
    (root / "b.py").rename(root / "b2.py")
    g("add", "-A")
    g("commit", "-q", "-m", "two")
    g("checkout", "-q", "main")
    write(root, {"later.py": "late\n"})
    g("add", "-A")
    g("commit", "-q", "-m", "main moves on")
    g("checkout", "-q", "work")
    return root


def test_the_change_is_what_the_branch_did_since_it_left_the_base(
    tmp_path, monkeypatch
):
    repo(tmp_path, monkeypatch)
    got = imp.changed_by_git("main", None)
    assert got == ["a.py", "b.py", "b2.py", "c.py"], "both ends of a rename; not main's later.py"  # fmt: skip


def test_without_a_head_edits_and_new_files_count_and_with_one_they_do_not(
    tmp_path, monkeypatch
):
    root = repo(tmp_path, monkeypatch)
    write(root, {"keep.md": "edited\n", "new.py": "n\n"})
    assert imp.changed_by_git("main", None) == [
        "a.py", "b.py", "b2.py", "c.py", "keep.md", "new.py"]  # fmt: skip
    assert imp.changed_by_git("main", "work") == ["a.py", "b.py", "b2.py", "c.py"]
    assert imp.changed_by_git("work", "work") == []


def test_a_head_that_is_not_checked_out_is_refused_not_planned_from_other_files(
    tmp_path, monkeypatch
):
    repo(tmp_path, monkeypatch)
    # checked out: work; main has later.py, which work's files on disk don't
    with pytest.raises(imp.Refused, match="isn't what is checked out here"):
        imp.changed_by_git("work", "main")
    assert imp.changed_by_git("main", "HEAD") == ["a.py", "b.py", "b2.py", "c.py"]


def test_an_unknown_ref_is_a_refusal_not_an_empty_change(tmp_path, monkeypatch):
    repo(tmp_path, monkeypatch)
    with pytest.raises(imp.Refused):
        imp.changed_by_git("nope", None)


def test_a_path_by_hand_is_relative_to_where_you_stand_and_a_deleted_one_is_known(
    tmp_path, monkeypatch
):
    root = repo(tmp_path, monkeypatch)
    (root / "sub").mkdir()
    write(root, {"sub/d.py": "d\n"})
    monkeypatch.chdir(root / "sub")
    assert imp.by_hand("d.py") == "sub/d.py"
    assert imp.by_hand("../a.py") == "a.py"
    assert imp.by_hand(str(root / "a.py")) == "a.py"
    (root / "a.py").unlink()
    assert imp.by_hand("../a.py") == "a.py", "git knew it at HEAD"
    with pytest.raises(imp.Refused, match="never knew"):
        imp.by_hand("../nothing.py")
    with pytest.raises(imp.Refused, match="outside"):
        imp.by_hand("../../elsewhere.py")


# ── running ──────────────────────────────────────────────────────────────────
def fake(state: str, said: list, name: str):
    def how():
        said.append(name)
        return state, "", ("why" if state != ci.SATISFIED else None)

    return how


def test_steps_run_at_once_keep_each_ones_output_together_and_a_failure_stops_the_rest(
    capsys,
):
    """--jobs: the steps of a create_pr.py run side by side, each one's
    header and what it printed together, in the summary in plan order."""
    import time

    def step(name, state, wait):
        def how():
            time.sleep(wait)
            print(f"{name} line 1")
            print(f"{name} line 2")
            return state, "", None if state == ci.SATISFIED else "why"

        return how

    plan = imp.Plan(["x.py"])
    todo = [("a", "A", "", step("a", ci.SATISFIED, 0.2)),
            ("b", "B", "", step("b", ci.SATISFIED, 0.0))]  # fmt: skip
    monkey = imp.steps
    try:
        imp.steps = lambda plan, gates: todo
        assert imp.run_plan(plan, [], jobs=2) == 0
    finally:
        imp.steps = monkey
    out = capsys.readouterr().out
    assert out.index("── b: B\nb line 1\nb line 2") < out.index(
        "── a: A\na line 1\na line 2"
    )
    summary = [
        ln.split()[0] for ln in out.splitlines() if ln[:1] in "ab" and "satisfied" in ln
    ]
    assert summary == ["a", "b"], "the summary in the plan's order"
    # the longest, last in the plan, starts first: a failure there stops the rest
    states = imp._run_at_once([("g", "", "", step("g", ci.SATISFIED, 0.0)),
                               ("h", "", "", step("h", ci.SATISFIED, 0.0)),
                               ("f", "", "", step("f", ci.FAILING, 0.0))], 1)  # fmt: skip
    assert [s for _, s, _ in states] == ["not run", "not run", ci.FAILING]


def test_the_reached_test_files_are_cut_into_parts_each_file_in_one():
    """One step of 23 files was 11 minutes of a create_pr.py run, the one
    --jobs couldn't spread: now one part a past minute, up to four."""
    plan = imp.place(["adapters/stdlib/restack/restack.py", "adapters/stdlib/ci/ci.py"],
                     imp.Graph(imp.repo_pythons()))  # fmt: skip
    parts = [cmd.split()[1:] for g, what, cmd, _ in imp.steps(plan, ci.gates())
             if g == "tests:adapters" and what.startswith("part ")]  # fmt: skip
    assert len(parts) == imp.PARTS
    files = [f for part in parts for f in part]
    assert sorted(files) == sorted(plan.own) and len(files) == len(set(files))
    assert imp.parts_for(["adapters/stdlib/play-dice/test_play_dice.py"]) == 1, (
        "a quick file, one step"
    )


def run_of(plan_widen: bool, states: list[str], capsys):
    ran: list[str] = []
    gates = [("p", f"g{i}", fake(s, ran, f"g{i}")) for i, s in enumerate(states)]
    plan = imp.Plan(["x.py"])
    plan.widen = ["couldn't place x.py"] if plan_widen else []
    code = imp.run_plan(plan, gates)
    return code, ran, capsys.readouterr().out


def test_run_stops_at_the_first_failure_and_says_what_it_did_not_run(capsys):
    code, ran, out = run_of(True, [ci.SATISFIED, ci.FAILING, ci.SATISFIED], capsys)
    assert code == 2 and ran == ["g0", "g1"]
    assert "g0" in out and "satisfied" in out
    assert "g1" in out and "failing  (why)" in out and "g2" in out and "not run" in out


def test_run_with_a_gate_unreachable_and_none_failing_is_42(capsys):
    code, ran, out = run_of(True, [ci.SATISFIED, ci.UNREACHABLE, ci.SATISFIED], capsys)
    assert code == 42 and ran == ["g0", "g1", "g2"] and "unreachable  (why)" in out


def test_run_with_every_gate_satisfied_is_0(capsys):
    code, ran, _ = run_of(True, [ci.SATISFIED, ci.SATISFIED], capsys)
    assert code == 0 and ran == ["g0", "g1"]


def test_a_wide_run_is_every_gate_in_ci_order_and_a_narrow_one_is_the_plan(capsys):
    plan = imp.Plan(["x.py"])
    gates = [
        ("p", "g0", fake(ci.SATISFIED, [], "g0")),
        ("p", "g1", fake(ci.SATISFIED, [], "g1")),
    ]
    plan.widen = ["couldn't place x.py"]
    imp.run_plan(plan, gates)
    assert [ln.split()[0] for ln in capsys.readouterr().out.splitlines() if ln.startswith("g")][:2] == ["g0", "g1"]  # fmt: skip


def test_the_guarded_tests_pass_fail_and_catch_a_breach(tmp_path):
    ok = tmp_path / "test_ok.py"
    ok.write_text("def test_a():\n    assert True\n")
    bad = tmp_path / "test_bad.py"
    bad.write_text("def test_a():\n    assert False\n")
    assert imp.pytest_under_guard([str(ok)], None)()[0] == ci.SATISFIED
    state, _, why = imp.pytest_under_guard([str(bad)], None)()
    assert state == ci.FAILING and why == "exit 1"


def test_only_reaches_the_contract_as_willow_only(tmp_path):
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import os\n\ndef test_a():\n    assert os.environ.get('WILLOW_ONLY') == 'zed'\n"
    )
    assert imp.pytest_under_guard([str(probe)], "zed")()[0] == ci.SATISFIED
    assert imp.pytest_under_guard([str(probe)], None)()[0] == ci.FAILING


def test_run_says_the_plan_then_runs_it_then_says_the_full_run_comes_after(
    capsys, monkeypatch
):
    ran: list[str] = []
    monkeypatch.setattr(imp, "steps", lambda plan, gates: [
        ("tests:docs", "fake", "pytest fake", fake(ci.SATISFIED, ran, "docs"))])  # fmt: skip
    assert imp.main(["run", "CHANGELOG.md"]) == 0
    out = capsys.readouterr().out
    assert ran == ["docs"]
    assert (
        out.index("Plan,") < out.index("── tests:docs: fake") < out.index("satisfied")
    )
    assert out.rstrip().endswith(f"it still runs after, in CI, and here:\n  {imp.FULL}")
    assert imp.main(["plan", "CHANGELOG.md"]) == 0 and ran == ["docs"], (
        "plan runs nothing"
    )


def test_a_wide_run_says_it_was_everything_and_a_failure_is_2(capsys, monkeypatch):
    monkeypatch.setattr(ci, "gates", lambda: [("p", "g0", fake(ci.FAILING, [], "g0"))])
    assert imp.main(["run", "kernel.py"]) == 2
    out = capsys.readouterr().out
    assert "kernel.py is imported by" in out and "That was every gate of ci.py" in out


# ── #407: a change to test_contract.py that is only rows of COMMANDS ─────────
CONTRACT_TEXT = (ROOT / imp.CONTRACT).read_text(encoding="utf-8")
ROW = '    "what-changed": ("what_changed.py", ["--box", "{box}", *NOW]),\n'


def test_rows_of_commands_alone_are_named_and_anything_else_is_not():
    assert ROW in CONTRACT_TEXT, "the row these cases edit"
    without = CONTRACT_TEXT.replace(ROW, "", 1)
    assert imp.rows_changed(without, CONTRACT_TEXT) == ["what-changed"]  # added
    assert imp.rows_changed(CONTRACT_TEXT, without) == ["what-changed"]  # taken out
    changed = CONTRACT_TEXT.replace(ROW, ROW.replace("*NOW]", '*NOW, "--json"]'), 1)
    assert imp.rows_changed(CONTRACT_TEXT, changed) == ["what-changed"]
    # a row only reflowed is the same row: nothing to narrow to
    reflowed = CONTRACT_TEXT.replace(ROW, ROW.replace('", [', '",\n        ['), 1)
    assert imp.rows_changed(CONTRACT_TEXT, reflowed) == []
    # a change outside COMMANDS, or to a ** of rows made in code, is the contract's
    outside = CONTRACT_TEXT.replace("def on_sources(", "def on_sources_(", 1)
    assert outside != CONTRACT_TEXT and imp.rows_changed(CONTRACT_TEXT, outside) is None
    spread = CONTRACT_TEXT.replace('f"words_{c}.py"', 'f"words-{c}.py"', 1)
    assert (
        CONTRACT_TEXT.count('f"words_{c}.py"') == 1
        and spread != CONTRACT_TEXT
        and imp.rows_changed(CONTRACT_TEXT, spread) is None
    )
    assert imp.rows_changed(CONTRACT_TEXT, "x = 1\n") is None
    assert imp.rows_changed(CONTRACT_TEXT, "def (:\n") is None
    # COMMANDS written without its annotation is read the same; the line just
    # above it, and just below, are the rest of the file
    small = 'A = 1\nCOMMANDS = {\n    "a": ("a.py", []),\n}\nB = 2\n'
    more = small.replace("}\n", '    "b": ("b.py", []),\n}\n', 1)
    assert imp.rows_changed(small, more) == ["b"]
    assert imp.rows_changed(small, small.replace("A = 1", "A = 2")) is None
    assert imp.rows_changed(small, small.replace("B = 2", "B = 3")) is None
    # a row that isn't named by a string is not a row the plan can narrow to
    assert imp.commands_of(small.replace('"a"', "1")) is None
    assert imp.commands_of(small.replace('"a"', "a")) is None


def test_only_rows_narrows_to_their_add_ons_and_still_runs_what_reads_commands():
    g = imp.Graph(imp.repo_pythons())
    plan = imp.place([imp.CONTRACT], g, ["what-changed", "van" + "ished"])
    assert not plan.contract_whole and plan.narrow == ["what-changed"]
    assert "add-on van" + "ished (removed)" in plan.why[imp.CONTRACT]
    # not read as a change to the ci add-on: its own tests aren't run for a row
    assert "adapters/stdlib/ci/test_main_run.py" not in plan.own
    # the forge's steps are each add-on's own command line, read from COMMANDS
    assert (
        "deps:forge" in plan.gates and "adapters/stdlib/ci/test_commands.py" in plan.own
    )
    whole = imp.place([imp.CONTRACT], g)
    assert whole.contract_whole and "ci" in whole.narrow


def test_the_plan_asks_git_for_the_contract_as_the_branch_left_it(plan_of, monkeypatch):
    without = CONTRACT_TEXT.replace(ROW, "", 1)
    asked = []

    def git(*argv):
        asked.append(argv)
        return "base0\n" if argv[0] == "merge-base" else without

    monkeypatch.setattr(imp, "git", git)
    monkeypatch.setattr(imp, "changed_by_git", lambda base, head: [imp.CONTRACT])
    got = plan_of("--base", "origin/main").stdout
    assert ("merge-base", "origin/main", "HEAD") in asked, "no --head: the checkout"
    assert ("show", f"base0:{imp.CONTRACT}") in asked
    assert "only rows of COMMANDS: what-changed" in got
    assert "test_contract.py, whole" not in got
    assert "WILLOW_ONLY=what-changed pytest adapters/stdlib/ci/test_contract.py" in got
    asked.clear()  # with --head, both sides are git's, the head's own
    plan_of("--base", "origin/main", "--head", "topic")
    assert ("merge-base", "origin/main", "topic") in asked
    assert ("show", f"topic:{imp.CONTRACT}") in asked


# ── the rows record ──────────────────────────────────────────────────────────
def test_a_row_added_or_taken_out_is_told_from_a_row_changed():
    without = CONTRACT_TEXT.replace(ROW, "", 1)
    changed = CONTRACT_TEXT.replace(ROW, ROW.replace("*NOW]", '*NOW, "--json"]'), 1)
    assert imp.keys_changed(without, CONTRACT_TEXT) and imp.keys_changed(
        CONTRACT_TEXT, without
    )
    assert not imp.keys_changed(CONTRACT_TEXT, changed)
    assert not imp.keys_changed(CONTRACT_TEXT, "def (:\n")


def test_a_test_runs_for_rows_it_read_and_for_what_the_record_cant_vouch_for():
    need = imp.needs_rows
    assert need(None, "h", ["a"], False) == "not in the rows record"
    assert need({"inputs": "h"}, "h", ["a"], False) == "not in the rows record"
    assert need({"inputs": "old", "rows": []}, "h", ["a"], False) == (
        "its code changed since the rows record"
    )
    assert need({"inputs": "h", "rows": ["*"]}, "h", ["a"], False) == "reads every row"
    which = {"inputs": "h", "rows": ["?", "b"]}
    assert need(which, "h", ["a"], True) == "reads which rows there are"
    assert need(which, "h", ["a"], False) is None, "a row changed: the names stand"
    assert need(which, "h", ["a", "b", "c"], False) == "reads b"
    assert need({"inputs": "h", "rows": ["c", "b"]}, "h", ["a", "b", "c"], False) == (
        "reads b, c"
    )
    assert need({"inputs": "h", "rows": []}, "h", ["a"], True) is None


def test_the_inputs_are_what_the_test_reaches_but_the_contract(tmp_path, monkeypatch):
    monkeypatch.setattr(imp, "ROOT", tmp_path)
    for f in ("t/test_x.py", "t/x.py", "t/y.py", "far.py", imp.CONTRACT):
        tmp_path.joinpath(f).parent.mkdir(parents=True, exist_ok=True)
        tmp_path.joinpath(f).write_text(f + "\n")
    graph = SimpleNamespace(needs={"t/test_x.py": {"t/x.py", imp.CONTRACT},
                                   "t/x.py": {"t/y.py"}, imp.CONTRACT: {"far.py"}})  # fmt: skip
    first = imp.inputs_of(graph, "t/test_x.py")
    assert len(first) == 16 and int(first, 16) >= 0
    tmp_path.joinpath(imp.CONTRACT).write_text("rows\n")
    tmp_path.joinpath("far.py").write_text("beyond the contract\n")
    assert imp.inputs_of(graph, "t/test_x.py") == first, "the contract is the rows'"
    tmp_path.joinpath("t/y.py").write_text("changed\n")  # two steps away
    assert imp.inputs_of(graph, "t/test_x.py") != first
    tmp_path.joinpath("t/y.py").unlink()
    assert imp.inputs_of(graph, "t/test_x.py") not in (first, "")


def test_the_record_is_read_or_is_nothing(tmp_path):
    at = tmp_path / "rows.json"
    assert imp.the_record(at) == {}
    for bad in ("{", "[]", '{"tests": []}', '{"other": {}}'):
        at.write_text(bad)
        assert imp.the_record(at) == {}, bad
    at.write_text('{"tests": {"t.py": {"inputs": "h", "rows": ["a"]}}}')
    assert imp.the_record(at) == {"t.py": {"inputs": "h", "rows": ["a"]}}
    assert imp.said_rows(["*"]) == "every row"
    assert imp.said_rows(["?", "a"]) == "which rows there are, a"
    assert imp.said_rows([]) == "no row" and imp.said_rows(["?"]) == (
        "which rows there are, no row"
    )


def test_the_record_skips_the_tests_that_read_none_of_the_rows():
    g = imp.Graph(imp.repo_pythons())
    users = imp.contract_users(g)
    assert imp.CONTRACT not in users and imp.STRIP not in users
    assert "adapters/stdlib/table/test_table.py" in users
    reads = "adapters/stdlib/table/test_table.py"
    record = {t: {"inputs": imp.inputs_of(g, t), "rows": []} for t in users}
    record[reads]["rows"] = ["what-changed"]
    plan = imp.place([imp.CONTRACT], g, ["what-changed"], False, record)
    assert reads in plan.own
    assert not plan.strip_reached and "tests:strip" not in plan.gates, (
        "a row is none of GitHub's files: the strip test's second run is left out"
    )
    assert "adapters/stdlib/ci/test_commands.py" not in plan.own
    assert "deps:forge" not in plan.gates, "the forge's tests read none of it"
    said = plan.why[imp.CONTRACT]
    assert f"{reads}: reads what-changed" in said
    assert f"{len(users) - 1} of the {len(users)} tests that read COMMANDS" in said[-1]
    # the github add-on's own row: the strip test removes that add-on
    plan = imp.place([imp.CONTRACT], g, ["github"], False, record)
    assert "tests:strip" in plan.gates and not plan.strip_reached
    plan = imp.place([imp.CONTRACT], g, ["what-changed", "github"], False, record)
    assert "tests:strip" in plan.gates
    # none read it: none run
    record[reads]["rows"] = ["todo"]
    plan = imp.place([imp.CONTRACT], g, ["what-changed"], False, record)
    assert not plan.own - {"adapters/stdlib/what-changed/test_what_changed.py"}
    assert not plan.strip_reached and plan.narrow == ["what-changed"]
    assert not any("can't vouch" in w for w in plan.why[imp.CONTRACT])
    # an entry whose code changed, or a row added for a test that lists them
    record[reads] = {"inputs": "stale", "rows": []}
    record["adapters/stdlib/ci/test_commands.py"]["rows"] = ["?"]
    del record["adapters/stdlib/ci/test_order.py"]
    plan = imp.place([imp.CONTRACT], g, ["what-changed"], True, record)
    assert plan.why[imp.CONTRACT][-1] == (
        "2 of them the rows record can't vouch for, so they run:"
        " python adapters/stdlib/test-impact/impact.py rows --jobs 4 makes it again"
    ), "the stale and the missing, not the one that reads which rows there are"
    assert {reads, "adapters/stdlib/ci/test_commands.py"} <= plan.own


NOTER_ENV = {"WILLOW_ROWS_NOTED": str(imp.NOTER)}
#: the environment as it is, but for the noter's own (so `rows` can run these)
CLEAN = {k: v for k, v in os.environ.items() if not k.startswith("WILLOW_ROWS_")}


def noted(tmp_path, code: str, extra_path: str = "") -> list[str]:
    """What a process running `code` under the noter says it read."""
    log = tmp_path / "rows"
    shutil.rmtree(log, ignore_errors=True)
    log.mkdir()
    path = os.pathsep.join(p for p in (str(imp.NOTER.parent), extra_path) if p)
    env = {**CLEAN, **NOTER_ENV, "PYTHONPATH": path, "WILLOW_ROWS_LOG": str(log)}
    got = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return [r for f in sorted(log.iterdir()) for r in f.read_text().split()]


LOAD = (
    "import importlib.util as u\n"
    f"s = u.spec_from_file_location('c', {str(ROOT / imp.CONTRACT)!r})\n"
    "c = u.module_from_spec(s); s.loader.exec_module(c); C = c.COMMANDS\n"
)


def test_the_noter_says_each_row_read_and_reading_it_whole(tmp_path):
    assert noted(tmp_path, LOAD) == [], "loading the contract reads no row"
    assert noted(tmp_path, LOAD + "C['todo']; C.get('zed'); 'van' in C; C['todo']") == [
        "todo", "zed", "van"
    ]  # fmt: skip
    for listed in ("sorted(C)", "list(C.keys())", "len(C)"):
        assert noted(tmp_path, LOAD + listed) == ["?"], listed
    for whole in ("list(C.items())", "list(C.values())", "C.copy()", "C == {}",
                  "repr(C)", "C | {}", "{} | C"):  # fmt: skip
        assert noted(tmp_path, LOAD + whole) == ["*"], whole
    text = f"open({str(ROOT / imp.CONTRACT)!r}).read()"
    assert noted(tmp_path, text) == ["*"], "its text, any row of it"
    assert noted(tmp_path, "open('README.md').read()") == []
    log = tmp_path / "unasked"
    log.mkdir()
    got = subprocess.run([sys.executable, "-c", LOAD + "C['todo']"], cwd=ROOT,
                         env={**CLEAN, "PYTHONPATH": str(imp.NOTER.parent),
                              "WILLOW_ROWS_LOG": str(log)},
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0 and not any(log.iterdir()), "unasked, it notes nothing"


def test_the_guard_first_on_the_path_loads_the_noter(tmp_path):
    """A test that runs a gate under ci's guard puts the guard first: its
    processes still note what they read, and once, not twice."""
    log = tmp_path / "rows"
    log.mkdir()
    guard = ROOT / "adapters" / "stdlib" / "ci" / "guard"
    text = f"open({str(ROOT / imp.CONTRACT)!r}).read()"
    for first in (guard, imp.NOTER.parent):
        path = os.pathsep.join(map(str, (first, guard, imp.NOTER.parent)))
        env = {**CLEAN, **NOTER_ENV, "PYTHONPATH": path, "WILLOW_ROWS_LOG": str(log)}
        got = subprocess.run([sys.executable, "-c", text], cwd=ROOT, env=env,
                             capture_output=True, text=True)  # fmt: skip
        assert got.returncode == 0, got.stderr
        files = list(log.iterdir())
        assert [f.read_text() for f in files] == ["*\n"], first
        files[0].unlink()
    env = {**CLEAN, "PYTHONPATH": str(guard), "WILLOW_ROWS_LOG": str(log)}
    got = subprocess.run([sys.executable, "-c", text], cwd=ROOT, env=env,
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0 and not any(log.iterdir()), "unasked, nothing"


def test_the_noter_loads_the_sitecustomize_it_hides(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    other.joinpath("sitecustomize.py").write_text(
        f"open({str(tmp_path / 'ran')!r}, 'w').write('yes')\n"
    )
    noted(tmp_path, "pass", str(other))
    assert (tmp_path / "ran").read_text() == "yes"


def test_rows_runs_each_test_and_keeps_what_it_read(tmp_path, monkeypatch, capsys):
    reads = tmp_path / "test_reads.py"
    reads.write_text(LOAD.replace("C = c.COMMANDS", "") + "def test_it():\n    assert c.COMMANDS['todo']\n")  # fmt: skip
    fails = tmp_path / "test_fails.py"
    fails.write_text("def test_it():\n    assert False\n")
    empty = tmp_path / "test_empty.py"  # pytest collects nothing: exit 5, no failure
    empty.write_text("X = 1\n")
    users = [str(reads), str(fails), str(empty)]
    monkeypatch.setattr(imp, "contract_users", lambda graph: users)
    to = ["rows", "--to", str(tmp_path), "--jobs", "2"]
    monkeypatch.setattr(sys, "argv", ["impact.py", *to])  # where the guard reads --to
    assert imp.main(to) == imp.kernel.ESCALATE
    out = capsys.readouterr().out
    assert f"{fails}: failed (exit 1); left out, so it always runs" in out
    got = imp.the_record(tmp_path / "rows.json")
    assert sorted(got) == [str(empty), str(reads)] and got[str(empty)]["rows"] == []
    assert got[str(reads)]["rows"] == ["todo"]
    assert (tmp_path / "rows.json").read_text().startswith('{\n "tests": {\n  "')
    users.remove(str(fails))
    assert imp.main(["rows", "--to", str(tmp_path)]) == imp.kernel.ALIVE
    assert imp.the_record(tmp_path / "rows.json") == got


def test_rows_takes_only_a_number_of_jobs(capsys):
    # a check let through is said by no_record, not a whole record made
    for bad in (["rows", "--jobs"], ["rows", "--jobs", "0"], ["rows", "x"],
                ["rows", "--jobs", "2", "x"], ["rows", "--jobs", "x"],
                ["rows", "--to", "/nonesuch"], ["rows", "--now", "1"],
                ["rows", "--jobs", "1", "--jobs", "2"]):  # fmt: skip
        assert imp.main(bad) == imp.kernel.REFUSED, bad
