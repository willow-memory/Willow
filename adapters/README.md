# adapters

Things built on top of `kernel.py`. The kernel is the base, and it runs alone:
delete this folder and it behaves the same, byte for byte.

The list of add-ons, built and planned, is in the main README under
[ADDONS.md](../ADDONS.md). It is
generated from the cards here, so this page holds only the rules.

## The one rule: the arrow points one way

An add-on uses the kernel; the kernel never imports, loads or names an add-on.
An add-on that writes to a record writes only through the kernel's own
`append` (or its commands), so the chain holds; anything that writes around
it, `verify` catches.

What an add-on can rely on:

- **the record:** rows, canonical JSON, the hash chain from 64 zeros
- **the functions:** `chunks`, `rank`, `look`, `read`, `append`, `verify`,
  `bite_key`, `newest`, `words`, `holds`, `held_by`, `config`, `read_words`,
  `h256`, held to `vectors/`
- **the command line:** exit 0 a person said it, 42 not enough to say, 2
  refused

## Two folders

- [stdlib/](stdlib/): needs nothing beyond Python's standard library, like the
  kernel. Copy the folder and run it.
- [deps/](deps/): needs something installed. Its card names every install up
  front, and it carries a pinned `requirements.txt` and a
  `requirements-floor.txt`: it is tested at both, the floor being each
  package's last release of 2020, or its first, or a higher one the card
  gives a reason for; see [deps/README.md](deps/README.md).

## What a folder holds

- the code;
- a card, `README.md`: what it's for, which of the kernel's surface it uses,
  what it never does;
- its own tests (`test_*.py`), which CI runs.

The card opens with a header that the add-on list in ADDONS.md is generated from:

    <!-- willow-addon
    section: Keeping track
    line: Numbers over time and a date gone by, beside an answer.
    source: box
    added: 2026-10-22
    writes: nothing
    network: none
    role: page
    tags: health
    -->

`section` is one of the list's sections, `line` is one sentence, `source` is
`bot` (rebuilt from willow-bot's one script), `box` (built from what the
kernel has) or `new`, and `added` is the date it was built. An add-on in
`deps/` adds `needs` (what to install, and its licence) and `floor` (its
floor versions, and why when above the rule's).

`role` is the part it plays in a stack, where `section` is what it's about;
[the UI](../ui/)'s steps are made of it, and an agent building a stack reads
it (`python ui/canvas.py pieces --role ROLE`):

| `role` | It |
|---|---|
| `reads` | turns a kind of file into text the kernel can search |
| `words` | is a words list, a language's or your own, that changes what a question finds |
| `page` | runs with nothing but your record, as a step on your page |
| `suggests` | suggests an answer, held until you seal it, or checks a model that does |
| `ways` | is where you ask from: a terminal, an editor, an assistant, a page |
| `guards` | keeps something from being shown or done: a hook, a filter |
| `makes` | makes a file for another program, where you point it |
| `tools` | is run by you, with words or options of its own |
| `repo` | works on willow's own repository; it has `runs-in: repo`, and only it does |

Two roles have a second level: readers by what their files come from
(documents, mail and chat, notes and saved pages, exports from apps, code
and data, media), and the ways in by where you'd be. The UI and the add-on
list read both from one place, [readme/groups.py](stdlib/readme/groups.py),
so an add-on sits in the same place on the page and in ADDONS.md; a built
reader or way in that groups.py doesn't place fails its test.

A reader says what it reads, `reads: .eml, .mbox`: kinds of file by
extension, or a file it looks for by name (`zotero.sqlite`), or `none` for
one that reads no kind of file (a repository, a page it fetches). The UI
offers a reader by it for the files in your folders the kernel can't read,
and for the ones it reads as plain text when the reader, tried on a few of
them, takes some (its `mirror` writes text for them) and not a file of the
kind with nothing in it. `stdlib/ci/test_contract.py` holds each kind to
the reader's own code.

What an add-on leans on is on its card too, so whoever copies it knows what
to copy with it:

    uses: amounts
    looks-for: coming-up, stale

`uses` names the add-ons it needs beside it, to run or to be tested; a stack
that has it has these too. `looks-for` names the ones it uses when they're
there: without one it still runs and says what's missing, and its tests hold
either way. `runs-in: repo` marks a tool that works on willow's own
repository, which isn't copied out of it. Each is optional. CI holds every
add-on to them twice: `stdlib/ci/test_contract.py` fails one whose code reaches an
add-on its card doesn't name, and `tests:alone` runs each add-on's tests in a
copy holding only the kernel, the add-on and what it `uses`.

Where its idea or its code came from, when it came from another project, is
on its card too, idea or built, beside `source`:

    from: shape, https://github.com/wagtail/Willow, BSD-3-Clause
    from: code, https://github.com/willow-memory/willow-mcp, Apache-2.0

Each part is how it was taken, the address, and that project's licence as
SPDX writes it (`none` when it has none), with `;` between parts. `shape`
is the idea rebuilt here, no code taken; `code` is code ported here; `dep`
is the project installed and used, by a deps add-on that names it in
`needs`. A project with no licence gives only a shape, and a copyleft one
gives no code: an add-on is Apache-2.0, and its code can't be GPL's.
Code taken keeps its notice: a built add-on whose `from` says `code` is
refused until a NOTICE, LICENSE or COPYING file of the source's is in its
folder. The list shows it in words, linked. `source: bot` stays the word
for willow-bot's one script, whose code was rebuilt, not copied.

A header or an idea with a field no card has (`form:` for `from:`) is
refused, so a field spelt wrong is never read as one left out.

`tags` is optional: one tag of your own, lowercase words joined by -, for
finding it. The rest are worked out every time the list is written, never
stored, so they follow the card when it changes: whether it needs an
install, whether it goes online, and two topic words it shares with the
add-ons nearest it, found by [similar](stdlib/similar/). See what an add-on
gets with

    python adapters/stdlib/similar/similar.py tags NAME

Tags are for finding things, never a promise: what it needs and where it
goes are said from `needs` and `network`, whatever the tags say.

## Its promises, checked

`writes` and `network` are promises, and CI holds every add-on to them:

| Line | Values |
|---|---|
| `writes` | `nothing` (it only prints); `record` (it writes the record, through the kernel); `to` (it writes only where `--to` points: a mirror folder, or one file); or a file of this repo by name, such as `README.md`. Several are joined with commas. |
| `network` | `none`; `loopback` (this machine only); or what it reaches and why, such as `api.anthropic.com, to ask for suggestions`. |
| `version` | `MAJOR.MINOR.PATCH`: an idea is 0.0.N from 0.0.1, its first build 0.1.0, and each pull request that changes it steps it once, by the size of the change ([Releases](../CONTRIBUTING.md#releases)). `adapters/stdlib/ci/versions.py` holds the step. |
| `hands` | Only when it gives another program something that program may send on, such as an assistant's model: what it gives, and to whom, such as `the passages served for each prompt, to Claude Code's model`. Left off when it hands nothing; never `none`. |

`network` is what the add-on itself connects to, and the guard sees it.
`hands` is what it passes to a program that may send it on, which no guard
on this machine can follow: a hook's context, an MCP server's results, a
sampling request. The law asks that what leaves is said before it leaves
(III.5), and an add-on can't know where the program it hands to sends
things, so the card says what it hands and to whom, and installing it is
the person's yes. `readme.py check` refuses a card with no `hands` line
whose code writes a hook's `additionalContext`, a JSON-RPC reply, a
sampling request or an MCP SDK server, unless its reason for handing
nothing is written beside the check. A hook that hands text on through
plain standard output can't be told from its code; the stack in
`adapters/stdlib/stack/examples/hands.md` lists every place that might.

Three more hold for every add-on, whatever its card says: it never changes
an original (the folder given to `--from`, or a box's pile), never writes a
box but through the kernel, and never reads the key itself.

The add-ons' tests run under a guard, [ci/guard](stdlib/ci/guard/), loaded
into every Python process they start. It watches each file written, removed
or renamed, each read of the key, and each connection or name lookup, works
out whose code asked, and checks it against that add-on's card. A breach
stops the add-on and goes on a log, and a breach the add-on catches and
hides is still on the log; CI fails a run whose log isn't empty. The guard
sees what the tests run, so a promise is only as checked as the tests are
thorough.

## Adding an idea, or building one

Anyone can do either; [CONTRIBUTING.md](../CONTRIBUTING.md) says how. An idea is
an entry in [planned.json](planned.json) with the same fields as a card,
promises included, and a `kind` (`stdlib` or `deps`). Before adding one, see
what's near it:

    python adapters/stdlib/similar/similar.py near "your idea in a sentence"

Something near is extended or connected to, not added again; a new one
beside it only on the maintainer's word (CONTRIBUTING.md says how).

To build one, make its folder, write its card with the header (the same
promises, or changed in the open with the reason in the pull request), and
take its entry out of [planned.json](planned.json) in the same change, then
run

    python adapters/stdlib/readme/readme.py write

CI fails if the main README is behind the cards, if a name is both built and
planned, if two entries have the same line, if a folder is missing its card
or tests, or if an add-on breaks a promise while its tests run.
