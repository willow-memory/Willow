<!-- willow-addon
section: Privacy and safety
line: Which of your passages went to which online model, read from the record by model card: what left this machine and where to.
source: new
added: 2026-11-01
version: 0.1.1
writes: nothing
network: none
role: page
uses: openai-compatible
-->
# sent-log

Which of your passages went to which model, and where to, read from the record.

    python adapters/stdlib/sent-log/sent_log.py --box DIR

    row 4  2026-10-23T00:00:00Z  proposal:eb63d0addbe2…
           gemma-3-4b-it at http://127.0.0.1:8080/v1 (this machine)
           went: garden.md:1 63d9b600aca4
    1 proposal(s) on the record; 0 bite(s) served passages and were proposed on by no one, which this cannot see past; 0 refused proposal(s) name nothing

**No suggestion names a model card yet.** The idea says "by model card", and
[model-card](../model-card/) puts a card's hash on the record, but no
assistant names that hash in what it proposes, and nothing the kernel
writes names a model: a `proposal` row holds its subject, verdict and the bite
it answered, and its `who` is the kernel's, whoever made the suggestion. So
this reads the one place a model is named, the proposal's `claim`, in the
suggestions contract's one form, read by
[openai-compatible](../openai-compatible/)'s `read_claim`: "MODEL at URL
(temperature 0, seed 0) answered from N of the M passages served", or
"FILE in this process (...)", or "MODEL via NAME (...)" for a program
that names no address, which is said as `not said`, never as this machine. Every proposer that keeps the contract is
named (openai-compatible, local-model, translate, sort-ask, in-process),
with the settings it was asked at, and a claim from before the settings
were said still reads. It is read from the proposal file only when that
file is the bytes the subject hashes (otherwise it's `broken`, not read), and
the passages are the ones the proposal's bite served, minus any marked echo,
which that add-on never sends. `went` is said only when the claim counts its passages and its M equals
that count; otherwise the passages are `served, may have gone`. A loopback
address is `this machine` (openai-compatible's line: `localhost` or an IP
loopback address, so `127.0.0.1.example.com` is online); any other host is
`online: HOST`.

**Scrubbed or as it was.** openai-compatible scrubs every passage it sends off
this machine with [privacy](../privacy/)'s shapes and says so at the end of its
claim, `; scrubbed first, withheld email 2, key 1` (or `withheld nothing`).
This shows it under `went`: `sent scrubbed, withheld: email 2, key 1`. An
online claim without it, from before that, or another proposer's, is shown as
`sent as they were: its claim does not say they were scrubbed`. The text of a
passage is never on the record, only its fingerprint, so this reads what was
withheld from the claim, which is the proposer's own word.

**What it cannot tell**, and prints rather than hides:

- The claim is the proposer's own words, not an attested card. A person's own
  suggestion, or another assistant's with a different claim, shows as
  `model not named` with the claim quoted.
- An ask whose reply cited nothing, or whose endpoint failed, leaves a bite
  and no proposal, though the passages may already have left. Those bites are
  counted ("proposed on by no one"). So the list is a floor, never a clean bill.
- A refused proposal keeps no claim, so it names nothing.

Once an assistant names its card's hash in each suggestion, this is the
add-on to read it.

**Exit codes**, the kernel's: 0 every proposal names its model and endpoint
(or there are none); 42 one is unnamed or its file is missing or not what was
proposed; 2 refused (a bad command line, a record that doesn't verify).

**Uses:** the kernel's `read`, `subject_of`.

**Never:** writes anything, reads the key, seals, or goes online.
