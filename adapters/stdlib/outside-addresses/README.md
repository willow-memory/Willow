<!-- willow-addon
section: Trust and proof
line: Every outside address your pages load, link to or name, by file and line: what a page reaches for when someone opens it.
source: new
added: 2026-12-01
version: 0.1.1
writes: nothing
network: none
role: page
output: report
-->
# outside-addresses

What your pages reach for when someone opens them.

    python adapters/stdlib/outside-addresses/outside_addresses.py --box DIR [--allow HOST ...] [--json]
    python adapters/stdlib/outside-addresses/outside_addresses.py --from FOLDER [--allow HOST ...] [--json]

A page that is opened fetches things: a stylesheet, a script, a font, an
address its script calls. Each one tells another machine that the page was
opened, and a page that says "nothing leaves this computer" is only as true
as that list is short. This reads the pages in a folder (.html, .htm, .js,
.mjs, .css, .svg) and lists every address that isn't in the
folder, by file and line, as a report (the
[report contract](../ci/README.md#the-report-contract)), a group for each
way it is reached:

    outside-addresses: populated, 3 outside addresses in 2 of 5 files, to 2 hosts: cdn.example, fonts.example
    ## loads
      index.html:4   fonts.example  https://fonts.example/css2?family=Lora
      play.js:88     cdn.example    https://cdn.example/dice.js
    ## links
      index.html:30  cdn.example    https://cdn.example/about

| Group | What it is |
|---|---|
| loads | fetched when the page is opened or its script runs: a `src`, a stylesheet's `<link>`, a `srcset`, a `url()` or `@import`, a form's `action`, a `fetch`, an `XMLHttpRequest`, a `WebSocket`, an `import` |
| links | an `<a href>`: followed only when a person clicks it |
| names | written in the file some other way, in a string or in the text; whether the page ever fetches it, this can't say |

**A box, or a folder.** `--box` reads the pages of everything the box
reads: its folder, and each place it reads where it is kept, named as the
box names them (the place's name, a slash, the path). `--from` reads any
folder, a box or not.

**What counts.** An address with a host: `http`, `https`, `ws`, `wss` or
`ftp`, or one that starts with two slashes and a host. A place in the
folder, a `data:` or `blob:` address, `mailto:` and `tel:` aren't listed.
An XML namespace (`xmlns`, `createElementNS`) names a vocabulary and is
never fetched: it is counted, not listed.

**Hosts you expect.** `--allow HOST`, as often as you like, names a host
you mean the pages to use. Its addresses, and those of any host under it
(`--allow example.com` for `fonts.example.com`), are counted and not listed,
so what is left is what you didn't expect.

**What it gets wrong.** It reads what is written, and never opens a page or
goes online to find out:

- An address a script builds from pieces (`base + "/api"`) it can't see.
- A page loaded by a page it lists is not followed: the fonts a stylesheet
  pulls in come from wherever that stylesheet says, which isn't in your
  folder.
- A comment that starts with two slashes and a host with no space
  (two slashes, then cdn.example) is read as an address, under names.
- A link built in a script's string is a link only if its `<a` is in the
  2,000 characters before it.

`--json` gives the same report as one JSON object. It only reads, and
writes nothing.

Exit codes, the kernel's: 0 nothing outside, or only links and names
(empty, or populated); 42 a page loads from a host you didn't allow
(populated), and waits on you; 2 refused.

**Where it comes from:** [ref-check](../ref-check/)'s walk and its report,
turned round: ref-check checks the links that stay in your folder and
passes over the ones that leave, and those are the ones this lists. Built
for [Die-Namic](https://github.com/rudi193-cmd/die-namic-games)'s pages,
which say they keep nothing, before they are put where a family opens them.

**Never:** opens a page, goes online, follows an address, or writes
anything.
