<!-- willow-addon
section: Reading more kinds of files
line: Saved web pages, .html and .mhtml, as their readable text, with the address they came from.
source: new
added: 2026-10-24
version: 0.2.2
writes: to
network: none
role: reads
reads: .html, .htm, .mhtml, .mht
uses: clauses, json-paths
-->
# web-pages

Saved web pages as their readable text, with the address they came from.

    python adapters/stdlib/web-pages/web_pages.py mirror --from FOLDER --to MIRROR [--body-only] [--data]
    python kernel.py init --box BOX --pile MIRROR --key KEY

A link to a file outside FOLDER is named on stderr, counted as skipped and never read;
a link that stays inside is read as the file it comes to.

The kernel reads a web page as the words it shows, but a page saved from a
browser is often one long line of markup, so its paragraphs run together,
and an .mhtml is a whole message of parts the kernel doesn't open. For each
.html, .htm, .mhtml or .mht under FOLDER this writes
`MIRROR/<same path>.txt`:

    address: https://example.org/terms

    Terms

    We keep data.

a first line saying where the page came from, then the page's blocks
(paragraphs, headings, list items), one paragraph each, so an answer lands
on the paragraph that says it.

A `<br>` ends a block too, as an address's or a name's lines want it to,
except on a page that ends twenty lines or more with one: that is a printed
report saved as a page, every printed line ended with a `<br>`, and its
lines are read as wrapped lines (a short line ends a paragraph unless the
next goes on in lower case), one sentence a line. A sentence that ran over
a printed line's end is then one passage, not two.

**Where it came from** is the first of: the `saved from url=` note a
browser writes into an .html it saves (Internet Explorer's Mark of the Web),
except `about:internet`, which marks a zone, not an address; an .mhtml's
`Snapshot-Content-Location`, or its page's `Content-Location`; the page's
canonical link; its `og:url`. A page that says none of these gets
`address: not in the file`, never a guess.

**Menus, with `--body-only`:** a county's page opens with its whole menu
(Departments, Courthouse, Assessor and the rest), and every one of those
words then answers a question about the county. With `--body-only` a page's
menus are left out: any nav, footer or aside element, and any element whose
role says navigation, contentinfo or complementary, with everything inside
it. Without the flag nothing is left out, and the same folder gives the same
bytes as before. A header is kept, since an article's title is often in one,
and so is an element that never closes: what the rule cannot cut cleanly
stays in. On seven saved pages about a Nebraska county, the county's own page
went from 647 words to 174, the menu gone and its history facts kept; the
other five that had menus lost between 39 and 568 words, and one with no menu markup came
out the same.

**The data a page keeps in its scripts, with `--data`.** A site's pages
often carry their records in a script, not in the words they show: a list
of rallies the page draws its table from, a catalog's items. With `--data`,
each is written beside the page's text: a `<script type="application/json">`
(or `application/ld+json`), named by its id, and an assignment in a script
(`window._RALLY_DATA = [...]`, `const ITEMS = {...}`), named by what it is
assigned to, as `MIRROR/<same path>.<name>.txt`:

    data: window._RALLY_DATA, in the page's scripts

    [1155]
    Pharaohs 30th Anniversary
    2023
    pharaohs-30th-anniversary
    Hosted by Ogden, Utah, organized by Fat Bastard and Just the Tiph.

one record a passage, written by the [json-paths](../json-paths/) add-on's
own `convert`, so a page's data reads the way a .json file does. Nothing is
run: only a value that reads as JSON exactly as written is taken, so a
script's loose objects (`{id: 7, title: 'x'}`) are left, and so is an empty
array or object. A script with a `src` has no body here to read. Without
the flag, nothing of the scripts is written and the same folder gives the
same bytes as before. Built for NASA, the North America Scootering Archive
in the SAFE App Store, whose rally pages hold 1,158 rallies and their
hand-written history in a script, and showed none of it.

**Its charset:** UTF-8, or the one the page's own `<meta charset>` names
in its first 4,096 bytes. An .mhtml's page is read in the charset its part
names, else the same way: Chrome names none on the part, only in the page.

**The reader contract** (shared with every file reader): hidden files and
folders are skipped; nothing is written inside FOLDER; the mirror and the
folder can't be inside each other; the same folder gives the same bytes; a
page it can't read is skipped and counted.

**What it was built for:** the three news reports of
[demo/google-privacy-2026-10-16](../../../demo/google-privacy-2026-10-16/),
saved as fetched: each came out as its own paragraphs (220, 336 and 349 of
them), under the address its canonical link gives.

**Which browser saved it:** Chrome and Edge save .mhtml; Firefox saves
only .html, without a saved-from note, so a page Firefox saved gets its
address from the page's canonical link or og:url, if it has one. A "complete"
save puts the page's files in a folder beside it; an .html there (a frame)
is read as a page of its own.

**Can't:** run a page's scripts, so text a page only draws with JavaScript
isn't there, beyond the JSON `--data` reads as written; or keep a page's
pictures. A page's menus and footers come out
as paragraphs too unless `--body-only` leaves them out; that rule reads the
page's own markup, so a menu a page draws from a plain div with no role
stays, and so does a "Skip to content" link.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.

**Exit codes:** 0 wrote at least one file; 42 nothing to read; 2 refused.

**Uses:** the clauses add-on's `blocks_of_html` and `inside`, which read a
page's blocks the kernel's way; the json-paths add-on's `convert` and
`parts`, for a page's data; the kernel's exit codes; Python's `email`
package for .mhtml.

**Never:** writes inside your folder, changes an original, or goes online.
