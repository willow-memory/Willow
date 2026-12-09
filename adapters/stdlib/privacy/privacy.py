"""privacy.py: what a question prints, with personal data and keys withheld.

    python adapters/stdlib/privacy/privacy.py bite --box DIR [--now TS] "your words"
    python adapters/stdlib/privacy/privacy.py scrub < FILE

`bite` runs the kernel's own bite (the record and the exit code are the
kernel's) and withholds, in every passage and approved answer it prints:

    email, phone            an address; a number with an area code, or +country,
                            or a national one from 0 in groups (0113 555 0122);
                            a town's number with none, 643-2271, an exchange's
                            name (HEmlock 3-2271), or 643 2271 after a word that
                            says it is a phone; one said a word a digit
                            ("six four three, twenty-two seventy-one")
    address                 a house number, a street's name and its kind (1418
                            North Columbia Avenue, 412 north fifth street), and
                            a farm's or post office's: Route 2, Box 47; Rural
                            Route 2; R.R. 3; P.O. Box 113; HC 61 Box 5
    account                 a bank number after its label: sort code, account
                            number, acct, a/c or routing; the label is kept
    card                    13 to 19 digits, or 4x4 groups, that start as a card
                            network's do and pass the Luhn check
    iban                    an IBAN whose mod-97 check holds
    ssn, itin               a US social security number, labelled or 3-2-4; an
                            ITIN, 9xx-7x-xxxx in its ranges
    ein                     a US employer number, 12-3456789
    birthdate, passport,    a number after its label (DOB, passport no., driver's
    licence, medical, nhs,  licence, MRN, NHS number, case or claim no.); the
    case                    label is kept, and the number holds a digit, so
                            "passport renewal" and "claim no longer open" are
                            prose and left
    ip                      an address that names a machine (not 127.x or 0.0.0.0,
                            and an IPv6 one of three groups or more)
    mac, wallet, location   a MAC address; a Bitcoin or Ethereum address; a
                            latitude and longitude to four places
    discord                 a Discord mention, <@ and the person's id
    key                     a private key block; AWS, GitHub (fine-grained too),
                            GitLab, npm, SendGrid, Slack, Google, Stripe, Groq,
                            Hugging Face, Cerebras, xAI and model-provider API
                            keys; a JWT; a Discord bot token; an AWS secret
                            access key (40 characters, after its label or
                            beside its key id); a bearer or basic token after
                            `Authorization:`; a long value of letters and
                            digits after `api_key`, `secret`, `token` and the
                            like (`api_key = "abcd1234efgh5678"`)
    password                one typed after its label (`password: hunter2`,
                            `pw = widgets1998`, `pw Wendouree#14`, a config's
                            `DB_PASSWORD=Tr1al-pw-01`), the second
                            half of a login pair (`ana@example.org / Tide2024!`,
                            `HomeNet / x7Kp9q2z`), one said in a sentence
                            (`the wifi password is CorrectHorse7Staple`), the
                            words of a `passphrase:`, the password in a URL
                            (`postgres://admin:[withheld: password]@db/prod`;
                            the scheme and user stay) or a .netrc line, and,
                            in a file whose name
                            says it's a list of them (passwords.txt, logins.md),
                            every value that looks like one

Each is replaced by `[withheld: KIND]`, and the output says how many of each
it withheld (`"withheld": {"phone": 2}`). `scrub` does the same to any text,
except the password-list rule, since a pipe has no file name.

A password's label is kept, so the line still reads. A value only looks like
a password with six characters or more, a letter and a digit:
"password policy", "pw reset" and "and / or" are prose and left alone, and so
is a placeholder ("changeme", "example", "None") or a value that names where
the password comes from (`env:WIFI`, `$PASS`, `${DB_PASS}`,
`lexer.get_token()`). A placeholder is the whole value or its start
("your-password-here"), not a value that holds the word (`hunter2example` is
a password). A typed password is on its label's line, so code's `if
password:` and the line under it are left alone. After "password is" the
value must look typed (a digit, a capital inside it, or a symbol): "the
password is required" and "the password policy is reviewed yearly" are prose;
a plain word ("the password is Wendouree") is a miss, said below. A key's
value after `api_key`, `secret` or `token` must be 16 characters or more of
letters and digits, so `token: the lexer's stream` and a bare hash or base64
image, which no label names, are left.

A number said aloud is a phone only in three words or more that start with
the exchange a digit a word and make 7, 10 or 11 digits, so "nineteen
forty-four, nineteen forty-five" (years) and "one, two, three, ..."
(counting) are left. A street's kind is in capitals (Way, Drive), or after an
ordinal (fifth street), since "way" and "drive" are words of prose; a number
after a colon is a time, not a house; and a house number that reads as a
year is one only after "at", "on", "lived" and the like: "In 1952 Main
Street was paved" is left. A route alone (Route 66) is a road.

What it misses, said rather than hidden: a password that is one plain word
said in a sentence, a secret with no label and no shape, a street with no
number or a house number said as one word ("nine Elm Street"), a phone
number said with its exchange in tens, and a person's name
on its own (a name is only a word; the kernel's demo found both getting
through). A home path's account name is transcript-redact's to take out, not
this. Checksums keep it from crying wolf on order numbers and serials; an EIN
has none, so an order number written 12-3456789 is withheld too.

The shapes are willow-bot's `onescript/scrub.py` (its `pii` and `credentials`
sets), rebuilt here for a person's own folder: the same patterns, Luhn and
mod-97 checks, and the rule that loopback and unspecified addresses name no
one. Two differences: a labelled number must hold a digit (the one script's
takes the word after "case number" or "passport"), and a GitHub fine-grained
token, which the one script misses, is a key.

It never writes to the record (the kernel's bite row holds no words anyway),
and it never changes which passages are served, only what they show.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

MARK = "[withheld: {kind}]"

_PEM = r"(?:RSA |EC |OPENSSH |DSA |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?"
KEYS = [
    re.compile(rf"-----BEGIN {_PEM}-----.*?(?:-----END {_PEM}-----|\Z)", re.DOTALL),
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16,}"),
    re.compile(r"gh[posur]_[A-Za-z0-9]{36,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),  # a fine-grained GitHub token
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"xapp-\d-[A-Za-z0-9-]{10,}"),  # a Slack app-level token
    re.compile(
        r"hooks\.slack\.com/services/T[A-Za-z0-9]+/B[A-Za-z0-9]+/[A-Za-z0-9]{16,}"
    ),
    re.compile(r"glpat-[A-Za-z0-9_-]{20,}"),  # GitLab
    re.compile(r"npm_[A-Za-z0-9]{36}"),
    re.compile(r"SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),  # SendGrid
    re.compile(r"pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{40,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{35,}"),
    re.compile(r"(?:sk|rk)_live_[0-9a-zA-Z]{16,}"),
    re.compile(r"gsk_[A-Za-z0-9]{20,}"),  # Groq
    re.compile(r"hf_[A-Za-z0-9]{20,}"),  # Hugging Face
    re.compile(r"csk-[A-Za-z0-9]{20,}"),  # Cerebras
    re.compile(r"xai-[A-Za-z0-9]{20,}"),  # xAI
    re.compile(r"sk-(?:ant-)?[A-Za-z0-9_\-]{20,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{6,}\.eyJ[A-Za-z0-9_\-]{6,}\.[A-Za-z0-9_\-]{6,}"),
    # a Discord bot token
    re.compile(r"[MN][A-Za-z0-9_-]{23,26}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}"),
]
_NO = r"(?:\s*(?:no\b\.?|number\b|#))?[\s#:.]*"
#: a number that holds a digit, so "passport renewal" is prose and left
_NUM = r"(?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]"
#: a number after its label, the label kept so the line still reads
LABELLED = [
    (
        "birthdate",
        re.compile(
            r"(?i)(?P<label>\b(?:dob\b|d\.o\.b\.?|date of birth|birth\s?date|born(?:\s+on)?\b)"
            r"[\s:.]*)(?P<num>\d{1,4}[-/]\d{1,2}[-/]\d{1,4}|[A-Za-z]+\.?\s+\d{1,2},?\s+\d{4})"
        ),
    ),
    (
        "passport",
        re.compile(rf"(?i)(?P<label>\bpassport{_NO})(?P<num>{_NUM}{{6,9}})\b"),
    ),
    (
        "licence",
        re.compile(
            rf"(?i)(?P<label>\b(?:driver'?s?\s+licen[cs]e|DL\b){_NO})(?P<num>{_NUM}{{5,15}})\b"
        ),
    ),
    (
        # read before the phones, whose national shape ten digits also fit
        "nhs",
        re.compile(
            rf"(?i)(?P<label>\bNHS{_NO})(?P<num>\d{{3}}[ -]?\d{{3}}[ -]?\d{{4}})\b"
        ),
    ),
    (
        "medical",
        re.compile(
            rf"(?i)(?P<label>\b(?:MRN|medical record){_NO})(?P<num>{_NUM}{{5,12}})\b"
        ),
    ),
    (
        # a code that opens something: a gate, a door, an alarm, a phone's
        # PIN, a lock's combination. A bare "code" (error code 404, zip
        # code) is not one, and the number is digits alone
        "code",
        re.compile(
            r"(?i)(?P<label>\b(?:(?:gate|door|alarm|entry|access|lock|keypad|unlock)\s+code"
            r"|pass\s?code|PIN(?:\s+(?:number|code))?|combination)"
            r"(?:\s+(?:is|was))?[\s:#.=]*)(?P<num>\d{3,10})\b"
        ),
    ),
    (
        "case",
        re.compile(
            r"(?i)(?P<label>\b(?:case|claim)\s*(?:no\b\.?|number\b|#)[\s#:.]*)"
            rf"(?P<num>{_NUM}+)\b"
        ),
    ),
]
#: 9xx-7x-xxxx in the ITIN's ranges; read before the SSN, which it also looks like
ITIN = re.compile(r"\b9\d{2}[-\s](?:5\d|6[0-5]|7\d|8[0-8]|9[0-24-9])[-\s]\d{4}\b")
EIN = re.compile(r"\b\d{2}-\d{7}\b")
WALLET = re.compile(r"\b(?:bc1[a-z0-9]{25,59}|0x[0-9a-fA-F]{40})\b")
MAC = re.compile(r"(?<![\w:-])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![\w:-])")
#: a latitude and longitude to four places or more: where someone was
LOCATION = re.compile(r"(?<![\d.])-?\d{1,2}\.\d{4,},\s*-?\d{1,3}\.\d{4,}(?![\d.])")
DISCORD_USER = re.compile(r"<@!?\d{17,20}>")
EMAIL = re.compile(r"[^\s@\"'<>()\[\],;:]+@[^\s@\"'<>()\[\],;:]+\.[A-Za-z]{2,}\b")
SSN = re.compile(
    r"\b(?:ssn|social security(?: number| no\.?)?)\b[\s#:.]*\d{3}-?\d{2}-?\d{4}\b"
    r"|\b\d{3}[-\s]\d{2}[-\s]\d{4}\b",
    re.IGNORECASE,
)
CARD_GROUPS = re.compile(r"\b(?:\d{4}[-\s]){3}\d{4}\b")
CARD_BARE = re.compile(r"\b\d{13,19}\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
PHONE = re.compile(
    r"(?<![\d+])(?:\+?1[-.\s]?)?(?:\(\d{3}\)\s?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?!\d)"
    r"|\+[1-9]\d{6,14}(?![A-Za-z0-9])"
)
# a national number from its trunk 0, in groups: 0113 555 0122, 07700 900123
PHONE_NATIONAL = re.compile(
    r"(?<![\d+])0\d{2,4}[-.\s]\d{3,4}(?:[-.\s]?\d{3,4})?(?![\d-])"
)
# a number with no area code, as a town's phones were written before area
# codes were dialled: 643-2271 or 643.2271. With a space between only after a
# word that says it is a phone (`phone 643 2271`), and an exchange's name
# (`HEmlock 3-2271`) with its two capitals or after such a word
PHONE_LOCAL = re.compile(r"(?<![\d+.-])\d{3}[-.]\d{4}(?![\d.-]?\d)")
_PHONE_WORD = (
    r"\b(?:tele)?phone(?:\s+(?:number|no\.?))?|\bnumber|\bcall(?:ed)?|\bdial(?:led|ed)?"
)
PHONE_SAID = re.compile(
    rf"(?i)(?P<label>(?:{_PHONE_WORD})(?:\s+(?:was|is|at|me\s+at))?[\s:#.,]*)"
    r"(?P<num>(?-i:[A-Z][A-Za-z]{1,9})\s?\d[-\s]\d{4}|\d{3}\s\d{4})(?!\d)"
)
PHONE_EXCHANGE = re.compile(r"\b[A-Z]{2}[a-z]{0,8}\s?\d-\d{4}(?!\d)")
#: a number said a word at a time: "six four three, twenty-two seventy-one"
_ONES = "one|two|three|four|five|six|seven|eight|nine"
_WORD_DIGITS = {
    **dict.fromkeys(["zero", "oh", *_ONES.split("|")], 1),
    **dict.fromkeys(
        "ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
        "eighteen nineteen".split(),
        2,
    ),
}
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_SAID = rf"(?:(?:{_TENS})(?:[- ](?:{_ONES}))?|double|triple|zero|oh|{_ONES}|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen)"
SAID_DIGITS = re.compile(rf"(?i)\b{_SAID}\b(?:[ \t]*[,-]?[ \t]*\b{_SAID}\b)+")
_SAID_TOKEN = re.compile(rf"(?i)\b{_SAID}\b")
#: a street address: a house number, a direction or none, a street's name
#: (in capitals, or an ordinal), and what kind of street it is
_DIRECTION = r"(?:(?:N|S|E|W|NE|NW|SE|SW)\.?|North|South|East|West|Northeast|Northwest|Southeast|Southwest|(?-i:north|south|east|west))"
_ORDINAL = (
    r"(?i:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh"
    r"|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth"
    r"|nineteenth|twentieth|\d{1,3}(?:st|nd|rd|th))"
)
_STREETS = (
    "street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|place|pl"
    "|way|circle|cir|terrace|ter|parkway|pkwy|trail|trl"
)
#: what kind of street, in capitals (`Avenue`, `Ave`); in small letters only
#: after an ordinal (`fifth street`), since `way` and `drive` are words of prose
_STREET = rf"(?-i:(?:{'|'.join(s.capitalize() for s in _STREETS.split('|'))})\b)"
_HOUSE = rf"\d{{1,6}}[A-Za-z]?\b|{_SAID}(?:[\s-]+{_SAID})+"
STREET_ADDRESS = re.compile(
    rf"(?P<before>\b\w+\s+)?(?P<num>(?<![\w#.:-])(?:{_HOUSE}))\s+(?:{_DIRECTION}\s+)?"
    rf"(?:{_ORDINAL}\s+(?:{_STREET}|(?i:{_STREETS})\b)"
    rf"|[A-Z][A-Za-z'’-]+(?:\s+[A-Z][A-Za-z'’-]+){{0,2}}\s+{_STREET})"
)
#: a farm's or a post office's: Route 2, Box 47; Rural Route 2; R.R. 3;
#: P.O. Box 113; HC 61 Box 5. A route alone is a road, and left
RURAL_ADDRESS = re.compile(
    r"(?i:\b(?:rural\s+route|route|rte\.?)\s*#?\s*\d+,?\s+box\s*#?\s*\d+"
    r"|\brural\s+route\s*#?\s*\d+"
    r"|\bp\.?\s?o\.?\s+box\s*#?\s*\d+|\bpost\s+office\s+box\s*#?\s*\d+"
    r"|\bh\.?c\.?\s*\d+,?\s+box\s*#?\s*\d+)"
    r"|\bR\.?\s?R\.?\s*#?\s*\d+(?:,?\s+(?i:box)\s*#?\s*\d+)?"
)
ACCOUNT = re.compile(
    r"(?P<label>\b(?:sort[\s-]?code|(?:bank\s+)?account(?:\s+(?:number|no\.?|#))?"
    r"|acct(?:\s+no\.?)?|a/c|routing(?:\s+number)?)[\s:#.]*)(?P<num>\d[\d-]{4,}\d)\b",
    re.IGNORECASE,
)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
IPV4 = re.compile(rf"(?<![\d.]){_OCTET}(?:\.{_OCTET}){{3}}(?![\d.])")
IPV6 = re.compile(
    r"(?<![\w:])(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}(?![\w:])"
    r"|(?<![\w:])(?:[0-9A-Fa-f]{1,4}:){1,6}:(?:[0-9A-Fa-f]{1,4}:){0,5}[0-9A-Fa-f]{1,4}(?![\w:])"
)


def v6_host(value: str) -> bool:
    """An IPv6 address with three groups or more: `a::b` is C++, not a host."""
    return len([g for g in value.split(":") if g]) >= 3


NOT_A_HOST = re.compile(r"^(?:127\.|0\.0\.0\.0$|255\.255\.255\.255$)")
#: what a password looks like: six or more characters, a letter and a digit,
#: no space; so a word of prose, "lose!!" included, never is one
SECRET = r"(?=[^\s/,;()]*[A-Za-z])(?=[^\s/,;()]*\d)[^\s/,;()]{6,}"
_LABEL = r"(?:password|passwd|passphrase|passcode|pwd|pw)"
#: the end of a variable's name in a config or .env file: `DB_PASSWORD`,
#: `MYSQL_ROOT_PASSWORD`, `SMTP_PASS`; `pass` only this way, never on its own
_ENV_LABEL = r"(?:[A-Za-z0-9]+_)+(?:password|passwd|passphrase|passcode|pass|pwd|pw)"
#: a value that names where the password comes from: none, an env var, a
#: variable, or a call (`password = lexer.get_token()`, `os.getenv("PW")`)
_SOURCE = r'(?:""|"?(?:None|null|NULL)"?(?![\w-])|"?env:|\$|[A-Za-z_][\w.]*\()'
#: willow-bot's onescript/scrub.py typed_password: a label, a : or =, a value
#: on the same line; never a comparison, a label alone, a value that names a
#: source, or code's `if password:` and the line under it
TYPED = re.compile(
    rf"(?i)(?P<label>(?<![\w$])\$?(?:{_ENV_LABEL}|{_LABEL})\b['\"]?\s*(?<![=!<>])[:=](?!=)[ \t]*)"
    rf"(?!{_SOURCE})(?P<pw>\"[^\"\n]+\"|'[^'\n]+'|[^\s\"',;)}}\]]+)"
)
#: the label, a space, the value: `pw Wendouree#14`
SPACED = re.compile(rf"(?i)(?P<label>(?<![\w$]){_LABEL}[ \t]+)(?P<pw>{SECRET})(?!\S)")
#: a login, a slash with a space each side, a password: `ana@example.org / Tide2024!`
PAIR = re.compile(rf"(?P<label>(?<![^\s:])[^\s/:]+[ \t]+/[ \t]+)(?P<pw>{SECRET})(?!\S)")
#: in a file of passwords, every value that looks like one, wherever it is on
#: the line: `ancestry: Considine1911`, `(changed -> Wendouree#15)`
LISTED = re.compile(rf"(?P<label>)(?<![^\s:(>])(?P<pw>{SECRET})(?![^\s,;)])")
#: a value that is no secret: a word standing in for one, whole or as its start
#: ("your-password-here", "example123"), never one that only holds the word
#: ("hunter2example")
PLACEHOLDER = re.compile(
    r"(?i)^[\"'<\[{(]*(?:(?:your|example|placeholder|changeme|redacted|xxxx+|\*\*\*)"
    r"|(?:none|null|true|false|password|secret|token|pass|dummy|sample|test)[\"'>\])}]*$)"
)
#: a password written in a sentence, the way it is said: `the wifi password is
#: CorrectHorseBatteryStaple`; only a value that looks typed (`looks_typed`) is
#: one, so `password is required` is prose
PROSE = re.compile(
    rf"(?i)(?P<label>(?<![\w$]){_LABEL}(?:\s+(?:for|of|to)\s+[\w'.-]+(?:\s+[\w'.-]+){{0,3}}?)?"
    r"\s+(?:is|was|will be|would be|became)[ \t]+)"
    r"(?P<pw>\"[^\"\n]+\"|'[^'\n]+'|[^\s\"',;)}\]]*[^\s\"',;)}\].])"
)


def names_a_source(value: str) -> bool:
    """`${DB_PASS}`, `$DB_PASS`, `%(pw)s`, `{{ pw }}`, `<password>`: where the
    value comes from, not the value."""
    return bool(re.fullmatch(r"\$\{?\w+\}?|%\(\w+\)s|\{\{.*\}\}|<.*>", value))


def looks_typed(value: str) -> bool:
    """Whether a word after "password is" is a password and not prose: six
    characters or more with no space, and a digit, a capital inside it
    (CorrectHorse) or a symbol with a letter; or six digits or more. A plain
    word ("required", "Wendouree") is prose, and said to be missed."""
    v = value.strip("\"'")
    if len(v) < 6 or PLACEHOLDER.search(v) or " " in v:
        return False
    if v.isdigit():
        return True
    return any(c.isalpha() for c in v) and (
        any(c.isdigit() for c in v)
        or re.search(r"[a-z][A-Z]", v) is not None
        or re.search(r"[!@#$%^&*_+=~]", v) is not None
    )


#: an AWS secret access key, 40 base64 characters, by its label or beside the
#: access key id on the line; read before KEYS, which would take the id out
AWS_SECRET = [
    re.compile(
        r"(?i)(?P<label>\baws[\w-]*?secret[\w-]*?key\w*[\"']?\s*[:=]\s*[\"']?)"
        r"(?P<pw>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+])"
    ),
    re.compile(
        r"(?i)(?P<label>\bsecret[_ -]?(?:access[_ -]?)?key\w*[\"']?\s*[:=]\s*[\"']?)"
        r"(?P<pw>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+])"
    ),
    re.compile(
        r"(?P<label>\b(?:AKIA|ASIA)[0-9A-Z]{16}\b[^A-Za-z0-9\n]{1,6})"
        r"(?P<pw>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+])"
    ),
]
#: a credential in a URL: `postgres://admin:Tr0ub4dor3xample@db.internal/prod`;
#: the scheme and the user are kept
URL_CRED = re.compile(
    r"(?P<label>\b[A-Za-z][A-Za-z0-9+.-]*://[^\s:/@\"'<>]*:)(?P<pw>[^\s/@\"'<>]+)(?=@[^\s@])"
)
#: a header carrying a credential: `Authorization: Bearer abc...`
AUTH = re.compile(
    r"(?i)(?P<label>\bauthorization[\"']?\s*[:=]\s*[\"']?(?:bearer|token|basic|digest)\s+)"
    r"(?P<pw>[A-Za-z0-9_\-.~+/]{8,}=*)"
)
#: a variable named for a credential, a : or =, a long value that mixes
#: letters and digits: `api_key = "abcd1234efgh5678"`, `client_secret: ...`
NAMED_KEY = re.compile(
    r"(?i)(?P<label>(?<![\w$])[\w.-]*(?:api[_-]?key|apikey|secret|token|access[_-]?key"
    r"|private[_-]?key|auth[_-]?key|credential)s?[\"']?\s*(?<![=!<>])[:=](?!=)\s*[\"']?)"
    r"(?P<pw>(?=[A-Za-z0-9_\-./+=]*[A-Za-z])(?=[A-Za-z0-9_\-./+=]*\d)[A-Za-z0-9_\-./+=]{16,})"
)
#: a passphrase is words: `passphrase: purple monkey dishwasher`, to the line's end
PASSPHRASE = re.compile(
    r"(?i)(?P<label>(?<![\w$])passphrase\b[\"']?\s*[:=]\s*)(?P<pw>[^\s\"'$][^\n\"']*[^\s\"'.,;])"
)
#: a .netrc line: `machine host login name password value`
NETRC = re.compile(
    r"(?i)(?P<label>\bmachine\s+\S+\s+login\s+\S+\s+password\s+)(?P<pw>\S+)"
)
#: a file named as a list of them: passwords.txt, my-logins.md, credentials-old;
#: the singular only on its own, so password-reset-steps.md is notes, not a list;
#: a word between separators holds none, so a name of many `_0`s is read once
LIST_NAME = re.compile(
    r"(?i)^(?:my[ _-]?)?(?:(?:passwords|logins|credentials)(?:[ _-][^\W_]+)*|password|passwd)$"
)


def password_list(path: str) -> bool:
    """Whether a file's name says it is a list of passwords."""
    return bool(LIST_NAME.search(Path(path).stem))


#: the first digits a card network's numbers start with: Visa (4), Mastercard
#: (51-55, 2221-2720), American Express (34, 37), Discover (6011, 644-649, 65),
#: Diners Club (300-305, 36, 38, 39), JCB (3528-3589), UnionPay (62), Maestro
#: (50, 56-69), Mir (2200-2204) and RuPay (60, 65, 81, 82, 508). A run of
#: years (1900-2199), ports, sizes or a library's barcode (3 1833 …) starts
#: with none of them
NETWORKS = re.compile(
    r"(?:30[0-5]|3[46-9]|352[89]|35[3-8]\d|4|5|6|220[0-4]|222[1-9]|22[3-9]\d"
    r"|2[3-6]\d\d|27[01]\d|2720|81|82)"
)


def card(value: str) -> bool:
    """Whether digits, grouped or not, are a card's: a network's first
    digits and the Luhn check, both. Four four-digit numbers in a row are
    often years, ports or sizes, and a number of a card's length passes the
    check one time in ten."""
    digits = re.sub(r"[-\s]", "", value)
    return bool(NETWORKS.match(digits)) and luhn(digits)


def luhn(digits: str) -> bool:
    total = 0
    for i, d in enumerate(int(c) for c in reversed(digits)):
        total += (d * 2 - 9 if d * 2 > 9 else d * 2) if i % 2 else d
    return total % 10 == 0


def iban_ok(value: str) -> bool:
    s = value.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def scrub(text: str, found: dict, listed: bool = False) -> str:
    """`text` with every kind withheld; `found` counts each kind. `listed`:
    the text is from a file of passwords (`password_list`)."""

    def hide(kind: str, keep=lambda v: False):
        def sub(m: re.Match) -> str:
            if keep(m.group(0)):
                return m.group(0)
            found[kind] = found.get(kind, 0) + 1
            return MARK.format(kind=kind)

        return sub

    def withheld_as(kind: str, keep=lambda v: False):
        """A labelled value hidden, the label kept; `keep` says it is no secret."""

        def sub(m: re.Match) -> str:
            value = m.group("pw")
            if (
                value.startswith("[withheld")
                or PLACEHOLDER.search(value)
                or keep(value)
            ):
                return m.group(0)
            found[kind] = found.get(kind, 0) + 1
            return m.group("label") + MARK.format(kind=kind)

        return sub

    for rx in AWS_SECRET:  # before KEYS, which would take the id out from beside it
        text = rx.sub(withheld_as("key"), text)
    for rx in KEYS:  # first: a key can hold digits that look like a phone
        text = rx.sub(hide("key"), text)
    text = URL_CRED.sub(
        withheld_as("password", names_a_source), text
    )  # before the email it looks like
    text = AUTH.sub(withheld_as("key"), text)
    text = NAMED_KEY.sub(withheld_as("key", lambda v: v.startswith(("/", "."))), text)
    text = EMAIL.sub(hide("email"), text)
    text = NETRC.sub(withheld_as("password"), text)
    text = PROSE.sub(withheld_as("password", lambda v: not looks_typed(v)), text)
    text = PASSPHRASE.sub(withheld_as("password", lambda v: v.startswith("env:")), text)
    for rx in (TYPED, SPACED, PAIR, *((LISTED,) if listed else ())):
        text = rx.sub(withheld_as("password"), text)
    text = IBAN.sub(hide("iban", lambda v: not iban_ok(v)), text)

    def account(m: re.Match) -> str:
        num = m.group("num")
        if sum(c.isdigit() for c in num) < 6 or DATE.fullmatch(num):
            return m.group(0)  # too short to be a bank number, or a date
        found["account"] = found.get("account", 0) + 1
        return m.group("label") + MARK.format(kind="account")

    text = ACCOUNT.sub(account, text)

    def labelled(kind: str):
        def sub(m: re.Match) -> str:
            found[kind] = found.get(kind, 0) + 1
            return m.group("label") + MARK.format(kind=kind)

        return sub

    for kind, rx in LABELLED:
        text = rx.sub(labelled(kind), text)
    text = DISCORD_USER.sub(hide("discord"), text)  # its digits before a card
    text = ITIN.sub(hide("itin"), text)
    text = SSN.sub(hide("ssn"), text)
    text = CARD_GROUPS.sub(hide("card", lambda v: not card(v)), text)
    text = CARD_BARE.sub(hide("card", lambda v: not card(v)), text)
    text = EIN.sub(hide("ein"), text)
    text = WALLET.sub(hide("wallet"), text)
    text = MAC.sub(hide("mac"), text)
    text = LOCATION.sub(hide("location"), text)
    text = PHONE.sub(hide("phone"), text)
    digits = lambda v: sum(c.isdigit() for c in v)  # noqa: E731
    text = PHONE_NATIONAL.sub(hide("phone", lambda v: digits(v) not in (10, 11)), text)
    text = PHONE_SAID.sub(
        lambda m: m.group("label") + hide("phone")(m), text
    )  # the word that says it is a phone is kept
    text = PHONE_EXCHANGE.sub(hide("phone"), text)
    text = PHONE_LOCAL.sub(hide("phone"), text)

    def said(m: re.Match) -> str:
        phone = said_digits(m.group(0))
        if phone is None:
            return m.group(0)
        found["phone"] = found.get("phone", 0) + 1
        return m.group(0)[: len(m.group(0)) - len(phone)] + MARK.format(kind="phone")

    text = SAID_DIGITS.sub(said, text)
    text = RURAL_ADDRESS.sub(hide("address"), text)

    def street(m: re.Match) -> str:
        before, num = m.group("before") or "", m.group("num")
        year = re.fullmatch(r"(?:1[89]|20)\d\d", num)
        if year and before.strip().lower() not in _AT:
            return m.group(0)  # a year, as in "In 1952 Main Street was paved"
        found["address"] = found.get("address", 0) + 1
        return before + MARK.format(kind="address")

    text = STREET_ADDRESS.sub(street, text)
    text = IPV4.sub(hide("ip", lambda v: bool(NOT_A_HOST.match(v))), text)
    text = IPV6.sub(hide("ip", lambda v: not v6_host(v)), text)
    return text


def said_digits(run: str) -> str | None:
    """The tail of a run of number words that is a phone number said aloud:
    7, 10 or 11 digits in three words or more, a word's digits counted as
    said (`six` one, `twenty-two` two, `double two` two). A run counted up or
    down (`one, two, three, four, ...`) is counting, not a number."""
    words = [m.group(0).lower() for m in _SAID_TOKEN.finditer(run)]
    spans = [m.span() for m in _SAID_TOKEN.finditer(run)]
    sizes, times = [], 1
    for w in words:
        if w in ("double", "triple"):
            sizes.append(0)
            times = 2 if w == "double" else 3
            continue
        base = w.split("-")[0].split(" ")[0]
        size = _WORD_DIGITS.get(base) or (1 if base in _ONES.split("|") else 0)
        if not size:  # a tens word: twenty is 20, twenty-two is 22
            size = 2
        sizes.append(size * times if size == 1 else size)
        times = 1
    ones = _ONES.split("|")
    values = [ones.index(w) + 1 if w in ones else None for w in words]
    for start in range(len(words)):
        if sizes[start] == 0 and start:
            continue
        tail = values[start:]
        if (
            None not in tail
            and len(tail) > 2
            and len({b - a for a, b in zip(tail, tail[1:])}) == 1
            and abs(tail[1] - tail[0]) == 1
        ):
            return None  # counting
        single = [w in ones or w in ("zero", "oh", "double", "triple") for w in words]
        if (
            len(words) - start >= 3
            and all(single[start : start + 3])  # an exchange said a digit a word
            and sum(sizes[start:]) in (7, 10, 11)
        ):
            return run[spans[start][0] :]
    return None


#: what may come before a year-like number for it to be a house's:
#: "lived at 1952 Main Street", not "In 1952 Main Street was paved"
_AT = {"at", "on", "address", "is", "was", "to", "from", "lived", "live", "lives"}


def well_formed(argv: list[str]) -> bool:
    """`--box DIR [--now TS] "your words"`, nothing more: a command line the
    kernel would refuse is refused here, with this add-on's own usage."""
    opts, words, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--now"):
            opts[a] = next(it, "")
        else:
            words.append(a)
    return bool(opts.get("--box")) and len(words) == 1 and not words[0].startswith("--")


def bite(argv: list[str]) -> int:
    if not well_formed(argv):
        print(__doc__.split("\n\n")[1].splitlines()[0], file=sys.stderr)
        return kernel.REFUSED
    got = io.StringIO()
    with contextlib.redirect_stdout(got):
        code = kernel.main(["bite", *argv])
    out = got.getvalue()
    try:
        doc = json.loads(out)
    except ValueError:  # a refusal: the kernel's words, untouched
        print(out, end="")
        return code
    found: dict = {}
    for s in doc.get("served", []):
        listed = password_list(s["where"].rsplit(":", 1)[0])
        s["text"] = scrub(s["text"], found, listed)
    if "answer" in doc:
        doc["answer"] = scrub(doc["answer"], found)
    doc["withheld"] = dict(sorted(found.items()))
    print(json.dumps(doc, ensure_ascii=False))
    return code


def main(argv: list[str]) -> int:
    if argv[:1] == ["bite"]:
        return bite(argv[1:])
    if argv == ["scrub"]:
        found: dict = {}
        sys.stdout.write(scrub(sys.stdin.read(), found))
        print(json.dumps({"withheld": dict(sorted(found.items()))}), file=sys.stderr)
        return kernel.ALIVE
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
