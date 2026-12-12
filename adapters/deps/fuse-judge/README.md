<!-- willow-addon
section: Finding things
line: Finds passages by word match and a small embedding model together, and says nothing when a reading model scores the best too low.
source: new
added: 2026-12-12
version: 0.1.0
needs: numpy, model2vec, fastembed; BSD-3-Clause, MIT, Apache-2.0
floor: numpy 2.1.0, model2vec 0.3.0, fastembed 0.5.0; the 2020 rule names releases that have no wheel for Python 3.13 or no such package, and these are the first that resolve there
writes: nothing
network: huggingface.co, to download two small models the first time, then none
role: tools
uses: batch-ask
-->
# fuse-judge

Find a [batch-ask](../../stdlib/batch-ask/) index's passages by words and by
meaning together, and say nothing when a reading model finds none worth
serving.

    python adapters/deps/fuse-judge/fuse_judge.py ask --index INDEX
        [--judge loose|strict|strictest|N] [--settings FILE] [--top N]
        ("your question" | --questions FILE)

Three steps, each one a model or a library that is not the kernel:

1. **Word match and meaning.** SQLite's BM25 over the passages, and
   Model2Vec's `potion-retrieval-32M` (a static embedding, no GPU) over the
   same passages, each give a top ten; the two lists are fused by reciprocal
   rank.
2. **A reader.** The best five are each read together with the question by a
   cross-encoder, `ms-marco-MiniLM-L-6-v2` through fastembed, which gives each
   a score.
3. **A cut-off.** Only passages scoring at least the cut-off are served, best
   first. When none does, the answer is empty and says the best score it saw
   and the cut-off, so a person sees how near it came.

**The cut-off is a setting**, because the right one depends on the questions.
`--judge`, else the `judge` key of the JSON file `--settings` names, else
`loose`:

| setting | cut-off | for |
|---|---|---|
| `loose` | -7 | a question that may be off-topic (the default) |
| `strict` | 1 | a person's own notes, where a near-miss on the same topic is the danger |
| `strictest` | 3 | fewer wrong answers still |
| a number | itself | anything between |

On sixty questions of one person's boxes, labelled by hand (15 with an answer,
37 without), `loose` served 15 of the 15 and 35 of the 37; `strict` 12 and 7;
`strictest` 11 and 2. On three public sets (SciFact, NFCorpus, FiQA, 120
questions with an answer and 60 without), `loose` kept 109 of the 120 and
`strict` 53, and neither served more than 8 of the 60 off-topic ones. A
question with no answer in the folder but much on its topic is what `strict`
is for; one worded unlike its passages is what it loses. The numbers and how
they were taken are in the osier repository's retrieval notes (its docs folder); the labels
are those of one person and one other reader, on a small sample, and the
cut-off was read off the same questions.

Each answer is a JSON line like [latent](../latent/)'s:

    {"state": "populated", "setting": "loose", "cut": -7.0,
     "served": [{"rank": 1, "where": "notes/a.md:12", "id": "5731…",
                 "score": 6.2, "echo": "…", "text": "…"}]}

and, when nothing is served, `"state": "empty"`, `"served": []` and `"best"`.
With `--questions FILE` (scan's format: one a line, or `name<TAB>question`)
each line also names its `question`, and the passages are embedded once for
all of them.

It is not the kernel's answer. It serves passages the kernel's half rule
would not, ranked by models, so nothing it prints can be cited into an
approval: it points at where to look. The kernel's `bite` stays the answer.

## What it reads and writes

It reads an index; it never reads a folder, and it writes nothing: no index,
no cache of vectors, no box, no key. The two models are downloaded from
huggingface.co the first time they are used and kept in the libraries' own
cache; it reaches no other site. The first run also embeds every passage,
about thirty seconds for a million, and a question after that about a tenth
of a second to read. `--judge` is checked before either model is loaded.

Exit codes, the kernel's: `0` something was served (for one question of FILE,
at least); `42` nothing was; `2` refused: a bad command line, a `--judge` or
a `--settings` that is not a cut-off, not an index, or numpy, model2vec or
fastembed missing.
