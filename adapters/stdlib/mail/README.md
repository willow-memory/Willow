<!-- willow-addon
section: Reading more kinds of files
line: .eml and .mbox files, with sender, date and subject kept.
source: new
added: 2026-10-23
version: 0.1.1
writes: to
network: none
role: reads
output: mirror
reads: .eml, .mbox
-->
# mail

Your email, as plain text the kernel can read. Each message file (.eml) and each
mailbox (.mbox) in a folder becomes a text file with the sender, recipients,
date and subject kept above the body.

    python adapters/stdlib/mail/mail.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Then point the kernel at the mirror, as its pile:

    python kernel.py init --box BOX --pile MIRROR --key KEY

Each message becomes a header block, a blank line, the body, and then any
attachments, listed by name:

    From: Ada Example <ada@example.org>
    To: Ben Example <ben@example.org>
    Date: 2026-10-14 09:15
    Subject: Roof estimate

    The estimate is in. The total is 4,200.

    Attachment: estimate.pdf

The body is the first plain-text part, else the HTML part with its tags
stripped. Quoted-printable and base64 are decoded, and encoded headers are
read. Date is the sender's own clock time, as the message wrote it, so the same
input always gives the same line. An mbox gives each message a `== message N`
line first. A file at inbox/a.eml is written to MIRROR/inbox/a.eml.txt; folders
and files whose names start with a dot are not read. A file that isn't a
message is skipped and counted in the summary line.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.

**Exit codes:** 0 wrote some; 42 nothing readable; 2 refused (FOLDER is not a
folder, or MIRROR and FOLDER are inside each other).

**Uses:** the kernel's exit codes (`kernel.ALIVE`, `kernel.ESCALATE`,
`kernel.REFUSED`). The tests run the kernel's `init` and `bite` on a mirror.

**Where each passage came from** is in a hidden map beside its mirror,
`MIRROR/.places/<same path>.txt.json`, which the kernel never reads, as
[the mirror contract](../ci/README.md#the-mirror-contract) says: each
passage at its message (`message 3`), numbered as its heading numbers it: a
message's lines are decoded, so they are not the file's.

**Never:** writes in your folder, modifies originals, reads attachments'
content, goes online.
