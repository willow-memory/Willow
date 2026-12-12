<!-- willow-addon
section: Finding things
line: A model on this machine suggests if a name after 's ("Pat's Helen", "Mom's Weiler") is a person or a thing, citing the line, for your seal.
source: new
added: 2026-12-08
version: 0.1.1
writes: record
network: loopback
role: suggests
uses: openai-compatible, people
output: report, suggestions
-->
# things-ask

The rung after [people](../people/)'s `--things`: for each name after 's it
can't settle, a model on this machine says what the word is, and the kernel
holds the answer for your seal. Nothing is settled here.

```
python adapters/stdlib/things-ask/things_ask.py --box DIR --model NAME \
    [--url URL] [--reasoning EFFORT] [--limit N] [--now TS] [--json]

things-ask: populated, 3 suggestions of 3 words asked about, by qwen2.5-coder:1.5b
## suggested
  diary.txt:14  Grandma's Biscuit: a thing, said diary.txt:14: Biscuit is a sweet, chewy treat.; diary.txt:15: Biscuit is a sweet, soft bread.  (waits on your seal)
  diary.txt:8   Mom's Weiler: a thing, said diary.txt:8: Weiler is a restaurant.  (waits on your seal)
  diary.txt:9   Pat's Helen: a person, said diary.txt:9: Helen is a woman.  (waits on your seal)
```

**What it asks about.** "Hammers came for Mom's Weiler" and "31 Oct - Mags
& Pat's Helen" are written alike: a name, 's, one capitalized word. A piano
and a person; the line alone doesn't say which, so people's `--things`
marks each `(?)`, to weigh. Those words are what this asks about, each once,
on up to three of its lines.

**How each line is asked.** The kernel bites on the line's own words, so the
question is on your record and the passage that holds the line is served.
The model is sent one message, in the shape rat's fix asks in: the job in
capitals and the question plain ("THIS IS YOUR QUESTION. What is Pat's
Helen, in the line ...?"), the line with the one before and after it,
labelled with where they are, and what the answer looks like ("Answer in a
few words, starting `Helen is`, and nothing else."). Asked to pick person or
thing, every small model tried picked the same one for every word; asked
what the word is, a 1.5B model said "a woman", "a man", "a car".

**How the answer is read**, by code: what follows "WORD is" with a word for
a person in it ("a woman", "Jo's friend", "her grandson", but not "a
person's home") is a person; anything else said is a thing (a piano, a dog,
a recipe: all something they have); nothing, or only a name ("Biscuit is.",
"Weiler is Helen."), is unsure. Its lines must agree: Grandma's Biscuit
walked round the park and made for the bake sale is said, not suggested.

**What goes to the door.** A word its lines agree on is proposed as
`things/<word>.txt`, `Word: Weiler` and `Is: thing`, citing the passage, its
claim saying which model read it so and what it said. Unsure, or lines that
disagree, is listed under **not suggested** with what was said, and proposed
to no one. A word a suggestion already stands for, sealed or waiting, isn't
asked again; `--limit N` asks about the first N words.

**Once sealed**, people reads it for every line the word is on: a person
leaves the lists of things, a thing loses its `(?)`. Writing the same two
lines yourself, through any add-on that proposes, settles it the same way.

**Which model.** On six words from one diary, qwen2.5-coder 1.5B put all
six on the right side, though not always for the right reason: the Weiler
"a restaurant", the Biscuit walked round the park "a sweet, chewy treat".
qwen2.5 3B instruct called Helen "a place name" and Tom "a nickname for
Tom", both things; qwen2.5 0.5B said nothing for four and was right on two.
What it said is in each suggestion, so a wrong reason shows before you
seal. Run yours on a few words you know first.

**Only a model here.** URL is Ollama's http://127.0.0.1:11434/v1 unless you
give another, and one off this machine (anything but a loopback address or
localhost) is refused before anything is sent. Asked through
[openai-compatible](../openai-compatible/)'s ask, at temperature 0 with its
own fixed seed (7); `--reasoning none|low|medium|high` asks a thinking model
to think that much.

It prints [a report](../ci/README.md#the-report-contract), and `--json`
gives the same report as one JSON object.

Exit codes, the kernel's: 0 nothing left to ask about (empty); 42
suggestions wait on your seal, or words were asked and none settled
(populated), or the model didn't answer (unreachable); 2 refused (a bad
command line, a URL off this machine, no box).

**Uses:** people's `persons`, `mentions`, `theirs`, `settled` and `shown`,
and the kernel's `words`, `bite` and `propose`.

**Never:** settles a word; seals; asks a model off this machine; sends the
model anything but the line asked about and the lines either side of it.
