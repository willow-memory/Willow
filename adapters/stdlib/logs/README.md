<!-- willow-addon
section: Reading more kinds of files
line: System and app logs (syslog, journald's export, nginx): each line dated, so you can ask when it started.
source: new
added: 2026-10-29
version: 0.1.3
writes: to
network: none
role: reads
reads: .log
-->
# logs

Your system and web-server logs, searchable by time, host, program and message.

    python adapters/stdlib/logs/logs.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each entry of a log is a dated line:

    2024-03-02 08:15  host sshd: Accepted publickey for ana from 10.0.0.2
    Mar 02 08:16  host cron: (root) CMD (run-parts /etc/cron.hourly)
    2024-03-02 08:17  192.0.2.7 GET /garden 200 1234

Four kinds are read: syslog (the classic `Mar  2 08:15:30 host sshd[1234]:`
form or rsyslog's ISO form), journald's export (`journalctl -o export`), a web
server's access log (nginx and Apache combined), and an application's own log,
an ISO time and then its level (`2026-02-27T08:03:10Z ERROR build 813 failed`,
`2026-02-27 08:03:10,412 [WARN] disk low`), the level kept. A classic syslog line has no
year and none is invented: it keeps its month and day as written. Process ids are
taken off, and a line that is not an entry (a stack trace) is left out. A file is
one of these when most of its first twenty lines are; any other `.log` is
skipped and counted, and one over 50 MB is not read.

Each file is written to MIRROR at the same relative path with .txt added.
A mirror bigger than the kernel reads from one file (1 MB) is cut between
entries into parts it can read, `<name>.txt`, then `<name>.part2.txt` and
on, so a busy day's journal isn't silently left out; parts a shorter earlier
run left behind are removed. A line over the kernel's 500 characters is broken at spaces, so the kernel reads all of it.
FOLDER is only read: hidden folders and files are skipped, and nothing is
written inside it. A file that can't be read is skipped and counted, never a
crash:

    wrote 2 files to MIRROR; skipped 1

Point the kernel at MIRROR to ask questions of it: `kernel.py init --pile MIRROR`.

**Exit codes:** 0 wrote some; 42 nothing readable; 2 refused (FOLDER is not a
folder, or MIRROR and FOLDER are inside one another).

**Uses:** the kernel's exit codes (`ALIVE`, `ESCALATE`, `REFUSED`); Python's
standard library for the format.

**Never:** writes inside FOLDER, modifies an original, writes anything outside
MIRROR, or goes online.
