<!-- willow-addon
section: Assistants
line: Each fix you allowed, kept on the record by its shape, and tried again on the next failure of that shape before any model is asked.
source: new
added: 2026-12-04
version: 0.1.0
writes: record
network: none
role: suggests
-->
# fix-book

A fix you allowed is worth more than once. This keeps each one on the box's
record by its shape, not its words, and replays it on the next failure of
the same shape, so the next time the fix comes from the book and no model
is asked.

```
python adapters/stdlib/fix-book/fix_book.py keep --box DIR --failure <failure>.txt \
    --before <function before>.py --after <function after>.py [--where <path>]
python adapters/stdlib/fix-book/fix_book.py try --box DIR --failure <failure>.txt \
    --code <function>.py [--uses <what it reads>.py] [--json]

fix row 7 kept: a AssertionError, 1 edit
it stands unattested; only your seal approves anything

from row 7:
def minutes_to_s(minutes):
    return minutes * 60
```

**What a shape is.** The kind of failure (the error it raised, or a failed
assert) and the edits from before to after, each as the tokens it changed
with one token on either side. What was particular to that failure is kept
by its part in it, never its value:

- **the missing one**: the key, name or attribute a KeyError, NameError or
  AttributeError said wasn't there;
- **the one near it** that took its place, found again on replay among the
  names and keys of the new code and what it reads, when exactly one is near;
- **a scaled number**: one the fix multiplied by what the failing assert
  wanted over what it got, so `* 100` to `* 1000` for `assert 200 == 2000`
  replays as `* 6` to `* 60` for `assert 12 == 120`;
- **any name** standing next to an edit. An edit of only the missing name
  needs nothing around it: the failure already says where it is.

**What `try` gives.** Every kept fix of the same kind, newest first, replayed
where all its edits fit; a fix of one edit gives a candidate for each place
it fits, at most five. Nothing here runs the code. A candidate is a
suggestion: whoever asked compiles it, tests it, and shows it to you, and a
failing test ends it the same as any other answer.

**What it never does.** It never decides. Each row stands unattested; only
you approve, with `kernel.py seal`. It reads no key, and writes nothing but
its rows, through the kernel.

Exit codes, the kernel's: 0 kept, or `try` has a candidate; 42 `try` has
none; 2 refused: a record that doesn't verify, a file that can't be read or
tokenized, a change that changes no token, a bad command line.
