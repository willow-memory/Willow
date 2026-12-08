<!-- willow-addon
section: Your own words
line: Which club or group put on an event on record, in a member's own word: each group's events listed, two members' different word both kept.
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

    python adapters/stdlib/hosted-by/hosted_by.py link --box DIR --to FOLDER --event TEXT --group NAME --by WHO [--kind WORD] [--at WHERE]... [--now TS]
    python adapters/stdlib/hosted-by/hosted_by.py list --box DIR [--group NAME] [--json]

**`link` keeps one member's word as a file of theirs**, in `--to`, their
own folder (it must be there), named for the event, the group and them:

    link --box nasa --to sweetpea --event "Camp Scoot 2007" --group Pharaohs --by SweetPea --kind rally
    wrote sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:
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
      riggs/2007-08 Camp Scoot -- Atomic SC (Riggs).txt:1         2007-08  Camp Scoot, said by Riggs on 2026-12-08
    ## Pharaohs
      sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:1  2007-08  Camp Scoot, said by SweetPea on 2026-12-08
    ## said two ways
      riggs/2007-08 Camp Scoot -- Atomic SC (Riggs).txt:1         2007-08  Camp Scoot: Atomic SC, said by Riggs
      sweetpea/2007-08 Camp Scoot -- Pharaohs (SweetPea).txt:1  2007-08  Camp Scoot: Pharaohs, said by SweetPea

An event two members gave to different groups is under each, and again
under "said two ways": both kept, neither chosen, as kept-clash keeps two
answers. `--group NAME` lists one group's.

The folder is the member's own words, as memoir keeps answers: nothing is
proposed or sealed here. What they said reaches anyone else only as an
answer they seal and send by share.

Writes only in `--to`; reads the box's files. Exit codes, the kernel's: 0 a
link written, or a list (`populated`, or `empty` when the box holds no
link); 2 refused.
