<!-- willow-addon
section: Finding things
line: Finds code by meaning, not just matching words, using scan's index: a question reaches code that says the same thing another way.
source: new
added: 2026-10-24
version: 0.3.0
needs: numpy, scipy; BSD-3-Clause
floor: numpy 2.1.0, scipy 1.14.1; the 2020 rule names numpy 1.19, which has no wheel for Python 3.13 (the version the deps CI job runs), and 2.1.0 is the first that does; scipy 1.14.1 is the first with 3.13 wheels
writes: to
network: none
role: tools
uses: batch-ask
-->
# latent

Rank a [batch-ask](../../stdlib/batch-ask/) index's passages by meaning instead of by
words.

    python adapters/deps/latent/latent.py rank --index INDEX \
        [--changed-from INDEX] [--only FILE] [--top N] [--to SPACE] \
        ("your question" | --questions FILE)

The kernel, and scan's BM25, match words: ask "memory exhausted" and they
miss code that says "out of memory". This ranks by latent semantic analysis
— TF-IDF over the index's passages, then a truncated SVD — so terms that
keep the same company (a synonym pair, a word and its abbreviation) sit
close, and a question reaches a passage that shares its sense without sharing
its words. It downloads no model; the meaning comes from the passages
themselves.

It reads an index scan built, never a folder. `--changed-from INDEX` ranks
only the passages that index lacks, as scan's own does, so a release can be
asked about only what its fix changed. Each answer is a JSON line like
scan's, each passage with its rank, file and line.

**Many questions, one build.** `--questions FILE` asks every question in
FILE, in scan's format (one a line, or `name<TAB>question`; `#` starts a
comment), and builds the space once for them all. A line each, with its
`question` name. Ten questions cost one build, not ten.

**Built once, kept.** `--to SPACE` keeps the built space in the file SPACE.
The next run that ranks the very same passages reads it from there and
builds nothing, so a folder that hasn't changed is asked in the time a
question takes, as [index-cache](../../stdlib/index-cache/) does for scan's
own index. Standard error says which happened:

    latent: built the space of 6595 passages and kept it in kit.space
    latent: the space kept in kit.space is of these 6595 passages; not built again

A space is kept for one set of passages: the index's, less what
`--changed-from` and `--only` leave out, read into words by this
`kernel.py`. A passage added, edited or gone, another `--only`, or another
kernel, is another set: it builds again and replaces what was kept, since
one changed passage moves every term's weight. So one SPACE per question
you keep asking; two stacks sharing one would each build over the other.
It is written whole or not at all, through a scratch file beside it. A
SPACE that is there and is not one latent kept is refused and left as it
was, and so is one whose folder is not there. An index too small to have a
space (fewer than two passages or terms) keeps nothing.

On the kit of a competition (6,595 passages, an 8-core, 15 GiB machine) the
build took 143 s of a 150 s stack run.

**After a word search.** `--only FILE` ranks only the passages FILE names,
so another add-on picks a few hundred and latent orders them by meaning.
It reads:

- scan's JSON lines (`scan.py scan --rank bm25 --top 300 ...`), or latent's
  own, taking every served passage's id;
- [ripgrep](../ripgrep/)'s and [code-shape](../code-shape/)'s `path:line
  id  text` lines, whose 12-character ids it matches to the index's whole
  ones;
- one id a line.

It skips any other line, such as a summary. A FILE that names no passage of
the index is refused, since it was likely made from another folder. If only
some of its ids are missing, it says how many and ranks the rest. The
trade: ranked only among what the words found, a passage that shares none
of the question's words is reached only if the word search picked it, so
ask the search for its synonyms too (several `--questions`, or ripgrep
more than once into one FILE). With `--questions`, every question ranks
within the same FILE.

**Not the kernel's answer.** Ranked by meaning, it serves passages a `bite`
would not, so nothing it prints can be cited into an approval; it is a way to
find where to look, read then against the files. On willow's PHP2Shell demo
it put the fix's code in the top three more often than BM25 did
(demo/php2shell): 84% against 80% over the four releases, and 94% against 88%
on the two CVEs disclosed after any model was trained.

**How:** reads each passage as its words and its path's (a folder's name is the
person's word: "Dad" is in the folder, not in the care log), less the kernel's
common words (`FUNCTION`), a word said nine times weighing 1 + log 9, not 9. It
builds the TF-IDF matrix of those (sparse: a passage holds a few dozen of the
thousands of terms), L2-normalises each row, keeps up to 200 SVD dimensions
(fewer when there are fewer passages or terms), and ranks by cosine to the
question, read the same way, in that reduced space. A matrix of 64 MiB dense
or less is cut by numpy's full SVD, exactly; a larger one by scipy's sparse SVD
of its 200 largest singular values, from a fixed start, so the same index and
question give the same order every run. The two cut the same space: the tests
rank the same passages in the same order by either.

On the 37 questions with planted answers of willow's persona demos (hollis,
bernadette, corwin, teodora, odile; the files PLANTED.md names), reading words
this way put a planted file first 20 times and in the top five 27 (it was 13
and 20 reading every word, path out), and reached 4 of the 6 questions the
kernel serves nothing for. Each part helped a little and none was tried
before the rest was fixed: dropping common words took the top five from 20 to
24, a sublinear count from 24 to 26, the path from 26 to 27 and first places
from 13 to 20. A plain word-form step (`stem`) did not help, and 200
dimensions beat 50, 100 and 300.

**How big:** built for every run that has no kept space to read (once for all
of `--questions`). On a 4-core, 15 GiB machine, over scan indexes of willow's
own files (the same as the dense version's table, which it replaces):

| passages | terms | time | peak memory | the dense version |
|---:|---:|---:|---:|---|
| 5,071 | | 1.6 s | 0.16 GiB | 27 s |
| 18,555 | 11,579 | 3.1 s | 0.31 GiB | refused (1.6 GiB matrix) |
| 51,303 | | 7.3 s | | refused |
| 55,903 | | 7.9 s | 0.80 GiB | refused |

A space kept with `--to` answers three questions in 0.6 s at 56,000 passages
(a 150 MB file). latent refuses (exit 2), before allocating anything, an index
whose sparse SVD would take more than **2 GiB** of working memory
(`working_bytes`: its Lanczos basis, the factors it returns and the matrix),
saying how many passages and terms it holds and the memory it would need;
that is about 100,000 passages of prose at 200 dimensions. To ask a bigger
index, rank only what changed with `--changed-from`, or only what a word
search found with `--only`; the bound counts what both leave. Or index less.

**Needs:** numpy and scipy, pinned in `requirements.txt` and floored in
`requirements-floor.txt`; tested at both.

**Uses:** scan's `Index` and `passages`, and the kernel's `words` and `echo`.

**Exit codes:** 0 something ranked; 42 nothing shared a sense, or the index
held too little; 2 refused (a bad command line, not an index, numpy
or scipy missing, an `--only` FILE that names no passage of the index, a build
past 2 GiB, or a `--to` that is not a kept space or has no folder — never
a quiet skip). With `--questions`, 0 when any
question ranked something.

**Never:** writes anything but SPACE (and, while writing it, a scratch file
beside it), reads a folder, reads the key, or goes online.
