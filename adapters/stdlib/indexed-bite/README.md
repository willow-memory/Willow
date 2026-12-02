<!-- willow-addon
section: Finding things
line: The kernel's bite answered from scan's kept index: the same passages, exit code and record row, with no model and no network.
source: new
added: 2026-12-02
version: 0.1.0
writes: record
network: none
role: ways
uses: batch-ask, index-cache
-->
# indexed-bite

The kernel's bite, answered from [batch-ask](../batch-ask/)'s index of your
folder instead of a fresh read of every file: the same passages, the same
JSON, the same exit code and the same row on the record as `kernel.py bite`,
in a fraction of the time on a big folder.

    python adapters/stdlib/indexed-bite/indexed_bite.py --box DIR [--index INDEX [--keep]] "question"

| State | What it prints, and its exit code |
|---|---|
| your files hold the question | the kernel's `populated` JSON, each passage with its file and line; 0 |
| only passages repeating the question | `echo`; 42 |
| nothing holds it | `empty`; 42 |
| an answer you sealed for these words | `sealed`, with it; 0 |
| the box can't be asked (a broken record, an unreadable words list, no words) | the kernel's own refusal on stderr; 2 |

From the index only while [index-cache](../index-cache/)'s manifest says it
is current for everything the box reads (its pile and, for a box laid with
`init --from`, every source). Otherwise, with no `--index`, or without
batch-ask and index-cache, the kernel reads the folder itself, so what you
get is always the kernel's bite. With `--keep`, the index is brought current
first, in the same program: index-cache's own check, and a rebuild only when
a file the box reads moved.

Only the kernel's `look` hints, worked out from every passage for a person
to read, aren't given from an index.

**As a function**, for a program of your own:

    code, out, err = indexed_bite.bite(box, question, index, keep=False)

gives what the command line prints and its exit code; `indexed(box,
question, index)` gives the document, or None when the index can't answer
as the kernel would. [claude-code](../claude-code/),
[browse](../browse/) and [session-seal](../session-seal/) ask through it.

**Why its own add-on:** a regulated or air-gapped install that runs with no
model, no assistant and no network can take this and nothing more than
batch-ask and index-cache.

**Uses:** the kernel's own functions (`config`, `read_words`, `read`,
`bite_key`, `sealed`, `standing`, `append`, `echo`, `now`, and its `bite`
when the index can't answer), index-cache's check and `main`, and scan's
`Index.rank`.

**Never:** approves, reads your key, goes online, or hands a passage to a
model. The record keeps the question's fingerprint and the places it found,
never its words.
