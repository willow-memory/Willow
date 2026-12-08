<!-- willow-addon
section: Finding things
line: Dates the kernel doesn't read, in EDTF: doubt kept ('about 1880', 'sometime in March'), worded days, old years ('450 BC').
source: new
added: 2026-10-27
version: 0.2.1
writes: nothing
network: none
role: page
-->
# fuzzy-dates

A family history says "about 1880", a letter "sometime in March", a label
"the 1990s". The kernel's dates are exact days, so these say nothing to it;
this reads them with the doubt kept, in EDTF (ISO 8601-2, the library
world's format for exactly this), each with the phrase as written and where
it is.

```
python adapters/stdlib/fuzzy-dates/fuzzy_dates.py --box DIR

1880~      about 1880             family/gran.md:4
188X       the early 1880s        family/gran.md:9
1944-21    spring 1944            letters/war.md:2
XXXX-03    sometime in March      notes.md:7
1880/1885  between 1880 and 1885  family/tree.md:3
../1900    before 1900            family/tree.md:8
3 fuzzy dates, the doubt kept
```

**The grammar is words, small and said in full**, and nothing else is
guessed: about, around, circa, roughly or approximately before a month and
year or a year (`1880~`, `1972-03~`); maybe, possibly or perhaps before a
year (`1880?`); a decade, with or without early, mid or late (`188X`);
spring, summer, autumn, fall or winter of a year (EDTF's seasons, `1944-21`
to `1944-24`); before or after a year (`../1900`, `1950/..`); between one
year and another, or from one to another (`1880/1885`); sometime in a
month (`XXXX-03` for a year unsaid); early or late in a year, the early or
latter part of it, or the close, end or beginning of it (`1872`); and a year
said as two digits, in '79 or of '79, or a season of it, spring of '79
(`XX79`, `XX79-21`: the century is unsaid, so the format leaves it
unspecified and the add-on does not choose one); and a month and its year
with no day, March 1972, May of 2003 or the ISO 2003-05 (`1972-03`), the
day being the doubt. A year is four digits, 1000
to 2999, or said with its era (below), so a price, a page number or "about 500 people" never reads as one,
and a bare question mark is a sentence's, not a date's; a two-digit year
needs its apostrophe, and `'60s` is a decade, not a year. Early, mid and late
stay in the phrase shown, not the EDTF: the decade, or the year, is what the
format can carry.

The two-digit and early-or-late shapes came from reading a county's old
histories, where "late in 1893", "very early in the year 1873" and "in the
spring of '79" are how a date is said and none of the other shapes read them.

**A day the kernel reads is left to it; one it doesn't is read here.** The
kernel's `newest` reads a day in numbers in the years 1900 to 2099
(2003-05-01, 21/10/2026). This reads a day in words at any year ("3 March
1972", "the 3rd of March 1972", "April 25, 1759", "12 MAR 1871", as a
family tree writes one: `1759-04-25`), and a day in numbers in a year
outside the kernel's (1759-04-25, and 25/04/1759 only where the day can't
be taken for the month, as the kernel reads). A day no month has (31 April)
is none; February may have its 29th in any year, since an old record's
calendar may leap where today's wouldn't. Run together, 17590425 is left
unread: an order number or an ID would read as a day in some past year.

**A year with its era reads back to the first:** AD 950, 1066 AD, 450 BC,
5 BCE, with about, circa, before or after (`0950`, `1066`, `-0449`,
`-0004`, `-0449~`, `../-1199`). EDTF counts as astronomers do, so 1 BC is
`0000` and 450 BC `-0449`; no one says 0 AD, and it reads as nothing. A
decade before Christ ("the 1200s BC") reads as nothing rather than as the
1200s. The era is in capitals, CE and BC after the year and AD either side,
and never before a lowercase word or inside a longer number: "12 ad
slots", "18 CE hours" (continuing education) and "CE 800-555-0177" (a
phone number, on Corwin's bank statement) are no years.

A day's month never reads as a month alone: 3 March 1972 is a day, and the
ISO month inside a longer name
(`2003-05-amerivespa`, a folder of rally photos) is no date. "May" is read
as the month before a year; "maybe" stays the doubt word. Overlapping readings keep the first, so the years
inside "between 1880 and 1885" read once, as the span.

On willow's demo folders, Hollis's piano ledger gives 198: 89 instruments
logged by their build decade ("1910s upright"), 83 days his mail writes in
words ("10 May 2024", "January 15, 2023"), 24 months his guild bulletins are
for. Days in words are most of the rest: Bernadette's 267 are nearly all her
notes', mail's and Kindle's ("20 June 2024", "23 February 2025"), and
Blackout's 40 the filings' ("November 5, 2026"); Teodora's 356 are her
invoices' months ("Services for May 2026") and her mail's and chats' days,
Odile's 289 her tuning log's next visits ("next: Feb 2024"), Corwin's 80
his licence letters' days and statements' months. Stewart's crossover notes give 3 ("from 2020 to 2023",
"April 2023"); Money Hour gives 1, and the other three folders none, and
say so.

It only reads, and the same folder gives the same bytes. Exit codes, the
kernel's: 0 fuzzy dates found; 42 none; 2 refused.

**Uses:** the kernel's `chunks` and `config`.

**Never:** changes your files; writes anything, even the record; reads a
doubt the words don't say, or a bare number as a year; reads a day the
kernel reads.
