<!-- willow-addon
section: Your own words
line: A question a week about your life, answered in your own words and kept, so your story is in your files.
source: new
added: 2026-12-02
version: 0.1.1
writes: to
network: none
role: words
output: report
-->
# memoir

A question a week about your life, answered in your own words and kept, so
your story is in your files. Or someone else's: a grandparent's, or a
community's, asked about what an archive of theirs already holds.

    python adapters/stdlib/memoir/memoir.py ask    --to FOLDER [--questions FILE] [--box DIR] [--every DAYS] [--now TS] [--json]
    python adapters/stdlib/memoir/memoir.py answer --to FOLDER [--questions FILE] (--text TEXT | --file FILE) [--now TS]
    python adapters/stdlib/memoir/memoir.py skip   --to FOLDER [--questions FILE] [--now TS]

`ask` gives the next question no file in FOLDER answers. `answer` keeps
what you said as a file of its own, named for the day and the question:

    # What rally was your first one?

    Answered 2026-12-02.

    Amerivespa 2004 in Washington. We rode down from Philly in the rain.

Your words are kept as you gave them, trimmed of blank lines at either end.
`skip` keeps that you passed a question by, so it isn't asked again.
FOLDER is yours: lay a box over it, or name it as one of a box's sources,
and what you said is asked like any other file, dated by its name.

**A question a week, or your own pace.** Once a question is kept, the next
comes seven days later; until then `ask` says when. A line in your list
sets your own pace, and it stays set, since the list is yours:

    every: 3 days

`every: 1` is a question a day, `every: 30` one a month, `every: 0` the
next one whenever you ask. `--every DAYS` sets the gap for one ask, over
the list's, and `--every 0` asks the next one now, for a sitting of
several.

**The questions.** With no list, it asks its own about a life, from the
start. `--questions FILE` gives your own, one a line, `#` lines and blank
lines skipped. A line beginning `then:` follows the question above it: it
is asked only once that one is answered, never after a skip, and with your
answer quoted above it:

    What rally was your first one?
    then: What do you remember about the ride there?

**What the box holds near what you said.** With `--box`, a follow-up also
shows the box's passages that hold what you said before, as a prompt for
the memory: each sentence of your answer searched the kernel's way (its
rank and the box's words list), the first passage each finds, at most
three, shown at its line that holds the most of your words. A passage of
FOLDER itself is never shown: your own answer isn't a prompt.

    memoir: populated, question 2 of 12: What do you remember about the ride there?
      question 2 of 12                                          What do you remember about the ride there?
    ## you said
      2026-12-02-what-rally-was-your-first-one.md               Amerivespa 2004 in Washington. We rode down from Philly in the rain.
    ## in the box
      archive/data/rallies/2004-06-amerivespa/meta.json.txt:21  Held in the nation's capital, Washington D.C.

That is NASA, the North America Scootering Archive, in the SAFE App Store:
its rallies made passages by [json-paths](../json-paths/), and its
oral-history questions as the list.

`ask` prints [a report](../ci/README.md#the-report-contract); `--json`
gives it as one JSON object. States and exit codes: `populated` (42) a
question waits on you; `empty` (0) every question is kept, or the next one
isn't due yet, and it says when. `answer` and `skip` print the file they
kept (0). 2 refused: no such folder, an unreadable list, a `then:` that
follows nothing, an `every:` that isn't a whole number of days or is set twice, a question asked twice, an empty answer, a file already
there.

**Uses:** the kernel's `config`, `read_words`, `pile_of_box`, `chunks`,
`rank`, `words`, `toks`, `held_by`, `FUNCTION` and `now`.

**Never:** writes anything but a new file in FOLDER, never over one;
writes a box or its record; makes FOLDER when it isn't there; reads the
key; asks a model, or anything off this machine. Nothing it keeps is
approved: what you said is your file, and an answer drawn from it is
sealed by you, as any other.
