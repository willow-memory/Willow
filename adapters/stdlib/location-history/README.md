<!-- willow-addon
section: Reading more kinds of files
line: Google Maps Timeline and other location exports: where you were, by day.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
reads: .json
-->
# location-history

Where you were, searchable by day and place.

    python adapters/stdlib/location-history/location_history.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each place visited and each trip is a dated line, oldest first, with the hours
it covers:

    2024-03-02 08:15-09:10  Kitchen Cafe, 1 High St, Leeds
    2024-03-02 09:10-09:40  walking 1.5 km
    2024-03-02 12:00-17:30  HOME (45.123, 7.456)

Two shapes are read: the Takeout "Semantic Location History" months (an object
with `timelineObjects`) and the newer Timeline export (an object with
`semanticSegments`). A visit is named by its place name and address, or by its
kind of place and position when that is all the export gives; a trip is its
type in lower case and how far, when stated. A stay across midnight shows both
days. The times are the file's own, to the minute. Raw location points are not
read; other JSON is skipped and counted.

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
