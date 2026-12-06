<!-- willow-addon
section: Reading more kinds of files
line: Joplin's .jex export, read without unpacking it: each note as plain text with its title and dates.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
reads: .jex, .md
-->
# joplin

Your Joplin notes, searchable with their notebook and dates.

    python adapters/stdlib/joplin/joplin.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each note in the archive is written with its title, its notebook path and its
dates, then its text:

    note: Tomato notes
    notebook: Garden/Veg
    created: 2024-03-02; updated: 2024-03-05

    Plant out after the last frost.

A `.jex` is a tar archive and is read as one, without unpacking it to disk. The
notebook path is built from the notebooks' own parents. Notes in the trash, the
`key: value` metadata Joplin writes under each note, tags, pictures and other
resources are left out. Notes come in the order of their names in the archive;
a member over 5 MB is left out, and a file that is not a tar archive is
skipped and counted.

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
