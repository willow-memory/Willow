"""restack: main merged into a branch, the repo's own conflicts settled by rule,
any other one stopping it untouched, and nothing moved before test_docs.py
passes."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import restack as rs  # noqa: E402

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}  # fmt: skip


def conflict(ref: str, mine: str) -> str:
    return f"<<<<<<< HEAD\n{ref}=======\n{mine}>>>>>>> abc (theirs)\n"


# ── the rules ────────────────────────────────────────────────────────────────
def test_changelog_puts_the_branchs_entries_above_refs_inside_unreleased():
    text = ("# Changelog\n\n## Unreleased\n\n### Added\n\n"
            + conflict("- `scan`, from main. (#15)\n", "- `lending`, from the branch.\n")
            + "- older.\n\n## v0.1.0 · 2026-10-23\n")  # fmt: skip
    got = rs.changelog(text)
    assert "- `lending`, from the branch.\n- `scan`, from main. (#15)\n- older." in got
    assert "<<<<<<<" not in got


def test_changelog_never_settles_a_conflict_outside_unreleased():
    text = "## Unreleased\n\n- a\n\n## v0.1.0\n\n" + conflict("- x\n", "- y\n")
    with pytest.raises(rs.Stop, match="outside ## Unreleased"):
        rs.changelog(text)


BASE_LOG = (
    "# Changelog\n\n## Unreleased\n\n### Added\n\n- old. (#1)\n\n## v0.1.0\n\n- first\n"
)


def test_fragments_moves_each_new_entry_named_for_its_number_or_branch():
    mine = BASE_LOG.replace(
        "- old. (#1)\n",
        "- `a`, wrapped\n  over two. (#12)\n- `b`, unnumbered.\n- old. (#1)\n### Fixed\n\n- `c`, bug #3.\n",
    )
    got = rs.fragments(
        BASE_LOG, BASE_LOG, mine, "feat/x", {"changes/12.added.md": "taken\n"}
    )
    assert got == {
        "changes/12.added.1.md": "`a`, wrapped over two.\n",
        "changes/+feat-x.added.md": "`b`, unnumbered.\n",
        "changes/+feat-x.fixed.md": "`c`, bug #3.\n",
    }


def test_fragments_is_none_with_nothing_new_and_skips_what_ref_holds():
    assert rs.fragments(BASE_LOG, BASE_LOG, BASE_LOG, "x", {}) is None
    mine = BASE_LOG.replace("- old. (#1)\n", "- `held`, below. (#9)\n- old. (#1)\n")
    # stacked on #9: its entry is REF's fragment already, so it only leaves
    assert (
        rs.fragments(
            BASE_LOG, BASE_LOG, mine, "x", {"changes/9.added.md": "`held`, below.\n"}
        )
        == {}
    )


@pytest.mark.parametrize("mine", [
    BASE_LOG.replace("- old. (#1)\n", "- new.\n- old, edited. (#1)\n"),
    BASE_LOG.replace("### Added", "### Notes").replace("- old. (#1)\n", "- new.\n- old. (#1)\n"),
])  # fmt: skip
def test_fragments_stops_on_any_other_change_or_a_heading_with_no_kind(mine):
    with pytest.raises(rs.Stop, match="CHANGELOG.md"):
        rs.fragments(BASE_LOG, BASE_LOG, mine, "x", {})


TREE = "│   │   ├── {n}/\n│   │   │   ├── {n}.py    it\n│   │   │   ├── test_{n}.py\n"
CLOSE = "│   │   │   └── README.md\n"


def test_described_reads_each_path_and_its_words_from_the_nesting():
    text = ("willow/\n├── adapters/\n│   ├── stdlib/\n" + TREE.format(n="gaps") + CLOSE
            + "```\n\n### adapters/stdlib/: a group\n\n```\n" + TREE.format(n="mail") + CLOSE)  # fmt: skip
    got = rs.described(text)
    assert got["adapters/stdlib/gaps/gaps.py"] == "it"
    assert got["adapters/stdlib/mail/test_mail.py"] == "", "a test says nothing"
    assert "adapters/stdlib/mail/README.md" in got, "read past a cut"


def test_only_the_files_the_branch_added_keep_its_words():
    ref = "willow/\n├── adapters/\n│   ├── stdlib/\n" + TREE.format(n="gaps") + CLOSE
    mine = ref.replace("gaps.py    it", "gaps.py    the branch's") + (
        "│   │   ├── mail/\n│   │   │   ├── mail.py    new\n"
        "│   │   │   ├── empty.py\n" + CLOSE
    )
    got = rs.added_words(ref, mine)
    assert got == {"adapters/stdlib/mail/mail.py": "new"}, got


def test_keep_words_puts_back_what_the_branch_wrote_at_files_pys_column():
    text = "willow/\n├── adapters/\n│   ├── stdlib/\n" + TREE.format(n="gaps") + CLOSE
    made = text.replace("gaps.py    it", "gaps.py")
    got = rs.keep_words(made, {"adapters/stdlib/gaps/gaps.py": "the gaps, by hand"})
    line = next(x for x in got.splitlines() if "gaps.py" in x and "test_" not in x)
    assert line == "│   │   │   ├── gaps.py".ljust(30) + "the gaps, by hand"
    assert rs.keep_words(text, {}) == text, "nothing to keep, nothing moves"


def test_contract_keeps_both_sides_commands_lines_refs_first():
    ref = '    "scan": ("scan.py", ["index"]),\n'
    mine = '    "lending": ("lending.py", ["--box", "{box}"]),\n'
    assert rs.contract("COMMANDS = {\n" + conflict(ref, mine) + "}\n") == (
        "COMMANDS = {\n" + ref + mine + "}\n"
    )
    with pytest.raises(rs.Stop, match="outside COMMANDS"):
        rs.contract(conflict("def f():\n", '    "x": ("x.py", []),\n'))


def test_a_conflict_it_cant_read_stops():
    with pytest.raises(rs.Stop, match="can't read"):
        rs.hunks("no markers here\n", lambda *a: "")


CARD = "# ci\n\n**Every file:** files.py.\n\n**A to Z:** order.py.\n"


def test_a_card_both_sides_added_a_paragraph_to_keeps_both_refs_first():
    """#243 and #244 each added paragraphs to ci's card at the same place."""
    ref = CARD.replace("\n\n**A to Z", "\n\n**Made again:** made.py.\n\n**A to Z")
    mine = CARD.replace("\n\n**A to Z", "\n\n**Its line:** commands.py.\n\n**A to Z")
    assert rs.added_both("README.md", CARD, ref, mine) == (
        "# ci\n\n**Every file:** files.py.\n\n**Made again:** made.py.\n\n"
        "**Its line:** commands.py.\n\n**A to Z:** order.py.\n"
    )


def test_a_list_both_sides_added_to_keeps_both_with_no_gap():
    base = "- a\n- z\n"
    got = rs.added_both("x.md", base, "- a\n- b\n- z\n", "- a\n- c\n- z\n")
    assert got == "- a\n- b\n- c\n- z\n"


def test_a_side_that_changed_a_line_the_base_had_stops():
    with pytest.raises(rs.Stop, match="changed lines the base had"):
        rs.added_both("x.md", "one\n", "one, said again\n", "one, said otherwise\n")


ADDON = "<!-- willow-addon\nline: x.\nversion: {v}\n-->\n# x\n\n**One:** a.\n\n**Two:** b.\n"


def test_a_cards_version_both_sides_stepped_is_refs_to_be_stepped_after():
    """#441 and main each stepped secrets-audit to 0.1.5: the card conflicted
    on its version line, which no rule on lines may settle."""
    base, ref = ADDON.format(v="0.1.4"), ADDON.format(v="0.1.5")
    mine = ADDON.format(v="0.1.5").replace("**Two:** b.", "**Two:** b, said again.")
    mine = mine.replace("0.1.5", "0.1.6")  # the branch stepped past main
    got = rs.added_both("README.md", *(lambda b, m: (b, ref, m))(*rs.refs_version(base, ref, mine)))  # fmt: skip
    assert got == ref.replace("**Two:** b.", "**Two:** b, said again."), (
        "REF's version, the branch's words: versions.py write steps it after"
    )
    plain = "# not a card\n\nversion: 1\n"
    assert rs.refs_version(plain, ADDON.format(v="0.1.5"), plain) == (plain, plain)
    assert rs.refs_version(base, plain, mine) == (base, mine), "REF's isn't a card"


TESTS = "import os\n\n\ndef test_a():\n    pass\n"


def test_two_tests_added_at_one_place_are_both_kept_two_lines_apart():
    ref = TESTS + "\n\ndef test_main():\n    assert 1\n"
    mine = TESTS + "\n\ndef test_branch():\n    assert 2\n"
    got = rs.added_both("x/test_x.py", TESTS, ref, mine)
    assert got == TESTS + (
        "\n\ndef test_main():\n    assert 1\n\n\ndef test_branch():\n    assert 2\n"
    )
    imports = rs.added_both(
        "test_x.py", TESTS, "import re\n" + TESTS, "import json\n" + TESTS
    )
    assert imports == "import re\nimport json\n" + TESTS, "imports, no gap"
    with pytest.raises(rs.Stop, match="changed lines the base had"):
        rs.added_both(
            "test_x.py", TESTS, TESTS.replace("pass", "1"), TESTS.replace("pass", "2")
        )
    inside = "X = {\n    1: 1,\n}\n"
    with pytest.raises(rs.Stop, match="isn't whole top-level code"):
        rs.added_both("test_x.py", inside, inside.replace("}", "    2: 2,\n}"),
                      inside.replace("}", "    3: 3,\n}"))  # fmt: skip


FREEZE = {
    "about": "phase 0",
    "tools_at_freeze": {"kernel.py": "aaa", "a/todo.py": "ttt"},
    "added": {"gaps.json": "first"},
}


def dumped(doc: dict, indent: int = 1) -> str:
    return json.dumps(doc, indent=indent) + "\n"


def test_a_freeze_each_side_made_is_kept_key_by_key():
    """main froze the kernel again (#442); the branch froze todo.py (#441)."""
    ref = json.loads(json.dumps(FREEZE))
    ref["tools_at_freeze"]["kernel.py"], ref["added"]["kernel.py"] = "bbb", "27"
    mine = json.loads(json.dumps(FREEZE))
    mine["tools_at_freeze"]["a/todo.py"], mine["added"]["a/todo.py"] = "uuu", "26"
    got = rs.keyed_json("demo/k/FROZEN.json", dumped(FREEZE), dumped(ref), dumped(mine))
    assert json.loads(got) == {
        "about": "phase 0",
        "tools_at_freeze": {"kernel.py": "bbb", "a/todo.py": "uuu"},
        "added": {"gaps.json": "first", "kernel.py": "27", "a/todo.py": "26"},
    }
    assert got.startswith('{\n "about"'), "REF's indent"
    mine["tools_at_freeze"]["kernel.py"] = "ccc"
    with pytest.raises(
        rs.Stop, match="tools_at_freeze kernel.py: both sides changed it"
    ):
        rs.keyed_json("demo/k/FROZEN.json", dumped(FREEZE), dumped(ref), dumped(mine))


def test_accepted_survivors_merge_by_add_on_and_id_a_to_z():
    base = {"b": {"1": "one"}, "d": {"2": "two"}}
    ref = {"b": {"1": "one", "3": "main's"}, "d": {"2": "two"}}
    mine = {"a": {"9": "branch's"}, "b": {"1": "one"}}  # added a, took d's out
    got = rs.keyed_json(rs.ACCEPTED, dumped(base, 2), dumped(ref, 2), dumped(mine, 2))
    assert got == dumped({"a": {"9": "branch's"}, "b": {"1": "one", "3": "main's"}}, 2)
    assert rs.by_key(rs.ACCEPTED) and rs.by_key("demo/x/FROZEN.json")
    assert not rs.by_key("demo/x/y/FROZEN.json") and not rs.by_key("x.json")
    with pytest.raises(rs.Stop, match="isn't JSON"):
        rs.keyed_json(rs.ACCEPTED, "{}", "{", "{}")


def test_the_docs_say_the_kernels_length_and_the_case_count_as_merged():
    # restack writes only in the scratch worktree it makes with tempfile, which
    # is what its card's `writes: nothing` allows (the guard holds it so)
    tmp_path = Path(tempfile.mkdtemp(prefix="restack-counts-"))
    (tmp_path / "kernel.py").write_text("x = 1\n" * 2_444)
    line = "├── kernel.py                 the whole program (about 2,080 lines)\n"
    (tmp_path / "FILES.md").write_text(line)
    (tmp_path / "README.md").write_text(line + "\n4,694 test cases, and 4,694 cases.\n")
    (tmp_path / "vectors").mkdir()
    cases = {"cases": {"a": [{"in": 1}, {"in": 2}], "b": {"x": [{"in": 3}]}}}
    (tmp_path / "vectors" / "cases.json").write_text(json.dumps(cases))
    row = "| `cases.json` | 4,694 cases in 2 parts |\n| other | 9 cases |\n"
    (tmp_path / "vectors" / "README.md").write_text(row)
    rs.counts(tmp_path)
    said = line.replace("2,080", "2,440")
    assert (tmp_path / "FILES.md").read_text() == said
    assert (
        tmp_path / "README.md"
    ).read_text() == said + "\n3 test cases, and 3 cases.\n"
    assert (tmp_path / "vectors" / "README.md").read_text() == row.replace(
        "4,694", "3"
    ), "only the cases.json row"
    shutil.rmtree(tmp_path)


def repo_at(tmp_path: Path, files: dict[str, str]) -> Path:
    work = tmp_path / "w"
    work.mkdir(exist_ok=True)
    for name, text in files.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text)
    if not (work / ".git").exists():
        git(work, "init", "-q")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "x")
    return work


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_a_freeze_the_merge_broke_is_named_for_a_person(tmp_path):
    def frozen(h: str) -> str:
        return json.dumps(
            {"files": {"g.json": sha("g")}, "tools_at_freeze": {"t.py": h}}
        )

    work = repo_at(tmp_path, {"t.py": "branch's\n", "demo/k/g.json": "g",
                              "demo/k/test_k.py": "# holds tools_at_freeze\n",
                              "demo/k/FROZEN.json": frozen(sha("branch's\n"))})  # fmt: skip
    branch = git(work, "rev-parse", "HEAD")
    assert rs.unfrozen(work, (branch,)) is None, "as frozen"
    repo_at(tmp_path, {"t.py": "merged\n"})
    assert rs.unfrozen(work, (branch,)) == (
        "demo/k/FROZEN.json: t.py isn't as frozen once merged; a new freeze is a person's commit"
    )
    (work / "demo/k/test_k.py").write_text("# holds the files only\n")
    assert rs.unfrozen(work, (branch,)) is None, "tools a demo only records"
    old = repo_at(tmp_path, {"demo/k/FROZEN.json": frozen("never"),
                             "demo/k/test_k.py": "# holds tools_at_freeze\n"})  # fmt: skip
    assert rs.unfrozen(work, (git(old, "rev-parse", "HEAD"),)) is None, (
        "a freeze no side held: the branch's own, not the merge's"
    )


GEN = """import hashlib, json, pathlib
here = pathlib.Path(__file__).parent
kernel = (here.parent / "kernel.py").read_bytes()
answer = kernel.decode().strip()
doc = {"kernel_sha256": hashlib.sha256(kernel).hexdigest(),
       "cases": {"words": [{"in": "a", "out": answer}, {"in": "b", "out": "same"}]}}
(here / "cases.json").write_text(json.dumps(doc))
"""


def test_the_vectors_are_made_again_and_a_case_neither_side_answered_stops(tmp_path):
    work = repo_at(tmp_path, {"kernel.py": "one\n", "vectors/gen.py": GEN})
    subprocess.run([sys.executable, "vectors/gen.py"], cwd=work, check=True)
    one = git(repo_at(tmp_path, {}), "rev-parse", "HEAD")
    assert rs.vectors(work, (one,)) is False, "current: not made"
    rs.REGEN[work] = True
    assert rs.vectors(work, (one,)) is True, "a vectors file conflicted: made"
    (work / "kernel.py").write_text("two\n")
    with pytest.raises(rs.Stop, match="a words case answers what neither side did"):
        rs.vectors(work, (one,))
    cases = json.loads((work / rs.CASES_JSON).read_text())["cases"]["words"]
    assert cases[0]["out"] == "two", "made from the kernel as merged"
    two = git(repo_at(tmp_path, {}), "rev-parse", "HEAD")  # a side answering so
    rs.REGEN[work] = True
    assert rs.vectors(work, (one, two)) is True


def entry(name: str) -> dict:
    return {"name": name, "kind": "stdlib", "line": f"{name}."}


def test_planned_is_refs_list_less_what_the_branch_built_plus_what_it_added():
    dump = lambda xs: json.dumps(xs, indent=1)  # noqa: E731
    base = dump([entry("a"), entry("b"), entry("c")])
    ref = dump([entry("a"), entry("c"), entry("d")])  # main built b, added d
    mine = dump([entry("a"), entry("b"), entry("e")])  # branch built c, added e
    got = json.loads(rs.planned(base, ref, mine))
    assert [x["name"] for x in got] == ["a", "d", "e"]
    assert rs.planned(base, ref, mine).startswith('[\n {\n  "name"'), (
        "the file's own indent"
    )
    with pytest.raises(rs.Stop, match="isn't JSON"):
        rs.planned(base, "{", mine)


def test_planned_is_settled_a_to_z_as_order_holds_it():
    """The branch's new idea goes where its name puts it, never at the end:
    the list is kept A to Z, and ci/order.py fails one that isn't (#325)."""
    dump = lambda xs: json.dumps(xs, indent=1)  # noqa: E731
    base = dump([entry("apple"), entry("pear")])
    ref = dump([entry("apple"), entry("pear"), entry("quince")])  # main added quince
    mine = dump([entry("apple"), entry("fig"), entry("pear")])  # the branch added fig
    names = [x["name"] for x in json.loads(rs.planned(base, ref, mine))]
    assert names == ["apple", "fig", "pear", "quince"] == sorted(names)
    # and a REF that was itself out of order comes back in it
    ref = dump([entry("pear"), entry("apple")])
    names = [x["name"] for x in json.loads(rs.planned(base, ref, mine))]
    assert names == ["apple", "fig", "pear"]


@pytest.mark.parametrize("argv", [[], ["--onto"], ["--onto", "main"], ["main", "x"],
                                  ["--onto", "main", "--stray"], ["--into", "main", "x"]])  # fmt: skip
def test_a_bad_command_line_is_refused_and_names_the_script(argv):
    got = subprocess.run([sys.executable, str(HERE / "restack.py"), *argv],
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 2 and "restack.py" in got.stderr


# ── on a real clone of this repo ─────────────────────────────────────────────
def git(cwd: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=cwd, env=ENV, check=True,
                          capture_output=True, text=True).stdout.strip()  # fmt: skip


@pytest.fixture
def clone(tmp_path):
    """This repo's committed files, a branch `work` with one changelog entry,
    and `main` moved on with another in the same place."""
    repo = tmp_path / "repo"
    # the files as they are, not a clone: mutants tests a copy with no .git,
    # and the restack.py under test is the one in that copy
    shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"))  # fmt: skip
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the repo as it is")
    log = repo / "CHANGELOG.md"
    head = "### Added\n\n"

    def add(branch: str, line: str, base: str = "main"):
        git(repo, "checkout", "-q", "-B", branch, base)
        text = log.read_text(encoding="utf-8")
        log.write_text(text.replace(head, head + line, 1), encoding="utf-8")
        git(repo, "commit", "-q", "-am", line)

    add("work", "- `work`, from the branch.\n")
    add("main", "- `mainline`, from main. (#99)\n", base="main")
    git(repo, "checkout", "-q", "--detach")
    return repo


_DOCS_PASS: list[bool] = []


def docs_pass(repo: Path) -> bool:
    """Whether the copy's own test_docs.py passes at main. It doesn't in the
    copy test_strip.py makes, its FILES.md naming what was stripped: there
    nothing can move, and the tests hold restack to saying so. Every clone's
    main is the same files, so it is asked once a run, not once a test (50 s
    each; three tests asked it, and restack's mutants timed out at 600 s)."""
    if _DOCS_PASS:
        return _DOCS_PASS[0]
    work = repo.parent / "main-docs"
    git(repo, "worktree", "add", "-q", "--detach", str(work), "main")
    got = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "test_docs.py"], cwd=work, capture_output=True)  # fmt: skip
    git(repo, "worktree", "remove", "--force", str(work))
    _DOCS_PASS.append(got.returncode == 0)
    return _DOCS_PASS[0]


def run(repo: Path, *argv: str) -> subprocess.CompletedProcess:
    script = repo / "adapters" / "stdlib" / "restack" / "restack.py"
    return subprocess.run([sys.executable, str(script), *argv], cwd=repo, env=ENV,
                          capture_output=True, text=True)  # fmt: skip


def test_a_branch_is_put_on_top_with_its_changelog_settled_and_nothing_else_touched(
    clone,
):
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    if not docs_pass(clone):
        assert got.returncode == 2 and "test_docs.py fails" in got.stdout, got.stdout
        assert git(clone, "rev-parse", "work") == old, "nothing moves unchecked"
        return
    assert got.returncode == 0, got.stdout + got.stderr
    assert "CHANGELOG.md, 1 new entry moved to changes/" in got.stdout
    assert "  push: git push origin work" in got.stdout
    assert git(clone, "merge-base", "--is-ancestor", "main", "work") == ""
    # merged, not rewritten: the branch's old commit is still under it
    assert git(clone, "log", "-1", "--format=%s", "work") == "Merge main into work"
    assert git(clone, "merge-base", "--is-ancestor", old, "work") == ""
    # the branch's entry is a fragment now, and CHANGELOG.md is main's
    assert git(clone, "show", "work:CHANGELOG.md") == git(
        clone, "show", "main:CHANGELOG.md"
    )
    assert (
        git(clone, "show", "work:changes/+work.added.md") == "`work`, from the branch."
    )
    assert git(clone, "worktree", "list").count("\n") == 0, (
        "its scratch worktree is gone"
    )
    again = run(clone, "--onto", "main", "work")
    assert again.returncode == 42 and "already holds main" in again.stdout


def test_a_conflict_with_no_rule_stops_it_and_leaves_the_branch_as_it_was(clone):
    for branch, words in (("work", "branch words"), ("main", "main words")):
        git(clone, "checkout", "-q", branch)
        (clone / "LIMITS.md").write_text(words + "\n", encoding="utf-8")
        git(clone, "commit", "-q", "-am", words)
    git(clone, "checkout", "-q", "--detach")
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    assert got.returncode == 2
    assert (
        "work: stopped, left as it was: LIMITS.md: a side changed lines the base had"
        in got.stdout
    )
    assert git(clone, "rev-parse", "work") == old
    assert git(clone, "worktree", "list").count("\n") == 0


def test_a_checkout_with_changes_of_yours_is_never_moved(clone, tmp_path):
    there = tmp_path / "there"
    git(clone, "worktree", "add", "-q", str(there), "work")
    (there / "mine.txt").write_text("not committed\n")
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    assert got.returncode == 2 and "with changes of yours" in got.stdout
    assert git(clone, "rev-parse", "work") == old
    (there / "mine.txt").unlink()
    moved = run(clone, "--onto", "main", "work")
    if not docs_pass(clone):
        assert moved.returncode == 2 and git(there, "rev-parse", "HEAD") == old
        return
    assert moved.returncode == 0, moved.stdout
    assert git(there, "rev-parse", "HEAD") == git(clone, "rev-parse", "work") != old


def test_a_branch_git_does_not_know_is_refused(clone):
    got = run(clone, "--onto", "main", "no-such-branch")
    assert got.returncode == 2 and "git doesn't know no-such-branch" in got.stdout


# ── test_contract.py, settled by what each side added ────────────────────────
BASE = """import os

NOW = ["--now"]

PILE_EXTRA = {
    "scrub": {"photo.png": b""},
}

READERS: dict = {
    "office": ("office.py", {"a.docx": (
        b"roof"
    )}),
    "clauses": ("clauses.py", {"t.html": b"terms"}),
}  # fmt: skip

COMMANDS: dict = {
    "amounts": ("amounts.py", ["--box", "{box}"]),
    **{name: (script, ["mirror"]) for name, (script, _) in READERS.items()},
}  # fmt: skip
"""
MARKDOWN = """    "markdown": ("markdown.py", {"notes.md": (
        b"# Notes"
    )}),
"""
CSV = """    "csv-rows": ("csv_rows.py", {"rows.csv": (
        b"a,b"
    )}),
"""
SPLAT = "READERS.items()},\n"


def after_office(text: str, entry: str) -> str:
    """`entry` put after office's, whose last line every such entry shares."""
    old = '    )}),\n    "clauses"'
    assert text.count(old) == 1
    return text.replace(old, "    )}),\n" + entry + '    "clauses"')


def swapped(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def test_contract_entries_puts_each_sides_new_entries_whole_at_its_dicts_end():
    ref = after_office(BASE, CSV)
    mine = after_office(BASE, MARKDOWN)
    mine = swapped(
        mine, SPLAT, SPLAT + '    # said over it\n    "zed": ("zed.py", [])\n'
    )
    mine = swapped(
        mine, '"photo.png": b""},\n', '"photo.png": b""},\n    "w": {}  # w\n'
    )
    mine = swapped(mine, "import os\n", "import os\nimport json\n")
    got = rs.contract_entries(BASE, ref, mine)
    ast.parse(got)
    assert got.count(MARKDOWN) == got.count(CSV) == 1
    assert got.index(CSV) < got.index(MARKDOWN) < got.index("}  # fmt: skip"), (
        "REF's entries first, the branch's at the end, before the closing brace"
    )
    assert SPLAT + '    # said over it\n    "zed": ("zed.py", []),\n}' in got, (
        "after a splat, its comment with it, given a comma"
    )
    assert '"photo.png": b""},\n    "w": {},  # w\n}' in got
    assert got.startswith("import os\nimport json\n\nNOW"), "the branch's import"
    readers = rs.keyed(got, rs.tables(ast.parse(got))["READERS"])
    assert list(readers) == ['"office"', '"csv-rows"', '"clauses"', '"markdown"']
    assert rs.contract_entries(BASE, BASE, BASE) == BASE


def test_contract_entries_carries_only_whats_new_to_ref():
    both = after_office(BASE, MARKDOWN)
    assert rs.contract_entries(BASE, both, both) == both, "REF has it already"
    amounts = '    "amounts": ("amounts.py", ["--box", "{box}"]),\n'
    plain = swapped(BASE, amounts, "")
    ref = swapped(
        plain, "    **{name", '    "amounts": ("amounts.py", []),\n    **{name'
    )
    with pytest.raises(rs.Stop, match='both sides added "amounts" to COMMANDS'):
        rs.contract_entries(plain, ref, BASE)
    bare = swapped(BASE, 'b"terms"}),\n}', 'b"terms"})\n}')
    mine = swapped(bare, 'b"terms"})\n}', 'b"terms"}),\n' + CSV + "}")
    with pytest.raises(rs.Stop, match="not only adds entries"):
        rs.contract_entries(bare, bare, mine)  # the branch gave base's last a comma
    got = rs.contract_entries(BASE, bare, after_office(BASE, CSV))
    assert 'b"terms"}),\n' + CSV + "}" in got, "REF's last entry given its comma"


@pytest.mark.parametrize("change", [
    ('b"roof"', 'b"a new roof"'),  # an entry that was there, changed
    ('    "amounts": ("amounts.py", ["--box", "{box}"]),\n', ""),  # one removed
    ('NOW = ["--now"]', 'NOW = ["--then"]'),  # another statement
    ("import os\n", ""),  # an import gone
    ("}  # fmt: skip\n\nCOMMANDS", "}  # fmt: skip\n# a word\nCOMMANDS"),
])  # fmt: skip
def test_contract_entries_stops_when_the_branch_changed_anything_but_adding(change):
    mine = after_office(swapped(BASE, *change), MARKDOWN)
    with pytest.raises(rs.Stop, match="not only adds entries"):
        rs.contract_entries(BASE, after_office(BASE, CSV), mine)


def test_contract_entries_stops_on_what_it_cant_take_whole():
    ref, mine = after_office(BASE, CSV), after_office(BASE, MARKDOWN)
    with pytest.raises(rs.Stop, match="doesn't parse on the branch"):
        rs.contract_entries(BASE, ref, BASE + "def (\n")
    shared = swapped(BASE, '    "clauses"', '    "x": 1, "clauses"')
    with pytest.raises(rs.Stop, match='READERS\'s "x" shares a line'):
        rs.contract_entries(BASE, ref, shared)
    with pytest.raises(rs.Stop, match="REF has no READERS"):
        rs.contract_entries(BASE, "import os\n", mine)
    flat = swapped(ref, 'b"terms"}),\n}', 'b"terms"})}')
    with pytest.raises(rs.Stop, match="doesn't close on a line of its own"):
        rs.contract_entries(BASE, flat, mine)
    with pytest.raises(rs.Stop, match="no import to put"):
        rs.contract_entries(
            BASE, swapped(ref, "import os\n", ""), "import json\n" + BASE
        )


CONTRACT_FILE = "adapters/stdlib/ci/test_contract.py"


def reader(name: str) -> str:
    return (f'    "{name}": ("{name}.py", {{"{name}.md": (\n'
            f'        b"# {name} notes\\n"\n    )}}),\n')  # fmt: skip


#: two readers no add-on is named, so a real reader landing never collides
ONE, TWO = "made-up-reader-one", "made-up-reader-two"


def add_reader(repo: Path, branch: str, name: str, also=lambda t: t) -> None:
    """On `branch`, a READERS entry after codebase-memory's, as each reader adds
    its own after one that is there."""
    git(repo, "checkout", "-q", branch)
    path = repo / CONTRACT_FILE
    text = swapped(path.read_text(encoding="utf-8"), '    )}),\n    "nestor"',
                   "    )}),\n" + reader(name) + '    "nestor"')  # fmt: skip
    path.write_text(also(text), encoding="utf-8")
    git(repo, "commit", "-q", "-am", f"{name}, a reader")


def test_two_readers_conflicting_in_readers_are_settled_whole(clone):
    add_reader(clone, "work", ONE,
               lambda t: swapped(t, "import zipfile\n", "import zipfile\nimport base64\n"))  # fmt: skip
    add_reader(clone, "main", TWO)
    # the failure as it was met: git splits the two entries, so neither side
    # of the conflict holds a whole one and the line rule can't settle it
    git(clone, "checkout", "-q", "--detach", "work")
    subprocess.run(["git", "merge", "-q", "main"], cwd=clone, env=ENV, capture_output=True)  # fmt: skip
    split = (clone / CONTRACT_FILE).read_text(encoding="utf-8")
    assert "<<<<<<<" in split
    with pytest.raises((rs.Stop, SyntaxError)):
        ast.parse(rs.contract(rs.swap(split)))
    git(clone, "merge", "--abort")
    git(clone, "checkout", "-q", "--detach")
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    if not docs_pass(clone):
        assert got.returncode == 2 and "test_docs.py fails" in got.stdout, got.stdout
        assert git(clone, "rev-parse", "work") == old
        return
    assert got.returncode == 0, got.stdout + got.stderr
    assert CONTRACT_FILE in got.stdout
    text = git(clone, "show", f"work:{CONTRACT_FILE}") + "\n"
    ast.parse(text)
    assert text.count(reader(ONE)) == text.count(reader(TWO)) == 1
    assert text.count("\nimport base64\n") == 1 and "<<<<<<<" not in text


@pytest.mark.parametrize("change", [
    ('{"letter.docx": _docx("The roof is fixed.")}', '{"letter.docx": _docx("Fixed.")}'),
    ('NOW = ["--now", "2026-10-23T00:00:00Z"]', 'NOW = ["--now", "2026-10-24T00:00:00Z"]'),
])  # fmt: skip
def test_a_reader_branch_that_changed_more_than_it_added_stops_untouched(clone, change):  # fmt: skip
    add_reader(clone, "work", ONE, lambda t: swapped(t, *change))
    add_reader(clone, "main", TWO)
    git(clone, "checkout", "-q", "--detach")
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    assert got.returncode == 2, got.stdout + got.stderr
    assert "work: stopped, left as it was: test_contract.py: the branch changes" in got.stdout  # fmt: skip
    assert git(clone, "rev-parse", "work") == old
    assert git(clone, "worktree", "list").count("\n") == 0


# ── everything the repo makes, from the repo's one list ──────────────────────
def test_the_makers_are_read_from_the_trees_own_list_less_what_may_go_online(tmp_path):
    assert rs.makers(tmp_path) == [], "a tree with no list has none"
    ci = tmp_path / "adapters" / "stdlib" / "ci"
    ci.mkdir(parents=True)
    (ci / "made.py").write_text(
        'X = 1\nMADE = (\n    ("one", "a/one.py"),\n'
        f'    ("dates", "{rs.ONLINE[0]}"),\n    ("two", "b/two.py"),\n)\n'
    )
    assert rs.makers(tmp_path) == ["a/one.py", "b/two.py"]
    for unreadable in (
        "MADE = (",
        "OTHER = ()\n",
        "MADE = (1, 2)\n",
        "MADE = made()\n",
    ):
        (ci / "made.py").write_text(unreadable)
        assert rs.makers(tmp_path) == [], unreadable
    # and the real one names the lists kept A to Z, which restack's own short
    # list never did: the gap that sent #325 red
    real = rs.makers(ROOT)
    assert "adapters/stdlib/ci/order.py" in real and rs.ONLINE[0] not in real
    assert set(rs.MADE.values()) <= set(real)


def test_stale_asks_only_the_listed_scripts_it_did_not_run(tmp_path):
    assert rs.stale(tmp_path) is None, "no list, nothing asked"
    ci = tmp_path / "adapters" / "stdlib" / "ci"
    ci.mkdir(parents=True)
    online = tmp_path / rs.ONLINE[0]
    # a script it ran is never asked, even one whose check would fail
    (tmp_path / "ran.py").write_text("import sys\nsys.exit(1)\n")
    (ci / "made.py").write_text(
        f'MADE = (("ran", "ran.py"), ("dates", "{rs.ONLINE[0]}"))\n'
    )
    online.write_text(
        "import sys\nassert sys.argv[1:] == ['check']\nprint('all current')\n"
    )
    assert rs.stale(tmp_path) is None
    online.write_text(
        "import sys\nprint('first line')\nprint('a pin has no date', file=sys.stderr)\nsys.exit(1)\n"
    )
    assert rs.stale(tmp_path) == f"{rs.ONLINE[0]} check: a pin has no date"
    online.write_text("import sys\nsys.exit(3)\n")
    assert rs.stale(tmp_path) == f"{rs.ONLINE[0]} check: no output"
    (ci / "made.py").write_text('MADE = (("ran", "ran.py"),)\n')
    assert rs.stale(tmp_path) is None, "off the list, not asked"
    assert rs.listed(tmp_path) == ["ran.py"] == rs.makers(tmp_path)


def on_main(repo: Path, edit, message: str) -> None:
    git(repo, "checkout", "-q", "main")
    edit()
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    git(repo, "checkout", "-q", "--detach")


def test_a_list_main_left_out_of_order_is_put_right_on_the_branch(clone):
    """order.py is on the repo's list and was never on restack's: a branch
    restacked onto such a main passed test_docs and failed test_order in CI."""
    planned = clone / "adapters" / "planned.json"

    def edit():
        ideas = json.loads(planned.read_text(encoding="utf-8"))
        ideas.append(
            {
                **ideas[0],
                "name": "aaa-out-of-order",
                "line": "An idea put at the end, for restack's test.",
            }
        )
        planned.write_text(
            json.dumps(ideas, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    on_main(clone, edit, "an idea at the end of the list")
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    if not docs_pass(clone):
        assert got.returncode == 2 and git(clone, "rev-parse", "work") == old
        return
    assert got.returncode == 0, got.stdout + got.stderr
    assert "the made files, made again" in got.stdout
    names = [
        e["name"] for e in json.loads(git(clone, "show", "work:adapters/planned.json"))
    ]
    assert names == sorted(names) and "aaa-out-of-order" in names


def test_a_made_file_left_stale_stops_it_and_the_branch_is_not_moved(clone):
    dates = clone / rs.ONLINE[0]
    stub = "import sys\nif sys.argv[1:] == ['check']:\n    print('a pin has no date')\n    sys.exit(1)\n"
    on_main(
        clone,
        lambda: dates.write_text(stub, encoding="utf-8"),
        "a check that always fails",
    )
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    assert got.returncode == 2, got.stdout + got.stderr
    assert git(clone, "rev-parse", "work") == old, "nothing moves unchecked"
    if docs_pass(clone):
        assert (
            f"a file the repo makes is stale ({rs.ONLINE[0]} check: a pin has no date); not moved"
            in got.stdout
        )


def test_a_card_both_sides_stepped_to_one_version_is_stepped_again(clone):
    """#441 and main each stepped one add-on to the same version: the card
    conflicts on its version line, or merges clean with the branch owing a
    step; either way ci/versions.py write steps the branch's from REF's."""
    card = clone / "adapters" / "stdlib" / "restack-open" / "README.md"
    was = re.search(r"^version: (.*)$", card.read_text(encoding="utf-8"), re.M)[1]
    a, b, c = (int(x) for x in was.split("."))
    once, twice = f"{a}.{b}.{c + 1}", f"{a}.{b}.{c + 2}"
    for branch, old, new in (
        ("work", "**Never forced.**", "**Never forced, ever.**"),
        ("main", "**In CI:**", "**In CI, on main:**"),
    ):
        git(clone, "checkout", "-q", branch)
        text = card.read_text(encoding="utf-8")
        text = text.replace(f"version: {was}", f"version: {once}").replace(old, new)
        card.write_text(text, encoding="utf-8")
        git(clone, "commit", "-q", "-am", f"{branch} steps restack-open")
    git(clone, "checkout", "-q", "--detach")
    old = git(clone, "rev-parse", "work")
    got = run(clone, "--onto", "main", "work")
    if not docs_pass(clone):
        assert got.returncode == 2 and git(clone, "rev-parse", "work") == old
        return
    assert got.returncode == 0, got.stdout + got.stderr
    assert "versions stepped from REF's" in got.stdout
    text = git(clone, "show", "work:adapters/stdlib/restack-open/README.md")
    assert f"version: {twice}" in text
    assert "**Never forced, ever.**" in text and "**In CI, on main:**" in text
