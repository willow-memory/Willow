<!-- willow-addon
section: Trust and proof
line: How often the kernel rightly says "not in your files": CLINC150's 150 requests as a folder, asked 1,000 that none of them hold.
source: new
added: 2026-12-20
version: 0.1.0
writes: to
network: raw.githubusercontent.com, CLINC150's data (CC BY 3.0) downloaded once
role: tools
output: report
uses: batch-ask
-->
# out-of-scope

How often the kernel rightly says "not in your files", measured on questions
no one wrote for willow. CLINC150 is 150 kinds of request a person makes of
an assistant, each with a hundred ways of asking it, and a thousand
questions that are none of them. Laid out as a folder, a file a request, it
is a box where the right answer to a thousand questions is nothing.

    python adapters/stdlib/out-of-scope/out_of_scope.py run --to DIR [--from FILE] [--examples N] [--json]

DIR is an empty folder, or a new one in a folder that is there: it makes
DIR, never a folder above it. A folder an earlier run made is run again,
its files made again and a download that's still the pinned file kept; a
folder holding anything else, or a link where an earlier run's file or
folder would be, is refused, so nothing past a link is deleted or written. The questions are asked through
[batch-ask](../batch-ask/)'s `scan`, which gives the kernel's own answers
from an index: all 5,500 in under twenty seconds, where the kernel alone
takes a tenth of a second each.

## What it found

The first run, 2026-12-20, on CLINC150 as published at clinc/oos-eval
`828f809`:

    out-of-scope: populated, of 1000 questions no request holds, 525 got nothing (52.5%) and 475 a passage anyway; of 4500 a request holds, 2837 found it first (63.0%)
    ## questions no request holds
      nothing served             525 (52.5%)
      served anyway              475 (47.5%)
    ## questions a request holds
      its file first             2837 (63.0%)
      another's first            1471 (32.7%)
      nothing served             192 (4.3%)
    ## no request holds them, by their own words
      1 word                     4 (57.1%) of 7 served anyway
      2 words                    82 (88.2%) of 93 served anyway
      3 words                    69 (38.5%) of 179 served anyway
      4 words                    163 (65.7%) of 248 served anyway
      5+ words                   157 (33.2%) of 473 served anyway
    ## served anyway, the first few
      todo_list.txt:12           how much has the dow changed today
      account_blocked.txt:74     what is the account number to the internet service i have
      gas_type.txt:12            can you put the car in fuel efficient mode
      application_status.txt:51  at what age can someone get a card
      who_made_you.txt:35        who invented the internet

On these short questions the half rule lets nearly half through. It serves
a passage holding half the question's own words (the common ones left out),
and half of an even count is a whole word fewer than half of the next odd
one: two words need one, three need two, four need two. So a question of
two words is served anyway 88% of the time and one of three 39%. "How much
has the dow changed today" has two words of its own, *changed* and
*today*, and the to-do list's passage holds both, on two of its lines:
"will an oil change be on my to-do list tomorrow" (*change*, the plain form
of *changed*) and "tell me the content of my to do list today".

This counts; it changes nothing. The half rule is the kernel's promise and
its beats test it ([searching](../../../docs/agents/searching.md)), and what
to do about short questions is a decision for the kernel, made there. The
folder is CLINC150's, not a person's: a hundred near-identical ways of
asking one thing is a folder dense in the words people ask with.

## What it does

- **The data**, without `--from`, is downloaded once from the commit of
  clinc/oos-eval pinned in the script, and refused unless its SHA-256 is
  the one pinned (unreachable, exit 42: give `--from` a copy). `--from FILE`
  reads a copy you have, or any file of the same shape: an object whose
  `train`, `test` and `oos_test` are lists of `[question, request]` pairs.
  A request's name is its file's, so it is `a-z`, `0-9` and `_` only, at
  most 100 of them, and never `oos`, which is what no request holds.
- **What would make a count wrong is refused, never counted:** an empty
  question, a question holding a control character (a NUL would have the
  kernel read its file as binary, and that request could never be found),
  and a file the kernel reads no passage of, whatever the reason.
- **The folder** is `<DIR>/pile`: a file a request, its training questions one a
  line. `<DIR>/index` is scan's index of it.
- **The questions** are the test set: each of `oos_test`, where nothing is
  right, and each of `test`, where its request's file is. "Found it first"
  means the first passage served is that file's.
- **Everything stays in DIR**: the data, `<DIR>/pile`,
  `<DIR>/index`, `<DIR>/questions.txt`, and `<DIR>/answers.jsonl`, every answer as scan gives it, so a
  count can be read back to the passages it came from.

States and exit codes: populated, 0; unreachable, 42; 2 refused.

## Credit

CLINC150 is Stefan Larson, Anish Mahendran, Joseph J. Peper, Christopher
Clarke, Andrew Lee, Parker Hill, Jonathan K. Kummerfeld, Kevin Leach,
Michael A. Laurenzano, Lingjia Tang and Jason Mars, "An Evaluation Dataset
for Intent Classification and Out-of-Scope Prediction", EMNLP-IJCNLP 2019,
published at github.com/clinc/oos-eval under CC BY 3.0. Nothing of it is
kept in this repository: it is downloaded to DIR when you run it.
`example-data.json`, which the tests use, is written here and is none of it.
