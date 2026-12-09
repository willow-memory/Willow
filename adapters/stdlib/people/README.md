<!-- willow-addon
section: Finding things
line: Everyone your files name, and every place each is mentioned; who has died, once you sealed it.
source: new
added: 2026-10-27
version: 0.2.4
writes: nothing
network: none
role: page
-->
# people

The roster of the people your folder speaks of, most mentioned first, and,
named, any one of them with every place they're mentioned.

```
$ python adapters/stdlib/people/people.py --box DIR
  654  Nell       in 24 files, 2021-03-05 to 2026-09-20
  553  Dad        in 32 files, 2021-03-07 to 2026-10-18
   26  Ferris     in 6 files, 2021-03-26 to 2026-08-21
9 people, by what the files do with a name

$ python adapters/stdlib/people/people.py --box DIR ferris
2021-03-26  logbook/2021.txt:112          Ferris came by about the Steinway.
2026-08-21  messages/sms_dad_2026.txt:81  [2026-08-21 19:36] Dad: Ferris came by, we played cards
27 mentions of "Ferris" in 6 files
```

`--json` gives the roster and every drill-down at once, as one
[report](../ci/README.md#the-report-contract): a group a person, most
mentioned first, and a row a mention, its place and then its date and line.
A program that wants everyone's places asks once, and your folder is read
once, where asking a person at a time read it again for each. With a name,
only that person's group.

**A name is known by what the files do with it**, not by a list of names: it
is written capitalized at least as often as lowercase ("Walked" starts
sentences, but "walked" outnumbers it, so it is no one; a "kati" typed
quickly in a chat doesn't cost Kati her name); at least once it does a
person's thing — it speaks (a chat's stamped speaker line, "Kati said" and
the other speech verbs), or it comes, calls, rings, visits, meets, asks,
tells, thanks, pays or helps, or is rung, met, told or thanked by name — and
it isn't a month's or a weekday's name, which also come and go (a weekday's
short form too: "met Wed"), or a value code writes capitalized (None, True,
False).

**Credited by name.** "Organized by Fat Bastard and Just the Tiph", and
proposed, founded, run, led or started by: each name after the by, split at
a comma, "and" or "&", is a person, and a name of several words is kept
whole, a small word inside it (the, of, de, van, von and a few more) and
all ("Just the Tiph", "Teo van Dijk"). Its mentions are the lines that
write all of it, in any case, and it is asked whole:

    $ python adapters/stdlib/people/people.py --box DIR "just the tiph"

Hosted by isn't a credit: a town or a club hosts as often ("Hosted by
Ogden, Utah"). A name only credited is no one where the files also write it
before a year or an anniversary, as a club's or an event's ("Secret Society
- 2003", "Pharaohs 30th Anniversary"); a name that also does a person's
thing stands, whatever follows it.

A scene writes a person with their nickname in quotes beside the name
(Rowan "Bird" Hart, Ines ("Sparky"), Odette "Big Wheel" Marsh): the name
and the nickname are each a person, the nickname capitalized as the
nicknames add-on reads it, so a quoted "okay" is speech, and one of
several words kept whole. Quoted bare, without brackets, it needs the
surname after it: a newspaper quotes a title after a name as often
(Capitol "Mohawk", a singing society "Sloboda", South Omaha "Sun"). Each is held as a credited name is: no one where
the files also write it before a year or an anniversary. They stand as two
people; that Bird is Rowan is the nicknames add-on's words list, or a
keeper's listing (consent-register's `known`).

**What's theirs, with `--things`:** the things the files write as each
person's, an heirloom, a scooter, a recipe, a jacket. The shapes are the
ones a family's or a club's files use:

| As written | Read as |
|---|---|
| "Grandma's quilt", "Dad’s 1964 Vespa GS" | the quilt, the Vespa: theirs |
| "Deb said she'd bring her PX200 and her old blue jacket" | both Deb's: a her, his or their after the name, where the sentence names no one else |
| "The trophy that belonged to Al", "a jacket made by Deb" | theirs: belonged, made, built, painted, knitted, sewn, carved, given, left, willed, handed down, owned or ridden, to or by them |
| "Deb's husband", "her mother's" | no thing: a relative is a person |
| "Dad's got the keys", "Sam's put it in", "Sam's expires 2029" | no thing: Dad and Sam doing, not having |
| "Deb and Al swapped his tools for her tent" | no thing: whose is not said |
| `"Notes/Bernie's Vault/"` in a .py file | no thing: code's path |

```
$ python adapters/stdlib/people/people.py --box DIR --things
  Al       trophy, riding jacket
  Dad      1964 Vespa GS, Lambretta
  Deb      PX200, old blue jacket
  Grandma  quilt
4 people with things your files write as theirs

$ python adapters/stdlib/people/people.py --box DIR deb --things
    1  old blue jacket  shoebox.txt:4
    1  PX200            shoebox.txt:4
2 things your files write as Deb's
```

A thing is up to four words, ending where a stop, a mark, a number or
another person does ("her garage since 2021" is the garage). A word alone
that only points back ("Sam's favourite.", "on her mind") is none. A name
after the 's is kept ("Mom's Weiler", a piano; "Pat's Helen", a person),
marked `(?)`: the list says what it counted, and you weigh it. Once you seal
what the word is (`Word: Helen`, `Is: person`, as
[things-ask](../things-ask/) suggests), a person leaves every list of
things and a thing loses its mark. `--json` gives a group a
person and a row a line, its thing first.

**What `--things` misses, said rather than hidden.** A word that says
where or how a thing went doesn't end its name yet: "Rode Deb's Vespa home
in the rain" lists "Vespa home", and "Walked Grandma's Biscuit round the
park" lists "Biscuit round" (which also hides that Biscuit is one word to
weigh). Words like home, round, along, across and past belong among the
words a thing ends before; a stop or a comma after the thing avoids it.

**Events, with `--events`:** the gatherings the files name, as the
roster is, and with WHO every line naming one. An event is a name before
a year or an anniversary ("Amerivespa 2004", "Pharaohs 30th Anniversary",
the club's anniversary, not the club), or one of two words or more ending
in an event's word: rally, run, ride, fest, weekend, parade, reunion,
picnic, wedding, funeral, day and the like ("Duluth Blister Run", "Harter
Family Reunion"). A single word is one only written before a year twice
or more, and never a month, a season or an event's word alone ("Aug
2004", "Spring 1987", "Rally 2004"). A number before a street is a
house's, not a year ("Address 2071 SW Park Avenue"), and "14 years" says
how long, not which ("worked on the Spade Ranch 14 years").

**And what each holds, with `--events --things`:** read as a place's
things are (place-names), and what it was for or during:

| As written | Read as |
|---|---|
| "the Amerivespa 2004 patch", "Amerivespa's raffle" | Amerivespa's |
| "the Concours d'Elegance at Amerivespa 2004" | Amerivespa's: a name at it |
| "the quilt was made for the Harter Family Reunion" | the reunion's: what it was for |
| "At the Harter Family Reunion, the pie contest went to Aunt May" | the reunion's: what was at it |
| "the Big Wet One Rally scooter rally", "Scooter Rage XX" | no thing: what it is, and its number |

```
$ python adapters/stdlib/people/people.py --box DIR --events --things
  Amerivespa             Concours d'Elegance, patch, raffle
  Harter Family Reunion  quilt, pie contest
2 events with things your files write as theirs
```

No person is an event's thing ("Deb at Amerivespa"), and a club written
before a year is shown as one ("Pharaohs" on NASA): the roster says what
it counted, and you weigh it.

**What isn't a person's doing.** Called just after a thing's word (a, an,
the, is, was, also, so, within two words of it) names the thing: "a scooter
rally called Scotch Turkey Fest" and "the town is called Moab" call no one,
while "Dad called Nell" and "then called Ferris" still do. And a line of a
code file (.py, .ts, .astro, .sql, .sh and the like) is never a person's
doing: "calls Willow server" is a function called, and "Keep replies short"
a prompt's instruction. A code file's lines still mention a name the rest of
the folder makes a person. A web page is not code. A name after left or
visited isn't a person's doing ("Train 54 left Portland", "we visited
Quebec"), nor a compass point after came ("he came West"), though one before them is ("Ferris left early"); nor one after a
or an and a word or two that describe it ("an old Indian came in": one of a
kind), nor a verb a hyphen joins ("so-called American hotel"). A paper's rank
before a name ("Col. Culp"), a body that meets or says ("The Rambler's
Club met", "the Army said"), and the home town after a name's of ("Mrs.
Heintz, of Covington visited") are no one either. Every word
that passes is a person, and the roster says what it counted, never who
matters: a town that does a person's thing can stand in it, and reading the
roster is how you'd notice.

**A mail's sender, a possessive, a street.** A mail header's person ("From:
Teo Marinescu <teo@…>") is someone by their whole name, unless the name is
one word or ends in a business's word ("Kellner Electric Supply"). A name's
possessive is the name ("says Gerry's Men's Shed" is Gerry). A street after
its name is no one ("Everyone on Harbor Street helped"), though Lane is a
name as often.

**A directory's entry.** A line that opens a city directory's way, a
surname, the given name (an initial or a middle name beside it) and a
comma, and gives a home after h, bds, res or rms ("Fairbrother Charles,
butcher, 60 Main, h 12 Prince"), is that person, by the whole name as it
stands. A scan's smudge before the name is passed over, a word of prose
never is ("We met Ada Okafor, and her h 12 friends" is no entry), and a
letter's greeting or a Mrs or Jr after the name isn't part of it. A
business's page, with no home on its lines, gives no one this way.

**The keeper's listings.** A sealed listing from
[consent-register](../consent-register/)'s `known` puts each mention of a
name under the person it says, by their listed name; where two listings
give the same name, the narrower one decides in its own files ("Marisol"
is Marisol Archuleta in the minutes, Marisol Vega everywhere else), and
consent-register's `export` and `about` read it the same way. A name the
roster takes but never finds mentioned has no row.

**Wide, for consent.** `persons(pile, wide=True)` keeps every word the
rules above pass over as likely no one: after left or visited, after a or
an, a quoted nickname with no surname after it, a weekday's short form, a
title or a court's role alone, a body, a home town, every person on a
line and not the first alone ("Marisol said … Femia kept one"), and more
of what people do (kept, gave, bought, sent, married, taught, worked,
lived, died, signed), which on a roster also takes "Roofing sent".
[consent-register](../consent-register/)
reads that way, since a word wrongly taken for someone only holds a file
for a grant, while a person missed lets it out without their say.

**A mention is a line.** Every line that writes the name, in any case,
counts once and is cited; the drill-down lists them oldest first, dated by
the line, the nearest date above it in its file, or the file's name, undated
mentions last, and the roster's spans skip what no date reaches.

On willow's demo folders the rosters come out as the families they are:
Hollis's Nell, Dad, Mom, Dana, Ferris and Dr Marchetti; Bernadette's Bernie,
Gerry, Mags and Siobhán; Teodora's Teo, Sam, Row, Maisie, Ana and Jo;
Odile's Kati, Harriet, Everett and Cyrus — 44 names for Odile, a few of them
places that moved. NASA, a scooter-rally archive in the SAFE App Store, used
to seat Willow, Keep and Scotch, from its code and a rally's name; now it
seats the four its rally notes credit, Sweetpea, Dudley, Fat Bastard and
Just the Tiph, and not the two clubs credited beside them.

**Who has died.** People die wherever a folder keeps their names, and the
roster says so once the box's keeper has: a person whose death is sealed in
the box (consent-register's `died`: who, the day, who said so) is shown
`died DATE` after their span, and their drill-down, and their group in
`--json`, opens with that record, cited where it is written. Only a sealed
death that still stands counts, matched to a roster name in any case; one
waiting on the seal counts for nothing, and a record that doesn't verify
gives no one dead. The roster never guesses a death from the files.

It only reads, and the same folder gives the same bytes. Exit codes, the
kernel's: 0 people found; 42 none, or WHO is no one the files name; 2
refused.

**Uses:** the kernel's `chunks`, `words`, `newest`, `FUNCTION`, `config`,
`read`, `sealed`, `standing` and `subject_of`.

**Never:** changes your files; writes anything, even the record; keeps a
list of names; says who matters; takes a host for a person.
