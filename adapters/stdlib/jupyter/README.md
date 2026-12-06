<!-- willow-addon
section: Reading more kinds of files
line: Jupyter notebooks: Markdown cells, code and text outputs as passages, cited by cell.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
output: mirror
reads: .ipynb
-->
# jupyter

Your notebooks, searchable, cell by cell.

    python adapters/stdlib/jupyter/jupyter.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each notebook becomes text with one block for each cell, headed by its number
and kind, so a passage is cited by its cell:

    notebook: Tide analysis (python3, python)

    cell 1 (markdown)
    # Tides at the estuary

    cell 2 (code)
    df = load("harbours.csv")
    output:
    6 rows

A cell's source is written as it is. A code cell's text outputs follow under
"output:": printed text, a result's plain-text form, and an error's name and
message; the first 20 lines of each, and how many more. Pictures and other
binary outputs are left out, not guessed at. Raw cells are written as "raw",
and a cell with no source and no output is left out. Notebooks in the older
nbformat 3 are read too. The .ipynb_checkpoints folders Jupyter keeps are
skipped like any hidden folder.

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

**Where each passage came from** is in a hidden map beside its mirror,
`MIRROR/.places/<same path>.txt.json`, which the kernel never reads, as
[the mirror contract](../ci/README.md#the-mirror-contract) says: each
passage at its cell (`cell 4`), the title at `notebook metadata`.

**Never:** writes inside FOLDER, modifies an original, writes anything outside
MIRROR, or goes online.
