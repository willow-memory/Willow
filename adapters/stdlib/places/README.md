<!-- willow-addon
section: Reading more kinds of files
line: KML and GeoJSON files: each place's name, note and coordinates as a passage.
source: new
added: 2026-10-29
version: 0.1.2
writes: to
network: none
role: reads
reads: .kml, .geojson, .gpx
-->
# places

Your saved places, searchable by name and by what you wrote about them.

    python adapters/stdlib/places/places.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each place becomes a paragraph, so a question about a place finds its name,
your note on it, and where it is. Three kinds of file are read, by extension:
.kml, .geojson and .gpx.

    place: Allotment (Leeds / Plots)
    note: Plot 14, the gate sticks.
    at 53.80080, -1.54910

| File | Each place is | Its note is |
|---|---|---|
| KML | a Placemark, with the folders it is in | the description, HTML taken off |
| GeoJSON | a Feature, named by name, title or label | description, note, comment, text or address |
| GPX | a waypoint, route or track | the description and comment |

A point is written as latitude then longitude, five decimals. A line or an area
is written as its kind and its first point ("line of 120 points from ..."); the
rest of its shape is not copied. A place with no name is "unnamed place".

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
