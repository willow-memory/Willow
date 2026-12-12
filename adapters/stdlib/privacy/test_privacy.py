"""privacy: personal data and keys withheld from what a question prints, by
shape and checksum, and counted; never what the kernel serves or records."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("privacy", HERE / "privacy.py")
pv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pv)
NOW = ["--now", "2026-10-23T00:00:00Z"]


@pytest.mark.parametrize(
    "text, kind",
    [
        ("call (555) 010-0142 today", "phone"),
        ("call +442079460123 today", "phone"),
        ("call 0113 555 0122 today", "phone"),  # national, from its trunk 0
        ("mobile 07700 900123", "phone"),
        ("freephone 0800 123 456", "phone"),  # ten digits
        ("Northbank sort code 00-00-00", "account"),
        ("pay into account 00012345", "account"),
        ("Account No. 000123456789", "account"),
        ("routing number 011000015", "account"),
        ("write to ana@example.org", "email"),
        ("card 4111 1111 1111 1111", "card"),
        ("card 4111111111111111", "card"),
        ("IBAN GB82 WEST 1234 5698 7654 32", "iban"),
        ("SSN 078-05-1120", "ssn"),
        ("router at 192.0.2.10", "ip"),
        ("token sk-ant-abcdefghijklmnopqrstuvwxyz0123", "key"),
        ("token ghp_abcdefghijklmnopqrstuvwxyz0123456789", "key"),
        ("-----BEGIN PRIVATE KEY-----\nMIIB\n-----END PRIVATE KEY-----", "key"),
        ("wifi password: hunter2", "password"),
        ("user: cwcftp pw = widgets1998", "password"),
        ('    password = "Tide2024!"  # in code, on its line', "password"),
        ("password:\thunter2 and then\nthe next line", "password"),
        ("netbank: client 61847720  pw Wendouree#14", "password"),
        ("wifi: HomeNet / x7Kp9q2z", "password"),
        ("token github_pat_11ABCDEFG0abcdefghijkl_mnopqrstuv", "key"),
        ("groq gsk_abcdefghijklmnopqrstuvwx", "key"),
        ("hf hf_abcdefghijklmnopqrstuvwx", "key"),
        ("cerebras csk-abcdefghijklmnopqrstuvwx", "key"),
        ("xai xai-abcdefghijklmnopqrstuvwx", "key"),
        ("bot " + "M" + "x" * 24 + "." + "y" * 6 + "." + "z" * 27, "key"),  # Discord
        ("DOB: 1984-03-07", "birthdate"),
        ("born on March 7, 1984", "birthdate"),
        ("passport no. 123456789", "passport"),
        ("driver's licence: D1234567", "licence"),
        ("MRN 00123456", "medical"),
        ("claim number CL-2024-0091", "case"),
        ("Tuesday at 8 works. Gate code is 4471.", "code"),
        ("door code: 90210", "code"),
        ("alarm code 1234#", "code"),
        ("my PIN is 0000", "code"),
        ("PIN number 482913", "code"),
        ("bike lock combination 512", "code"),
        ("the passcode 246810", "code"),
        ("keypad code was 7788", "code"),
        ("ITIN 912-78-1234", "itin"),
        ("EIN 12-3456789", "ein"),
        ("tip 0x52908400098527886E0F7030069857D2E4169EE7", "wallet"),
        ("laptop 00:1A:2B:3C:4D:5E", "mac"),
        ("parked at 51.50740, -0.12780", "location"),
        ("thanks <@123456789012345678>", "discord"),
        ("host 2001:db8:85a3::8a2e:370:7334", "ip"),
    ],
)
def test_each_kind_is_withheld_and_counted(text, kind):
    found = {}
    out = pv.scrub(text, found)
    assert f"[withheld: {kind}]" in out and found == {kind: 1}


@pytest.mark.parametrize(
    "text",
    [
        "order 4111111111111112",  # fails Luhn: an order number, not a card
        "IBAN GB00 WEST 1234 5698 7654 32",  # fails mod-97
        "loopback 127.0.0.1 and 0.0.0.0",
        "version 1.2.3.4.5 of the tuner",
        "met at 7.30 on 12/10",
        "shifts 0900 1200 1730",  # times, too few digits for a phone
        "build 0113 555",  # too few digits for a phone
        "part 011 555 012",  # nine digits: too few for a phone
        "account 2026-10-22 statement",  # a date, not a bank number
        "accounting for 123456 widgets",  # not the label
        "account 1234",  # too short for a bank number
        "The password policy changed last year.",  # prose, not a password
        "pw reset sent, see docs/a / b2c3d4e5",  # no digit; a path, not a login
        "password: changeme",  # a placeholder
        "password: env:WIFI",  # names where it comes from
        "password = lexer.get_token()",  # a call names where it comes from
        "if not password:\n    raise Unset(entryname)",  # a block, not a value
        "elif tt == 'password':\n    if seen1990:",  # a block, not a value
        "if ($p == $password) { ok(); }",  # a comparison
        "Q3 / Q4 plans and 2024 / 2025",  # no letter and digit both
        "ancestry: Considine1911",  # a password only in a file of them
        "passport renewal is due in May",  # a label with no number after it
        "driver's licence expires soon",
        "medical record request sent",
        "case number unknown, claim no longer open",
        "error code 404 and zip code 80202",  # a bare "code" opens nothing
        "the gate code changed, ask Walt",  # a label with no number after it
        "a combination of 300 parts",  # the number isn't the label's
        "pin 12 to the board",  # too few digits for a code
        "the gate 4471",  # a miss the card says: what it opens isn't named
        "4471",  # a few digits alone read as a year, a time, a house number
        "PIN-protected and spinning 4471",  # PIN inside a word; no label before
        "the DL folder and dl 5 files",
        "std::vector and a::b",  # C++, not a host
        "born in the spring",
        "at 12:30:45 the 3.14159 run",  # a time, and pi alone is no place
    ],
)
def test_lookalikes_are_left(text):
    found = {}
    assert pv.scrub(text, found) == text and found == {}


def test_an_nhs_number_is_withheld_as_one_not_as_a_phone():
    found = {}
    got = pv.scrub("Patient: Elena Voss. NHS number: 999 000 0018.", found)
    assert got == "Patient: Elena Voss. NHS number: [withheld: nhs]."
    assert found == {"nhs": 1}
    for text in ("the NHS budget rose 12 percent", "ring NHS 111"):
        assert pv.scrub(text, {}) == text, text


def test_a_password_in_a_config_file_is_withheld_by_its_variable_name():
    found = {}
    got = pv.scrub("SERVICE_PORT=8443\nDB_PASSWORD=Tr1al-kestrel-pw-0001", found)
    assert got == "SERVICE_PORT=8443\nDB_PASSWORD=[withheld: password]"
    assert found == {"password": 1}
    for text in ("DB_PASSWORD=${DB_PW}", "DB_PASSWORD_FILE=/run/secrets/db",
                 "MYSQL_ROOT_PASSWORD=changeme", "the pass: was closed"):  # fmt: skip
        assert pv.scrub(text, {}) == text, text


def test_a_login_pair_withholds_the_password_and_keeps_who_it_is_for():
    found = {}
    got = pv.scrub("myGov: ana@example.org / Tide2024!", found)
    assert got == "myGov: [withheld: email] / [withheld: password]"
    assert found == {"email": 1, "password": 1}


def test_in_a_file_of_passwords_every_one_is_withheld():
    for listed in ("Desktop/passwords.txt", "logins.md", "My Passwords.txt",
                   "credentials-old.csv", "password.txt"):  # fmt: skip
        assert pv.password_list(listed), listed
    for notes in ("notes/password-reset-steps.md", "passwordless.md", "wifi.txt"):
        assert not pv.password_list(notes), notes
    text = (
        "PASSWORDS - do not lose!!\nancestry: Considine1911\n"
        "netbank: pw Wendouree#14 (changed -> Wendouree#15)\nNetflix: kieran knows\n"
    )
    found = {}
    got = pv.scrub(text, found, listed=True)
    assert "Considine1911" not in got and "Wendouree" not in got
    assert "do not lose!!" in got and "kieran knows" in got, "prose stays"
    assert found == {"password": 3}
    assert pv.scrub(text, {}, listed=False).count("[withheld") == 1, "only the pw"


def test_a_file_name_built_to_backtrack_is_read_at_once():
    """CodeQL's case: separators and digits repeated, a name that once took
    seconds per two more. Read in well under a second now, at any length."""
    import time

    start = time.monotonic()
    assert not pv.password_list("passwords" + "_0" * 60 + "!")
    assert pv.password_list("passwords" + "_0" * 60)
    assert time.monotonic() - start < 1


def test_a_bank_number_keeps_its_label_so_the_line_still_reads():
    found = {}
    got = pv.scrub("Pay by bank transfer: sort code 00-00-00 account 00012345.", found)
    assert got == (
        "Pay by bank transfer: sort code [withheld: account] account [withheld: account]."
    )
    assert found == {"account": 2}


def test_a_bite_serves_the_same_passages_with_the_data_withheld(tmp_path):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "clients.md").write_text(
        "Harriet Vale tunes in spring: (555) 010-0177, h@example.net\n"
    )
    b = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
                    "--key", str(tmp_path / "k"), *NOW], check=True, capture_output=True)  # fmt: skip
    q = "when does harriet tune"
    got = subprocess.run([sys.executable, str(HERE / "privacy.py"), "bite", "--box", str(b), *NOW, q],
                         capture_output=True, text=True)  # fmt: skip
    plain = subprocess.run([sys.executable, str(KERNEL), "bite", "--box", str(b), *NOW, q],
                           capture_output=True, text=True)  # fmt: skip
    mine, theirs = json.loads(got.stdout), json.loads(plain.stdout)
    assert got.returncode == plain.returncode == 0
    assert [s["id"] for s in mine["served"]] == [s["id"] for s in theirs["served"]]
    assert (
        "010-0177" not in got.stdout and "example.net" not in got.stdout
    )  # not "555": hashes hold it
    assert (
        "010-0177" in plain.stdout
    )  # the kernel itself prints it: that's this add-on's job
    assert mine["withheld"] == {"email": 1, "phone": 1}
    assert "010-0177" not in (b / "record.jsonl").read_text()


def test_a_bite_on_a_file_of_passwords_withholds_each_one(tmp_path):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "passwords.txt").write_text("ancestry login: Considine1911\n")
    b = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
                    "--key", str(tmp_path / "k"), *NOW], check=True, capture_output=True)  # fmt: skip
    got = subprocess.run([sys.executable, str(HERE / "privacy.py"), "bite", "--box", str(b),
                          *NOW, "ancestry login"], capture_output=True, text=True)  # fmt: skip
    doc = json.loads(got.stdout)
    assert "Considine1911" not in got.stdout and doc["withheld"] == {"password": 1}
    assert doc["served"][0]["text"] == "ancestry login: [withheld: password]"


def a_card(start: str, length: int = 16) -> str:
    """A number of `length` digits beginning `start`, its last digit the one
    the Luhn check needs: built here, so no card is written in this file."""
    body = start + "0" * (length - len(start) - 1)
    return next(body + d for d in "0123456789" if pv.luhn(body + d))


def grouped(digits: str) -> str:
    return " ".join(digits[i : i + 4] for i in range(0, len(digits), 4))


def test_a_card_of_each_network_is_withheld_grouped_or_not():
    starts = ["4", "51", "55", "2221", "2720", "34", "37", "6011", "644", "65",
              "300", "36", "3528", "62", "50", "2200", "60", "81", "508"]  # fmt: skip
    for start in starts:
        number = a_card(start)
        for written in (number, grouped(number)):
            found = {}
            assert pv.scrub(f"paid with {written}", found) == (
                "paid with [withheld: card]"
            ), start
            assert found == {"card": 1}
    amex = a_card("37", 15)  # fifteen digits, bare
    assert pv.scrub(amex, {}) == "[withheld: card]"


def test_four_years_ports_or_sizes_in_a_row_are_not_a_card():
    def run(first, step=1, sep=" "):
        return sep.join(str(first + i * step) for i in range(4))

    rows = [run(y) for y in range(1900, 2200)] + [
        run(y, sep="-") for y in range(1990, 2030)
    ]
    rows += [run(8080), run(9000, 10), " ".join(str(1024 * 2**i) for i in range(4))]
    for row in rows:
        assert pv.scrub(row, {}) == row, row


def test_a_number_that_passes_the_check_but_starts_as_no_card_is_left():
    for start in ("1", "7", "80", "9", "2100", "2721", "31", "33", "3527", "359"):
        number = a_card(start)
        assert pv.luhn(number)
        for written in (number, grouped(number)):
            assert pv.scrub(written, {}) == written, start


def test_a_card_that_fails_the_check_is_left_grouped_too():
    number = a_card("4")
    wrong = number[:-1] + str((int(number[-1]) + 1) % 10)
    assert pv.scrub(grouped(wrong), {}) == grouped(wrong)


AWS_ID = "AKIA" + "IOSFODNN7EXAMPLE"
AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"  # AWS's documented example


@pytest.mark.parametrize(
    "text, kept",
    [
        # a password said in a sentence, or labelled in prose
        ("The wifi password is CorrectHorseBatteryStaple", "The wifi password is "),
        ("router admin password: hunter2example", "router admin password: "),
        (
            "the password for the guest wifi is Lemon7Tree!",
            "the password for the guest wifi is ",
        ),
        ('my pwd was "Tr0ub4dor&3"', "my pwd was "),
        ("passphrase: purple monkey dishwasher", "passphrase: "),
        ("pwd=Zebra9", "pwd="),
        # a credential in a URL: the scheme and who it is for stay
        (
            "postgres://admin:Tr0ub4dor3xample@db.internal:5432/prod",
            "postgres://admin:",
        ),
        ("mongodb+srv://app:s3cr3tPw@cluster0.example.net/x", "mongodb+srv://app:"),
        ("redis://:p4ssw0rdx@cache:6379", "redis://:"),
        # an AWS secret access key, by its label or beside its id
        (f"aws_secret_access_key = {AWS_SECRET}", "aws_secret_access_key = "),
        (f"AWS_SECRET_ACCESS_KEY={AWS_SECRET}", "AWS_SECRET_ACCESS_KEY="),
        (f'"SecretAccessKey": "{AWS_SECRET}"', '"SecretAccessKey": "'),
        (f"{AWS_ID} {AWS_SECRET}", ""),
        (f"{AWS_ID},{AWS_SECRET}", ""),
        # headers, config, netrc, connection strings
        ("Authorization: Bearer abcDEF123456ghiJKL", "Authorization: Bearer "),
        (
            "curl -H 'Authorization: Basic dXNlcjpwYXNzd29yZA==' x",
            "Authorization: Basic ",
        ),
        ('api_key = "abcd1234efgh5678"', 'api_key = "'),
        ("client_secret: 9fA2bC7dE1gH4jK8", "client_secret: "),
        ("STRIPE_API_KEY=Zk39sd8f7a6s5d4f3", "STRIPE_API_KEY="),
        ("machine example.com login bob password s3cretword", "password "),
        ("Server=db;User Id=sa;Password=Pa55w0rd!;", "Password="),
        ("PIN: 4821", "PIN: "),
    ],
)
def test_a_password_or_secret_in_the_ways_people_write_one_is_withheld(text, kept):
    found = {}
    got = pv.scrub(text, found)
    assert kept in got and "[withheld: " in got, got
    for value in ("CorrectHorse", "hunter2example", "Lemon7Tree", "Tr0ub4dor", "Zebra9",
                  "dishwasher", "monkey", "wJalr", "EXAMPLEKEY", "AKIA", "abcDEF", "dXNlcj",
                  "abcd1234", "9fA2bC7", "Zk39sd8", "s3cretword", "Pa55w0rd", "s3cr3tPw",
                  "p4ssw0rdx", "4821"):  # fmt: skip
        assert value not in got, (value, got)
    assert found, "and it is counted"


def test_the_label_stays_so_the_line_still_reads():
    found = {}
    got = pv.scrub("wifi password is CorrectHorseBatteryStaple. Ask Ana.", found)
    assert got == "wifi password is [withheld: password]. Ask Ana."
    assert found == {"password": 1}
    found = {}
    got = pv.scrub(f"aws_secret_access_key = {AWS_SECRET}", found)
    assert got == "aws_secret_access_key = [withheld: key]" and found == {"key": 1}
    found = {}
    got = pv.scrub("url postgres://admin:Tr0ub4dor3xample@db.internal:5432/prod", found)
    assert got == "url postgres://admin:[withheld: password]@db.internal:5432/prod"
    assert found == {"password": 1}, "not counted as an email too"
    found = {}
    got = pv.scrub(f"{AWS_ID} {AWS_SECRET}", found)
    assert got == "[withheld: key] [withheld: key]" and found == {"key": 2}


@pytest.mark.parametrize(
    "text",
    [
        "the password policy is reviewed yearly",
        "The password is required for guests.",
        "the password is a secret",
        "password is optional",
        "password reset steps are on the wiki",
        "Her password was changed last week",
        "the password for the staging server is reviewed monthly",
        "a password is Wendouree",  # a plain word: a said miss, not a guess
        "the PIN is on the card",
        "pin is required",
        "PIN code as a topic",
        "passphrases are reviewed",
        "passphrase: none",
        "passphrase: env:SSH_PASS",
        "Authorization: Bearer token",
        "Authorization: Bearer YOUR_TOKEN_HERE",
        "Authorization: Bearer <token>",
        "the Authorization header is sent with each request",
        "api_key = os.environ['API_KEY']",
        "api_key: your-api-key-here",
        "api_key = get_api_key_from_config()",
        "token: the lexer's token stream",
        "secret: true",
        "secret_name: prod-db-credentials-v2",
        "token_count: 12345678901234567890",
        "client_secret = ${CLIENT_SECRET}",
        "aws_secret_access_key = YOUR_SECRET_ACCESS_KEY",
        "the secret key to success is practice",
        "secret access key rotation is yearly",
        "machine example.com login bob",
        "postgres://localhost:5432/prod",
        "http://localhost:8080/api",
        "postgres://user:pass@localhost/db",
        "postgres://user:${DB_PASS}@db/prod",
        "https://example.com/path?x=1&y=2",
        # a long base64 image, a hash, a commit: long, but labelled nothing
        "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
        "sha256: 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        "commit 3f786850e387550fdab836ed7e6dc881de23001b",
        "40 characters, wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY, alone",
    ],
)
def test_ordinary_words_and_lookalikes_are_left_untouched(text):
    found = {}
    assert pv.scrub(text, found) == text and found == {}


@pytest.mark.parametrize(
    "token",
    [
        "xapp-1-A0123456789-0123456789-abcdef0123456789",
        "glpat-abcdefghij0123456789",
        "npm_" + "a1B2c3D4e5" * 3 + "a1B2c3",
        "SG." + "abcdefghijklmnop" + "." + "qrstuvwxyz012345",
        "https://hooks.slack.com/services/T0123ABCD/B0123ABCD/abcdefghijklmnop0123",
    ],
)
def test_more_token_shapes_are_keys(token):
    found = {}
    got = pv.scrub(f"saved {token} here", found)
    assert "[withheld: key]" in got and got.endswith(" here"), got
    assert found == {"key": 1}


def test_a_placeholder_is_a_value_that_is_one_not_one_that_holds_the_word():
    assert pv.scrub("password: hunter2example", {}) != "password: hunter2example"
    assert pv.scrub("password: example-password", {}) == "password: example-password"
    assert pv.scrub("password: yourpasswordhere", {}) == "password: yourpasswordhere"


@pytest.mark.parametrize(
    "text, kept, kind",
    [
        # a town's phone before area codes were dialled, as a narrator says it
        ("Kit: phone 643-2271.", "Kit: phone ", "phone"),
        ("or call 643 2271 after six", "or call ", "phone"),
        ("our number was HEmlock 3-2271", "our number was ", "phone"),
        ("Ring HE 3-2271 for the hall", "Ring ", "phone"),
        (
            "She said it: six four three, twenty-two seventy-one.",
            "She said it: ",
            "phone",
        ),
        ("oh one one three, four nine six, oh one two two", "", "phone"),
        ("double two five, six seven eight nine", "", "phone"),
        # where someone lived
        ("We lived at 1418 North Columbia Avenue in Seward", "We lived at ", "address"),
        ("we were at 412 north fifth street then", "we were at ", "address"),
        ("9 W. 3rd Ave, upstairs", "", "address"),
        ("fourteen eighteen North Columbia Avenue", "", "address"),
        ("We lived at 1952 Main Street.", "We lived at ", "address"),
        ("out to the farm on Route 2, Box 47.", "out to the farm on ", "address"),
        ("mail went to Rural Route 2 then", "mail went to ", "address"),
        ("R.R. 3, Box 12", "", "address"),
        ("write to P.O. Box 113, Seward", "write to ", "address"),
        ("HC 61 Box 5", "", "address"),
    ],
)
def test_a_number_or_address_said_aloud_is_withheld(text, kept, kind):
    found: dict = {}
    out = pv.scrub(text, found)
    assert out.startswith(kept + f"[withheld: {kind}]"), out
    assert found == {kind: 1}


@pytest.mark.parametrize(
    "text",
    [
        "Count: one, two, three, four, five, six, seven.",  # counting
        "seven, six, five, four, three, two, one, go",
        "nineteen forty-four, nineteen forty-five, nineteen forty-six",  # years
        "Oh, one more thing: two or three of us.",
        "In 1952 Main Street was paved.",  # a year, not a house
        "In 1944 Fifth Army Road crews came through",
        "00:00:24  Just way off, the road went on",  # a transcript's time
        "drove 300 miles down the road",
        "we lived on Main Street",  # a street with no number is a street
        "Take Route 66 west, then Highway 34",  # a road, not a farm's address
        "Box 47 alone",
        "The 1941-1945 war; zip 68434-1234",
        "the 82nd Airborne Division",
        "six four three",  # too few digits for a phone
        "one\ntwo three four five six seven",  # a run stops at a line's end
    ],
)
def test_prose_with_numbers_and_streets_in_it_is_left(text):
    assert pv.scrub(text, found := {}) == text and not found
