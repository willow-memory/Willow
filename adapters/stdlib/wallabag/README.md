<!-- willow-addon
section: Reading more kinds of files
line: wallabag's JSON or HTML export: saved entries as plain text, with their tags.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
reads: .json
-->
# wallabag

Your wallabag articles, searchable with their tags and highlights.

    python adapters/stdlib/wallabag/wallabag.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each entry is written, oldest first by the day it was saved, with its title,
URL, tags and highlights, then the article's text:

    2024-03-02  Tomato growing guide
    url: https://example.org/tomatoes
    tags: garden, veg
    highlight: "Stake early." (note: do this in April)

    Plant after frost.

The article is wallabag's saved HTML read as the kernel reads a page: scripts,
styles and tags out, entities read. An entry with no title is named by its URL.
Your annotations are kept as highlights with the note written on them. The
reading time, language and archived or starred marks are not copied. Only a
JSON file that is a list of entries with a `url` and a `content` is read (the
HTML export is not); other JSON is skipped and counted.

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
