<!-- willow-addon
section: Reading more kinds of files
line: A Trello board's JSON export: cards, checklists and comments, by list.
source: new
added: 2026-10-29
version: 0.1.2
writes: to
network: none
role: reads
reads: .json
-->
# trello

Your Trello boards, searchable by list, card and comment.

    python adapters/stdlib/trello/trello.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

A board is written as its name, then each open list with its open cards:

    board: Garden

    list: To do
    - Stake the tomatoes (due 2024-03-09) [urgent, veg]
      Use the long canes.
      checklist Tools: [x] canes, [ ] twine
      comment 2024-03-02 Ana: Borrow Ben's.

A card keeps its name, due day, label names, description, checklists (each item
ticked or not) and its comments, oldest first, with the day and who wrote them.
Archived lists and cards are left out, as are members, attachments and custom
fields. Only a JSON file with `lists` and `cards` is read; other JSON is skipped
and counted.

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
