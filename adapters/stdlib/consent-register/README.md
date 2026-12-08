<!-- willow-addon
section: Trust and proof
line: A narrator's grants, until when or after their death, and the say of each person their story names, sealed; an export refuses the rest.
source: new
added: 2026-12-02
version: 0.3.2
uses: people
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

    python adapters/stdlib/consent-register/consent_register.py grant  --box DIR --narrator NAME --files PATH --may LEVEL --held-by WHO [--until DATE] [--after death] [--as subject] [--not-to cloud|assistants] [--given-by WHO [--of-age DATE]] [--sensitive KIND[,KIND]] [--now TS]
    python adapters/stdlib/consent-register/consent_register.py died   --box DIR --person NAME --on DATE --said-by WHO [--now TS]
    python adapters/stdlib/consent-register/consent_register.py not-about --box DIR --person NAME --files PATH --said-by WHO [--now TS]
    python adapters/stdlib/consent-register/consent_register.py known  --box DIR --person NAME [--also "NAME; NAME"] [--born YEAR] [--died YEAR] [--in PATH] --said-by WHO [--now TS]
    python adapters/stdlib/consent-register/consent_register.py known  --box DIR --from FILE [--in PATH] --said-by WHO [--now TS]
    python adapters/stdlib/consent-register/consent_register.py sensitive --box DIR --files PATH --kinds KIND[,KIND]|none --said-by WHO [--now TS]
    python adapters/stdlib/consent-register/consent_register.py list   --box DIR [--now TS] [--json]
    python adapters/stdlib/consent-register/consent_register.py about  --box DIR --person NAME [--now TS] [--json]
    python adapters/stdlib/consent-register/consent_register.py forget --box DIR --person NAME [--json]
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

**Never to a machine.** Someone may let a family or a club read their
words and still not want them handed to a model. A grant given `--not-to
cloud` keeps its files from any model off the box's machine; `--not-to
assistants` from every model, on this machine or not, and from an
assistant the Model Context Provider serves. People still read what the
grant lets out (`export` is unchanged); a runtime asks `lets_out(...,
to="cloud")` or `to="assistants"` before it hands passages on, and a file
is held there when its teller's grant, or the grant of anyone it names,
keeps it from that reach (`Rosa's grant keeps it from every model and
assistant`).

**Given for them.** When a narrator can no longer say it themselves, a
daughter with power of attorney, a guardian or a parent may give the grant
for them: `--given-by "Ruth Hale, her daughter, power of attorney"` writes
who gave it into the grant (`Given by:`), and the keeper's seal and the
register's list say it (`given for them by Ruth Hale, ...`). It lets out
exactly what the same grant would without it; the line is a record of whose
word it was, not a different grant. A narrator's own grant needs none, and
one naming the narrator is refused.

**A minor.** A child's grant is given for them by a parent or guardian,
and stands only until they come of age: `--given-by "Ruth Okafor, her
mother" --of-age 2027-03-14` writes the day into the grant (`Of age:`), and
on that day it ends, as an `--until` would, and the files are held until
the narrator gives their own. The age is the law's where they live (18 in
most places, 19 in Nebraska), so the keeper gives the day, from the
intake form. When a sealed listing over their files says the year they
were born (`known --born`) and that makes them a minor wherever they live,
under 18 today, their own grant is refused, and so is one given for them
without the day they come of age. A grant is the say over what is let out;
whether a child should be recorded at all is the society's call before
the tape runs.

**What's on record for one person.** A narrator, or their family, may
ask what the archive holds about them. `about --person NAME` reads it out
from the record, by any name a listing says they go by: the grants they
gave or that were given for them, each with where it stands (standing,
waiting on your seal, replaced, ended); grants they gave for someone else
(`given by`); their death, their listings, and the keeper's word that a
file isn't about them; and each story they told or that names them, with
whether it is let out with its teller's name, without it, or held, and
why, and which model it is kept from. It writes nothing, and it shows no
one else's grant but those given for them, or by them.

**The kinds held apart.** An oral history touches health, faith, politics
and the rest of a life, and the GDPR (Art. 9), like most laws of its kind,
holds those apart: they need a yes of their own. The keeper seals which
kinds a file or folder touches (`sensitive --files PATH --kinds
health,religion`; the kinds are ethnicity, politics, religion, union,
genetics, biometrics, health and sexuality); `--kinds none` takes the mark
off again. A file so marked is let out only when its teller's grant says
yes to each kind (`grant --sensitive health,religion`), and so does the
own grant of each person it names (`it names Rosa and touches health,
which their grant doesn't say yes to`): it is their life too. A grant
without `--sensitive` says yes to none, and the dead are past what the
kinds guard, as the GDPR's reach ends at death. The mark says nothing
about anyone, so its record names no one.

**Forgetting someone.** A person may ask to be forgotten (in Europe, the
GDPR's right to erasure). The box's chain keeps each record's hash, never
its text: the names are in the record's own files, its proposal and the
copy the seal wrote, and deleting those leaves the chain whole. A record
the register writes carries a random `Salt:` line, so its hash can't be
rebuilt from a guessed name once its files are gone, and it asks the
kernel its question without the name (`consent narrators/ada`, `died`),
since the chain keeps that question's hash too. `forget --person NAME`
lists, by every name a listing gives them, each file that is theirs (their
grants, their death, their listings, the keeper's word a file isn't about
them) and each record of someone else's that names them in passing (who
gave a grant, who said so, who holds it). Remake each of those without the
name first, then delete the files: once their listing is gone, their other
names no longer lead back to them. The register deletes nothing itself;
the keeper does. With their say gone, a story that names them is held
again, as for anyone who hasn't had theirs. A record made before salts
were is counted, since its hash could still be matched to a guessed name;
a box laid again beside, with the person left out, is the way past it.
Two things the register can't reach: the stories themselves (`about`
lists those that name them; editing them is the society's), and the names
of the box's files, which the chain keeps wherever a question served
them. Name files by number, not by person.

**The people a story names.** A story is about more people than the one
who tells it, and they die, or say no, as its teller does. Each person a
file names (as [people](../people/) finds them: a name the files treat as
someone's, doing a person's thing, read wide: "we visited Grandma", "a
friend Maria came", Ray "Hoss", a lone "Justice", all of which the
roster passes over as likely no one, since a town held waits on a grant
while a person missed would go out without their say) holds that file back until they have
had their say, whatever the teller's grant lets out:

- **their own grant**, `grant --narrator Rosa --as subject`, over the file
  or its folder, at `named`: the story shows their name, so a `publish`
  grant (without it) doesn't let it out. It stands beside the teller's
  grant, never in its place, and the newest of theirs stands, as a
  teller's does. Their own grant decides even after their death: a `none`
  holds the file.
- else **their death**, sealed (`died`);
- else **the keeper's word that the file isn't about them**, `not-about
  --person Rosa --files PATH --said-by WHO`, sealed like a grant: a name
  shared with someone else, a dog, a boat. It covers that file or folder
  and that person only.

A held file is refused with who it names: `it names Rosa, who hasn't had
their say`. The teller's own name holds nothing: their whole name, or a
word of it ("Ada" in Ada Okafor's story). Every other name is matched as
the record writes it, case and spacing aside, so a grant, a death or a
not-about for someone a story calls Rosa names them Rosa, unless the keeper
listed her.

**Who the stories may be about.** The people add-on finds a name the files
treat as someone's ("Rosa said", "told Rosa"), not every name: "we rode
with Bud", a nickname, "my brother". The keeper lists who a box's stories
may be about, and every other name each goes by, sealed like a grant:

    python adapters/stdlib/consent-register/consent_register.py known --box DIR \
        --person "Joseph Hale" --also "Bud; Grandpa Joe" --said-by "the keeper"

A mention of any of those names holds a file as that person, found or not,
and their own grant, death or not-about under any of them counts: a death
sealed as Grandpa Joe lets out a story about Bud. A name found that is one
of a listed person's is that person, not a second one. A name written with
a capital is matched only as written ("Bud", never a rose's bud); one
written in lowercase in any case. `--in PATH` lists them for one file or
folder only ("my brother" in Ada's folder is Tom; in Ben's, someone else).
The newest sealed listing for a person in a place stands.

A family tree or a club's roll lists everyone at once: `--from FILE`, one
person a line, their name and then each other name, by `;` (`Joseph Hale;
Joseph; Bud; Grandpa Joe`; a line starting `#` is a note). Every listing is
proposed in one, each waiting on the seal; one standing already as the
line says is left as it is, so the same file given again proposes only
what changed. A file that names someone twice, or a line with no name, is
refused whole. Until it is
sealed it holds nothing. A name neither found nor listed holds nothing;
the teller's grant still does.

**Born long ago, or died.** A listing may say the year its person was
born (`--born 1880`, or `born 1880` as a part of a `--from` line), and
the year they died (`--died 1998`, `died 1998`), as a family's tree
records them, which often has no day for it. Once sealed, a person listed
as died, or born 110 or more years back, has died, by the keeper's
listing, with no death record: a story naming them is let out, and a grant until
their death is theirs to give no longer. It is the usual line for sharing
a tree (FamilySearch's). The year is four digits ("about 1880" is
refused; give the year the keeper takes it to be), and it is the keeper's
word, as the rest of the listing is: a family's tree writes one only for
someone past the line, so a living cousin's birth year never goes in the
record.

**For a program.** `lets_out(box, paths, need="publish")` answers what
`export` answers, for a runtime that brings a narrator's files into a box:
which of those files a standing grant lets out, and why each other is held
back (`no standing grant`, `Ada Okafor's grant waits on their death`, `it
names Rosa, who hasn't had their say`). Given `pile=`, passages of those
files not yet in the box, it finds the names there; otherwise in the box.
Mirroring only what it lets out, and again when grants change, is how a
withdrawal or a death reaches every way a box is asked.

**`list`** prints [a report](../ci/README.md#the-report-contract) of every
grant: `standing`, `waiting on your seal`, `ended`, `replaced` (a later
grant over the same files was sealed), each sealed death under `died`, and each sealed not-about under `not about them`, and each sealed listing
under `known`. `--json` gives the same as one object.

**`export`** prints each passage under PATH that its standing grant lets
out and that names no one waiting on their say, as `## path:line` and the text, and with `--as named` the narrator's
name under it. Every passage without a grant that lets it out is refused:
each file is named on stderr with why (`no standing grant`, `Ada Okafor's
grant says kept, not shown`), and the count. It writes nothing; where the
lines go is yours to say.

Built for NASA, the North America Scootering Archive in the SAFE App Store,
whose oral histories are kept by [memoir](../memoir/): a narrator's folder
of answers, a grant over it, and an export that shows only what they let out.

Exit codes, the kernel's: `grant` 42, the grant waits on the seal; `list` 0,
or 42 when one waits; `export` 0 when every passage went out, 42 when any
was refused for want of a grant; `died`, `not-about` and `known` 42, waiting on the seal;
2 refused (not a box, a record that doesn't verify, a level or date that
isn't one, an `--until` already passed, an `--after` that isn't death, a
death on a day yet to come or already on the record, a not-about already
on the record, a listing that names another name twice or the person's own, an `--as` that isn't subject, a PATH that leaves the box, the same grant given twice in a day,
no passage under PATH).

**Uses:** the kernel's `bite`, `propose`, `sealed`, `standing`,
`subject_of`, `pile_of_box`, `read`, `config` and `now`; people's
`persons` and `mentions`, for the names a file holds.

**Never:** seals or declines; reads the key; writes anything but a bite and
a proposal, through the kernel; lets a passage out on an unsealed, ended or
replaced grant, or a file naming someone who hasn't had their say.
