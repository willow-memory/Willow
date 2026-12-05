<!-- willow-addon
section: Trust and proof
line: A narrator's grants (keep, publish with their name), who holds them, until when or after their death, sealed; an export refuses the rest.
source: new
added: 2026-12-02
version: 0.1.0
writes: record
network: none
role: tools
output: report
-->
# consent-register

A narrator's grants (keep, publish, publish with their name), who holds
them, and until when, sealed; an export refuses a line without one. For an
oral history, a family's letters, anyone's words kept in a box that isn't
theirs.

    python adapters/stdlib/consent-register/consent_register.py grant  --box DIR --narrator NAME --files PATH --may LEVEL --held-by WHO [--until DATE] [--after death] [--now TS]
    python adapters/stdlib/consent-register/consent_register.py died   --box DIR --person NAME --on DATE --said-by WHO [--now TS]
    python adapters/stdlib/consent-register/consent_register.py list   --box DIR [--now TS] [--json]
    python adapters/stdlib/consent-register/consent_register.py export --box DIR --files PATH --as publish|named [--now TS]

**A grant** is what the narrator said yes to, about their files in the box:
PATH is a file or a folder as the box names its passages (`narrators/<name>`,
under a source named narrators). LEVEL is one of:

| `--may` | the holder may |
|---|---|
| `keep` | keep the files; nothing is shown |
| `publish` | show them, without the narrator's name |
| `named` | show them with the narrator's name |
| `none` | nothing: the narrator took it back |

`grant` hands it to the kernel as a proposal, with the day it was given, and
waits on the box keeper's seal (`kernel.py seal`, with their key). Nothing
stands until it is sealed. The sealed grant is written where the kernel
writes every sealed answer:

    written/consent/ada-okafor/2026-12-02-named.md
    Narrator: Ada Okafor
    Files: narrators/ada
    May: named
    Held by: NASA archive
    Given: 2026-12-02
    Until: 2031-12-31

**The newest sealed grant over a file stands.** A narrator who takes it back
gets a `none` grant, sealed like any other; the one before stays on the
record, replaced, so what they agreed to and when is never lost. A grant
with `--until` ends after that day, and an ended grant lets nothing out:
an older one doesn't stand in for it.

**After their death.** People die wherever an archive keeps their words,
and some say yes only for afterwards: "not while I'm alive". A grant given
`--after death` lets nothing out (its files are kept, not shown) until the
narrator's death is on the record. `died` proposes it: who died, the day,
and who said so (a daughter, an obituary, the club). It counts once the
keeper seals it, like a grant, and is written beside their grants:

    written/consent/ada-okafor/died.md
    Person: Ada Okafor
    Died: 2027-03-01
    Said by: her daughter

A death is matched to a grant's narrator by name, case and spacing aside. A
grant without `--after` is written exactly as before, so no grant already
sealed changes. A death already sealed isn't proposed twice, and one on a
day yet to come is refused.

**For a program.** `lets_out(box, paths, need="publish")` answers what
`export` answers, for a runtime that brings a narrator's files into a box:
which of those files a standing grant lets out, and why each other is held
back (`no standing grant`, `Ada Okafor's grant waits on their death`).
Mirroring only what it lets out, and again when grants change, is how a
withdrawal or a death reaches every way a box is asked.

**`list`** prints [a report](../ci/README.md#the-report-contract) of every
grant: `standing`, `waiting on your seal`, `ended`, `replaced` (a later
grant over the same files was sealed), and each sealed death under `died`. `--json` gives the same as one object.

**`export`** prints each passage under PATH that its standing grant lets
out, as `## path:line` and the text, and with `--as named` the narrator's
name under it. Every passage without a grant that lets it out is refused:
each file is named on stderr with why (`no standing grant`, `Ada Okafor's
grant says kept, not shown`), and the count. It writes nothing; where the
lines go is yours to say.

Built for NASA, the North America Scootering Archive in the SAFE App Store,
whose oral histories are kept by [memoir](../memoir/): a narrator's folder
of answers, a grant over it, and an export that shows only what they let out.

Exit codes, the kernel's: `grant` 42, the grant waits on the seal; `list` 0,
or 42 when one waits; `export` 0 when every passage went out, 42 when any
was refused for want of a grant; `died` 42, the death waits on the seal;
2 refused (not a box, a record that doesn't verify, a level or date that
isn't one, an `--until` already passed, an `--after` that isn't death, a
death on a day yet to come or already on the record, a PATH that leaves the box, the same grant given twice in a day,
no passage under PATH).

**Uses:** the kernel's `bite`, `propose`, `sealed`, `standing`,
`subject_of`, `pile_of_box`, `read`, `config` and `now`.

**Never:** seals or declines; reads the key; writes anything but a bite and
a proposal, through the kernel; lets a passage out on an unsealed, ended or
replaced grant.
