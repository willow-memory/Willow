<!-- willow-addon
section: Assistants
line: A PostToolUse hook that runs the repo's fast checks on the file just edited and hands back only what failed, the same for the same file.
source: new
added: 2026-12-04
version: 0.1.0
writes: nothing
network: none
role: guards
tags: hooks
hands: whether the file just edited compiles, and what failed in the tests that reach it, to the assistant's model
-->
# hook-checks

After an assistant edits a file, the file is compiled and the tests that
reach it are run, and only what failed is handed back: a small model writes
the diff, and code tells it what broke, the same words for the same file.

```
python adapters/stdlib/hook-checks/hook_checks.py run [--repo DIR] [--python PY] [--timeout S]
python adapters/stdlib/hook-checks/hook_checks.py check [--repo DIR] [--python PY] [--timeout S]
    [--first TEST ...] FILE...
```

`run` is a PostToolUse hook. It reads the JSON Claude Code, Gemini CLI and
Cursor send on standard input, and after a Write, Edit or MultiEdit of a file
in the repository (`--repo DIR`, else the call's `cwd`, else here):

| Step | What it does |
|---|---|
| compiled | a Python file by Python's own `compile()`, a JSON file by the json module, a TOML file by tomllib (Python 3.11 and later); where it doesn't, the line it stops at, and no test runs |
| tested | the test files that reach it: `test_<name>.py` or `<name>_test.py`, or a test file whose import lines name its module; a test file edited is its own. pytest runs them under `--python` (this Python by default), in the repository, with no bytecode and no cache written |

```
src/net.py compiles; 1 test file reaches it (tests/test_net.py), and failed:
___________ test_retry_limit ___________
tests/test_net.py:7: in test_retry_limit
    assert net.RETRY_LIMIT == 5
E   assert 3 == 5
FAILED tests/test_net.py::test_retry_limit - assert 3 == 5
```

What comes back is only pytest's FAILURES and ERRORS and its summary lines,
with the repository's path and the run's timing taken out, at most 80
lines and twenty test files: the same file gives the same words. It is
printed as the JSON a PostToolUse hook prints, the words as its
`additionalContext` and, when something failed, a `block` decision's
`reason`, which Claude Code hands the assistant. The edit is already made;
a PostToolUse hook can only say what it did. A passing file says so in one
line; another call, a file outside the repository, or one with nothing to
check, print nothing.

`check` is the same for a person: each FILE checked, its words printed, and
exit 42 when any failed.

`--first TEST` (a pytest id, `tests/test_net.py::test_retry_limit`, given
again for each) runs those tests alone first, and the files that reach FILE
only when they all pass: a fixer trying one change after another learns a
try left its own test failing in that test's time, not the whole file's.
A TEST in no file that reaches FILE is left out, and one pytest can't find
in its file is passed over, the files run as without it. `--timeout` holds
for each of the two runs. Only `check` takes it.

Exit codes: 0 allowed (or `check` found nothing failing); 42 `check` found
a failure; 2 refused (a bad command line, a call that isn't a JSON object,
DIR not a folder).

**What reaches a file** is read from names and import lines, not from
running anything: a test that reaches a module through another, or imports
it by a name built at run time, isn't found, and the full suite is still
yours to run.

**Uses:** nothing but Python and, for tests, pytest under `--python`.

**Never:** writes a file of its own, edits or undoes the edit, runs a test
file outside the repository, or reads your key.
