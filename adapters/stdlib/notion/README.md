<!-- willow-addon
section: Reading more kinds of files
line: Notion's export zip, Markdown and CSV, as plain text with each page's title and path.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
reads: .zip, .csv
-->
# notion

Your Notion workspace, searchable by page, path and database row.

    python adapters/stdlib/notion/notion.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Point it at the zip Notion's export gives you: it is read as the zip it is,
without unpacking it, and so is a zip nested inside it (large exports come in
parts). Each page and database is written with its path:

    page: Garden / Veg / Tomato notes

    Created: March 2, 2024 8:15 AM
    Plant out after the last frost.

    table: Garden / Seed orders
    Name | Qty | Supplier
    Basil | 3 | Seeds Ltd

The path is the page's folders and title with Notion's 32-digit ids taken off,
joined with " / ". A page's first heading is its title and is not repeated; the
Markdown is otherwise kept as written. A database's CSV keeps its header and
rows, cells joined with " | ". Images and other files are not copied. A zip
whose pages are not named with Notion's ids is skipped and counted, and a member over 5 MB is left out, and a zip of more than 20,000 members is not read.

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
