<!-- willow-addon
section: Your own words
line: Which club or group put on an event on record, in a member's own word or its name: each group's events, and series still to say.
source: new
added: 2026-12-08
version: 0.1.0
writes: to
network: none
role: words
-->
# hosted-by

Which club or group put on an event on record, in a member's own word: each
group's events listed, two members' different word both kept. For a club's
rallies, a society's reunions, a team's shows: the archive often has the
event and not who ran it, or only a guess, and the people who were there
know.

    python adapters/stdlib/hosted-by/hosted_by.py link --box DIR --to FOLDER --event TEXT --group NAME --by WHO [--kind WORD] [--at WHERE]... [--series [--years Y[-Y]]] [--now TS]
    python adapters/stdlib/hosted-by/hosted_by.py seed --box DIR --to FOLDER --groups FILE [--kind WORD] [--now TS]
    python adapters/stdlib/hosted-by/hosted_by.py list --box DIR [--group NAME] [--json]
    python adapters/stdlib/hosted-by/hosted_by.py series --box DIR [--kind WORD] [--waiting] [--json]

**`link` keeps one member's word as a file of theirs**, in `--to`, their
own folder (it must be there), named for its date, them and a fingerprint
of what it says, never its words (a club named "Secret Society" would be
taken for a key's file on the way in).
The folder is kept apart from what the box reads, never in its pile or a
source (a box's files are never written to), and comes in as any of the
member's files do, mirrored by a runtime's bring:

    link --box nasa --to sweetpea --event "Camp Scoot 2007" --group Pharaohs --by SweetPea --kind rally
    wrote sweetpea/2007-08 SweetPea 0a0033f540.txt:
      Camp Scoot 2007 was a Pharaohs rally, said by SweetPea on 2026-12-08.

Its first line says it in a sentence, so a question ("which club ran Camp
Scoot 2007") finds it once the box reads the folder; the lines under it say
it for `list`:

| Line | Is |
|---|---|
| `group:` | the club or group, as the member names it |
| `event:` | the event's title on record, its year at the end taken off |
| `when:` | its date on record: `2007-08`, or `2008` when a year is all it has |
| `on record:` | where the record is in the box, a line for each |
| `said_by:`, `said_on:` | who said it, and the day |

**An event is a record the box already holds**: a `title:` line, and a year
or a date on a line whose name says it is one (`year:`, `date_rally:`,
`date_start:`), as json-paths writes a rally. Every word of `--event` must
be in its title or its year. When they fit several, the title that is the
words exactly is it; when that still leaves several, none is chosen: each is
listed with where it is, and `--at WHERE` names the one. `--at` given twice
or more links the records that are one event told twice (a gallery's and a
page's). An event not on record is refused: say it in the box first.

**A member's word is never written over.** Saying it again is refused;
saying the event was another group's, when they said it already, is
refused with the file that says so: it is theirs to delete first.

**`list` gives each group's events in order**, from every link the box
holds: the files `link` wrote, and any record with a `group:` or `club:`
line, an `event:` or `rally:` line and a `said_by:` line:

    hosted-by: populated, 2 links, 2 groups, 1 event said two ways
    ## Atomic SC
      riggs/2007-08 Riggs 0a0997d9f6.txt:1        2007-08  Camp Scoot, said by Riggs on 2026-12-08
    ## Pharaohs
      sweetpea/2007-08 SweetPea 0a0033f540.txt:1  2007-08  Camp Scoot, said by SweetPea on 2026-12-08
    ## said two ways
      riggs/2007-08 Riggs 0a0997d9f6.txt:1        2007-08  Camp Scoot: Atomic SC, said by Riggs
      sweetpea/2007-08 SweetPea 0a0033f540.txt:1  2007-08  Camp Scoot: Pharaohs, said by SweetPea

An event two members gave to different groups is under each, and again
under "said two ways": both kept, neither chosen, as kept-clash keeps two
answers. `--group NAME` lists one group's.

**A series is one event year after year**: the same title without its
year, number, ordinal or numeral ("Slaughterhouse X - 2004",
"Slaughterhouse 2002"), and without "annual", "anniversary", "year" and the
`--kind` word. `link --series` links each of its events, a file each, and
`--years 2006-2012` only those years; an event of it the member already gave
to another group is left, and said. `series` lists each series and which of
its events have a group, the most events first; `--waiting` only those with
none, what is left for members to say:

    hosted-by: populated, 178 series, 703 events, 44 with a group
    ## camp scoot: 11 events, 2003 to 2012, 10 with a group
      rallies/2003-09-campscoot/meta.json.txt:1  2003-09  Camp Scoot - 2003: Atomic SC (said by SweetPea on 2026-12-08)

**`seed` links what an event's own name says**, from a groups list: one
group a line, its other names after ` = `, `#` a note:

    Boston Stranglers
    ASRA = American Scooter Racing Association

An event whose title holds one of a group's names, word for word, is linked
to it with `from: its name` in place of `said_by:`, and "by its name" in its
sentence, so no one's word is claimed for it; `list` says "from its name".
An event already linked to that group is passed by, so running it again
writes only what is new. A name is not always the host (a rally named for a
town, a club named for its rally): the list is what decides, and a member's
word beside it is listed both ways when they differ.

The folder is the member's own words, as memoir keeps answers: nothing is
proposed or sealed here. What they said reaches anyone else only as an
answer they seal and send by share.

Writes only in `--to`; reads the box's files. Exit codes, the kernel's: 0 a
link written (of a series, one at least), a seed, or a list (`populated`,
or `empty` when the box holds no link or no series); 2 refused.
