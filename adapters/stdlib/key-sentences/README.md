<!-- willow-addon
section: Finding things
line: The few sentences the rest of a file or folder leans on most, each with its file and line, or a plain word that nothing stands out.
source: new
added: 2026-12-19
version: 0.1.0
from: shape, https://github.com/summanlp/textrank, MIT
writes: nothing
network: none
role: tools
output: report
-->
# key-sentences

The few sentences the rest of a file or folder leans on most, each with its
file and line: what a long file is about before you ask it anything. When
nothing stands out, it says so.

    python adapters/stdlib/key-sentences/key_sentences.py --box DIR [--file PATH] [--top N] [--json]

    key-sentences: populated, 3 of 6 sentences stand out, in 1 file
      k.md:8  The kernel never changes.  (3 times)
      k.md:3  The kernel ranks passages by content words.
      k.md:5  Add-ons use the kernel and never change it.

## How it picks

Two sentences lean on each other when they share words, read the kernel's
way (a word's plain form, the common words left out). Each pair is weighed
as TextRank weighs it: the words they share over the logs of their lengths.
Then each sentence's score is fed by its neighbours' scores, round after
round, until no score moves (TextRank, Mihalcea and Tarau, 2004; the shape
of [summanlp/textrank](https://github.com/summanlp/textrank), rebuilt here
with no code taken and nothing to install).

- **It quotes, never writes.** Every row is a sentence your files hold, at
  the line it starts on.
- **Nothing stands out, said plainly.** A sentence stands out when its score
  is above the average of the sentences it leans on, near or far. When no
  sentence shares a word with another, or each scores the same as the rest
  of its group, it says nothing stands out, with exit 0. It never picks one
  at random to have something to show.
- **The same files, the same answer.** Ties go to the first file and line in
  sorted order.
- **What counts as a sentence.** One ends with `.`, `!` or `?`, and may run
  on across up to six lines to get there. It needs three words that aren't
  common ones. What a blank line, a list item, a line that opens with a
  date or a `[time]`, or a passage's end breaks off first never ended, and
  isn't one: a CSV's rows, a log's records, a chat line with no stop. A
  heading, a code block and a table's rows aren't sentences either.
- **Said again, shown once.** A sentence said again, word for word but for
  its numbers (a message's time, an invoice's number), is shown once, at
  its first place, with how many times.

`--file` reads one file of the box, by the path an answer names it with;
without it, the whole box. Past 3000 sentences it doesn't try, and asks for
a file (unreachable, exit 42). `--top` is how many it shows at most (5).

Over a whole folder, long sentences tend to win: they share more words with
more of the rest. On one file it reads best. It reads each file as the
kernel's box does: a mail or a page read raw shows its headers and markup,
so point it at a mirror a reader made ([mail](../mail/), [web-pages](../web-pages/)) for those.

States and exit codes: populated, 0; empty, 0, nothing stands out;
unreachable, 42, too many sentences to score at once; 2 refused. It only
reads.
