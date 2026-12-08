"""consent_register.py: a narrator's grants (keep, publish, publish with
their name), who holds them, and until when, sealed; an export refuses a
line without one. Python 3.9+.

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

A grant is what a narrator said yes to, about their files in the box (PATH,
a file or a folder as the box names its passages): `keep` (the archive
keeps them), `publish` (shown, without their name), `named` (shown with
it), or `none` (they took it back). `grant` hands it to the kernel as a
proposal, with the day it was given; it stands only once the box's keeper
seals it with their key. The newest sealed grant over a file is the one
that stands, so a narrator withdraws by a `none` grant, sealed like any
other, and the earlier one stays on the record, replaced. A grant with an
`--until` day ends after it. A grant `--after death` lets nothing out until
the narrator's death is on the record: `died` proposes it (who died, the
day, who said so), and it counts once the keeper seals it, as a grant does.
Until then the files are kept, not shown.

A story names others besides its teller, and they have their say too. Each
person the files name (as the people add-on finds them, by what the files
do with a name) holds back a file that names them, unless it is the
narrator, or they gave their own grant over it (`grant --as subject`, at
`named`, since the file shows their name), or their death is sealed, or the
keeper sealed that the file isn't about them (`not-about`). A subject's own
standing grant decides even after their death: a `none` holds the file.
The keeper may list who the box's stories may be about (`known`), with the
other names each goes by ("Bud", "Grandpa Joe", "my brother" in one
narrator's folder): a mention of any of them holds a file as that person,
found by the people add-on or not, and their say under any of those names
counts. A listing may give the year they were born (`--born`) or died
(`--died`), as a family's tree records them: sealed, one born 110 or more
years back, or listed as died, has died, as a sealed death says.

`lets_out(box, paths)` answers for a program what `export` answers on the
command line: which of a box's files a standing grant lets out, and why
each other is held back. A runtime that mirrors a narrator's files into a
box asks it, so what isn't let out never comes in.

`list` prints a report of every grant: standing, waiting on a seal,
replaced, or ended. `export` prints each passage under PATH that a standing
grant lets out, `named` with the narrator's name under it, and refuses each
one without: it names the file and why, and writes nothing. `about` reads
out what the record holds for one person, by any name a listing gives them,
for them or their family: the grants they gave or that were given for them,
and where each stands; those they gave for someone else; their death, their
listings, the keeper's word a file isn't about them; and each story they
told or that names them, let out (and how far) or held, and why.
`sensitive` seals that files touch kinds the GDPR holds apart (health,
religion, ...); one so marked is let out only by a grant that says yes to
each kind (`--sensitive`), its teller's and that of each person it names.
`forget` lists each file that holds someone's name, theirs to delete and
others' to remake without it, for the keeper; every record carries a
random salt, and no question the register asks the kernel names anyone,
so the chain keeps nothing a guessed name could be matched to.

Exit codes, the kernel's: `grant` 42, a grant waits on the seal; `list` 0,
or 42 when one waits; `about` and `forget` 0; `export` 0 when every passage went out, 42 when one
was refused for want of a grant; 2 refused. It writes only through the
kernel (a bite and a proposal); it never seals, and never reads the key.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import secrets
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "people"))
import people  # noqa: E402

NAME = "consent-register"
USAGE = (
    "usage: consent_register.py grant --box DIR --narrator NAME --files PATH --may keep|publish|named|none"
    " --held-by WHO [--until DATE] [--after death] [--as subject] [--not-to cloud|assistants] [--given-by WHO [--of-age DATE]] [--sensitive KIND[,KIND]] [--now TS]\n"
    "       consent_register.py died --box DIR --person NAME --on DATE --said-by WHO [--now TS]\n"
    "       consent_register.py not-about --box DIR --person NAME --files PATH --said-by WHO [--now TS]\n"
    '       consent_register.py known --box DIR --person NAME [--also "NAME; NAME"] [--born YEAR] [--died YEAR] [--in PATH] --said-by WHO [--now TS]\n'
    "       consent_register.py known --box DIR --from FILE [--in PATH] --said-by WHO [--now TS]\n"
    "       consent_register.py sensitive --box DIR --files PATH --kinds KIND[,KIND]|none --said-by WHO [--now TS]\n"
    "       consent_register.py list --box DIR [--now TS] [--json]\n"
    "       consent_register.py about --box DIR --person NAME [--now TS] [--json]\n"
    "       consent_register.py forget --box DIR --person NAME [--json]\n"
    "       consent_register.py export --box DIR --files PATH --as publish|named [--now TS]"
)
#: what each grant lets the holder do, least first
LEVELS = ("none", "keep", "publish", "named")
SAYS = {
    "none": "taken back",
    "keep": "kept, not shown",
    "publish": "shown without their name",
    "named": "shown with their name",
}
FIELDS = ("Narrator", "Files", "May", "Held by", "Given", "Until")
#: a grant's field written only when given, so a grant made before it was
#: is the same text, and the same subject, as ever
AFTER = "After"
THEIR_DEATH = "their death"
#: a death on the record: who, the day, and who said so
DEATH = ("Person", "Died", "Said by")
#: a grant given by one a file names, not by its teller: written only then
AS = "As"
SUBJECT = "subject"
#: the machines a grant keeps its files from, written only when given:
#: `cloud`, any model off this machine; `assistants`, any model at all, on
#: this machine or not, and an assistant the Provider serves
NOT_TO = "Not to"
#: who gave a grant for its narrator, when it wasn't the narrator: a family
#: member holding their power of attorney, say. Who may stand in for a person
#: is the holder's rule; the record says who did. Written only when given.
GIVEN_BY = "Given by"
#: the day a narrator comes of age, on a grant given for them while a minor
#: (by a parent or guardian, under Given by): it ends the day before, and
#: from that day the say over their files is theirs, asked anew. The age is
#: the law's where they live (18 in most places, 19 in Nebraska), so the
#: keeper gives the day. Written only when given.
OF_AGE = "Of age"
#: one a listing says was born fewer years back than this is a minor
#: wherever they live: their grant is given for them, until they come of age
MINOR = 18
#: the kinds of a person's life the GDPR (Art. 9) holds apart, and most laws
#: like it: a file the keeper sealed as touching one is let out only by a
#: grant that says yes to it, its teller's and that of each person it names.
#: Written only when given, as "Sensitive: health, religion".
KINDS = ("ethnicity", "politics", "religion", "union", "genetics", "biometrics",
         "health", "sexuality")  # fmt: skip
SENSITIVE = "Sensitive"
#: the keeper's word that the files under a path touch those kinds; "none"
#: says a file once marked touches none of them now
TOUCHES = ("Files", "Kinds", "Said by")
NOT_SENSITIVE = "none"
#: a random line every record this writes carries, last: the record's hash
#: in the box's chain is of its whole text, so with this it can't be
#: rebuilt from a guessed name once the record's file is deleted (forget)
SALT = "Salt"
REACHES = {
    "cloud": "a model off this machine",
    "assistants": "every model and assistant",
}
#: the keeper's word that a file naming someone isn't about them
NOT_ABOUT = ("Person", "Not in", "Said by")
#: the keeper's word that a box's stories may be about someone, by these
#: names too, in the files under In
KNOWN = ("Person", "Also", "In", "Said by")
#: a listing may say the year its person was born: one born this many years
#: back or more has died, by the keeper's sealed listing, with no death
#: record needed (the usual line for sharing a tree; FamilySearch's)
BORN = "Born"
LONG_AGO = 110
#: or the year they died, as a family's tree records it: sealed, they have
#: died, as a sealed death says, though the tree has no day for it
DIED_IN = "Died"
NO_OTHER = "none"
EVERYWHERE = "the whole box"
ROOT = "consent/"


# ── the report: the shape every report add-on prints (ci/README.md) ─────────
def report(addon: str, state: str, said: str, groups: list) -> dict:
    """A report: its state, one line said, and each group's rows (where,
    what); a group named None comes first and has no heading."""
    return {"addon": addon, "state": state, "said": said,
            "groups": [{"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
                       for g, rows in groups if rows]}  # fmt: skip


def escaped(text: str) -> str:
    """Text taken from the person's files, safe to print: each control
    character (C0, DEL, C1) is shown as \\xNN, so a name can't move the cursor,
    set the window title or write the clipboard; the rest is left as it is."""
    out = []
    for c in text:
        n = ord(c)
        if 0xDC80 <= n <= 0xDCFF:  # a byte that isn't UTF-8, kept by the OS
            n -= 0xDC00
        elif not (n < 0x20 or 0x7F <= n < 0xA0):
            out.append(c)
            continue
        out.append(f"\\x{n:02x}")
    return "".join(out)


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(escaped(r["where"])) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {escaped(doc['said'])}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {escaped(g['name'])}")
        out += [
            f"  {escaped(r['where']):<{w}}  {escaped(r['what'])}".rstrip()
            for r in g["rows"]
        ]
    return "\n".join(out)


def say(doc: dict, as_json: bool) -> None:
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))


# ── a grant, as text and back ───────────────────────────────────────────────
def text_of(g: dict) -> str:
    keys = (*FIELDS,
            *(k for k in (AFTER, AS, NOT_TO, GIVEN_BY, OF_AGE, SENSITIVE, SALT) if k in g))  # fmt: skip
    return "".join(f"{f}: {g[f]}\n" for f in keys)


def death_text(d: dict, keys=DEATH) -> str:
    return "".join(f"{f}: {d[f]}\n" for f in (*keys, *([SALT] if SALT in d else [])))


def fields(text: str, keys) -> dict:
    got = {}
    for line in text.splitlines():
        k, sep, v = line.partition(": ")
        if sep and k in keys and k not in got:
            got[k] = v
    return got


def parse(text: str) -> dict | None:
    """A grant's fields from its text, or None when it isn't one this wrote."""
    got = fields(text, (*FIELDS, AFTER, AS, NOT_TO, GIVEN_BY, OF_AGE, SENSITIVE, SALT))
    if (
        set(got) - {AFTER, AS, NOT_TO, GIVEN_BY, OF_AGE, SENSITIVE, SALT} != set(FIELDS)
        or got["May"] not in LEVELS
    ):
        return None
    if OF_AGE in got and (GIVEN_BY not in got or not is_day(got[OF_AGE])):
        return None
    if got.get(AFTER, THEIR_DEATH) != THEIR_DEATH or got.get(AS, SUBJECT) != SUBJECT:
        return None
    if got.get(NOT_TO, "cloud") not in REACHES:
        return None
    if SENSITIVE in got and not kinds_in(got[SENSITIVE]) <= set(KINDS):
        return None
    return got


def parse_death(text: str) -> dict | None:
    """A death's fields from its text, or None when it isn't one this wrote."""
    got = fields(text, (*DEATH, SALT))
    if set(got) - {SALT} != set(DEATH):
        return None
    try:
        date.fromisoformat(got["Died"])
    except ValueError:
        return None
    return got


def parse_not_about(text: str) -> dict | None:
    """The keeper's word that a file isn't about someone, or None."""
    got = fields(text, (*NOT_ABOUT, SALT))
    return got if set(got) - {SALT} == set(NOT_ABOUT) else None


def kinds_in(text: str) -> set[str]:
    """The kinds a "Sensitive:" or "Kinds:" line names."""
    return {k.strip() for k in text.split(",") if k.strip()}


def says_yes_to(g: dict) -> set[str]:
    """The kinds a grant says yes to: none, unless it names them."""
    return kinds_in(g.get(SENSITIVE, ""))


def parse_touches(text: str) -> dict | None:
    """The keeper's word that files touch sensitive kinds, or None."""
    got = fields(text, (*TOUCHES, SALT))
    if set(got) - {SALT} != set(TOUCHES):
        return None
    ks = kinds_in(got["Kinds"])
    if ks != {NOT_SENSITIVE} and not (ks and ks <= set(KINDS)):
        return None
    return got


def touches(ts: list[dict], path: str) -> set[str]:
    """The sensitive kinds a file touches: for each path the keeper marked
    over it, their newest sealed word, all together."""
    last: dict[str, dict] = {}
    for t in ts:
        if t["seal"] is None or not covers(t["Files"], path):
            continue
        if t["Files"] not in last or t["seal"]["n"] > last[t["Files"]]["seal"]["n"]:
            last[t["Files"]] = t
    return {k for t in last.values() for k in kinds_in(t["Kinds"])} - {NOT_SENSITIVE}


def unsaid(touch: set[str], g: dict) -> str:
    """The kinds a file touches that a grant doesn't say yes to, as words."""
    return ", ".join(sorted(touch - says_yes_to(g)))


def parse_known(text: str) -> dict | None:
    """The keeper's listing of someone the stories may be about, or None."""
    got = fields(text, (*KNOWN, BORN, DIED_IN, SALT))
    if set(got) - {BORN, DIED_IN, SALT} != set(KNOWN):
        return None
    if any(f in got and not (len(got[f]) == 4 and got[f].isdigit())
           for f in (BORN, DIED_IN)):  # fmt: skip
        return None
    return got


def listing_text(k: dict) -> str:
    return death_text(k, (*KNOWN, *(f for f in (BORN, DIED_IN) if f in k)))


def salted(rec: dict) -> dict:
    """REC with a new random SALT."""
    return {**rec, SALT: secrets.token_hex(16)}


def unsalted(prop: dict) -> tuple:
    """A proposal as it would be without its SALT line: two the same in this
    are the same proposal, offered once, as the kernel holds an unsalted one."""
    data = "".join(ln for ln in prop["data"].splitlines(True)
                   if not ln.startswith(f"{SALT}: "))  # fmt: skip
    return (prop["path"], data, tuple(prop["cites"]), prop["claim"])


def offered(box: Path, props: list[dict]) -> str | None:
    """Why one of PROPS isn't offered, or None: one the same but for its
    salt waits on the keeper's seal, or was sealed or declined (CONST-V-11)."""
    rows, _ = kernel.read(box / "record.jsonl")
    mine = {unsalted(p) for p in props}
    for r in rows:
        if r["kind"] != "proposal" or r.get("verdict") != "pass":
            continue
        try:
            prop = json.loads(
                (box / "proposals" / f"{r['subject'][9:]}.json").read_text()
            )
            same = unsalted(prop) in mine
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if same and (why := kernel.offered(box, rows, r["subject"])):
            return why
    return None


def gone_by_listing(ks: list[dict], path: str, today: date) -> set[str]:
    """Every name of each person a listing standing over PATH says died (in
    a year come by now), or was born LONG_AGO years back or more: they have
    died, as a sealed death says."""
    return {
        who(n)
        for k in known_in(ks, path)
        if (DIED_IN in k and int(k[DIED_IN]) <= today.year)
        or (BORN in k and today.year - int(k[BORN]) >= LONG_AGO)
        for n in names_of(k)
    }


def names_of(k: dict) -> list[str]:
    """A listing's names: the person's, then each other they go by."""
    also = [] if k["Also"] == NO_OTHER else k["Also"].split("; ")
    return [k["Person"], *also]


def known_in(ks: list[dict], path: str) -> list[dict]:
    """The listings that stand over a file: for each person and each place
    the keeper listed them, the newest sealed."""
    last: dict[tuple, dict] = {}
    for k in ks:
        if k["seal"] is None or not (k["In"] == EVERYWHERE or covers(k["In"], path)):
            continue
        at = (who(k["Person"]), k["In"])
        if at not in last or k["seal"]["n"] > last[at]["seal"]["n"]:
            last[at] = k
    return list(last.values())


def mention(name: str) -> re.Pattern:
    """A listed name as the files would write it: as a whole word or words,
    any spacing; a name written with a capital only as written ("Bud", not
    a rose's bud), one written all in lowercase in any case ("my brother")."""
    inner = r"\s+".join(map(re.escape, name.split()))
    flags = 0 if name != name.lower() else re.IGNORECASE
    return re.compile(rf"(?<![\w'’-]){inner}(?![\w'’-])", flags)


def who(name: str) -> str:
    """A name as a death and a grant are matched: case and spacing aside."""
    return " ".join(name.split()).casefold()


def covers(files: str, path: str) -> bool:
    """A grant's PATH covers a passage's file: the file itself, or a file in
    the folder it names, never a name that only starts the same."""
    files = files.rstrip("/")
    return path == files or path.startswith(files + "/")


def grants(box: Path, rows: list[dict], read=parse) -> list[dict]:
    """Every grant proposed that passed the door: its fields, its subject,
    its proposal's row, and the seal row that holds it (None while it waits),
    read while its file still hashes to its subject. With READ=parse_death,
    every death proposed, the same way."""
    good = kernel.sealed(box, rows)
    out = []
    for r in rows:
        if r["kind"] != "proposal" or r.get("verdict") != "pass":
            continue
        subj = r["subject"]
        try:
            prop = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(prop, dict) or not str(prop.get("path", "")).startswith(ROOT):
            continue
        if kernel.subject_of(prop) != subj or (g := read(prop["data"])) is None:
            continue
        seal = good.get(subj)
        if seal is not None and kernel.standing(box, rows, subj, seal)[2] is not None:
            seal = None
        out.append({**g, "subject": subj, "path": prop["path"], "seal": seal})
    return out


def is_day(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def ended(g: dict, today: date) -> bool:
    """A grant has ended after its Until, and on the day its narrator comes
    of age, when it was given for them as a minor."""
    if OF_AGE in g and date.fromisoformat(g[OF_AGE]) <= today:
        return True
    return g["Until"] != "no end" and date.fromisoformat(g["Until"]) < today


def minor_by_listing(ks: list[dict], name: str, files: str, today: date) -> str | None:
    """The year a sealed listing standing over FILES says NAME was born,
    when that makes them a minor TODAY wherever they live; else None."""
    for k in known_in(ks, files):
        if (
            BORN in k
            and who(name) in {who(n) for n in names_of(k)}
            and today.year - int(k[BORN]) < MINOR
        ):
            return k[BORN]
    return None


def dead(ds: list[dict]) -> set[str]:
    """Who the record says has died: each sealed death, by who()."""
    return {who(d["Person"]) for d in ds if d["seal"] is not None}


def level(g: dict, gone: set[str]) -> str:
    """What a standing grant lets the holder do today: `keep` while a grant
    made for after the narrator's death waits on that death being sealed."""
    if g.get(AFTER) == THEIR_DEATH and who(g["Narrator"]) not in gone:
        return "keep"
    return g["May"]


def why_not(g: dict | None, gone: set[str]) -> str:
    if g is None:
        return "no standing grant"
    if level(g, gone) != g["May"]:
        return f"{g['Narrator']}'s grant waits on their death"
    return f"{g['Narrator']}'s grant says {SAYS[g['May']]}"


def standing_for(gs: list[dict], path: str, today: date,
                 subject: set[str] | None = None) -> dict | None:  # fmt: skip
    """The grant that stands over a file: the last sealed that covers it,
    unless that one has ended (an ended grant lets nothing out, and an
    earlier one doesn't stand in for it). Its teller's grants by default;
    given SUBJECT (the person's names, by who()), their own grants as one
    the file names, under any of those names."""
    sealed = [
        g
        for g in gs
        if g["seal"] is not None
        and covers(g["Files"], path)
        and (g.get(AS) == SUBJECT) == (subject is not None)
        and (subject is None or who(g["Narrator"]) in subject)
    ]
    if not sealed:
        return None
    last = max(sealed, key=lambda g: g["seal"]["n"])
    return None if ended(last, today) else last


def named(pile: list[dict], ks: list[dict] = ()) -> dict[str, dict[str, set[str]]]:
    """{file: {each person it names: their names, by who()}}: the people the
    people add-on finds in PILE (by what the files do with a name, read
    wide: a word wrongly taken for someone holds a file for a grant, a
    person missed would let it out without their say), and each
    person the keeper listed (`known`) over a file that mentions any of
    their names. A name found that is one of a listed person's is that
    person."""
    out: dict[str, dict[str, set[str]]] = {}
    for w, ms in people.mentions(pile, people.persons(pile, wide=True)).items():
        for m in ms:
            shown = " ".join(x.capitalize() for x in w.split())
            out.setdefault(m["path"], {})[shown] = {who(w)}
    if not ks:
        return out
    for path, rows in people.file_lines(pile).items():
        text = "\n".join(line for _, line in rows)
        here = out.setdefault(path, {})
        for k in known_in(ks, path):
            forms = theirs(k, ks, path)
            found = [s for s, f in here.items() if f & forms]
            mine = [n for n in names_of(k) if who(n) in forms]
            if not found and not any(mention(n).search(text) for n in mine):
                continue
            for shown in found:  # found by one of their names: the listed person
                forms |= here.pop(shown)
            here[k["Person"]] = here.get(k["Person"], set()) | forms
    return {p: h for p, h in out.items() if h}


def tells(forms: set[str], narrator: str) -> bool:
    """A person named is the teller: their whole name, or a word of it
    ("Ada" in Ada Okafor's story), by any name the person goes by."""
    return who(narrator) in forms or bool(forms & set(who(narrator).split()))


def about(path: str, names: dict, teller: str, gs: list[dict], gone: set[str],
          nots: list[dict], today: date,
          touch: set[str] = frozenset()) -> str | None:  # fmt: skip
    """Why a file is held for someone it names, or None when each has had
    their say: their own grant at `named` (the file shows their name), else
    their sealed death, else the keeper's sealed word it isn't about them;
    each under any name they go by."""
    for shown in sorted(names):
        forms = names[shown]
        if tells(forms, teller):
            continue
        g = standing_for(gs, path, today, subject=forms)
        if g is not None:
            if level(g, gone) == "named" and not (no := unsaid(touch, g)):
                continue
            if level(g, gone) == "named" and forms & gone:
                continue  # the dead are past what the kinds guard
            if level(g, gone) == "named":
                return f"it names {shown} and touches {no}, which their grant doesn't say yes to"
            return f"it names {shown}, and {why_not(g, gone)}"
        if forms & gone or any(
            n["seal"] is not None
            and who(n["Person"]) in forms
            and covers(n["Not in"], path)
            for n in nots
        ):
            continue
        return f"it names {shown}, who hasn't had their say"
    return None


# ── the verbs ───────────────────────────────────────────────────────────────
def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def slug(text: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())) or "narrator"


def grant(box: Path, g: dict, ts: str) -> int:
    asked = f"consent {g['Files']}"  # never the name: the chain keeps its hash
    got, said = quiet(kernel.bite, box, asked, ts)
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    served = json.loads(said).get("served", [])
    cites = sorted(
        {c["id"] for c in served if covers(g["Files"], c["where"].rsplit(":", 1)[0])}
    )
    until = "" if g["Until"] == "no end" else f", until {g['Until']}"
    if g.get(AFTER):
        until += f", after {g[AFTER]}"
    if g.get(NOT_TO):
        until += f", never to {REACHES[g[NOT_TO]]}"
    if g.get(GIVEN_BY):
        until += f", given for them by {g[GIVEN_BY]}"
    if g.get(OF_AGE):
        until += f" until they come of age on {g[OF_AGE]}"
    if g.get(SENSITIVE):
        until += f", yes to {g[SENSITIVE]}"
    whose = (
        f"{g['Narrator']}'s grant, as one named in them"
        if g.get(AS)
        else f"{g['Narrator']}'s grant"
    )
    prop = {
        "path": f"{ROOT}{slug(g['Narrator'])}/{g['Given']}-{g['May']}"
        + (f"-in-{slug(g['Files'])}" if g.get(AS) else "")
        + ".md",
        "data": text_of(salted(g)),
        "cites": cites,
        "claim": f"{whose}: {g['Files']} {SAYS[g['May']]}, held by {g['Held by']}{until}",
    }
    if why := offered(box, [prop]):
        return refuse(f"the kernel's door: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def died(box: Path, d: dict, ts: str) -> int:
    """A death proposed for the keeper's seal: until it is sealed, a grant
    made for after it lets nothing out. It asks its own question first, as a
    grant does, so the death answers that and never what the box was asked
    last."""
    got, said = quiet(kernel.bite, box, "died", ts)  # never the name
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    prop = {
        "path": f"{ROOT}{slug(d['Person'])}/died.md",
        "data": death_text(salted(d)),
        "cites": [],
        "claim": f"{d['Person']} died {d['Died']}, as {d['Said by']} said",
    }
    if why := offered(box, [prop]):
        return refuse(f"the kernel's door: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def not_about(box: Path, n: dict, ts: str) -> int:
    """The keeper's word that a file naming someone isn't about them,
    proposed for their own seal. It asks its own question, as a death does."""
    got, said = quiet(kernel.bite, box, f"not about {n['Not in']}", ts)
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    prop = {
        "path": f"{ROOT}{slug(n['Person'])}/not-in-{slug(n['Not in'])}.md",
        "data": death_text(salted(n), NOT_ABOUT),
        "cites": [],
        "claim": f"{n['Not in']} isn't about {n['Person']}, as {n['Said by']} said",
    }
    if why := offered(box, [prop]):
        return refuse(f"the kernel's door: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def sensitive(box: Path, t: dict, ts: str) -> int:
    """The keeper's word that files touch sensitive kinds, proposed for their
    own seal. It names no one, and asks its own question."""
    got, said = quiet(kernel.bite, box, f"sensitive {t['Files']}", ts)
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    prop = {
        "path": f"{ROOT}sensitive/{slug(t['Files'])}-{slug(t['Kinds'])}.md",
        "data": death_text(salted(t), TOUCHES),
        "cites": [],
        "claim": f"{t['Files']} touches {t['Kinds']}, as {t['Said by']} said"
        if t["Kinds"] != NOT_SENSITIVE
        else f"{t['Files']} touches no sensitive kind, as {t['Said by']} said",
    }
    if why := offered(box, [prop]):
        return refuse(f"the kernel's door: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
    if "pass  proposal:" not in said:
        return refuse(f"the kernel's door: {said.strip()}")
    subj = kernel.subject_of(prop)
    print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def whose(g: dict) -> tuple:
    """Whose say a grant is, and over what: its teller's over its files, or
    one named in them, each their own."""
    return (g.get(AS) and who(g["Narrator"]), g["Files"])


def born(k: dict) -> str:
    return (f", born {k[BORN]}" if BORN in k else "") + (
        f", died {k[DIED_IN]}" if DIED_IN in k else ""
    )


def as_listed(k: dict) -> tuple:
    """A listing as it stands: one the same in each of these is the same."""
    return (who(k["Person"]), k["In"], k["Also"], k["Said by"], k.get(BORN),
            k.get(DIED_IN))  # fmt: skip


def known(box: Path, ls: list[dict], ks: list[dict], ts: str) -> int:
    """The keeper's listings of who the box's stories may be about, proposed
    for their own seal, all in one; one that stands already, as it is, is
    left as it is. It asks its own question, as a death does."""
    standing = {as_listed(k) for k in ks if k["seal"] is not None}
    props = []
    for k in ls:
        if as_listed(k) in standing:
            print(f"standing {k['Person']}, as listed already")
            continue
        where = "box" if k["In"] == EVERYWHERE else slug(k["In"])
        also = "" if k["Also"] == NO_OTHER else f", also {k['Also']}"
        props.append({
            "path": f"{ROOT}{slug(k['Person'])}/known-in-{where}.md",
            "data": listing_text(salted(k)),
            "cites": [],
            "claim": f"{k['Person']}{also}{born(k)}, in {k['In']}, as {k['Said by']} said",
        })  # fmt: skip
    if not props:
        return kernel.ALIVE
    asked = f"known {len(ls)} people"  # never a name
    got, said = quiet(kernel.bite, box, asked, ts)
    if got == kernel.REFUSED:
        return refuse(f"the kernel wouldn't take the bite: {said.strip()}")
    if why := offered(box, props):
        return refuse(f"the kernel's door: {why}")
    got, said = quiet(kernel.propose, box, [json.dumps(p) for p in props], ts)
    if said.count("pass  proposal:") != len(props):
        return refuse(f"the kernel's door: {said.strip()}")
    for prop in props:
        subj = kernel.subject_of(prop)
        print(f"waiting  {prop['claim']}: python kernel.py seal --box {box} {subj}")
    return kernel.ESCALATE


def newest(gs: list[dict]) -> dict[tuple, int]:
    """Whose say over a grant's files → its newest seal."""
    last: dict[tuple, int] = {}
    for g in gs:
        if g["seal"] is not None:
            last[whose(g)] = max(last.get(whose(g), -1), g["seal"]["n"])
    return last


def grant_line(g: dict) -> str:
    """A grant as the list says it."""
    until = "no end" if g["Until"] == "no end" else f"until {g['Until']}"
    if g.get(AFTER):
        until += f", after {g[AFTER]}"
    if g.get(NOT_TO):
        until += f", never to {REACHES[g[NOT_TO]]}"
    if g.get(GIVEN_BY):
        until += f", given for them by {g[GIVEN_BY]}"
    if g.get(OF_AGE):
        until += f" until they come of age on {g[OF_AGE]}"
    if g.get(SENSITIVE):
        until += f", yes to {g[SENSITIVE]}"
    named_in = ", named in them" if g.get(AS) else ""
    return f"{g['Narrator']}{named_in}: {g['Files']} {SAYS[g['May']]}, held by {g['Held by']}, given {g['Given']}, {until}"


def state_of(g: dict, last: dict[tuple, int], today: date) -> str:
    """Where a grant stands: waiting on the keeper's seal, replaced by a
    newer one over the same files, ended, or standing."""
    if g["seal"] is None:
        return "waiting on your seal"
    if g["seal"]["n"] < last[whose(g)]:
        return "replaced"
    return "ended" if ended(g, today) else "standing"


def show(box: Path, gs: list[dict], today: date, as_json: bool,
         ds: list[dict] = (), nots: list[dict] = (),
         ks: list[dict] = (), ts: list[dict] = ()) -> int:  # fmt: skip
    last = newest(gs)
    groups: dict[str, list] = {
        "standing": [],
        "waiting on your seal": [],
        "ended": [],
        "replaced": [],
    }
    for g in gs:
        state = state_of(g, last, today)
        where = g["subject"][:21] + "…" if g["seal"] is None else g["path"]
        groups[state].append((where, grant_line(g)))
    for d in ds:
        what = f"{d['Person']} died {d['Died']}, as {d['Said by']} said"
        if d["seal"] is None:
            groups["waiting on your seal"].append((d["subject"][:21] + "…", what))
        else:
            groups.setdefault("died", []).append((d["path"], what))
    for x in nots:
        what = f"{x['Not in']} isn't about {x['Person']}, as {x['Said by']} said"
        if x["seal"] is None:
            groups["waiting on your seal"].append((x["subject"][:21] + "…", what))
        else:
            groups.setdefault("not about them", []).append((x["path"], what))
    for k in ks:
        also = "" if k["Also"] == NO_OTHER else f", also {k['Also']}"
        what = f"{k['Person']}{also}{born(k)}, in {k['In']}, as {k['Said by']} said"
        if k["seal"] is None:
            groups["waiting on your seal"].append((k["subject"][:21] + "…", what))
        else:
            groups.setdefault("known", []).append((k["path"], what))
    for t in ts:
        what = f"{t['Files']} touches {t['Kinds']}, as {t['Said by']} said"
        if t["seal"] is None:
            groups["waiting on your seal"].append((t["subject"][:21] + "…", what))
        else:
            groups.setdefault("sensitive", []).append((t["path"], what))
    n = {k: len(v) for k, v in groups.items()}
    if not gs and not ds and not nots and not ks and not ts:
        say(report(NAME, "empty", "no grant proposed yet", []), as_json)
        return kernel.ALIVE
    said = f"{n['standing']} standing, {n['waiting on your seal']} waiting on your seal, {n['ended']} ended, {n['replaced']} replaced"
    if ds:
        said += f", {n.get('died', 0)} died"
    if nots:
        said += f", {n.get('not about them', 0)} not about them"
    if ks:
        said += f", {n.get('known', 0)} known"
    if ts:
        said += f", {n.get('sensitive', 0)} sensitive"
    say(report(NAME, "populated", said, list(groups.items())), as_json)
    return kernel.ESCALATE if n["waiting on your seal"] else kernel.ALIVE


def keeps_from(g: dict | None, to: str) -> bool:
    """A grant keeps its files from TO: `assistants` keeps them from every
    model, so from a cloud one too."""
    return g is not None and g.get(NOT_TO) in ("assistants", to)


def reach(path: str, names: dict, g: dict, gs: list[dict], today: date,
          to: str) -> str | None:  # fmt: skip
    """Why a file let out may not go to TO (cloud or assistants): its
    teller's grant or the standing grant of someone it names keeps it from
    there; None when none does."""
    for g in [g, *(standing_for(gs, path, today, subject=f) for f in names.values())]:
        if keeps_from(g, to):
            return f"{g['Narrator']}'s grant keeps it from {REACHES[g[NOT_TO]]}"
    return None


def lets_out(box: Path, paths, need: str = "publish", ts: str | None = None,
             pile: list[dict] | None = None, to: str | None = None):  # fmt: skip
    """Which of PATHS (files as the box names them) a standing grant lets out
    at NEED (publish or named), and every person each names has had their
    say over, for a program: ({path: None when let out, else why not},
    None), or (None, why) when the box or its record won't do. The names
    are found in PILE, passages under those paths (a runtime's files not
    yet in the box), else in the box's own. Given TO (cloud or
    assistants), a file let out is held too where a grant over it keeps it
    from there. Reads the record through the kernel; writes nothing."""
    box = Path(box)
    if need not in ("publish", "named"):
        return None, "need is publish or named"
    if to is not None and to not in REACHES:
        return None, "to is cloud or assistants"
    if not (box / "kernel.json").is_file():
        return None, f"not a box: {box}"
    try:
        today = date.fromisoformat((ts or kernel.now())[:10])
    except ValueError:
        return None, "the time is a date, YYYY-MM-DD, or a time after it"
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return None, "the record doesn't verify: " + "; ".join(breaks)
    gs, dead_ones = grants(box, rows), dead(grants(box, rows, parse_death))
    nots = grants(box, rows, parse_not_about)
    if pile is None:
        pile = kernel.pile_of_box(kernel.config(box))
    ks = grants(box, rows, parse_known)
    ts = grants(box, rows, parse_touches)
    names = named(pile, ks)
    out = {}
    for path in paths:
        gone = dead_ones | gone_by_listing(ks, path, today)
        here = names.get(path, {})
        out[path] = held(path, here, gs, gone, nots, today, need, touches(ts, path))
        if out[path] is None and to is not None:
            out[path] = reach(path, here, standing_for(gs, path, today), gs, today, to)
    return out, None


def held(path: str, here: dict, gs: list[dict], gone: set[str], nots: list[dict],
         today: date, need: str, touch: set[str] = frozenset()) -> str | None:  # fmt: skip
    """Why a file isn't let out at NEED, or None when it is: its teller's
    standing grant lets it out that far, and says yes to each sensitive kind
    it TOUCHes (unless they have died), and everyone it names (HERE) has had
    their say, to those kinds too."""
    g = standing_for(gs, path, today)
    if g is None or LEVELS.index(level(g, gone)) < LEVELS.index(need):
        return why_not(g, gone)
    if (no := unsaid(touch, g)) and who(g["Narrator"]) not in gone:
        return f"it touches {no}, which {g['Narrator']}'s grant doesn't say yes to"
    return about(path, here, g["Narrator"], gs, gone, nots, today, touch)


def goes_by(name: str, ks: list[dict], path: str) -> set[str]:
    """NAME, by who(), and every other name a listing standing over PATH
    says they go by; PATH "" takes only listings for the whole box."""
    forms = {who(name)}
    for k in known_in(ks, path):
        ns = theirs(k, ks, path)
        if forms & ns:
            forms |= ns
    return forms


def theirs(k: dict, ks: list[dict], path: str) -> set[str]:
    """A listing's names, by who(), that are its person's in PATH: a name a
    narrower listing standing over PATH gives someone else is theirs there
    (people's `claimed`), so export, about and the roster read one Marisol
    in the minutes and the other everywhere else."""
    mine = people.claimed(known_in(ks, path), path)
    return {who(k["Person"])} | {
        who(n)
        for n in names_of(k)
        if who(mine.get(who(n), k["Person"])) == who(k["Person"])
    }


def files_of(box: Path, r: dict) -> list[str]:
    """A record's own files in the box, as they stand: its proposal, and
    where the seal wrote it."""
    out = [f"proposals/{r['subject'][9:]}.json", f"written/{r['path']}"]
    return [f for f in out if (box / f).is_file()]


def forget(box: Path, name: str, gs: list[dict], as_json: bool, ds: list[dict],
           nots: list[dict], ks: list[dict], ts: list[dict] = ()) -> int:  # fmt: skip
    """What to delete so the register no longer names someone, for the
    keeper to do: each record that is theirs (a grant they gave or that was
    given for them, their death, a listing of them, the keeper's word a file
    isn't about them), by every name a listing gives them; and each record
    of someone else's that names them in passing (who gave it, who said so,
    who holds it), to remake without their name before the old is deleted.
    The chain keeps each record's hash, never its text: a record with a
    salt can't be matched to a guessed name once its files are gone; one
    made before salts were can, and is counted. Writes nothing, deletes
    nothing."""
    forms = {who(name)}
    for k in ks:
        if forms & {who(n) for n in names_of(k)}:
            forms |= {who(n) for n in names_of(k)}
    theirs, passing = [], []
    unsalted_n = 0
    records = [(g, g["Narrator"], (GIVEN_BY, "Held by")) for g in gs]
    records += [(d, d["Person"], ("Said by",)) for d in ds]
    records += [(x, x["Person"], ("Said by",)) for x in nots]
    records += [(k, k["Person"], ("Said by",)) for k in ks]
    records += [(t, "", ("Said by",)) for t in ts]  # no one's but who said so
    for r, person, others in records:
        files = files_of(box, r)
        if not files:
            continue
        if who(person) in forms or (
            "Also" in r and forms & {who(n) for n in names_of(r)}
        ):
            theirs += [(f, f"delete: {person}'s record") for f in files]
            unsalted_n += SALT not in r
        elif any(mention(f).search(r.get(o, "")) for o in others for f in forms):
            passing += [
                (f, f"{person}'s record names them; remake it without, then delete")
                for f in files
            ]
    if not theirs and not passing:
        say(report(NAME, "empty", f"the register doesn't name {name}", []), as_json)
        return kernel.ALIVE
    said = (f"{name}: {len(theirs)} files of theirs to delete, {len(passing)} of "
            f"others' that name them")  # fmt: skip
    if unsalted_n:
        said += (f"; {unsalted_n} made before salts, whose hash could still be "
                 "matched to a guessed name")  # fmt: skip
    groups = [("theirs", theirs), ("others' that name them", passing)]
    say(report(NAME, "populated", said, groups), as_json)
    return kernel.ALIVE


def readout(box: Path, name: str, gs: list[dict], today: date, as_json: bool,
            ds: list[dict], nots: list[dict], ks: list[dict],
            ts: list[dict] = ()) -> int:  # fmt: skip
    """What the record holds about one person, for them or their family:
    the grants they gave or that were given for them, and where each
    stands; those given by them for someone else; their death, their
    listings, the keeper's word a file isn't about them; and each file
    they told or that names them, let out (and how far) or held, and why.
    Reads the record; writes nothing."""
    last = newest(gs)
    theirs, for_others = [], []
    for g in gs:
        forms = goes_by(name, ks, g["Files"])
        row = (g["path"], f"{grant_line(g)} ({state_of(g, last, today)})")
        if who(g["Narrator"]) in forms:
            theirs.append(row)
        elif any(mention(f).search(g.get(GIVEN_BY, "")) for f in forms):
            for_others.append(row)
    died_rows = [
        (d["path"], f"{d['Person']} died {d['Died']}, as {d['Said by']} said"
         + ("" if d["seal"] is not None else " (waiting on your seal)"))
        for d in ds if who(d["Person"]) in goes_by(name, ks, "")
    ]  # fmt: skip
    known_rows = [
        (k["path"], f"{k['Person']}{'' if k['Also'] == NO_OTHER else ', also ' + k['Also']}"
         f"{born(k)}, in {k['In']}, as {k['Said by']} said"
         + ("" if k["seal"] is not None else " (waiting on your seal)"))
        for k in ks if who(name) in {who(n) for n in names_of(k)}
    ]  # fmt: skip
    not_rows = [
        (x["path"], f"{x['Not in']} isn't about {x['Person']}, as {x['Said by']} said"
         + ("" if x["seal"] is not None else " (waiting on your seal)"))
        for x in nots if who(x["Person"]) in goes_by(name, ks, x["Not in"])
    ]  # fmt: skip
    pile = kernel.pile_of_box(kernel.config(box))
    names = named(pile, ks)
    dead_ones = dead(ds)
    files = []
    for path in sorted({c["path"] for c in pile}):
        forms = goes_by(name, ks, path)
        here = names.get(path, {})
        g = standing_for(gs, path, today)
        told = g is not None and who(g["Narrator"]) in forms
        if not told and not any(f & forms for f in here.values()):
            continue
        gone = dead_ones | gone_by_listing(ks, path, today)
        how = "they told it" if told else "it names them"
        touch = touches(ts, path)
        if held(path, here, gs, gone, nots, today, "named", touch) is None:
            what = f"{how}; let out with its teller's name"
        elif (why := held(path, here, gs, gone, nots, today, "publish", touch)) is None:
            what = f"{how}; let out without its teller's name"
        else:
            what = f"{how}; held: {why}"
        if why_kept := reach(path, here, g, gs, today, "cloud") if g else None:
            what += f"; {why_kept}"
        files.append((path, what))
    groups = [
        ("their grants", theirs),
        ("given by them for someone else", for_others),
        ("died", died_rows),
        ("known", known_rows),
        ("not about them", not_rows),
        ("their stories", files),
    ]
    if not any(rows for _, rows in groups):
        say(report(NAME, "empty", f"nothing on record about {name}", []), as_json)
        return kernel.ALIVE
    let = sum("; let out" in w for _, w in files)
    said = (f"{name}: {len(theirs)} grants, {len(files)} stories, {let} let out, "
            f"{len(files) - let} held")  # fmt: skip
    say(report(NAME, "populated", said, groups), as_json)
    return kernel.ALIVE


def export(box: Path, gs: list[dict], files: str, need: str, today: date,
           gone: set[str] = frozenset(), nots: list[dict] = (),
           ks: list[dict] = (), ts: list[dict] = ()) -> int:  # fmt: skip
    whole = kernel.pile_of_box(kernel.config(box))
    names = named(whole, ks)
    pile = [c for c in whole if covers(files, c["path"])]
    if not pile:
        return refuse(f"the box has no passage under {files}")
    refused: dict[str, str] = {}
    out = 0
    dead_ones = gone
    for c in pile:
        gone = dead_ones | gone_by_listing(ks, c["path"], today)
        why = held(c["path"], names.get(c["path"], {}), gs, gone, nots, today, need,
                   touches(ts, c["path"]))  # fmt: skip
        if why:
            refused.setdefault(c["path"], why)
            continue
        g = standing_for(gs, c["path"], today)
        print(f"## {c['path']}:{c['line']}\n\n{c['text']}\n")
        if need == "named":
            print(f"— {g['Narrator']}\n")
        out += 1
    for path, why in refused.items():
        print(f"refused  {path}: {why}", file=sys.stderr)
    print(
        f"exported {out} of {len(pile)} passages; refused {len(pile) - out}",
        file=sys.stderr,
    )
    return kernel.ESCALATE if refused else kernel.ALIVE


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in (
        "grant", "died", "not-about", "known", "sensitive", "list", "about", "forget",
        "export",
    ):  # fmt: skip
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    verb, rest = argv[0], argv[1:]
    takes = {"--box", "--now"} | {
        "grant": {
            "--narrator",
            "--files",
            "--may",
            "--held-by",
            "--until",
            "--after",
            "--as",
            "--not-to",
            "--given-by",
            "--of-age",
            "--sensitive",
        },
        "sensitive": {"--files", "--kinds", "--said-by"},
        "died": {"--person", "--on", "--said-by"},
        "not-about": {"--person", "--files", "--said-by"},
        "known": {
            "--person",
            "--from",
            "--also",
            "--born",
            "--died",
            "--in",
            "--said-by",
        },  # fmt: skip
        "list": set(),
        "about": {"--person"},
        "forget": {"--person"},
        "export": {"--files", "--as"},
    }[verb]
    needs = {
        "grant": {"--narrator", "--files", "--may", "--held-by"},
        "died": {"--person", "--on", "--said-by"},
        "not-about": {"--person", "--files", "--said-by"},
        "known": {"--said-by"},
        "sensitive": {"--files", "--kinds", "--said-by"},
        "list": set(),
        "about": {"--person"},
        "forget": {"--person"},
        "export": {"--files", "--as"},
    }[verb]
    opts: dict[str, str] = {}
    as_json = False
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--json" and verb in ("list", "about", "forget"):
            as_json = True
            i += 1
        elif a in takes and i + 1 < len(rest) and a not in opts:
            opts[a] = rest[i + 1]
            i += 2
        else:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
    if "--box" not in opts or not needs <= set(opts):
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").is_file():
        return refuse(f"not a box: {box}")
    ts = opts.get("--now") or kernel.now()
    try:
        today = date.fromisoformat(ts[:10])
    except ValueError:
        return refuse("--now is a date, YYYY-MM-DD, or a time after it")
    if any("\n" in v or "\r" in v for v in opts.values()):
        return refuse("a value is one line")
    files = opts.get("--files", "").strip()
    if "--files" in opts and (
        not files or files.startswith(("/", "\\")) or ".." in Path(files).parts
    ):
        return refuse(
            "--files is a file or folder as the box names it: plain and relative"
        )
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        return refuse("the record doesn't verify: " + "; ".join(breaks))
    ds = grants(box, rows, parse_death)
    nots = grants(box, rows, parse_not_about)
    ks = grants(box, rows, parse_known)
    ts_ = grants(box, rows, parse_touches)
    if verb == "sensitive":
        said_by, ks_ = opts["--said-by"].strip(), kinds_in(opts["--kinds"])
        if not said_by:
            return refuse("it says who said so")
        if ks_ != {NOT_SENSITIVE} and not (ks_ and ks_ <= set(KINDS)):
            return refuse(f"--kinds is one or more of {', '.join(KINDS)}, or none")
        t = {"Files": files.rstrip("/"), "Kinds": ", ".join(sorted(ks_)),
             "Said by": said_by}  # fmt: skip
        if touches(ts_, t["Files"]) == ks_ - {NOT_SENSITIVE} and any(
            x["seal"] is not None and x["Files"] == t["Files"] for x in ts_
        ):
            return refuse(
                f"that {t['Files']} touches {t['Kinds']} is on the record already"
            )
        return sensitive(box, t, ts)
    if verb in ("about", "forget"):
        if not opts["--person"].strip():
            return refuse(
                f"--person names who it's {'about' if verb == 'about' else 'to forget'}"
            )
        if verb == "forget":
            return forget(box, opts["--person"].strip(), grants(box, rows), as_json,
                          ds, nots, ks, ts_)  # fmt: skip
        return readout(box, opts["--person"].strip(), grants(box, rows), today,
                       as_json, ds, nots, ks, ts_)  # fmt: skip
    if verb == "list":
        return show(box, grants(box, rows), today, as_json, ds, nots, ks, ts_)
    if verb == "export":
        if opts["--as"] not in ("publish", "named"):
            return refuse("--as is publish or named")
        return export(
            box, grants(box, rows), files, opts["--as"], today, dead(ds), nots, ks, ts_
        )
    if verb == "known":
        said_by = opts["--said-by"].strip()
        if ("--person" in opts) == ("--from" in opts) or not said_by:
            return refuse("it names one person (--person) or a file of them (--from), "
                          "and who said so")  # fmt: skip
        where = opts.get("--in", "").strip().rstrip("/")
        if "--in" in opts and (
            not where or where.startswith(("/", "\\")) or ".." in Path(where).parts
        ):
            return refuse(
                "--in is a file or folder as the box names it: plain and relative"
            )
        if "--from" in opts:
            for flag in ("--also", "--born", "--died"):
                if flag in opts:
                    return refuse(
                        f"{flag} goes with --person; a file gives each its own"
                    )
            try:
                lines = Path(opts["--from"]).read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError) as e:
                return refuse(f"--from can't be read: {e}")
            lines = [ln for ln in lines if ln.strip() and not ln.startswith("#")]
        else:
            lines = [";".join([opts["--person"], opts.get("--also", "")])]
            for flag in ("--born", "--died"):
                if flag in opts:
                    lines[0] += f"; {flag[2:]} {opts[flag].strip()}"
        ls = []
        for n, line in enumerate(lines, 1):
            person, *also = [a.strip() for a in line.split(";")]
            at = f"line {n}: " if "--from" in opts else ""
            if not person:
                return refuse(f"{at}it names who the stories may be about")
            dates = {}
            for word, field in (("born", BORN), ("died", DIED_IN)):
                said = [a for a in also if a.lower().startswith(word + " ")]
                also = [a for a in also if a not in said]
                year = said[0][len(word) + 1 :].strip() if len(said) == 1 else ""
                if said and not (len(year) == 4 and year.isdigit()):
                    return refuse(f"{at}{word} is one year, four digits: {word} 1880")
                if year and word == "died" and int(year) > today.year:
                    return refuse(f"{at}died {year} hasn't come yet")
                if year:
                    dates[field] = year
            also = [a for a in also if a]
            if any(who(a) == who(person) for a in also) or len(
                {who(a) for a in also}
            ) < len(also):
                return refuse(
                    f"{at}--also names each other name once, and not the person's own"
                )
            ls.append({"Person": person, "Also": "; ".join(also) or NO_OTHER,
                       "In": where or EVERYWHERE, "Said by": said_by,
                       **dates})  # fmt: skip
        if not ls:
            return refuse("--from names no one")
        if len({who(k["Person"]) for k in ls}) < len(ls):
            return refuse("--from names someone twice")
        return known(box, ls, ks, ts)
    if verb == "not-about":
        person, said_by = opts["--person"].strip(), opts["--said-by"].strip()
        if not person or not said_by:
            return refuse("it names who it isn't about and who said so")
        if any(
            n["seal"] is not None
            and who(n["Person"]) == who(person)
            and n["Not in"] == files.rstrip("/")
            for n in nots
        ):
            return refuse(f"that {files} isn't about {person} is on the record already")
        return not_about(
            box,
            {"Person": person, "Not in": files.rstrip("/"), "Said by": said_by},
            ts,
        )
    if verb == "died":
        person, said_by = opts["--person"].strip(), opts["--said-by"].strip()
        if not person or not said_by:
            return refuse("a death names who died and who said so")
        try:
            day = date.fromisoformat(opts["--on"])
        except ValueError:
            return refuse("--on is a date, YYYY-MM-DD")
        if day > today:
            return refuse(f"--on {day.isoformat()} hasn't come yet")
        if who(person) in dead(ds):
            return refuse(f"{person}'s death is on the record already")
        return died(
            box, {"Person": person, "Died": day.isoformat(), "Said by": said_by}, ts
        )
    if opts["--may"] not in LEVELS:
        return refuse("--may is keep, publish, named or none")
    narrator, holder = opts["--narrator"].strip(), opts["--held-by"].strip()
    if not narrator or not holder:
        return refuse("a grant names its narrator and who holds it")
    until = "no end"
    if "--until" in opts:
        try:
            day = date.fromisoformat(opts["--until"])
        except ValueError:
            return refuse("--until is a date, YYYY-MM-DD")
        if day < today:
            return refuse(f"--until {day.isoformat()} has already passed")
        until = day.isoformat()
    if opts.get("--after", "death") != "death":
        return refuse("--after is death")
    if opts.get("--as", SUBJECT) != SUBJECT:
        return refuse("--as is subject")
    if opts.get("--not-to", "cloud") not in REACHES:
        return refuse("--not-to is cloud or assistants")
    g = {
        "Narrator": narrator,
        "Files": files.rstrip("/"),
        "May": opts["--may"],
        "Held by": holder,
        "Given": today.isoformat(),
        "Until": until,
    }
    if "--after" in opts:
        g[AFTER] = THEIR_DEATH
    if "--as" in opts:
        g[AS] = SUBJECT
    if "--not-to" in opts:
        g[NOT_TO] = opts["--not-to"]
    if "--sensitive" in opts:
        yes = kinds_in(opts["--sensitive"])
        if not yes or not yes <= set(KINDS):
            return refuse(f"--sensitive is one or more of {', '.join(KINDS)}")
        g[SENSITIVE] = ", ".join(sorted(yes))
    if "--given-by" in opts:
        if not opts["--given-by"].strip():
            return refuse("--given-by names who gave it")
        if who(opts["--given-by"]) == who(narrator):
            return refuse(
                "--given-by is someone else: a narrator's own grant needs none"
            )
        g[GIVEN_BY] = opts["--given-by"].strip()
    if "--of-age" in opts:
        if GIVEN_BY not in g:
            return refuse(
                "--of-age is for a minor's grant, given for them: name who gave it"
                " (--given-by)"
            )
        if not is_day(opts["--of-age"]):
            return refuse("--of-age is a date, YYYY-MM-DD")
        if date.fromisoformat(opts["--of-age"]) <= today:
            return refuse(
                f"--of-age {opts['--of-age']}: they are of age; the say is theirs"
            )
        g[OF_AGE] = date.fromisoformat(opts["--of-age"]).isoformat()
    elif (year := minor_by_listing(ks, narrator, g["Files"], today)) is not None:
        return refuse(
            f"{narrator} was born in {year}, as the keeper's listing says: a minor."
            " A minor's grant is given for them (--given-by) until the day they"
            " come of age (--of-age)"
        )
    return grant(box, g, ts)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
