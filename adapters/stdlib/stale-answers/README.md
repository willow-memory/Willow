<!-- willow-addon
section: Trust and proof
line: Approved answers whose cited passage has changed or gone. Citations are content hashes, so it's exact.
source: box
added: 2026-10-23
version: 0.1.3
writes: nothing
network: none
role: page
looks-for: pieces
output: report
-->
# stale-answers

Approved answers whose cited passage has changed or gone.

    python adapters/stdlib/stale-answers/stale_answers.py --box DIR [--json]

    stale-answers: populated, 1 approved; 1 stale
    ## proposal:eb63d0addbe2…  'Six hours.'
      garden.md:1  cited 63d9b600aca4: no longer in your folder

It prints [a report](../ci/README.md#the-report-contract), the shape every
report add-on shares: a line counting the approvals and the stale ones, then
a group per approval that doesn't hold, each row where a cited passage was
and then its id. `--json` gives the same report as one JSON object. When
every approval holds, or there are none, it is empty: `stale-answers: empty, 2
approved; 0 stale`.

A passage's id is the SHA-256 of its text, so when the cited words change or
their file goes, the id is nowhere in your folder, and this says so exactly.
The kernel keeps giving an approved answer whatever its sources do; this is
how you find out the ground moved under one.

An approval's cited passages are read from its proposal file, so the file has
to be what you approved. When it isn't (missing, or no longer the bytes the
key signed) the approval is a row of its own, first, marked `broken` with
why, never read for its cites, and counted:

    stale-answers: populated, 1 approved; 0 stale; 1 broken
      proposal:0a6fde95fa41…  broken: its proposal file is not the bytes that were sealed

**Exit codes:** 0 every approval holds, or there are none (empty); 42 one has
gone stale or broken and waits on you (populated); 2 refused (a record that
doesn't verify, or a place the box reads from that isn't there now, such as
a source's list of files that is gone).

A box that reads its files where they are kept (`init --from`) is looked
through in every place it reads, as the kernel reads it to answer.
With [pieces](../pieces/) beside it, the folder is read a folder at a time
and only the cited passages are looked for, so a big folder is never held in
memory all at once.

**Uses:** the kernel's `read`, `sealed`, `standing`, `config`, `chunks`,
`pile_of_box`, `places` and `where_of`; pieces' `box_passages` when it is beside.

**Never:** writes anything, or takes an approval back; that stays yours.
