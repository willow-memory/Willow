<!-- willow-addon
section: Reading more kinds of files
line: CI run logs you downloaded (GitHub Actions, GitLab CI, Forgejo Actions): each failing step as a passage.
source: new
added: 2026-10-29
version: 0.1.2
writes: to
network: none
role: reads
reads: .log, .txt
-->
# build-logs

Your CI run logs, searchable by failing step and its last lines.

    python adapters/stdlib/build-logs/build_logs.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each step that failed is a short passage: its name, the time of its error, the
last lines it printed and the error itself:

    failed step: Run pytest (2026-10-29 03:28)
      FAILED tests/test_garden.py::test_sun - assert 5 == 6
      ##[error]Process completed with exit code 1.

Three logs are read, told apart by their lines: GitHub Actions and Forgejo
Actions (a timestamp on every line, steps opened with `##[group]`, errors marked
`##[error]`), the same as `gh run view --log-failed` prints it (job, step and
timestamp separated by tabs), and GitLab CI (`section_start:` markers and an
`ERROR: Job failed` line). A step keeps its last 15 lines before the error, with
colour codes taken off. A log with no failing step, or that is not one of the
three, is skipped and counted: a run that passed has nothing to find.

Each file is written to MIRROR at the same relative path with .txt added.
FOLDER is only read: hidden folders and files are skipped, and nothing is
written inside it. A file that can't be read is skipped and counted, never a
crash:

    wrote 2 files to MIRROR; skipped 1

Point the kernel at MIRROR to ask questions of it: `kernel.py init --pile MIRROR`.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.

**Exit codes:** 0 wrote some; 42 nothing readable; 2 refused (FOLDER is not a
folder, or MIRROR and FOLDER are inside one another).

**Uses:** the kernel's exit codes (`ALIVE`, `ESCALATE`, `REFUSED`); Python's
standard library for the format.

**Never:** writes inside FOLDER, modifies an original, writes anything outside
MIRROR, or goes online.
