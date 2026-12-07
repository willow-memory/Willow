<!-- willow-addon
section: Reading more kinds of files
line: WhatsApp and Telegram exports, one dated line per message.
source: new
added: 2026-10-23
version: 0.1.3
writes: to
network: none
role: reads
output: mirror
reads: .json, .txt
-->
# chats

WhatsApp text exports and Telegram JSON exports, written out as one dated line
per message, so the kernel can answer from them.

    python adapters/stdlib/chats/chats.py mirror --from FOLDER --to MIRROR [--day-first | --month-first]

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

    2024-12-03 08:10  Dev Raman: I can do 600 tonight

Each message is one line: its day, its time, who sent it and the text. A
WhatsApp continuation line belongs to the message above it, and a Telegram text
given as a list of pieces is joined into one. Messages are grouped by day, with
a blank line between days, so each passage the kernel serves is one day of one
chat. chats/Dev.txt in FOLDER becomes MIRROR/chats/Dev.txt.txt. Files that
are not chat exports are not counted; a chat it cannot read is skipped and
counted. Telegram service messages (no sender) are left out.

**Date order.** A WhatsApp export writes day and month in the phone's order, so
the order is decided once per file from the file's own dates: a first number
over 12 means day first, a second number over 12 means month first. A file that
never settles it is written with its dates as they were given, and
`(date order unknown)` is written once at the top. `--day-first` or
`--month-first` settles it. A file whose dates contradict the flag is skipped.
It never guesses.

A WhatsApp file counts as a chat only when most of its non-blank lines start with
a date, so a file of long multi-line messages can fall below that and is not
counted.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.

**Exit codes:** 0 wrote some; 42 nothing readable; 2 refused (MIRROR inside
FOLDER or the other way round, or FOLDER not a folder).

**Uses:** nothing from the kernel's functions, only its exit codes. Its tests
run `kernel.py` `init` and `bite` on the mirror it writes.

**Where each passage came from** is in a hidden map beside its mirror,
`MIRROR/.places/<same path>.txt.json`, which the kernel never reads, as
[the mirror contract](../ci/README.md#the-mirror-contract) says: each
message on its lines in a WhatsApp export (`lines 12-14` with its
continuations), a Telegram message by its id (`message 4417`), and the
date-order note on the `whole file` it is about.

**Never:** writes inside FOLDER, changes an original, guesses a date order, or
goes online.
