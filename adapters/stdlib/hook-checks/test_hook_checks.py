"""hook-checks: after an edit, the file compiled and the tests that reach it
run, and only what failed handed back, the same for the same file."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "hook_checks.py"

NET = "RETRY_LIMIT = 3\n\n\ndef fetch(url):\n    return url\n"
TEST = "import net\n\n\ndef test_retry_limit():\n    assert net.RETRY_LIMIT == 5\n"


def run(*argv, call=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, argv)],
        input=json.dumps(call) if isinstance(call, dict) else call,
        capture_output=True, text=True, encoding="utf-8", cwd=cwd, check=False,
    )  # fmt: skip


def edit(path, tool="Edit", repo=None) -> dict:
    call = {"hook_event_name": "PostToolUse", "tool_name": tool,
            "tool_input": {"file_path": str(path)}}  # fmt: skip
    if repo is not None:
        call["cwd"] = str(repo)
    return call


def files(repo: Path) -> dict:
    return {p.relative_to(repo).as_posix(): p.read_bytes() for p in sorted(repo.rglob("*"))
            if p.is_file()}  # fmt: skip


@pytest.fixture
def repo(tmp_path) -> Path:
    r = tmp_path / "repo"
    (r / "tests").mkdir(parents=True)
    (r / "net.py").write_text(NET)
    (r / "tests" / "test_net.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n" + TEST
    )
    return r


def said(got) -> dict:
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


def test_a_passing_file_says_so_in_one_line_and_writes_nothing(repo):
    (repo / "net.py").write_text(NET.replace("3", "5"))
    before = files(repo)
    doc = said(run("run", "--repo", repo, call=edit(repo / "net.py")))
    assert "decision" not in doc
    assert doc["hookSpecificOutput"] == {
        "hookEventName": "PostToolUse",
        "additionalContext": "net.py compiles; 1 test file reaches it (tests/test_net.py): 1 passed.",
    }
    assert files(repo) == before, "no bytecode, no cache, nothing of its own"


def test_what_failed_and_only_that_the_same_each_time(repo):
    first = said(run("run", "--repo", repo, call=edit(repo / "net.py")))
    again = said(run("run", "--repo", repo, call=edit(repo / "net.py")))
    assert first == again, "the same file, the same words"
    assert first["decision"] == "block"
    words = first["reason"]
    assert words == first["hookSpecificOutput"]["additionalContext"]
    assert words.startswith(
        "net.py compiles; 1 test file reaches it (tests/test_net.py), and failed:\n"
    )
    assert "E   assert 3 == 5" in words
    assert words.endswith("FAILED tests/test_net.py::test_retry_limit - assert 3 == 5")
    assert str(repo) not in words and "seconds" not in words and " in 0." not in words
    assert "test session starts" not in words and "platform" not in words


def test_a_file_that_doesnt_compile_runs_no_test(repo):
    (repo / "net.py").write_text("RETRY_LIMIT = = 5\n")
    (repo / "tests" / "test_net.py").write_text(
        "from pathlib import Path\nimport net\n\n\ndef test_ran():\n"
        f"    Path({str(repo / 'ran')!r}).write_text('ran')\n"
    )
    doc = said(run("run", "--repo", repo, call=edit(repo / "net.py")))
    assert doc["decision"] == "block"
    assert doc["reason"] == ("net.py doesn't compile, so no test was run:\n"
                             "net.py:1: invalid syntax\n    RETRY_LIMIT = = 5")  # fmt: skip
    assert not (repo / "ran").exists()


def test_json_and_toml_are_compiled_too(repo):
    (repo / "conf.json").write_text('{"a": 1,}\n')
    doc = said(run("run", "--repo", repo, call=edit(repo / "conf.json", "Write")))
    assert doc["reason"].startswith(
        "conf.json doesn't compile, so no test was run:\nconf.json:1: "
    )
    (repo / "conf.json").write_text('{"a": 1}\n')
    doc = said(run("run", "--repo", repo, call=edit(repo / "conf.json", "Write")))
    assert doc["hookSpecificOutput"]["additionalContext"] == "conf.json compiles."
    if sys.version_info >= (3, 11):
        (repo / "p.toml").write_text("a = = 1\n")
        doc = said(run("run", "--repo", repo, call=edit(repo / "p.toml", "MultiEdit")))
        assert doc["reason"].startswith("p.toml doesn't compile")


@pytest.mark.parametrize("line,reaches", [
    ("import net", True),
    ("import os, net", True),
    ("from net import fetch", True),
    ("from pkg.net import fetch", True),
    ("import pkg.net as n", True),
    ("    from net import fetch", True),
    ("import network", False),
    ("from netty import x", False),
    ("# import net", False),
])  # fmt: skip
def test_what_reaches_a_module_by_its_import_lines(tmp_path, line, reaches):
    (tmp_path / "net.py").write_text(NET)
    (tmp_path / "test_other.py").write_text(f"{line}\n\n\ndef test_x():\n    pass\n")
    got = run("check", "--repo", tmp_path, "net.py")
    assert ("test_other.py" in got.stdout) is reaches, got.stdout


def test_what_reaches_by_name_a_package_and_a_test_itself(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("X = 1\n")
    (tmp_path / "net.py").write_text(NET)
    (tmp_path / "net_test.py").write_text("def test_named():\n    pass\n")
    (tmp_path / "test_pkg.py").write_text(
        "from pkg import X\n\n\ndef test_x():\n    assert X == 1\n"
    )
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "test_net.py").write_text("import net\n")
    assert "1 test file reaches it (net_test.py): 1 passed." in run(
        "check", "--repo", tmp_path, "net.py").stdout  # fmt: skip
    assert (
        "(test_pkg.py): 1 passed."
        in run("check", "--repo", tmp_path, "pkg/__init__.py").stdout
    )
    assert (
        "(net_test.py): 1 passed."
        in run("check", "--repo", tmp_path, "net_test.py").stdout
    )


def test_a_module_no_test_imports(tmp_path):
    (tmp_path / "lone.py").write_text("X = 1\n")
    got = run("check", "--repo", tmp_path, "lone.py")
    assert (
        got.returncode == 0
        and got.stdout == "lone.py compiles; no test file imports it.\n"
    )


def test_more_than_twenty_test_files_runs_the_first_twenty(tmp_path):
    (tmp_path / "net.py").write_text(NET)
    for i in range(22):
        (tmp_path / f"test_n{i:02}.py").write_text(
            "import net\n\n\ndef test_x():\n    pass\n"
        )
    got = run("check", "--repo", tmp_path, "net.py")
    assert "20 test files reach it (test_n00.py, " in got.stdout
    assert ", the first 20 of 22): 20 passed." in got.stdout


@pytest.mark.parametrize("call", [
    {"hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": {"file_path": "net.py"}},
    {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}},
    {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {}},
    {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": "net.py"},
])  # fmt: skip
def test_any_other_call_prints_nothing(repo, call):
    got = run("run", "--repo", repo, call=call)
    assert got.returncode == 0 and got.stdout == ""


def test_a_file_outside_the_repository_or_with_nothing_to_check(repo, tmp_path):
    (tmp_path / "away.py").write_text("x = = 1\n")
    (repo / "notes.md").write_text("# notes\n")
    for path in (tmp_path / "away.py", repo / "notes.md", repo / "gone.py"):
        got = run("run", "--repo", repo, call=edit(path))
        assert got.returncode == 0 and got.stdout == "", path


def test_the_calls_cwd_is_the_repository_without_repo(repo):
    doc = said(run("run", call=edit("net.py", repo=repo)))
    assert doc["decision"] == "block"


def test_a_python_without_pytest_is_said(repo, tmp_path):
    fake = tmp_path / "py"
    fake.write_text("#!/bin/sh\necho 'No module named pytest'\nexit 1\n")
    fake.chmod(0o755)
    doc = said(run("run", "--repo", repo, "--python", fake, call=edit(repo / "net.py")))
    assert doc["reason"].endswith(
        f"and failed:\npytest isn't installed for {fake}, so no test was run"
    )


def test_tests_that_run_too_long_are_stopped(repo):
    (repo / "tests" / "test_net.py").write_text(
        "import time\nimport net\n\n\ndef test_slow():\n    time.sleep(30)\n"
    )
    doc = said(run("run", "--repo", repo, "--timeout", "2", call=edit(repo / "net.py")))
    assert doc["reason"].endswith("the tests ran past 2 seconds and were stopped")


def test_a_python_that_wont_start(repo, tmp_path):
    doc = said(
        run(
            "run",
            "--repo",
            repo,
            "--python",
            tmp_path / "nope",
            call=edit(repo / "net.py"),
        )
    )
    assert "didn't start" in doc["reason"]


def test_check_is_the_same_for_a_person(repo, tmp_path):
    got = run(
        "check", "--repo", repo, "net.py", "tests/test_net.py", tmp_path / "away.py"
    )
    assert got.returncode == 42
    assert got.stdout.count("and failed:") == 2
    assert f"{tmp_path / 'away.py'}: not in {repo}" in got.stdout
    (repo / "net.py").write_text(NET.replace("3", "5"))
    got = run("check", "net.py", cwd=repo)
    assert got.returncode == 0 and got.stdout.endswith(": 1 passed.\n")
    (repo / "notes.md").write_text("# notes\n")
    assert run("check", "notes.md", cwd=repo).stdout == "notes.md: nothing to check.\n"


def test_first_runs_the_tests_named_alone_and_the_rest_only_when_they_pass(repo):
    """A fixer's try that leaves its own test failing is known in that
    test's time, not the file's: the slow test isn't run for it."""
    (repo / "tests" / "test_net.py").write_text(
        (repo / "tests" / "test_net.py").read_text()
        + "\n\ndef test_slow():\n    import time\n    time.sleep(3)\n    assert 0\n"
    )
    first = (
        "--first",
        "tests/test_net.py::test_retry_limit",
        "--first",
        "away.py::test_x",
    )
    got = run("check", "--repo", repo, *first, "net.py")
    assert got.returncode == 42
    assert "test_retry_limit" in got.stdout and "test_slow" not in got.stdout
    assert "test file reaches it (tests/test_net.py), and failed:" in got.stdout
    (repo / "net.py").write_text(NET.replace("3", "5"))
    got = run("check", "--repo", repo, *first, "net.py")
    assert got.returncode == 42, "it passed, so the file ran"
    assert "FAILED tests/test_net.py::test_slow" in got.stdout
    assert "test_retry_limit" not in got.stdout
    got = run(
        "check", "--repo", repo, "--first", "tests/test_net.py::test_gone", "net.py"
    )
    assert got.returncode == 42, "a test it can't find: the file runs as without it"
    assert "FAILED tests/test_net.py::test_slow" in got.stdout


@pytest.mark.parametrize("argv", [
    [], ["look"], ["run", "net.py"], ["check"], ["run", "--repo"], ["run", "--repo", ""],
    ["run", "--timeout", "0"], ["run", "--timeout", "x"], ["run", "--python", "a", "--python", "b"],
    ["run", "--fast"], ["run", "--first", "tests/test_net.py::test_x"],
    ["check", "--first", "tests/test_net.py", "net.py"], ["check", "--first"],
])  # fmt: skip
def test_a_bad_command_line_is_refused_and_names_the_script(argv):
    got = run(*argv, call="{}")
    assert got.returncode == 2 and "hook_checks.py" in got.stderr


def test_a_call_it_cant_read_or_a_repo_that_isnt_a_folder_is_refused(repo, tmp_path):
    for call in ("not json", "[1]", ""):
        got = run("run", "--repo", repo, call=call)
        assert got.returncode == 2 and "isn't a JSON object" in got.stderr
    got = run("run", "--repo", tmp_path / "none", call=edit("net.py"))
    assert got.returncode == 2 and "is not a folder" in got.stderr
    got = run("check", "--repo", tmp_path / "none", "net.py")
    assert got.returncode == 2 and "is not a folder" in got.stderr


def test_a_long_failure_is_cut_in_its_tracebacks_never_in_what_failed():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "hook_checks", HERE / "hook_checks.py"
    )
    hc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hc)
    out = "\n".join(
        ["=" * 20 + " FAILURES " + "=" * 20]
        + [
            f"___ test_{i} ___\n    assert f({i})\nE   AssertionError: {i}"
            for i in range(40)
        ]
        + ["=" * 10 + " short test summary info " + "=" * 10]
        + [f"FAILED test/test_x.py::test_{i} - AssertionError: {i}" for i in range(40)]
        + ["40 failed in 0.1s"]
    )
    said = hc.failures(out).splitlines()
    assert len(said) == hc.LINES + 1, "the cap, and the line that says what was cut"
    assert [s for s in said if s.startswith("FAILED ")] == [
        f"FAILED test/test_x.py::test_{i} - AssertionError: {i}" for i in range(40)
    ]
    assert "[80 more lines not shown]" in said, "120 traceback lines, 40 kept"
