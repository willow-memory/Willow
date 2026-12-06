<!-- willow-addon
section: Reading more kinds of files
line: Readwise's highlights export: every highlight with its book or article, and your note on it.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
reads: .csv
-->
# readwise

Your highlights, searchable by book, article, day and what you wrote beside them.

    python adapters/stdlib/readwise/readwise.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each highlight of a Readwise export is a dated line, oldest first:

    2024-03-02  The Hobbit by J.R.R. Tolkien, location 120: "In a hole in the ground there lived a hobbit."  (note: the best opening)  [fantasy]
    2024-03-04  Staking tomatoes by Ana Lopez: "Tie the stem loosely."

The line has the day highlighted, the title and author, the location when the
export gives one, your highlight in quotation marks, your note in brackets and the
tags. A highlight with no text but a note is written as the note alone. The Amazon
book id, colour and other columns are not copied. Only a CSV with `Highlight` and
`Book Title` columns is read; other CSV is skipped and counted.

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
