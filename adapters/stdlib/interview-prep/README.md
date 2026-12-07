<!-- willow-addon
section: Your own words
line: Questions for an interview from a curator's folder (its photos, places, people, disagreements), sealed by the curator before they're asked.
source: new
added: 2026-12-06
version: 0.1.0
uses: contradictions, fuzzy-people, people, place-names
writes: record, to
network: none
role: tools
-->
# interview-prep

Questions for an interview, drawn from what a curator gathered beforehand,
sealed by the curator before anyone asks them.

    python adapters/stdlib/interview-prep/interview_prep.py draft   --box DIR --narrator NAME [--to FILE]
    python adapters/stdlib/interview-prep/interview_prep.py propose --box DIR --narrator NAME [--from FILE] [--now TS]
    python adapters/stdlib/interview-prep/interview_prep.py list    --box DIR
    python adapters/stdlib/interview-prep/interview_prep.py sheet   --box DIR --narrator NAME --to FILE

Before an elder sits down with a volunteer, someone has usually gathered
what there is: letters, a clipping, a shoebox of photos, a tape. Lay a box
over it, read where it is kept (`kernel.py init --from gathered=FOLDER`),
and `draft` writes the questions it raises, one a line, each under a
`# from:` line naming the file it came from:

    # from: gathered/media/picnic.jpg
    Tell me about this photo, gathered/media/picnic.jpg: who is in it, where, and when?

    # from: gathered/letters/clipping.md:3
    What do you remember of Milford?

    # from: gathered/letters/clipping.md:3, gathered/letters/flood.md:4
    One paper gives 1931-06-09 and another 1931-06-02 (The bridge at Milford went out on 1931-06-09, after three d…): which is right, or are both?

In the order they're asked:

- **each photo, recording or film** in the folder, by its name: what the
  kernel can't read, and only the narrator can say anything about;
- **each photo the [photos](../../deps/photos/) reader dated**: who is in
  it, and what was happening that day;
- **the places the folder names most**, as [place-names](../place-names/)
  finds them, up to eight: what they remember of each;
- **the people it names most**, as [people](../people/) finds them, the
  narrator left out, up to eight;
- **names that may be one person**, as [fuzzy-people](../fuzzy-people/)
  finds them, up to eight ("Are Tobias Fenn, Tobias and Uncle Tobias one
  person, or more than one?"), and a first name two full names have ("Where
  the papers say only Nell, is it Nell Acorn or Nell Fenn?"); none with the
  narrator's own name, and none a sealed listing or `apart` already settled;
- **two lines that give one thing a different date or amount**, as
  [contradictions](../contradictions/) finds them: which is right. That
  reads written dates only as the kernel does (1931-06-02, or 09/06/1931),
  so "June 1931" is not compared.

Nothing is made up and no model is asked. The questions are fixed shapes
around what the folder says, and the place each comes from is beside it.

**The curator approves.** `propose` puts the list to the curator's seal,
and nothing is asked until they seal it. To change it first, `draft --to
FILE`, edit the file (cut, reword, add, reorder), and `propose --from FILE`:
what they seal is their own list, word for word. A list waiting, sealed or
declined is not offered again; a declined one is never used. `list` says
each list's state, and the seal to give for one waiting:

    waiting   hazel-acorn          6 questions  python kernel.py seal --box BOX proposal:8aab…
    sealed    tobias-fenn          4 questions

**The sealed list is memoir's.** Sealed, it is written to the box's
`written/interview-prep/<narrator>/questions.txt`, in
[memoir](../memoir/)'s own form, with `every: 0` so a sitting asks one
question after another. osier's interview and memoir take it as it is:

    python adapters/stdlib/memoir/memoir.py ask --to <narrator's folder> --questions BOX/written/interview-prep/<narrator>/questions.txt

**The sheet is the interviewer's page.** `sheet` writes it from the list
sealed last, and refuses while none is: the approved questions, numbered;
the photos and recordings to have in front of you; each place and person
with how often the folder names them and where first; the names that may
be one person, and why; and where the papers
disagree, both lines side by side. It says at its top that it is for the
interviewer only, drawn from the curator's folder and not from anything
the narrator said.

**The folder is the curator's, not testimony.** Nothing here files a word
as said by anyone, and the narrator's name never reaches the box's record:
the question it asks the kernel is "interview questions", and the name is
only in the proposal and what it writes.

It reads the box's files where they are and writes nothing beside them;
the sealed list is the kernel's to write. `draft --to` and `sheet --to`
write that one file, in a folder that must exist. Exit codes, the
kernel's: 0 done; 42 nothing to ask about, nothing proposed yet, or a list
waiting on the seal; 2 refused.

**Uses:** the kernel's `bite`, `propose`, `offered`, `sealed`, `declined`,
`standing`, `pile_of_box`, `sources`, `listed`, `words`; people's
`persons`, `mentions`, `shown`; place-names' `places`; contradictions'
`passages`, `disagreements`; fuzzy-people's `suggested`.
