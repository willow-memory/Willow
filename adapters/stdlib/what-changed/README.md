<!-- willow-addon
section: Trust and proof
line: What's new, edited or deleted in your folder since the last check, as fingerprint rows.
source: bot
added: 2026-10-24
version: 0.1.2
writes: record
network: none
role: page
tags: everyday
-->
# what-changed

What's new, edited or gone in your folder since you last looked.

    python adapters/stdlib/what-changed/what_changed.py --box DIR

    Since the last check (2026-10-20 09:12):
      new      letters/2026-10-22-bank.txt
      edited   care/log.txt
      deleted  old/insurance.txt

Each check goes on the record as one `what-changed` row, through the kernel's own
`append`. The row keeps paths and SHA-256 fingerprints, never what a file says.
A file is read a mebibyte at a time, so a big one is never held whole.

- **The first check** lists every file and its fingerprint (any file not in a hidden folder; a PDF too).
- **Each later check** keeps only what's new, edited or deleted since the one before.

A box that reads its files where they are kept (`init --from`) is checked in
every place, each file named as the kernel names it, a list's own files and
no others.

So what your folder held at any check can be rebuilt from the record alone,
and the record grows by what changed, not by the size of the folder. The
[record-history](../record-history/) add-on reads these rows out in plain sentences too.

An approved answer that cites an edited or deleted file may no longer hold;
the [stale-answers](../stale-answers/) add-on says exactly which.

Exit codes, the kernel's: 0 nothing changed, or the first check; 42
something changed; 2 refused (a record that doesn't verify).

**Never:** reads a file's words into the record, or changes your folder.
