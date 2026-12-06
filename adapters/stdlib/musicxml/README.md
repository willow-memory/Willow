<!-- willow-addon
section: Reading more kinds of files
line: MusicXML scores: titles, lyrics, tempo and performance markings as passages.
source: new
added: 2026-10-29
version: 0.1.1
writes: to
network: none
role: reads
reads: .musicxml, .xml
-->
# musicxml

Your scores, searchable by title, composer, words and markings.

    python adapters/stdlib/musicxml/musicxml.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each score is written as what can be read in words:

    title: Evening Song
    composer: Ana Example; lyricist: Ben Sample
    parts: Soprano
    key: G major; time: 3/4; tempo: 72
    markings: m.1 Andante; m.1 p
    lyrics (Soprano): Evening comes

The title is the work title, then the movement title when it differs; the
composer and lyricist are the credits of that type. The key, time and tempo are
the first the score gives. Markings are the words and dynamics of the first
part, each with its measure. Lyrics are each verse's syllables in order, joined
where the score splits a word across notes. The notes themselves are not copied. Only a
partwise score is read (a `.mxl` is a zip and is not), `.xml` files that are
not a score are skipped and counted, and a file that declares entities is not
read.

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
