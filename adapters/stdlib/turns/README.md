<!-- willow-addon
section: Reading more kinds of files
line: An interview transcript's speaker turns (Interviewer:, Narrator:) as lines cited by speaker and time, the narrator's words apart.
source: new
added: 2026-12-06
version: 0.1.1
writes: to
network: none
role: reads
output: mirror
reads: .txt
-->
# turns

An interview transcript's speaker turns as lines the kernel reads, each
cited by its time and speaker; who is the interviewer said by the questions
they asked, never guessed; and the narrator's words alone, when that is all
that may come in.

    python adapters/stdlib/turns/turns.py mirror --from FOLDER --to MIRROR [--as "LABEL=NAME; ..."] [--questions FILE] [--only NAME]

    00:00:04  Interviewer: Where were you born, and who raised you?
    00:00:09  Narrator: In Cedar Grove. My gran raised me, mostly, after the flood.

**What is read.** A .txt transcript of turns, as the tools that transcribe
an interview on your own machine write one:

| Written as | By |
|---|---|
| `[SPEAKER_00]: Where were you born?` | WhisperX, with speakers |
| `S00: Where were you born?` | a speaker label and a colon, as noScribe and others label them |
| `[00:14:22] Interviewer: And the flood?` | a time first, in brackets or not |
| `Hazel Acorn (00:14:22): Up to the porch.` | a time after the speaker |
| `Speaker 1  0:05` on its own line, the words below | Otter's export |
| `JOHNSON: Where were you born?` under a title block, `[12]` between pages | an archive's typed transcript (an oral history library's, or one read out of a PDF by [pdf](../../deps/pdf/)) |
| `INT:` and `JM:`, its lines broken by blank ones | a typewritten transcript read by OCR |
| `[2.] Q. Mr. President, ...` and `THE PRESIDENT. No.` | a press conference or a hearing, its labels ending in a full stop |
| `MS. FENN: May it please the Court:` under a cover page, a line number down each page, an index at the back | a court reporter's transcript |

A label is one to three words, each starting with a capital or a digit
(SPEAKER_00, S01, Speaker 2, Interviewer, Hazel Acorn, Mrs. Fenn). A label
ending in a full stop is read in a file where more lines are turns that way
than with a colon, its last word in capitals and no other word stopped but
a title (`Q.`, `THE PRESIDENT.`, `Mr. SMITH.`), so in a file written with
colons an answer's "OK. Then we went" is never a speaker. An editor's
number before a turn (`[2.]`) is passed over. A line
after a turn with no label of its own is that turn's, joined to it with a
space; blank lines between turns are passed over, and so is what a page
leaves: its number alone or in brackets (`[12]`), a reader's `== page 3`,
and a running head or foot, a line met three times or more once its
numbers are set aside that ends no sentence and is no note in brackets
(`Oral History Project  Hazel Acorn`, `12 June 1973  4`); an index's line,
a third of it page references or a count beside a page (`gift [2] 3:4,9`;
a year is no reference); and, in a file not all in capitals, a heading in
capitals (`ORAL ARGUMENT OF HAZEL FENN`). A turn is
written as one line, or, when it is longer than the kernel reads of a
line, as several, cut between its sentences (between words, for a sentence
longer than that), each under its speaker and time, so an answer pages
long is read to its end. A mirror bigger than the kernel reads of a file
is written in parts (its name and part2, part3 and on), each
with its own places, as every reader writes. Times are written
HH:MM:SS, hours added where a transcript leaves them off and fractions
dropped, as [subtitles](../subtitles/) writes them; a turn without one is
written without.

**What is not guessed at.** A file is a transcript when its first line with
words is a turn and some speaker has two turns, or, after a title block of
up to 20 lines (who, where, when, by whom), two speakers each have two
turns. A cover page written as fields (`Date: April 15, 2024`) is passed
over as the opening, and said: the turns before the first speaker met three
times or more, whose labels are never met again after it and aren't like
a speaker's (a full name given once, the surname after, is a speaker's).
Any other .txt is skipped, and it says why, so a shopping list is
never read as one. A file that is turns
in shape is read as one, whatever it is ("Note: ... / Note: ..."). Hidden
files and folders are never read.

**Who is who.** `--as "SPEAKER_00=Interviewer; SPEAKER_01=Hazel Acorn"`
names the labels by hand. `--questions FILE` takes the list the interview
was asked from, in [memoir](../memoir/)'s form (an
[interview-prep](../interview-prep/) list the curator sealed is one): the
label whose turns ask the most of its questions is the Interviewer, and the
other, where there are two, the Narrator. A turn asks a question when
one of its sentences puts one, ending in a question mark, holding half the
question's content words or more, the kernel's own half; an answer that
echoes the question's words asks nothing, and nor does a long answer whose
words are spread over many sentences, one of them a question it quotes. No label asking one, or two asking as many, and the labels
are left as written, and it says why. A name given by `--as` stands over
what the questions say, and a label `--as` names as another label is
joined to it. What was found is printed for each file:

    interview.txt: SPEAKER_00 is Interviewer, who asked 6 of the 8 questions

**A typo in a label.** A typed transcript misspells a speaker now and then
(`OHNSON` for `JOHNSON`), or gives their full name once and their surname
after. A label met once or twice, a letter from one met more (two letters,
past five) or ending in its last word, is said, never joined:

    abbott.txt: OHNSON may be JOHNSON: --as "OHNSON=JOHNSON"

A label with a digit in it is a tool's (`SPEAKER_01`, `Speaker 2`) and is
never taken for a typo.

**The narrator's words apart.** `--only NAME` writes only that speaker's
turns, each still at its time and its place in the transcript, so the
narrator's own words can come into a box by their grant (osier's `bring
--as narrators`, consent-register's grants) while the questions put to them
stay out. A file where NAME never speaks is skipped.

Each file is written to MIRROR at the same relative path with .txt added,
and beside it, where the kernel never reads, the map
[the mirror contract](../ci/README.md#the-mirror-contract) asks for:
`MIRROR/.places/<same path>.txt.json`, each turn's line to the lines of the
transcript it came from. FOLDER is only read. The same folder gives the
same bytes, and `wrote N files to MIRROR; skipped M` says what happened.
Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused
(FOLDER is not a folder, MIRROR and FOLDER are inside one another, `--as`
not LABEL=NAME, a question list that can't be read or holds no question,
or a mirror that can't be written: a full disk is said, never counted as a
skipped transcript).

**Never:** transcribes audio (that is another reader's, on your machine);
changes your files; writes outside MIRROR; names a speaker by a guess.

**Uses:** the kernel's `words`, `FUNCTION` and exit codes; the mirror is
for `chunks` to read.
