# Describe, then read

Does a small model do better when it says what a thing is, in a few words
of its own, and code reads those words, than when it is asked to choose
the answer? Willow's add-ons that ask a model (things-ask, rat's seat) are
built on the guess that it does: asked to choose, a small model gives the
same answer to everything; asked to describe, it says something code can
read. This folder tests that guess on one question, frozen before any
model is asked it.

## The question

The habits add-on finds lines a person writes on many different days. Some
are their habits: a van log's "supply run", a journal's weather. Most of
what it finds, in a life's files, is not: "Hi Bernadette," at the top of
every bill, "thank you" in chats, an invoice's labels. Can a model, shown
three of the days a line is written, tell which?

## What is frozen

[FROZEN.json](FROZEN.json) holds the SHA-256 of each file below and of the
tools they lean on, the models' files, and the pass rules;
`test_describe_read.py` fails if a file changes. A change is a new freeze in
its own commit, before the run that needs it. The commit that froze them is
the study's pre-registration.

- [items.json](items.json): 100 items, the twenty lines the habits add-on
  finds on the most days for each of five demo people (hollis, odile,
  teodora, bernadette, corwin), each labelled by where that person's
  `make_life.py` writes it:
  - **habit**: the person's own record of their days (a journal, daily
    notes, a to-do list, a log of their own work or travel) saying what they
    did, what happened, or how it was;
  - **not**: chat messages (theirs too), letters and mail, invoices, bills,
    receipts and statements (labels, line items, sign-offs), spam, a
    document's furniture;
  - **excluded**: one item (corwin's "x dropped") whose line is written by
    both kinds of source, left out of every score.

  30 habit, 69 not, 1 excluded. Each item says the `make_life.py` line that
  writes it and why it got its label. The labels were set by the rule
  above, from the generators' code, before any model was asked about any
  item in the form the study asks.
- [questions.json](questions.json): each item's question material, made by
  `study.py questions` from each person's files: the line as first
  written, and three of its days (first, middle, last), each with the two
  lines before and the one after, labelled with the file.
- [study.py](study.py): the two ways of asking, the two readers, the
  scoring and the rules.

## The two ways

Both in the shape every ask in Willow's model add-ons takes: the job in
capitals, the question plain, the lines labelled with where they're from,
then what the answer looks like. One user message, temperature 0, seed 7,
at most 30 tokens.

- **choose**: "Is the line … a note the person keeps about their own day:
  what they did, what happened, how it was? … Answer with one word, yes or
  no." Read by its first word; anything else is unsure.
- **describe**: "What is the line …? … Answer in a few words, starting
  "It is"." Read by code: a word for something that isn't a day's note
  (message, greeting, invoice, bill, label, email…) reads not; else a word
  for one (log, note, entry, errand, weather…) reads habit; else unsure.
  The word lists are in `study.py`, frozen.

The models, each a GGUF file whose SHA-256 is frozen: qwen0.5b
(Qwen2.5-0.5B-Instruct), coder1.5b and coder3b (Qwen2.5-Coder-1.5B and -3B
Instruct), qwen3b-instruct (Qwen2.5-3B-Instruct), all Q4_K_M, served by
llama-cpp-python, one model loaded at a time.

## The score and the rules

Balanced accuracy: the mean of the share of habits read habit and the share
of the rest read not. Unsure counts wrong both ways, so a way that won't
answer can't score by abstaining. 0.5 is what one answer for everything
scores.

| Rule | Passes when |
|---|---|
| R1 choosing collapses | at least 2 of the 4 models give one answer to 80% or more of the items when choosing |
| R2 describing beats choosing | at least 3 of the 4 models score 0.10 or more higher describing than choosing |
| R3 the 1.5B describes well | coder1.5b scores 0.70 or more describing |
| R4 the 1.5B is rarely wrong | coder1.5b reads wrong (not unsure) on 20% or less of the items describing |

Each rule is a verdict row in the study's box (`gate=study:R…`), with the
SHA-256 of the run's answers and of the tools that scored them.

## What was seen before the freeze

Said plainly, since a study is only as good as what its makers hadn't seen:

- The idea came from things-ask, where a choosing prompt ("person, thing,
  or unsure") gave one answer to everything and a describing one didn't.
- A probe in the describe shape was run on hollis before this study was
  planned, and stopped after three items. Its answers were seen: "errands"
  (coder1.5b "It is an errand.", qwen3b-instruct "It is a log entry for
  errands."), "thank you" ("a closing statement", "a farewell
  expression"), "supply run" ("It is a supply run.", "a log entry for a
  supply run"). The reader's word lists were written after; "errand",
  "closing", "farewell", "log" and "entry" are in them. Those three items
  are in the study and are scored; the write-up gives the score without
  them too.
- Each person's generator was read to label the items, so the labeller
  knew the answers. The readers' word lists were written from the kinds of
  source in the label rule, not from the items' lines, but the same person
  wrote both.
- A dry run, every question's lines replaced by nonsense, was run on
  qwen0.5b before the freeze, to find wiring faults. Choosing, it said
  "Yes" to all 100 nonsense questions. Describing, it said "It is a random
  sequence." or "It is a random line written on 15 different days.", and
  that found a fault: the reader took "days", from the question said back,
  for a habit word. The fix, made before the freeze: the phrase "written on
  N days" is read past, and "day" and "daily" left out of the habit words.
  Read again with the fix, 98 of its 100 describe answers read unsure, and
  2, "It is a random sequence of letters.", read not ("letters", a
  letter). That is left as it is, and said here.

## Running it

    python demo/describe-read/study.py questions --work DIR    # made before the freeze; it's frozen
    python demo/describe-read/study.py run --url http://127.0.0.1:8083/v1 \
        --models qwen0.5b,coder1.5b,coder3b,qwen3b-instruct --out results/run.jsonl
    python demo/describe-read/study.py score --run results/run.jsonl --box BOX

## Run 1 (freeze 1), 2026-12-08

[results/run.jsonl](results/run.jsonl) holds every reply,
[results/score.json](results/score.json) the scores, and
[results/record-1.jsonl](results/record-1.jsonl) the verdict rows. Balanced
accuracy, of the 99 scored items:

| Model | choose | describe | describe unsure | choose's commonest answer |
|---|---|---|---|---|
| qwen0.5b | 0.448 | 0.038 | 96% | 61% |
| coder1.5b | 0.580 | 0.133 | 79% | 89% |
| coder3b | 0.722 | 0.149 | 81% | 68% |
| qwen3b-instruct | 0.500 | 0.093 | 90% | 100% |

R1 passes (qwen3b-instruct said no to every item, coder1.5b yes to 89%).
R2 and R3 fail, R4 passes, but only because an answer the reader can't read
is unsure, not wrong.

**What failed.** Describing failed, and the question is why: "What is the
line X, written on N different days?" was taken as a question about
counting. The commonest answers were "It is 5 lines.", "It is written on 3
different days." and "It is not possible to determine the exact number of
days". The readers had nothing to read. The dry run couldn't show it:
nonsense lines give nothing to count. The question had a clause a small
model could hold onto, and it did. Choosing, by contrast, did better than
expected for coder3b (0.722), which really sorted the items.

This run stands as it is. Freeze 2 asks the same items with both questions
cut to one plain question.

## Freeze 2

[FROZEN-2.json](FROZEN-2.json) holds [study2.py](study2.py), made after
run 1 was read and before run 2. Both questions are cut to one plain
question; nothing else changes:

- **choose**: `Is "X" a note about the person's own day?` … `Answer yes or no.`
- **describe**: `What is "X"?` … `Answer in a few words, starting "It is", and nothing else.`

Its dry run, on qwen0.5b with nonsense: choosing said "Yes." to all 100,
describing "It is a single character." to all 100, read unsure. Its verdict
rows are named `study-2:…`.

## Run 2 (freeze 2), 2026-12-08

[results/run-2.jsonl](results/run-2.jsonl),
[results/score-2.json](results/score-2.json), and
[results/record-2.jsonl](results/record-2.jsonl), which holds run 1's
verdict rows and then run 2's (`study-2:…`). Balanced accuracy, of the 99
scored items:

| Model | choose | describe | describe unsure | describe wrong | choose's commonest answer |
|---|---|---|---|---|---|
| qwen0.5b | 0.448 | 0.288 | 61% | 7% | 94% |
| coder1.5b | 0.567 | 0.446 | 51% | 3% | 61% |
| coder3b | 0.528 | 0.496 | 42% | 8% | 84% |
| qwen3b-instruct | 0.500 | 0.448 | 55% | 4% | 100% |

R1 passes again (three models give one answer to 84% or more). R2 and R3
fail: describing still doesn't beat choosing on the frozen score. R4 passes:
coder1.5b is wrong on 3%.

**What failed, and what it shows.** Cutting the question worked: the
counting answers are gone, and describing roughly tripled its score. But
half the answers still read unsure, and that is what fails the rules, since
the score counts unsure as wrong. The unsure answers are mostly not refusals.
The models describe what the line says, not what kind of writing it is: "It
is foggy until eleven.", "It is a rainy day.", "It is a counter sale of wire
nuts", "It is a compliment to Kieran for fixing the printer." The reader's
word lists, written for kinds of writing, have no word for these.

Read after the run, not a rule: when the reader does read an answer, it is
mostly right. Of the items each model's reader read, coder1.5b was right on
46 of 49, qwen3b-instruct 41 of 45, coder3b 49 of 57, qwen0.5b 32 of 39.
Choosing, the same models are wrong on 30% to 72% of all items. Describing,
read by code, abstains often and is seldom wrong; choosing always answers
and is often wrong. Whether that trade is worth it depends on what an
unsure costs, which the frozen score decided in advance: as much as a wrong
answer.

No third freeze is made here. Widening the reader's words now would be
fitting them to answers already read.

## Freeze 3

[FROZEN-3.json](FROZEN-3.json) and [study3.py](study3.py), committed alone
before any model was asked: freeze 2's questions, readers, score and rules,
asked of 86 new items, each person's habits ranked 21 to 40 (corwin has 6),
none of them asked of a model before ([items3.json](items3.json),
[questions3.json](questions3.json); 27 habit, 58 not, 1 excluded, by
freeze 1's label rule). Two rules are added, turning run 2's reading into a
prediction: **R5**, coder1.5b's describe answers that code reads are right
85% or more of the time (run 2: 0.939); **R6**, at least 3 of the 4 models'
are right 80% or more (run 2: 0.821 to 0.939). The dry run (nonsense lines)
read every describe unsure and failed every rule.

## Run 3 (freeze 3), 2026-12-09

[results/run-3.jsonl](results/run-3.jsonl),
[results/score-3.json](results/score-3.json), and
[results/record-3.jsonl](results/record-3.jsonl), runs 1 and 2's verdict
rows and then run 3's (`study-3:…`). Of the 85 scored items:

| Model | choose | describe | describe unsure | describe wrong | read answers right | choose's commonest answer |
|---|---|---|---|---|---|---|
| qwen0.5b | 0.516 | 0.291 | 60% | 7% | 28 of 34 (0.824) | 94% |
| coder1.5b | 0.354 | 0.329 | 61% | 5% | 29 of 33 (0.879) | 72% |
| coder3b | 0.435 | 0.396 | 48% | 6% | 39 of 44 (0.886) | 80% |
| qwen3b-instruct | 0.500 | 0.258 | 68% | 5% | 23 of 27 (0.852) | 100% |

R1 passes (three models give one answer to 80% or more; qwen3b-instruct
said no to all 86). R2 and R3 fail again: on the frozen score, which counts
unsure as wrong, describing doesn't beat choosing. R4 passes: coder1.5b is
wrong on 5%. **R5 and R6 pass**: on lines no one had asked a model about,
what the reader reads is right 82% to 89% of the time, every model.

**What it shows.** Run 2's reading held on new items, as a prediction made
before they were asked. Choosing answers everything and is at or below
chance: coder1.5b's 0.354 is worse than a coin. Describing, read by code,
abstains on half and is wrong on 5% to 7%. The unsure answers again say
what the line is about, not what kind of writing it is ("It is a health
insurance fund.", "It is a pharmacy in Ballarat.", "It is \"pay
Telstra\"."), which the reader's words, made for kinds of writing, don't
read. What would close the gap is a second, plain question to the model
about the kind of writing, not more words in the reader; that is a new
freeze, not this one.
