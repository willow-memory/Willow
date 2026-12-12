<!-- willow-addon
section: Assistants
line: Where a bug most likely is: the functions your failing tests ran and your passing tests mostly didn't, ranked, before anyone reads the code.
source: new
added: 2026-12-04
version: 0.1.0
writes: nothing
network: none
role: suggests
-->
# suspects

Where a bug most likely is: the functions your failing tests ran and your passing tests mostly didn't, ranked, before anyone reads the code.

```
python adapters/stdlib/suspects/suspects.py --repo DIR [--python PY] [--timeout S] \
    [--most N] [--json] TEST...

0.87  calendar.py:182  itermonthdays  (16 of 16 failing tests ran it; 5 passing did)
0.82  calendar.py:254  yeardays2calendar  (14 of 16 failing tests ran it; 2 passing did)
```

A traceback says where a failure was seen, which is often not where the bug
is: a test built on unittest names only its own line, and a wrong number
three calls down shows up as a wrong answer at the top. This runs the tests
you name once, with pytest and a small plugin of its own, and notes which
functions of the repository's own code each test called (test files left
out). A function the failing tests ran and the passing ones didn't is the
likeliest place, and comes first.

**The score** is Ochiai's, from spectrum-based fault localization: the
failing tests that ran a function, over the square root of all failing tests
times every test that ran it. 1 when every failing test ran it and no
passing test did; 0 when no failing test did, and those aren't said. Ties go
to the one more failing tests ran, then fewer passing, then by place. With
`--json`, a list of `{"path", "line", "name", "score", "failed", "passed"}`;
the line is the function's first.

**What it can't tell apart.** Two functions every test runs together, such
as a conversion and its inverse, tie. It ranks functions, not lines, and a
bug in code no test runs is never ranked. It is a place to look first, never
a verdict.

**What it touches.** Nothing is written: no file of the repository, no
bytecode, no pytest cache; the plugin hands its record back on standard
output. It reads no key, goes nowhere, and decides nothing. `--python` runs
the tests with another Python (3.9 or later, with pytest), so a project's own
environment is the one that runs them.

Exit codes are the kernel's: 0 suspects ranked; 42 nothing to rank (no test
failed, or none ran the repository's own code); 2 refused (a bad command
line, a test that isn't a file of the repository, tests that couldn't be run
or took longer than `--timeout`, 300 seconds by default).
