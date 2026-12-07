<!-- willow-addon
section: Privacy and safety
line: Finds passwords, keys and card numbers sitting in plain files, by file and line, never showing the value.
source: bot
added: 2026-10-24
version: 0.1.5
writes: nothing
network: none
role: page
tags: everyday
output: report
uses: privacy
-->
# secrets-audit

The passwords and keys sitting in plain files in your folder, so you can
move them somewhere safer.

    python adapters/stdlib/secrets-audit/secrets_audit.py --box DIR [--json]
    python adapters/stdlib/secrets-audit/secrets_audit.py --from ANY-FOLDER [--json]

    secrets-audit: populated, 2 places hold a secret in plain text; values are never shown
    ## a password typed with its label
      wifi.txt:2        value not shown
    ## a key or token
      work/deploy.md:3  value not shown

It prints [a report](../ci/README.md#the-report-contract), the shape every
report add-on shares: a line saying what it found, then a group per kind,
each row a place. `--json` gives the same report as one JSON object. A
password manager is a safer home for what it lists.

| Kind | What counts |
|---|---|
| password | a password typed with its label: `password: hunter2`, `pw = widgets1998`, a config's `DB_PASSWORD=…`; one said in a sentence (`the wifi password is CorrectHorse7Staple`); one in a URL (`postgres://admin:…@host/db`) or a .netrc line |
| key | a private key block; AWS (secret access keys too), GitHub, GitLab, Slack, Google, Stripe or model-provider API keys; a JWT; a bearer token after `Authorization:`; a long value after `api_key`, `secret` or `token` |
| card | a card number that passes the Luhn check, or four groups of four |
| iban | an IBAN whose mod-97 check holds |
| ssn | a US social security number |

These are left alone: a label with no value, a comparison (`$p == $password`),
a value that names somewhere else (`env:WIFI`, `None`), a placeholder
(`changeme`, `example`), and e-mail addresses and phone numbers, which are
in every file and aren't secrets.

**Where the shapes come from:** the [privacy](../privacy/) add-on's checks
([willow-bot's scrub](https://github.com/willow-memory/willow-bot/blob/main/one-script/onescript/scrub.py), rebuilt there), and willow-bot's own typed-password
rule. A file is read the way the kernel reads it, so what's listed is what
an answer could have shown. A box that reads its files where they are kept
(`init --from`) is read in every place, each file named by its source's
name, a slash and its path, as the kernel names it. If the privacy add-on
was deleted, it says so and looks for typed passwords alone.

Exit codes, the kernel's: 0 nothing found (empty); 42 something found, which
waits on you (populated), or no files to look in (unreachable); 2 refused.

**Never:** prints a value it found, or writes anything.
