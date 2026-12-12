"""What can be taken away, taken away, and what's left still works.

Two copies of the repo, each stripped and run:

- **Without GitHub:** `.github/` and `adapters/stdlib/github/` deleted, and
  the add-on list regenerated, as anyone removing an add-on does.
  The kernel, its beats, every other add-on's tests and the vectors all
  pass, so willow is worked on the same with no host at all, or another.
- **The kernel alone:** all of `adapters/` deleted. The kernel's tests, its
  beats and the vectors pass: nothing in the base leans on an add-on.

The docs (`test_docs.py`) aren't run on either: they describe the repo as
it's published, and a stripped copy has removed files they name.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
HOST = ("adapters/stdlib/github/", ".github/")


def listed() -> list[str]:
    got = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True)  # fmt: skip
    return [f for f in got.stdout.splitlines() if (ROOT / f).is_file()]


def stripped(tmp: Path, without: tuple[str, ...]) -> Path:
    """A copy of the repo with every path under `without` left out, committed
    in a git repo of its own, as a checkout would be (some add-ons ask git)."""
    copy = tmp / "willow"
    for rel in listed():
        if not rel.startswith(without):
            (copy / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, copy / rel)
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "stripped"]):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
                       cwd=copy, check=True, capture_output=True)  # fmt: skip
        if args[0] == "init":  # the repo's own commits, reachable as in a checkout
            objects = subprocess.run(["git", "rev-parse", "--path-format=absolute",
                                      "--git-common-dir"], cwd=ROOT, check=True,
                                     capture_output=True, text=True).stdout.strip()  # fmt: skip
            (copy / ".git/objects/info/alternates").write_text(objects + "/objects\n")
    return copy


#: how long one run may take: a CI part's add-on tests, or each 16 files of
#: WILLOW_STRIP_ONLY's list (33 of them took 835 s of 900 run alone, #397)
PART, PER = 900, 16


def timeout() -> int:
    """PART seconds, and PART again for each PER files WILLOW_STRIP_ONLY
    names past the first PER: a long list is one run, not a CI part."""
    return PART * max(1, -(-len(only()) // PER))


def run(copy: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], cwd=copy, capture_output=True,
                          text=True, timeout=timeout())  # fmt: skip


REPORT = re.compile(r"^=+ (FAILURES|ERRORS) =+$", re.M)
SHOWN = 60_000


def why(stdout: str, stderr: str) -> str:
    """What a failed run said, from pytest's first report of a failure on.
    Its last lines are the summary, which names a failure and never says
    why: a demo failing three runs deep showed only "failing (exit 1)"."""
    m = REPORT.search(stdout)
    said = stdout[m.start() :] if m else stdout[-2000:]
    return said[-SHOWN:] + stderr[-1000:]


def passes(copy: Path, *argv: str) -> None:
    got = run(copy, *argv)
    assert got.returncode == 0, f"{' '.join(argv)}:\n{why(got.stdout, got.stderr)}"


PYTEST = ("-m", "pytest", "-q", "-p", "no:cacheprovider")


def chunk() -> tuple[int, int]:
    """Which part of this file's work to do: WILLOW_STRIP_CHUNK=K/N, as CI's
    tests:strip-K sets it, or (1, 1), all of it. CI cuts the add-on tests
    over N-1 jobs, since all of them in one went on for eight minutes; the
    first has the rest of this file's work, as long as one of the others."""
    k, n = os.environ.get("WILLOW_STRIP_CHUNK", "1/1").split("/")
    return int(k), int(n)


def only() -> list[str]:
    """WILLOW_STRIP_ONLY: test files, by spaces, to run in the stripped copy in
    place of every add-on's, as test-impact asks for a change that reaches
    this file by import: a change's own tests, without GitHub, in seconds."""
    return os.environ.get("WILLOW_STRIP_ONLY", "").split()


def adapter_args(copy: Path) -> list[str]:
    """What pytest runs of the add-ons in `copy`: all of adapters/stdlib, or
    this chunk's test files of it, cut as ci.py cuts them, none for the first;
    or, with WILLOW_STRIP_ONLY, the files it names that the copy still has."""
    if only():
        return [f for f in only() if (copy / f).is_file()]
    k, n = chunk()
    if n == 1:
        return ["adapters/stdlib"]
    if k == 1:
        return []
    spec = importlib.util.spec_from_file_location(
        "willow_ci_for_strip", ROOT / "adapters" / "stdlib" / "ci" / "ci.py"
    )
    ci = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ci)
    return ci.chunks(ci.adapter_tests(copy), n - 1, copy)[k - 2]


def test_a_long_list_of_files_has_time_for_each_part(monkeypatch):
    for n, want in ((0, 900), (1, 900), (16, 900), (17, 1800), (33, 2700)):
        monkeypatch.setenv("WILLOW_STRIP_ONLY", " ".join(f"t{i}.py" for i in range(n)))
        assert timeout() == want, n


def test_without_github_everything_else_passes(tmp_path):
    copy = stripped(tmp_path, HOST)
    assert not (copy / ".github").exists() and not (copy / "adapters/stdlib/github").exists()  # fmt: skip
    passes(
        copy, "adapters/stdlib/readme/readme.py", "write"
    )  # as anyone removing an add-on would
    first = chunk()[0] == 1 and not only()
    if first:
        passes(copy, "kernel.py", "test")
    args = adapter_args(copy)
    if only() and not args:
        return  # every file it named was GitHub's, gone from the copy
    passes(copy, *PYTEST, *(["test_kernel.py"] if first else []), *args)
    if first:
        passes(copy, *PYTEST, "vectors/test_vectors.py", "-k", "as_it_is_now")


def test_the_kernel_alone_passes(tmp_path):
    if chunk()[0] != 1:
        pytest.skip("in the first chunk")
    copy = stripped(tmp_path, ("adapters/",) + HOST)
    assert not (copy / "adapters").exists()
    passes(copy, "kernel.py", "test")
    passes(copy, *PYTEST, "test_kernel.py")
    passes(copy, *PYTEST, "vectors/test_vectors.py", "-k", "as_it_is_now")


@pytest.mark.parametrize("without", [HOST, ("adapters/",) + HOST])
def test_a_leftover_dependency_would_be_caught(tmp_path, without):
    """The strip can fail: a test that reaches for what was taken fails it."""
    if chunk()[0] != 1:
        pytest.skip("in the first chunk")
    copy = stripped(tmp_path, without)
    (copy / "test_kernel.py").write_text(
        (copy / "test_kernel.py").read_text(encoding="utf-8")
        + "\n\ndef test_planted():\n    assert (HERE.parent / 'adapters/stdlib/github/host.json').is_file()\n",  # fmt: skip
        encoding="utf-8",
    )
    assert run(copy, *PYTEST, "test_kernel.py").returncode == 1


def test_a_failure_is_shown_from_its_report_not_its_last_lines():
    table = "".join(f"demo:{n:<14} satisfied\n" for n in range(200))
    out = ("." * 72 + "\n") * 40 + "=" * 35 + " FAILURES " + "=" * 35 + "\n"
    out += "E   assert 'Prince Aldric is free' in rest\n" + table + "1 failed\n"
    said = why(out, "")
    assert "Prince Aldric is free" in said and said.endswith("1 failed\n")
    assert "." * 72 not in said  # the progress dots before the report aren't
    assert why("ok\n" * 2000, "boom") == ("ok\n" * 2000)[-2000:] + "boom"
