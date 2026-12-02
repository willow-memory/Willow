<!-- willow-addon
section: Finding things
line: Everyone your files name, and every place each is mentioned.
source: new
added: 2026-10-27
version: 0.2.0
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
it isn't a month's or a weekday's name, which also come and go, or a value code
writes capitalized (None, True, False).

**What isn't a person's doing.** Called just after a thing's word (a, an,
the, is, was, also, so, within two words of it) names the thing: "a scooter
rally called Scotch Turkey Fest" and "the town is called Moab" call no one,
while "Dad called Nell" and "then called Ferris" still do. And a line of a
code file (.py, .ts, .astro, .sql, .sh and the like) is never a person's
doing: "calls Willow server" is a function called, and "Keep replies short"
a prompt's instruction. A code file's lines still mention a name the rest of
the folder makes a person. A web page is not code. Every word
that passes is a person, and the roster says what it counted, never who
matters: a town someone "left" can stand in it (Odile's roster seats a
Creek), and reading the roster is how you'd notice.

**A mention is a line.** Every line that writes the name, in any case,
counts once and is cited; the drill-down lists them oldest first, dated by
the line, the nearest date above it in its file, or the file's name, undated
mentions last, and the roster's spans skip what no date reaches.

On willow's demo folders the rosters come out as the families they are:
Hollis's Nell, Dad, Mom, Dana, Ferris and Dr Marchetti; Bernadette's Bernie,
Gerry, Mags and Siobhán; Teodora's Teo, Sam, Row, Maisie, Ana and Jo;
Odile's Kati, Harriet, Everett and Cyrus — 44 names for Odile, a few of them
places that moved. NASA, a scooter-rally archive in the SAFE App Store, used
to seat Willow, Keep and Scotch, from its code and a rally's name; it seats
no one now, until its narrators' own stories name the people they rode with.

It only reads, and the same folder gives the same bytes. Exit codes, the
kernel's: 0 people found; 42 none, or WHO is no one the files name; 2
refused.

**Uses:** the kernel's `chunks`, `words`, `newest`, `FUNCTION` and `config`.

**Never:** changes your files; writes anything, even the record; keeps a
list of names; says who matters.
