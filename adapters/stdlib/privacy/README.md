<!-- willow-addon
section: Privacy and safety
line: Hides phone numbers, home addresses, emails, card, bank and ID numbers, and API keys in what a question prints, and says what it hid.
source: bot
added: 2026-10-23
version: 0.1.5
writes: record
network: none
role: guards
-->
# privacy

What a question prints, with personal data and keys withheld.

    python adapters/stdlib/privacy/privacy.py bite --box DIR [--now TS] "your words"
    python adapters/stdlib/privacy/privacy.py scrub < FILE

| Withheld | How it's told apart |
|---|---|
| phone | a number with an area code, or +country, or a national number from its 0 in groups (`0113 555 0122`, `07700 900123`), 10 or 11 digits; a town's number with none (`643-2271`), an exchange's name (`HEmlock 3-2271`), or `643 2271` after a word that says it is a phone; one said a word a digit, as a transcript writes it (`six four three, twenty-two seventy-one`, `double two`): three words or more, the exchange said a digit a word, 7, 10 or 11 digits, so years said aloud and counting are left |
| address | a house number, a street's name and its kind (`1418 North Columbia Avenue`, `412 north fifth street`, `fourteen eighteen North Columbia Avenue`), and a farm's or post office's (`Route 2, Box 47`, `Rural Route 2`, `R.R. 3`, `P.O. Box 113`, `HC 61 Box 5`). The street's kind is in capitals, or after an ordinal, since `way` and `drive` are words of prose; a number after a colon is a transcript's time; a house number that reads as a year counts only after `at`, `on`, `lived` and the like, so `In 1952 Main Street was paved` is left; `Route 66` alone is a road |
| account | a bank number after its label: sort code, account (number, no.), acct, a/c or routing; six digits or more, never a date. The label stays, so `sort code [withheld: account]` still reads |
| email | an address |
| card | 4x4 groups, or 13 to 19 digits, that start as a card network's numbers do (Visa, Mastercard, American Express, Discover, Diners Club, JCB, UnionPay, Maestro, Mir, RuPay) and pass the Luhn check: four years, ports or sizes in a row are left |
| iban | an IBAN whose mod-97 check holds |
| ssn | a US social security number, labelled or 3-2-4 |
| itin | a US taxpayer number, 9xx-7x-xxxx in its ranges |
| ein | a US employer number, 12-3456789 |
| birthdate, passport, licence, medical, nhs, case | a number after its label: DOB, passport no., driver's licence, MRN, NHS number, case or claim no. The label stays, and the number holds a digit, so `passport renewal` and `claim no longer open` are left |
| code | 3 to 10 digits after what they open: a gate, door, alarm, entry, access, lock, keypad or unlock code, a passcode, a PIN, a combination (`Gate code is 4471`, `my PIN is 0000`): a 4-digit secret is the usual one. The label stays; a bare `code` (`error code 404`, `zip code`) is left |
| ip | an address that names a machine (not 127.x or 0.0.0.0, and an IPv6 one of three groups or more) |
| mac | a network card's address |
| wallet | a Bitcoin or Ethereum address |
| location | a latitude and longitude to four places |
| discord | a Discord mention, `<@` and the person's id |
| key | a private key block; AWS, GitHub (fine-grained too), GitLab, npm, SendGrid, Slack, Google, Stripe, Groq, Hugging Face, Cerebras, xAI and model-provider API keys; a JWT; a Discord bot token; an AWS secret access key (40 characters, after its label or beside its key id); a bearer or basic token after `Authorization:`; a long value of letters and digits after `api_key`, `secret`, `token` and the like. The label stays: `api_key = "[withheld: key]"` |
| password | a value typed after its label (`password: hunter2`, `pw = widgets1998`, `DB_PASSWORD=…`, `Password=…;` in a connection string); one said in a sentence (`the wifi password is CorrectHorse7Staple`: it must look typed, with a digit, a capital inside, or a symbol); the words of a `passphrase:`; the password in a URL (`postgres://admin:[withheld: password]@db/prod`) or a .netrc line; the second half of a login pair (`ana@example.org / Tide2024!`); in a file whose name says it is a list of them, every value that looks like one. The label stays. `password policy`, `password is required`, `changeme`, `env:WIFI`, `${DB_PASS}` are left |

Each becomes `[withheld: KIND]`, and the output counts them
(`"withheld": {"phone": 2}`). The checksums keep it from crying wolf on order
numbers and serials.

**Misses, said rather than hidden:** a password that is one plain word in a sentence (`the password is Wendouree`), a secret with no label and no shape (a bare 40-character string beside nothing), a street with no number, a house number said as one word (`nine Elm Street`), a phone number said with its exchange in tens, a name on its own, and a
secret of a few digits with nothing before it saying what it opens: `4471` alone
reads as a year, a time or a house number, so it is left. Write what it opens
beside it (`gate 4471` is not enough; `gate code 4471` is) and it is withheld.
A home path's account name is [transcript-redact](../transcript-redact/)'s.
An EIN has no checksum, so an order number written 12-3456789 is withheld too.

**Source:** the shapes and checks of [willow-bot's one-script scrub module](https://github.com/willow-memory/willow-bot/blob/main/one-script/onescript/scrub.py) (its
personal-data and credential sets), rebuilt for a person's own folder. Two
differences: a labelled number must hold a digit, where the one script's takes
the word after `case number` or `passport`; and a GitHub fine-grained token,
which the one script misses, is a key.

**Uses:** the kernel's `main` (its own bite).

**Never:** changes which passages are served, only what they show; writes to
the record (the kernel's bite row holds no words anyway).
