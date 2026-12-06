<!-- willow-addon
section: Reading more kinds of files
line: Google Keep from Takeout: notes, lists and labels as dated passages.
source: new
added: 2026-10-29
version: 0.1.2
writes: to
network: none
role: reads
reads: .json
-->
# google-keep

Your Keep notes and lists, searchable with their day and labels.

    python adapters/stdlib/google-keep/google_keep.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Takeout gives one JSON file for each note. Each is written as:

    note: Shopping (2024-03-02)
    labels: home, food

    [ ] milk
    [x] eggs

The day is when the note was created, in UTC. A text note keeps its text; a
list keeps each item, with a tick for the ones done. The title is the note's
own, or "(untitled)", and an untitled note with nothing in it is not written.
Notes in the bin are skipped and counted, as is any JSON that is not a Keep note.
Pinned, archived, colour and attachments are not copied.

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
