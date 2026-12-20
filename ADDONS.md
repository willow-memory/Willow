# Add-ons

Everything below is an add-on: a folder beside the kernel that uses it and
never changes it. Some are built and tested; the rest are planned, and each
one's line says what it will do. This section is generated from the add-ons'
own cards by [adapters/stdlib/readme](adapters/stdlib/readme/), so an idea
becomes a built add-on only when it exists, and CI fails if this page falls
behind.
The list is open: anyone can add an idea, and anyone can build one from it.
[CONTRIBUTING.md](CONTRIBUTING.md) says how.

**How to read it:** a linked name is built; *(idea)* is not yet. What an
add-on needs installed, with its licence, and where it goes online are said in
words: the kernel itself never goes online. *bot* is rebuilt from
[willow-bot's one script](https://github.com/willow-memory/willow-bot), *box* is built from what the kernel already has, *new* is new.
Each carries up to five tags, worked out from the cards every time this page
is written: `no-install` or `needs-install`; `offline`, `this-machine` or
`online`; two topic words it shares with the add-ons nearest it; and the one
tag its author chose, if any. *near* names the three add-ons closest to it.

<!-- willow:pools -->
`█████████████░░░░░░░` **416 of 637 built** · 574 need no install · 63 need one

| Section | Built | Ideas | No install | Needs one |
|---|---|---|---|---|
| Reading more kinds of files | 102 | 41 | 133 | 10 |
| Finding things | 46 | 20 | 56 | 10 |
| Your own words | 26 | 7 | 30 | 3 |
| Keeping track | 46 | 19 | 63 | 2 |
| Trust and proof | 41 | 31 | 63 | 9 |
| Privacy and safety | 15 | 5 | 18 | 2 |
| Assistants | 53 | 23 | 68 | 8 |
| Ways to use it | 32 | 20 | 44 | 8 |
| Play | 29 | 31 | 54 | 6 |
| For maintainers | 26 | 24 | 45 | 5 |
<!-- /willow:pools -->

## Languages

A language pack takes one language's common words out of a question before
the kernel's `bite`, as the kernel already does for English. A pack is mostly
its list: someone who speaks the language can add one without much Python.
[CONTRIBUTING.md](CONTRIBUTING.md#pick-one-up) says how.

<!-- willow:languages -->
**13 built, 3 planned**, beside English, which the kernel has built in.

| Code | Pack | What it does |
|---|---|---|
| `ar` | [words-ar](adapters/stdlib/words-ar/) | Arabic common words ("في", "من", "على"). |
| `cy` | [words-cy](adapters/stdlib/words-cy/) | Welsh common words ("a", "y", "yn"). |
| `de` | [words-de](adapters/stdlib/words-de/) | German common words, so questions aren't matched on "der" and "und". |
| `es` | [words-es](adapters/stdlib/words-es/) | Spanish common words ("el", "y"). |
| `fr` | [words-fr](adapters/stdlib/words-fr/) | French common words ("le", "et"). |
| `hi` | words-hi *(idea)* | Hindi common words ('और', 'है'). |
| `it` | [words-it](adapters/stdlib/words-it/) | Italian common words ("il", "e"). |
| `ja` | words-ja *(idea)* | Japanese, which has no spaces: a small segmenter of its own and a common-words list. |
| `nl` | [words-nl](adapters/stdlib/words-nl/) | Dutch common words ("de", "en"). |
| `pl` | [words-pl](adapters/stdlib/words-pl/) | Polish common words ('i', 'w'). |
| `pt` | [words-pt](adapters/stdlib/words-pt/) | Portuguese common words ("o", "e"). |
| `ru` | [words-ru](adapters/stdlib/words-ru/) | Russian common words ("и", "в", "на"). |
| `sv` | [words-sv](adapters/stdlib/words-sv/) | Swedish common words ('och', 'att'). |
| `tlh` | [words-tlh](adapters/stdlib/words-tlh/) | Klingon common words ("'ej", "nuq"). |
| `tr` | [words-tr](adapters/stdlib/words-tr/) | Turkish common words ("ve", "bir"). |
| `zh` | words-zh *(idea)* | Chinese, which has no spaces: words found by a small segmenter of its own, and a common-words list. |
<!-- /willow:languages -->

## Newest

<!-- willow:newest -->
- 2026-12-12 · [**fuse-judge**](adapters/deps/fuse-judge/) \
  Finds passages by word match and a small embedding model together, and says nothing when a reading model scores the best too low.
- 2026-12-08 · [**which-event**](adapters/stdlib/which-event/) \
  Which event on record each photo or clip is from: the one that day, near where it was taken, every match cited.
- 2026-12-08 · [**things-ask**](adapters/stdlib/things-ask/) \
  A model on this machine suggests if a name after 's ("Pat's Helen", "Mom's Weiler") is a person or a thing, citing the line, for your seal.
- 2026-12-08 · [**hosted-by**](adapters/stdlib/hosted-by/) \
  Which club or group put on an event on record, in a member's own word or its name: each group's events, and series still to say.
- 2026-12-06 · [**videos**](adapters/stdlib/videos/) \
  When and where each video clip was recorded, and how long it runs, as dated lines.
<!-- /willow:newest -->

## Add-on of the week

<!-- willow:pick week=2026-W51 -->
**[typosquat](adapters/stdlib/typosquat/)** \
Dependency names a letter off from a popular one (reqeusts, lodahs), checked against a list of top packages you downloaded.

*Drawn for 2026-W51: SHA-256 of "willow add-on of the week 2026-W51", modulo the 416 built add-ons in name order.*
<!-- /willow:pick -->

<!-- willow:list -->
**Contents:** [Reading more kinds of files](#reading-more-kinds-of-files) · [Finding things](#finding-things) · [Your own words](#your-own-words) ·
[Keeping track](#keeping-track) · [Trust and proof](#trust-and-proof) · [Privacy and safety](#privacy-and-safety) · [Assistants](#assistants) ·
[Ways to use it](#ways-to-use-it) · [Play](#play) · [For maintainers](#for-maintainers)

## Reading more kinds of files

Each writes plain text into a mirror folder the kernel searches, so your originals are never touched.

### Documents and office files, a to n

- <a id="asciidoc"></a>[**asciidoc**](adapters/stdlib/asciidoc/) \
  AsciiDoc documents as the text they show, line for line, markup taken off, cited by the file's own lines. \
  *new* `no-install` `offline` `markup` `documents` · near: org, markdown, latex
- <a id="bibtex"></a>[**bibtex**](adapters/stdlib/bibtex/) \
  .bib files: each reference as a passage, so you can ask which paper said it and get its key. \
  *new* `no-install` `offline` `reference` · near: ris, equations, code-comments
- <a id="books"></a>[**books**](adapters/stdlib/books/) \
  Kindle "My Clippings.txt" highlights and .epub text. \
  *new* `no-install` `offline` `highlights` `book` · near: almanac, oakenscroll, text
- <a id="clauses"></a>[**clauses**](adapters/stdlib/clauses/) \
  A policy, contract or terms as one sentence a passage, so an answer lands on its clause; and what changed between two versions, by sentence. \
  *new* `no-install` `offline` `policies` · near: videos, web-pages, photos
- <a id="equations"></a>[**equations**](adapters/stdlib/equations/) \
  Each displayed equation in LaTeX sources as a passage of its own, with the sentences around it and its label, cited by the .tex file's line. \
  *new* `no-install` `offline` `latex` `sources` · near: latex, notation, code-comments
- <a id="latex"></a>[**latex**](adapters/stdlib/latex/) \
  LaTeX sources as plain prose, commands stripped, cited by the .tex file's own lines. \
  *new* `no-install` `offline` `latex` `prose` · near: equations, org, asciidoc
- <a id="man-pages"></a>[**man-pages**](adapters/stdlib/man-pages/) \
  The man pages installed on this machine as plain text, so you can ask your own system's docs. \
  *new* `no-install` `offline` · near: rtf, notion, books
- <a id="markdown"></a>[**markdown**](adapters/stdlib/markdown/) \
  Any Markdown file as the text it shows, with no word the file doesn't hold; a long one-line paragraph broken so the kernel reads it all. \
  *new* `no-install` `offline` `documents` · near: asciidoc, rtf, rst
- <a id="mediawiki"></a>[**mediawiki**](adapters/stdlib/mediawiki/) \
  A MediaWiki XML dump: each page's latest text, with its title and when it changed. \
  *new* `no-install` `offline` `title` `xml` · near: notion, warc, jira
- <a id="notation"></a>[**notation**](adapters/stdlib/notation/) \
  Each displayed LaTeX equation with the words its paper gives its symbols ("where η is the packing fraction"), so words find the equation. \
  Uses equations. *new* `no-install` `offline` `latex` `equation` · near: equations, latex, bibtex

#### Documents and office files, o to z

- <a id="ocr"></a>[**ocr**](adapters/deps/ocr/) \
  Text out of photos of letters and scanned PDFs. \
  Needs Pillow and pypdf, and the tesseract program, run not linked; MIT-CMU, BSD-3-Clause, Apache-2.0. *new* `needs-install` `offline` `pdf` `photos` · near:
  pdf, photos, sheets
- <a id="office"></a>[**office**](adapters/stdlib/office/) \
  .docx, .odt, .pptx, .xlsx and .ods, which are all zipped XML. \
  *new* `no-install` `offline` `office` `turns` · near: calendar, mail, text
- <a id="pdf"></a>[**pdf**](adapters/deps/pdf/) \
  Text out of PDFs. \
  Needs pypdf; BSD-3-Clause. *new* `needs-install` `offline` `pdf` · near: ocr, photos, sheets
- <a id="ris"></a>[**ris**](adapters/stdlib/ris/) \
  RIS citation exports from EndNote, Zotero, Mendeley and the journal databases: each reference as a passage that opens with its citation. \
  *new* `no-install` `offline` `zotero` `citation` · near: zotero, bibtex, day-one
- <a id="rst"></a>[**rst**](adapters/stdlib/rst/) \
  reStructuredText files as plain prose, line for line, with directives, roles, links and tables read. \
  *new* `no-install` `offline` `prose` `link` · near: asciidoc, latex, rtf
- <a id="rtf"></a>[**rtf**](adapters/stdlib/rtf/) \
  RTF documents as plain text. \
  *new* `no-install` `offline` `documents` · near: asciidoc, markdown, rst
- <a id="screenplay"></a>[**screenplay**](adapters/stdlib/screenplay/) \
  Fountain and Final Draft scripts: scenes, characters and lines, cited by scene. \
  *new* `no-install` `offline` · near: code-comments, bibtex, jupyter
- <a id="sheets"></a>[**sheets**](adapters/deps/sheets/) \
  Spreadsheets with formulas and formatting kept, beyond what the office add-on reads. \
  Needs openpyxl; MIT. *new* `needs-install` `offline` · near: pdf, photos, ocr
- <a id="text"></a>[**text**](adapters/stdlib/text/) \
  Plain-text files the kernel leaves out (UTF-16, an old code page, over 1 MB, lines past 500 characters) as UTF-8 it reads, line for line. \
  *new* `no-install` `offline` · near: mail, calendar, books
- <a id="zotero"></a>[**zotero**](adapters/stdlib/zotero/) \
  Your Zotero library, from a copy of zotero.sqlite: items, notes and PDF annotations, each with its citation. \
  *new* `no-install` `offline` `zotero` `annotations` · near: ris, readwise, evernote

### Mail and chat

- <a id="apple-mail"></a>[**apple-mail**](adapters/stdlib/apple-mail/) \
  Apple Mail's .emlx messages, read as the mail add-on reads an .eml. \
  Uses mail. *new* `no-install` `offline` `eml` `mail` · near: mail, text, calendar
- <a id="chats"></a>[**chats**](adapters/stdlib/chats/) \
  WhatsApp and Telegram exports, one dated line per message. \
  *new* `no-install` `offline` `messages` `chats` · near: sms, matrix, slack
- <a id="discord"></a>[**discord**](adapters/stdlib/discord/) \
  Discord's data package: your messages, one dated line each, by server and channel. \
  *new* `no-install` `offline` `messages` `channel` · near: slack, irc, matrix
- <a id="irc"></a>[**irc**](adapters/stdlib/irc/) \
  IRC logs from WeeChat, irssi or ZNC, one dated line per message, by network and channel. \
  *new* `no-install` `offline` `messages` `channel` · near: slack, matrix, chats
- <a id="linkedin"></a>[**linkedin**](adapters/stdlib/linkedin/) \
  LinkedIn's data export: messages, posts and connections as dated lines. \
  *new* `no-install` `offline` `posts` `messages` · near: reddit, meta-archive, discord
- <a id="mail"></a>[**mail**](adapters/stdlib/mail/) \
  .eml and .mbox files, with sender, date and subject kept. \
  *new* `no-install` `offline` `eml` `mail` · near: apple-mail, text, office
- <a id="mastodon"></a>[**mastodon**](adapters/stdlib/mastodon/) \
  A Mastodon or Pixelfed account archive's outbox.json: your posts as dated lines. \
  *new* `no-install` `offline` `posts` `archive` · near: x-archive, meta-archive, linkedin
- <a id="matrix"></a>[**matrix**](adapters/stdlib/matrix/) \
  Element's room export, JSON or HTML: one dated line per message in each Matrix room. \
  *new* `no-install` `offline` `messages` `html` · near: slack, chats, irc
- <a id="meta-archive"></a>[**meta-archive**](adapters/stdlib/meta-archive/) \
  Facebook and Instagram's Download Your Information files: posts, comments and messages as dated lines. \
  *new* `no-install` `offline` `posts` `archive` · near: x-archive, linkedin, meta-insights
- <a id="reddit"></a>[**reddit**](adapters/stdlib/reddit/) \
  Reddit's data export: your posts, comments and saved items as dated lines. \
  *new* `no-install` `offline` `posts` `data` · near: linkedin, meta-archive, mastodon
- <a id="slack"></a>[**slack**](adapters/stdlib/slack/) \
  Slack's export zip: one dated line per message, with channel and author. \
  *new* `no-install` `offline` `messages` `channel` · near: irc, matrix, chats
- <a id="sms"></a>[**sms**](adapters/stdlib/sms/) \
  Phone text messages, from an Android SMS backup or an iPhone backup's copy, one dated line per message. \
  *new* `no-install` `offline` `messages` `backup` · near: chats, slack, irc
- <a id="x-archive"></a>[**x-archive**](adapters/stdlib/x-archive/) \
  An X (Twitter) archive: your posts, replies and DMs as dated lines. \
  *new* `no-install` `offline` `posts` `messages` · near: meta-archive, mastodon, linkedin

### Notes, journals and saved pages, b to o

- <a id="bookmarks"></a>[**bookmarks**](adapters/stdlib/bookmarks/) \
  Browser bookmarks (HTML export, Firefox JSON) and history, read from a copy of its SQLite file. \
  *new* `no-install` `offline` `json` `html` · near: codebase-memory, nestor, wallabag
- <a id="day-one"></a>[**day-one**](adapters/stdlib/day-one/) \
  Day One's JSON export: each journal entry as a dated passage, with its place and weather. \
  *new* `no-install` `offline` `json` · near: chats, gh-json, karakeep
- <a id="evernote"></a>[**evernote**](adapters/stdlib/evernote/) \
  Evernote's .enex files: each note as plain text with its notebook, tags and dates. \
  *new* `no-install` `offline` `tags` · near: joplin, karakeep, wallabag
- <a id="google-keep"></a>[**google-keep**](adapters/stdlib/google-keep/) \
  Google Keep from Takeout: notes, lists and labels as dated passages. \
  *new* `no-install` `offline` `google` `takeout` · near: takeout, location-history, day-one
- <a id="joplin"></a>[**joplin**](adapters/stdlib/joplin/) \
  Joplin's .jex export, read without unpacking it: each note as plain text with its title and dates. \
  *new* `no-install` `offline` `unpacking` `title` · near: evernote, warc, apple-notes
- <a id="jrnl"></a>[**jrnl**](adapters/stdlib/jrnl/) \
  jrnl journals: each [YYYY-MM-DD HH:MM] entry as a dated passage. \
  *new* `no-install` `offline` `journal` `entry` · near: shell-history, outdated, day-one
- <a id="karakeep"></a>[**karakeep**](adapters/stdlib/karakeep/) \
  Karakeep's JSON export: bookmarks, notes and tags as plain text. \
  *new* `no-install` `offline` `tags` `json` · near: wallabag, evernote, joplin
- <a id="notes"></a>[**notes**](adapters/stdlib/notes/) \
  Obsidian and Logseq vaults, with [[links]] and #tags kept and backlinks listed. \
  *new* `no-install` `offline` `tags` · near: calendar, karakeep, evernote
- <a id="notion"></a>[**notion**](adapters/stdlib/notion/) \
  Notion's export zip, Markdown and CSV, as plain text with each page's title and path. \
  *new* `no-install` `offline` `title` `zip` · near: mediawiki, slack, joplin
- <a id="opml"></a>[**opml**](adapters/stdlib/opml/) \
  OPML feed and podcast lists, a line per feed under its folder, and outliner exports as indented items with their notes. \
  *new* `no-install` `offline` `feed` `listed` · near: rss-out, notes, slack

#### Notes, journals and saved pages, o to w

- <a id="org"></a>[**org**](adapters/stdlib/org/) \
  Org-mode files as plain lines, Org's markup taken off and each outline entry its own passage, cited by the .org file's own lines. \
  *new* `no-install` `offline` `markup` `entry` · near: asciidoc, latex, json-paths
- <a id="pocket"></a>[**pocket**](adapters/stdlib/pocket/) \
  Pocket's export, the HTML and CSV in its zip, as one dated line per saved article, now that Pocket is gone. \
  *new* `no-install` `offline` `html` `article` · near: slack, matrix, instapaper
- <a id="readwise"></a>[**readwise**](adapters/stdlib/readwise/) \
  Readwise's highlights export: every highlight with its book or article, and your note on it. \
  *new* `no-install` `offline` `book` `highlights` · near: wallabag, books, goodreads
- <a id="shortcuts"></a>[**shortcuts**](adapters/stdlib/shortcuts/) \
  Link files dragged to a desktop or folder (.url, .webloc, .desktop) as their title and the address they hold. \
  *new* `no-install` `offline` `title` `link` · near: bookmarks, notes, musicxml
- <a id="snapshot"></a>[**snapshot**](adapters/stdlib/snapshot/) \
  A web page or data file fetched once into a folder, as it came, with its address, the time and its SHA-256, so later answers cite the copy. \
  Goes online: the address you give, fetched once. *bot* `no-install` `online` `snapshot` `address` `sources` · near: web-pages, webarchive, clauses
- <a id="trello"></a>[**trello**](adapters/stdlib/trello/) \
  A Trello board's JSON export: cards, checklists and comments, by list. \
  *new* `no-install` `offline` `comments` `json` · near: karakeep, day-one, reddit
- <a id="wallabag"></a>[**wallabag**](adapters/stdlib/wallabag/) \
  wallabag's JSON or HTML export: saved entries as plain text, with their tags. \
  *new* `no-install` `offline` `html` `article` · near: karakeep, readwise, evernote
- <a id="warc"></a>[**warc**](adapters/stdlib/warc/) \
  WARC web archives (Webrecorder, Heritrix, the Internet Archive) read without unpacking: each page's text with its address and capture time. \
  *new* `no-install` `offline` `address` `unpacking` · near: joplin, web-pages, webarchive
- <a id="web-pages"></a>[**web-pages**](adapters/stdlib/web-pages/) \
  Saved web pages, .html and .mhtml, as their readable text, with the address they came from. \
  Uses clauses, json-paths. *new* `no-install` `offline` `address` `readable` · near: webarchive, snapshot, pdf
- <a id="webarchive"></a>[**webarchive**](adapters/stdlib/webarchive/) \
  Pages Safari saved as .webarchive, as their readable text with the address they came from, and their frames' text after them. \
  Uses web-pages. *new* `no-install` `offline` `address` `readable` · near: web-pages, snapshot, photos

### Exports from apps and services

- <a id="almanac"></a>[**almanac**](adapters/stdlib/almanac/) \
  An Almanac's catalog.json: each public dataset's description and source as passages, with when its link was last checked. \
  *new* `no-install` `offline` `almanac` `link` · near: oakenscroll, almanac-keep, books
- <a id="almanac-keep"></a>[**almanac-keep**](adapters/stdlib/almanac-keep/) \
  An Almanac entry's best permitted copy, from the publisher or its ranked recovery list, fetched into your folder with its SHA-256. \
  Uses snapshot. Goes online: the copy's address, fetched once. *new* `no-install` `online` `sha` `copy` · near: almanac, snapshot, copy-in
- <a id="bank"></a>[**bank**](adapters/stdlib/bank/) \
  Bank CSV and OFX statements as dated lines, with spending by month. \
  *new* `no-install` `offline` · near: mastodon, discord, linkedin
- <a id="calendar"></a>[**calendar**](adapters/stdlib/calendar/) \
  .ics events and .vcf contacts as dated lines. \
  *new* `no-install` `offline` · near: chats, sms, office
- <a id="family-tree"></a>[**family-tree**](adapters/stdlib/family-tree/) \
  Family trees from GEDCOM files: who was born where and when, and which record says so. \
  *new* `no-install` `offline` · near: places, bibtex, code-comments
- <a id="goodreads"></a>[**goodreads**](adapters/stdlib/goodreads/) \
  Goodreads and StoryGraph exports: the books you've read, when, and what you thought of them. \
  *new* `no-install` `offline` `title` `book` · near: letterboxd, slack, musicxml
- <a id="health"></a>[**health**](adapters/stdlib/health/) \
  Apple Health and Google Fit exports as daily numbers the readings add-on can trend. \
  *new* `no-install` `offline` `google` `trend` · near: home-sensors, apple-mail, sheets
- <a id="home-sensors"></a>[**home-sensors**](adapters/stdlib/home-sensors/) \
  Home Assistant's history export: sensor readings as dated numbers the readings add-on can trend. \
  *new* `no-install` `offline` `history` `trend` · near: health, location-history, sheets
- <a id="letterboxd"></a>[**letterboxd**](adapters/stdlib/letterboxd/) \
  Letterboxd's export: the films you've watched, your ratings and reviews, as dated lines. \
  *new* `no-install` `offline` · near: goodreads, takeout, musicxml
- <a id="listening"></a>[**listening**](adapters/stdlib/listening/) \
  Spotify's data download: what you listened to, by day, so you can ask what was on that summer. \
  *new* `no-install` `offline` `data` `download` · near: discord, linkedin, reddit
- <a id="location-history"></a>[**location-history**](adapters/stdlib/location-history/) \
  Google Maps Timeline and other location exports: where you were, by day. \
  *new* `no-install` `offline` `google` `history` · near: google-keep, orders, slack
- <a id="oakenscroll"></a>[**oakenscroll**](adapters/stdlib/oakenscroll/) \
  Oakenscroll's Office prediction ledger as dated passages you can ask: what you believed, how sure you were, and how it turned out. \
  *new* `no-install` `offline` `office` · near: almanac, jeles, books
- <a id="orders"></a>[**orders**](adapters/stdlib/orders/) \
  Amazon's order history and other shops' CSV exports: what you bought, when, and for how much. \
  *new* `no-install` `offline` `csv` `history` · near: location-history, reddit, bank
- <a id="pgn"></a>[**pgn**](adapters/stdlib/pgn/) \
  Chess games from PGN files: players, dates, openings and your annotations. \
  *new* `no-install` `offline` `annotations` · near: letterboxd, bibtex, matrix
- <a id="places"></a>[**places**](adapters/stdlib/places/) \
  KML and GeoJSON files: each place's name, note and coordinates as a passage. \
  *new* `no-install` `offline` · near: place-names, sarif, readwise
- <a id="strava"></a>[**strava**](adapters/stdlib/strava/) \
  Strava's export and GPX files: each run, ride and walk as a dated line with its distance and time. \
  *new* `no-install` `offline` · near: takeout, chats, slack
- <a id="takeout"></a>[**takeout**](adapters/stdlib/takeout/) \
  Google Takeout's My Activity and YouTube history, JSON or HTML, as dated lines. \
  *new* `no-install` `offline` `html` `json` · near: matrix, discord, chats

### Code and data, a to g

- <a id="agent-transcript"></a>[**agent-transcript**](adapters/stdlib/agent-transcript/) \
  Claude Code, Codex, Gemini CLI, Cursor and Copilot session files as plain text, each turn numbered, so you can ask what an agent was told. \
  *new* `no-install` `offline` `gemini` `claude` · near: cursor-chats, instruction-files, hook-elsewhere
- <a id="ai-code-tracking"></a>[**ai-code-tracking**](adapters/stdlib/ai-code-tracking/) \
  Which code Cursor's AI wrote, from its tracking database: each scored commit and conversation, and lines by tab, composer and human. \
  *new* `no-install` `offline` `track` `cursor` · near: musicxml, hurdat2, sarif
- <a id="build-logs"></a>[**build-logs**](adapters/stdlib/build-logs/) \
  CI run logs you downloaded (GitHub Actions, GitLab CI, Forgejo Actions): each failing step as a passage. \
  *new* `no-install` `offline` `log` `fails` · near: ci-why, logs, irc
- <a id="call-graph"></a>[**call-graph**](adapters/stdlib/call-graph/) \
  Your Python code as a call graph, read with no install: each function, its signature, what it calls and what calls it, by file and line. \
  *new* `no-install` `offline` `codebase` `function` · near: codebase-memory, sigmap, code-comments
- <a id="code-comments"></a>[**code-comments**](adapters/stdlib/code-comments/) \
  A codebase's comments and docstrings as passages, cited by file and line. \
  *new* `no-install` `offline` `codebase` `sources` · near: codebase-memory, asciidoc, latex
- <a id="codebase-memory"></a>[**codebase-memory**](adapters/stdlib/codebase-memory/) \
  codebase-memory-mcp's code graph, read from a copy of its SQLite file: each function, what calls it, and its file and line. \
  *new* `no-install` `offline` `codebase` `sqlite` · near: bookmarks, nestor, code-comments
- <a id="corpus-lens"></a>[**corpus-lens**](adapters/stdlib/corpus-lens/) \
  corpus-lens's process reports on your own sessions with agents, as passages: where your intent arrives, who writes the code. \
  *new* `no-install` `offline` `agent` `session` · near: agent-transcript, session-cost, sarif
- <a id="csv-rows"></a>[**csv-rows**](adapters/stdlib/csv-rows/) \
  CSV and TSV tables as one passage per row, the header row kept once as the first. \
  *new* `no-install` `offline` `csv` `log` · near: json-paths, google-keep, hurdat2
- <a id="cursor-chats"></a>[**cursor-chats**](adapters/stdlib/cursor-chats/) \
  Cursor agent chats, each kept in its own SQLite database, as plain text with each turn numbered, so you can ask what the agent was told. \
  *new* `no-install` `offline` `told` `cursor` · near: agent-transcript, notion, rtf
- <a id="dotfiles"></a>[**dotfiles**](adapters/stdlib/dotfiles/) \
  Your dotfiles as passages: which file sets what, for 'where did I set my editor?' \
  *new* `no-install` `offline` · near: org, json-paths, latex
- <a id="gh-json"></a>[**gh-json**](adapters/stdlib/gh-json/) \
  What gh prints with --json, or GitHub's API answers (issues, pull requests, runs), saved to a file and read as dated passages. \
  *new* `no-install` `offline` `issues` `pull` · near: github-archive, goodreads, jira
- <a id="git-history"></a>[**git-history**](adapters/stdlib/git-history/) \
  Commit messages and diffs as a dated pile: "when did we change the retry limit?" \
  *new* `no-install` `offline` `history` `messages` · near: clauses, discord, linkedin

#### Code and data, h to s

- <a id="hurdat2"></a>[**hurdat2**](adapters/stdlib/hurdat2/) \
  NOAA's hurricane track file (HURDAT2) with each storm's name and id on every track row, so 'Maria' finds Maria's rows. \
  *new* `no-install` `offline` `track` · near: csv-rows, ai-code-tracking, notion
- <a id="jira"></a>[**jira**](adapters/stdlib/jira/) \
  Jira's issue export, CSV or XML: each issue, comment and status change as dated passages. \
  *new* `no-install` `offline` `comments` `xml` · near: mediawiki, linkedin, day-one
- <a id="json-paths"></a>[**json-paths**](adapters/stdlib/json-paths/) \
  Any JSON or JSON Lines file as plain lines, one passage per record, each value beside its key. \
  *new* `no-install` `offline` `value` `key` · near: org, csv-rows, rst
- <a id="jupyter"></a>[**jupyter**](adapters/stdlib/jupyter/) \
  Jupyter notebooks: Markdown cells, code and text outputs as passages, cited by cell. \
  *new* `no-install` `offline` `markdown` `notebook` · near: code-comments, evernote, joplin
- <a id="lockfiles"></a>[**lockfiles**](adapters/stdlib/lockfiles/) \
  Lockfiles as passages (package-lock.json, pnpm-lock.yaml, poetry.lock, uv.lock, Cargo.lock, go.sum): each package and its locked version. \
  *new* `no-install` `offline` `json` `version` · near: sbom, unpinned, discord
- <a id="logs"></a>[**logs**](adapters/stdlib/logs/) \
  System and app logs (syslog, journald's export, nginx): each line dated, so you can ask when it started. \
  *new* `no-install` `offline` `messages` `log` · near: discord, linkedin, irc
- <a id="manifests"></a>[**manifests**](adapters/deps/manifests/) \
  Docker Compose and Kubernetes YAML: each service, image, port and volume as a passage. \
  Needs PyYAML; MIT. *new* `needs-install` `offline` · near: photos, pdf, ocr
- <a id="parallel-read"></a>[**parallel-read**](adapters/stdlib/parallel-read/) \
  A reader run over several folders at once, across every CPU core, so a big mirror of many sources builds in a fraction of the time. \
  *new* `no-install` `offline` `core` `mail` · near: fast-tests, test-shards, index-cache
- <a id="sarif"></a>[**sarif**](adapters/stdlib/sarif/) \
  SARIF reports from code scanners such as CodeQL and Semgrep: each finding as a passage with its rule and place. \
  *new* `no-install` `offline` `reports` · near: code-comments, places, codebase-memory
- <a id="sbom"></a>[**sbom**](adapters/stdlib/sbom/) \
  SBOMs in SPDX or CycloneDX JSON: each component, its version and licence, as passages. \
  *new* `no-install` `offline` `json` `version` · near: lockfiles, day-one, gh-json
- <a id="shell-history"></a>[**shell-history**](adapters/stdlib/shell-history/) \
  Your bash, zsh and fish history: what you ran, and when the shell recorded it. \
  *new* `no-install` `offline` `bash` `fish` · near: jrnl, subtitles, shell
- <a id="star-system"></a>[**star-system**](adapters/deps/star-system/) \
  A friend's star-system simulation (science_bitch) run deterministically: each body's Kepler period, and how well the run conserves momentum. \
  Needs numpy; BSD-3-Clause. *bot* `needs-install` `offline` · near: kart, wasm, static-search

### Media

- <a id="chordpro"></a>[**chordpro**](adapters/stdlib/chordpro/) \
  ChordPro song sheets: titles, lyrics and chords, so you can ask which song had that line. \
  *new* `no-install` `offline` `title` `lyrics` · near: musicxml, letterboxd, mediawiki
- <a id="musicxml"></a>[**musicxml**](adapters/stdlib/musicxml/) \
  MusicXML scores: titles, lyrics, tempo and performance markings as passages. \
  *new* `no-install` `offline` `title` `lyrics` · near: chordpro, goodreads, letterboxd
- <a id="photos"></a>[**photos**](adapters/deps/photos/) \
  When and where each photo was taken, as dated lines. \
  Needs Pillow; MIT-CMU. *new* `needs-install` `offline` `photos` · near: pdf, ocr, sheets
- <a id="subtitles"></a>[**subtitles**](adapters/stdlib/subtitles/) \
  Subtitle and transcript files (.vtt, .srt) as lines cited by timestamp, for podcasts and videos already transcribed. \
  *new* `no-install` `offline` `transcript` `transcribed` · near: transcripts, shell-history, turns
- <a id="transcripts"></a>[**transcripts**](adapters/deps/transcripts/) \
  Recordings transcribed on this machine into lines by time, a track per speaker when each had their own mic. \
  Needs faster-whisper and av (PyAV); MIT, BSD-3-Clause. A Whisper model folder you already have, in faster-whisper's form. *new* `needs-install` `offline`
  `transcribed` · near: pdf, photos, sheets
- <a id="turns"></a>[**turns**](adapters/stdlib/turns/) \
  An interview transcript's speaker turns (Interviewer:, Narrator:) as lines cited by speaker and time, the narrator's words apart. \
  *new* `no-install` `offline` `transcript` `speaker` · near: transcripts, office, interview-prep
- <a id="videos"></a>[**videos**](adapters/stdlib/videos/) \
  When and where each video clip was recorded, and how long it runs, as dated lines. \
  *new* `no-install` `offline` · near: photos, pdf, ocr

### Other readers


#### Other readers: ideas, not built yet, a to j

- <a id="apple-notes"></a>**apple-notes** (idea) \
  Apple Notes, read from a copy of its database: each note as plain text with its folder and dates. \
  *new* `no-install` `offline` `copy` `apple` · near: joplin, evernote, apple-mail
- <a id="archivebox"></a>**archivebox** (idea) \
  ArchiveBox snapshots: each saved page's text, with its URL and the date it was captured. \
  *new* `no-install` `offline` `snapshot` `saved` · near: warc, wayback, snapshot
- <a id="bluesky"></a>**bluesky** (idea) \
  A Bluesky repo.car export: your posts as dated lines, read by a small CAR and CBOR reader of its own. \
  *new* `no-install` `offline` `posts` · near: meta-insights, mastodon, umami-clicks
- <a id="canvas"></a>**canvas** (idea) \
  Canvas course exports: pages, assignments and discussions as passages. \
  *new* `no-install` `offline` `assignments` `course` · near: moodle, syllabus, google-classroom
- <a id="chat-dataset"></a>**chat-dataset** (idea) \
  Chat fine-tuning and evaluation sets in JSONL ({"messages": [...]}) as numbered turns, one example after another. \
  *new* `no-install` `offline` `chats` `messages` · near: cursor-chats, chats, agent-transcript
- <a id="confluence"></a>**confluence** (idea) \
  A Confluence space's HTML export as plain text, page by page. \
  *new* `no-install` `offline` `html` · near: wallabag, recipes, mediawiki
- <a id="forgejo-dump"></a>**forgejo-dump** (idea) \
  A Forgejo or Gitea dump, Codeberg's included: issues, pull requests and wiki pages as dated passages. \
  *new* `no-install` `offline` `issues` `request` · near: github-archive, forgejo, gh-json
- <a id="github-archive"></a>**github-archive** (idea) \
  Your GitHub account's data export: the issues, pull requests, reviews and comments you wrote, as dated passages with their links. \
  *new* `no-install` `offline` `issues` `request` · near: quote-review, contribute, forgejo-dump
- <a id="gitlab-export"></a>**gitlab-export** (idea) \
  A GitLab project export, read without unpacking it: its issues, merge requests and comments as dated passages. \
  *new* `no-install` `offline` `issues` `comments` · near: joplin, github-archive, google-classroom
- <a id="google-classroom"></a>**google-classroom** (idea) \
  Google Classroom from Takeout: assignments, announcements and comments as dated passages. \
  *new* `no-install` `offline` `comments` `takeout` · near: google-keep, gitlab-export, takeout
- <a id="homestead"></a>**homestead** (idea) \
  Homestead's exports from its law, ledger and health modules: records, deadlines and evidence as dated passages. \
  *new* `no-install` `offline` `health` `ledger` · near: gitlab-export, oakenscroll, github-archive
- <a id="instapaper"></a>**instapaper** (idea) \
  Instapaper's CSV and HTML export: saved articles and highlights as dated lines. \
  *new* `no-install` `offline` `html` `saved` · near: pocket, wallabag, readwise
- <a id="journiv"></a>**journiv** (idea) \
  Journiv journal entries, with their moods, as dated lines, once its export format is settled. \
  *new* `no-install` `offline` `journal` `entry` · near: day-one, mood, jrnl

#### Other readers: ideas, not built yet, l to r

- <a id="lessons"></a>**lessons** (idea) \
  Lesson plans from the Emerging Rule community library, by grade and subject, as passages a teacher can ask. \
  *new* `no-install` `offline` `lesson` `plan` · near: my-lessons, lesson-time, support-plan
- <a id="linkedin-analytics"></a>**linkedin-analytics** (idea) \
  LinkedIn's analytics export: each post's impressions, reactions and comments as dated lines, kept past LinkedIn's 90 days. \
  Uses office. *new* `no-install` `offline` `posts` `comments` · near: linkedin, tiktok-studio, reddit-pro
- <a id="medical-records"></a>**medical-records** (idea) \
  Your health records as FHIR JSON or C-CDA XML: visits, results and prescriptions as dated lines. \
  *new* `no-install` `offline` `health` `json` · near: box-health, umami-clicks, takeout
- <a id="meta-insights"></a>**meta-insights** (idea) \
  Meta Business Suite's insights CSVs: Facebook and Instagram reach, views and engagement per post as dated lines. \
  *new* `no-install` `offline` `posts` `views` · near: meta-archive, reddit-pro, bluesky
- <a id="moodle"></a>**moodle** (idea) \
  Moodle course backups: pages, assignments, quizzes and forum posts as passages. \
  *new* `no-install` `offline` `assignments` `course` · near: canvas, syllabus, front-page
- <a id="music-library"></a>**music-library** (idea) \
  Your music files' tags (MP3, FLAC, M4A): artist, album, year and track, as lines. \
  *new* `no-install` `offline` `track` `year` · near: listening, ai-code-tracking, hurdat2
- <a id="package-docs"></a>**package-docs** (idea) \
  The READMEs and docs in packages you've installed (site-packages, node_modules, Cargo's cache), so you can ask your dependencies offline. \
  *new* `no-install` `offline` `install` `package` · near: install-scripts, unpinned, ci-cache
- <a id="page-data"></a>**page-data** (idea) \
  The data a saved web page keeps in its scripts (a chart's numbers, a table drawn in the browser), as passages with the page's address. \
  *new* `no-install` `offline` `web` `address` · near: web-pages, recipes, webarchive
- <a id="past-papers"></a>**past-papers** (idea) \
  Past exam papers and their mark schemes as passages: which year asked this, and what earned the marks. \
  *new* `no-install` `offline` `exam` `paper` · near: model-exam, bibtex, equations
- <a id="quiet-corner"></a>**quiet-corner** (idea) \
  A Quiet Corner backup file: a teacher's classroom observations as dated passages, for that teacher's questions alone. \
  *new* `no-install` `offline` `classroom` · near: google-classroom, homestead, forgejo-dump
- <a id="recipes"></a>**recipes** (idea) \
  Recipes from saved web pages and recipe-app exports, as plain text: what can I cook with leeks? \
  *new* `no-install` `offline` `saved` `web` · near: web-pages, webarchive, confluence
- <a id="reddit-pro"></a>**reddit-pro** (idea) \
  Reddit Pro's analytics, saved as a CSV or copied as text: each post's views, upvotes and followers gained as dated lines. \
  *new* `no-install` `offline` `views` `posts` · near: post-stats, tiktok-studio, youtube-studio
- <a id="rpsync"></a>**rpsync** (idea) \
  RPSync's exported social statistics, read from a copy, as dated lines for each platform it collects. \
  *new* `no-install` `offline` `copy` · near: apple-notes, sqlite, discord

#### Other readers: ideas, not built yet, s to y

- <a id="screenshot-stats"></a>**screenshot-stats** (idea) \
  Dashboard screenshots read into dated numbers (views, ratio, upvotes, country shares), each line citing its image. \
  Needs Pillow and the tesseract program, run not linked; MIT-CMU, Apache-2.0. Uses ocr. *new* `needs-install` `offline` `views` `upvotes` · near: post-stats,
  issue-answer, reddit-pro
- <a id="scripture"></a>**scripture** (idea) \
  A scripture or other canonical text with your study notes beside it, cited by book, chapter and verse. \
  *new* `no-install` `offline` `book` `verse` · near: readwise, books, gutenberg
- <a id="scrivener"></a>**scrivener** (idea) \
  Scrivener projects: each document in the binder as plain text, by its place in the manuscript. \
  *new* `no-install` `offline` `documents` · near: rtf, apple-notes, sigmap
- <a id="sigmap"></a>**sigmap** (idea) \
  SigMap's signature map of a codebase as plain text: each function's signature with its file and line, for questions about the code. \
  *new* `no-install` `offline` `codebase` `function` · near: codebase-memory, code-comments, text
- <a id="signal"></a>**signal** (idea) \
  A Signal backup, decrypted with its passphrase, as one dated line per message. \
  Needs cryptography; Apache-2.0 or BSD. *new* `needs-install` `offline` `messages` `backup` · near: sms, teams, chats
- <a id="sqlite"></a>**sqlite** (idea) \
  Any SQLite database, read from a copy: each table as a section, each row a line with its column names. \
  *new* `no-install` `offline` `copy` `sqlite` · near: writefreely, apple-notes, codebase-memory
- <a id="statbot"></a>**statbot** (idea) \
  A Discord server's exported activity and growth stats, as dated lines by day and channel. \
  *new* `no-install` `offline` `channel` `stats` · near: discord, slack, tiktok-studio
- <a id="steam"></a>**steam** (idea) \
  Your Steam library from its local files: games, playtime and when you last played. \
  *new* `no-install` `offline` `game` `library` · near: game-baselines, play-life, game-master
- <a id="teams"></a>**teams** (idea) \
  Microsoft Teams chats from your Microsoft account's export, one dated line per message. \
  *new* `no-install` `offline` `messages` `chats` · near: chats, signal, sms
- <a id="tiktok-studio"></a>**tiktok-studio** (idea) \
  TikTok Studio's exported stats: each video's views, likes and followers gained as dated lines, kept past the app's 60-day window. \
  *new* `no-install` `offline` `views` `gained` · near: youtube-studio, reddit-pro, linkedin-analytics
- <a id="umami-clicks"></a>**umami-clicks** (idea) \
  Link clicks and UTM sources exported from Umami or Plausible, as dated lines: which post sent the visits. \
  *new* `no-install` `offline` `posts` `visits` · near: deep-links, bluesky, linkedin-analytics
- <a id="wis"></a>**wis** (idea) \
  Audio files transcribed by a Willow Inference Server you run on your own network, kept as dated text. \
  Needs a Willow Inference Server you run; Apache-2.0, called over HTTP, not linked. Goes online: your own Willow Inference Server, to transcribe the audio
  you point it at. From: dep of [toverainc/willow-inference-server](https://github.com/toverainc/willow-inference-server), Apache-2.0. *new* `needs-install`
  `online` `audio` `transcribed` · near: writefreely, wake-gate, calendar
- <a id="writefreely"></a>**writefreely** (idea) \
  WriteFreely posts, from its export or a copy of its SQLite database, as dated text. \
  *new* `no-install` `offline` `copy` `sqlite` · near: sqlite, bookmarks, cursor-chats
- <a id="youtube-studio"></a>**youtube-studio** (idea) \
  YouTube Studio's exported CSVs: each video's views, watch time and subscribers gained as dated lines. \
  *new* `no-install` `offline` `views` `csv` · near: tiktok-studio, reddit-pro, takeout

### What it makes for elsewhere

- <a id="gather"></a>[**gather**](adapters/stdlib/gather/) \
  Folders and files you name, copied into your pile under a name, only the kinds you keep, never a key or a file too big to read. \
  *new* `no-install` `offline` `kinds` `key` · near: repo-kinds, snapshot, json-paths

### Tools you run yourself

- <a id="new-kinds"></a>[**new-kinds**](adapters/stdlib/new-kinds/) \
  Kinds of file in your folders that no step of your stack reads yet, each with the readers that took some of them when tried on a few. \
  *new* `no-install` `offline` `step` `stack` · near: stack-bridges, route, repo-kinds

#### Tools you run yourself: ideas, not built yet

- <a id="file-kind"></a>**file-kind** (idea) \
  Each file the kernel leaves out, named by what its first bytes say it is (a PDF, a PNG, a zip), whatever its name or extension says. \
  From: shape of [wagtail/Willow](https://github.com/wagtail/Willow), BSD-3-Clause. *new* `no-install` `offline` `whatever` `pdf` · near: text, pdf, why-not
- <a id="reddit-history"></a>**reddit-history** (idea) \
  Your own older Reddit posts and comments, asked by username of an archive you name for a window of days, as dated lines. \
  Goes online: the archive you name, to read your own posts from a window of days. *new* `no-install` `online` `posts` `reddit` · near: reddit, meta-archive,
  reddit-api

## Finding things

### What runs on your page

- <a id="amounts"></a>[**amounts**](adapters/stdlib/amounts/) \
  Every sum of money in your files, with its date and the line it's on. \
  *new* `no-install` `offline` `debts` `amounts` · near: debts, who-said, route
- <a id="duplicates"></a>[**duplicates**](adapters/stdlib/duplicates/) \
  Passages that say the same thing in two files, and which one is newer. \
  *new* `no-install` `offline` · near: contradictions, connect, ref-check
- <a id="fuzzy-dates"></a>[**fuzzy-dates**](adapters/stdlib/fuzzy-dates/) \
  Dates the kernel doesn't read, in EDTF: doubt kept ('about 1880', 'sometime in March'), worded days, old years ('450 BC'). \
  *new* `no-install` `offline` · near: family-tree, syllabus, month-first
- <a id="on-this-day"></a>[**on-this-day**](adapters/stdlib/on-this-day/) \
  What you wrote on this date in earlier years. \
  *box* `no-install` `offline` · near: consent-register, coming-up, retire
- <a id="people"></a>[**people**](adapters/stdlib/people/) \
  Everyone your files name, and every place each is mentioned; who has died, once you sealed it. \
  *new* `no-install` `offline` `mention` · near: place-names, first-mention, play-hearts
- <a id="place-names"></a>[**place-names**](adapters/stdlib/place-names/) \
  Every place your files name, and every line each is mentioned, known by what the files do with a name, not a gazetteer. \
  Uses people. *new* `no-install` `offline` `mention` `people` · near: people, first-mention, places
- <a id="random-passage"></a>[**random-passage**](adapters/stdlib/random-passage/) \
  One passage from your folder at random, seeded so it can be replayed. \
  *bot* `no-install` `offline` · near: story-ideas, on-this-day, retire
- <a id="reading-level"></a>[**reading-level**](adapters/stdlib/reading-level/) \
  How hard a passage reads (sentence length, word length, Flesch), so a teacher can find texts for a class. \
  *new* `no-install` `offline` `sentence` `length` · near: key-sentences, sentences, pile-sweep
- <a id="which-event"></a>[**which-event**](adapters/stdlib/which-event/) \
  Which event on record each photo or clip is from: the one that day, near where it was taken, every match cited. \
  *new* `no-install` `offline` `clip` `event` `photos` · near: photos, hosted-by, videos
- <a id="who-said"></a>[**who-said**](adapters/stdlib/who-said/) \
  Your own quotes, gathered: every 'so-and-so, on this date: "..."' in your files, as a dated timeline of what was decided. \
  *new* `no-install` `offline` `timeline` `quote` · near: amounts, timeline, debts

### Models that suggest answers

- <a id="sort-ask"></a>[**sort-ask**](adapters/stdlib/sort-ask/) \
  A model on this machine suggests a category for each file your phrases didn't place, citing a passage, for your seal. \
  Uses openai-compatible, sort. Reaches this machine only. *new* `no-install` `this-machine` `category` `sorted` · near: sort, land, things-ask
- <a id="things-ask"></a>[**things-ask**](adapters/stdlib/things-ask/) \
  A model on this machine suggests if a name after 's ("Pat's Helen", "Mom's Weiler") is a person or a thing, citing the line, for your seal. \
  Uses openai-compatible, people. Reaches this machine only. *new* `no-install` `this-machine` `citing` `suggests` · near: sort-ask, in-process, local-model

### Checking a model before you trust it


#### Checking a model before you trust it: ideas, not built yet

- <a id="server-picks"></a>**server-picks** (idea) \
  The best, current MCP servers for a job, ranked on upkeep and source, with what each can touch, pinned to a version. \
  Goes online: api.github.com, to read public repositories and their recent activity. *new* `no-install` `online` `upkeep` `touch` `mcp` · near: skill-picks,
  mcp, my-installs
- <a id="skill-picks"></a>**skill-picks** (idea) \
  The best, current skills people have written for assistants, ranked on upkeep and source, with what each can touch, pinned to a version. \
  Goes online: api.github.com, to read public skill repositories and their recent activity. *new* `no-install` `online` `upkeep` `best` `skills` · near:
  server-picks, my-installs, home-upkeep
- <a id="which-one"></a>**which-one** (idea) \
  Two or more libraries or tools for the same job, side by side on upkeep, licence and fit, with the evidence printed. \
  Goes online: api.github.com, to read public repositories and their recent activity. *new* `no-install` `online` `compare` · near: contradictions,
  second-opinion, sheet-drift

### In your terminal

- <a id="bite-serve"></a>[**bite-serve**](adapters/stdlib/bite-serve/) \
  Keeps one box's record checked in one background process, so the kernel's bite answers without reading it all again. \
  Uses indexed-bite, index-cache, batch-ask. *new* `no-install` `offline` `index` `background` · near: pile-serve, indexed-bite, batch-ask
- <a id="indexed-bite"></a>[**indexed-bite**](adapters/stdlib/indexed-bite/) \
  The kernel's bite answered from scan's kept index: the same passages, exit code and record row, with no model and no network. \
  Uses batch-ask, index-cache. *new* `no-install` `offline` `index` `scan` · near: batch-ask, index-cache, latent

### What it makes for elsewhere

- <a id="batch-ask"></a>[**batch-ask**](adapters/stdlib/batch-ask/) \
  Index a big folder once, then ask it a list of questions in seconds with the kernel's own answers, of everything or only what's changed. \
  Uses todo. *box* `no-install` `offline` `scan` `batch` `index` · near: latent, index-cache, fuse-judge
- <a id="index-cache"></a>[**index-cache**](adapters/stdlib/index-cache/) \
  Keeps scan's index between runs and rebuilds it only when a file in your folder actually changed. \
  Uses batch-ask. *new* `no-install` `offline` `scan` `index` · near: batch-ask, indexed-bite, latent
- <a id="month-first"></a>[**month-first**](adapters/stdlib/month-first/) \
  For a folder you know writes dates month first: each one's ISO form written beside it, so it can be placed. \
  *new* `no-install` `offline` `form` `month` · near: abbreviations, chats, subscriptions
- <a id="pile-build"></a>[**pile-build**](adapters/stdlib/pile-build/) \
  Rebuilds pile-store's saved passages after each change, one build at a time, so your next question doesn't wait for it. \
  Uses pile-store. *bot* `no-install` `offline` `store` `pile` · near: pile-store, pile-serve, pile-rank
- <a id="pile-serve"></a>[**pile-serve**](adapters/stdlib/pile-serve/) \
  Keeps your folder's search ready in one background process on this machine, so a hook's lookup answers in milliseconds instead of seconds. \
  Uses pile-rank, pile-rungs. *bot* `no-install` `offline` `background` `process` `pile` · near: bite-serve, pile-rank, pile-rungs
- <a id="pile-store"></a>[**pile-store**](adapters/stdlib/pile-store/) \
  Your folder's passages kept in one file between questions, used only while the folder is unchanged, so add-ons don't re-read it each time. \
  Uses index-cache. *bot* `no-install` `offline` `store` `pile` · near: pile-serve, pile-build, pile-sweep

#### What it makes for elsewhere: ideas, not built yet

- <a id="by-function"></a>**by-function** (idea) \
  Code read by function and class instead of by line, so a hit names the function it's in. \
  Needs tree-sitter and its language pack; MIT. *new* `needs-install` `offline` `function` `hit` · near: codebase-memory, sigmap, claude-code
- <a id="crosswalk"></a>**crosswalk** (idea) \
  The outside IDs a passage points to (Wikidata, DOI, ORCID, GeoNames) kept beside it, so your notes join the world's. \
  *new* `no-install` `offline` `join` `ids` · near: world-ids, translate, joins
- <a id="meaning"></a>**meaning** (idea) \
  Search by meaning: "who owes me money" finds "invoice outstanding". \
  Needs sentence-transformers; Apache-2.0. Goes online: the model, downloaded once from Hugging Face. *new* `needs-install` `online` `owes` `money` · near:
  route, run-answer, sort
- <a id="vectors"></a>**vectors** (idea) \
  The meaning add-on's vectors kept in the store's own SQLite file, so they're computed once per passage, not at every question. \
  Needs sqlite-vec and model2vec; MIT or Apache-2.0. *bot* `needs-install` `offline` `sqlite` `store` `pile` · near: pile-store, codebase-memory, welcome
- <a id="watch"></a>**watch** (idea) \
  A file re-read the moment it changes (inotify, FSEvents, or polling), so the index is always current. \
  *new* `no-install` `offline` `index` `moment` · near: index-cache, batch-ask, policy-watch

### Tools you run yourself, a to p

- <a id="all-passages"></a>[**all-passages**](adapters/stdlib/all-passages/) \
  Every matching passage, ranked, not just the top three. \
  *box* `no-install` `offline` `ranked` `match` · near: claim-check, latent, thesis
- <a id="batch-glance"></a>[**batch-glance**](adapters/stdlib/batch-glance/) \
  What a scan found, a line a question: where its best passage is, how it opens, and which of the question's words it lacks. \
  Uses batch-ask. *new* `no-install` `offline` `batch` `best` · near: batch-ask, latent, fuse-judge
- <a id="code-shape"></a>[**code-shape**](adapters/deps/code-shape/) \
  Search code by its shape, not its words: every call of a kind, whatever it's named. \
  Needs the ast-grep program, from ast-grep-cli on PyPI or your own ast-grep; MIT. *new* `needs-install` `offline` `search` · near: risky-code, dialect, stems
- <a id="codeowners"></a>[**codeowners**](adapters/stdlib/codeowners/) \
  Who owns this file: the CODEOWNERS rule that matches it, cited by line, on GitHub, GitLab and Forgejo alike. \
  *new* `no-install` `offline` `gitlab` `github` · near: gitlab, many-boxes, play-checkers
- <a id="copy-in"></a>[**copy-in**](adapters/stdlib/copy-in/) \
  New files from another folder or device copied into yours, each logged with its SHA-256; nothing deleted, a changed file a second copy. \
  *new* `no-install` `offline` `sha` `copy` · near: removed, almanac-keep, snapshot
- <a id="fair-merge"></a>[**fair-merge**](adapters/stdlib/fair-merge/) \
  Each folder ranked on its own and the lists merged in turns, so a big corpus can't crowd out a small one; one that found nothing says so. \
  Uses batch-ask. *bot* `no-install` `offline` `found` `pile` · near: batch-ask, bench, parallel-read
- <a id="first-mention"></a>[**first-mention**](adapters/stdlib/first-mention/) \
  When your files first mention something, and the line that does. \
  *new* `no-install` `offline` `mention` · near: place-names, dialect-dates, people
- <a id="fuse-judge"></a>[**fuse-judge**](adapters/deps/fuse-judge/) \
  Finds passages by word match and a small embedding model together, and says nothing when a reading model scores the best too low. \
  Needs numpy, model2vec, fastembed; BSD-3-Clause, MIT, Apache-2.0. Uses batch-ask. Goes online: huggingface.co, to download two small models the first time,
  then none. *new* `needs-install` `online` `index` `match` · near: latent, batch-ask, pile-rungs
- <a id="key-sentences"></a>[**key-sentences**](adapters/stdlib/key-sentences/) \
  The few sentences the rest of a file or folder leans on most, each with its file and line, or a plain word that nothing stands out. \
  From: shape of [summanlp/textrank](https://github.com/summanlp/textrank), MIT. *new* `no-install` `offline` `sentence` `key` · near: sentences,
  secrets-audit, connect
- <a id="land"></a>[**land**](adapters/stdlib/land/) \
  The files sort placed, copied (never moved) into a folder per category, each copy logged with its hash. \
  Uses sort. *new* `no-install` `offline` `category` `sorted` · near: sort, sort-ask, pii-audit
- <a id="latent"></a>[**latent**](adapters/deps/latent/) \
  Finds code by meaning, not just matching words, using scan's index: a question reaches code that says the same thing another way. \
  Needs numpy, scipy; BSD-3-Clause. Uses batch-ask. *new* `needs-install` `offline` `index` `scan` · near: batch-ask, fuse-judge, indexed-bite
- <a id="misquote"></a>[**misquote**](adapters/stdlib/misquote/) \
  A quote that is almost in your files: the closest passage, and the words it adds, drops or changes, so a misquote shows as one. \
  *new* `no-install` `offline` `quote` `dropped` · near: quotes, quote-check, stale-answers
- <a id="pieces"></a>[**pieces**](adapters/stdlib/pieces/) \
  Your folder's passages a folder at a time, the same as the kernel reads them, so a big folder is never held in memory all at once. \
  *new* `no-install` `offline` · near: indexed-bite, pile-store, random-passage

#### Tools you run yourself, p to w

- <a id="pile-gold"></a>[**pile-gold**](adapters/stdlib/pile-gold/) \
  Your approved answers used as a test: each question asked again, scored by how often search puts its passage in the top five. \
  Uses batch-ask, pile-rank. *box* `no-install` `offline` `search` `pile` · near: asked-again, pile-store, pile-serve
- <a id="pile-rank"></a>[**pile-rank**](adapters/stdlib/pile-rank/) \
  Finds passages that use your folder's own phrases ("sourdough bread"), not just the separate words, ranked without any AI model. \
  Uses pile-store. *bot* `no-install` `offline` `phrases` `ranked` `pile` · near: pile-rungs, pile-serve, pile-store
- <a id="pile-rungs"></a>[**pile-rungs**](adapters/stdlib/pile-rungs/) \
  Tries the strict word match first, then your folder's phrases, and says which one found the answer and why the others didn't. \
  Uses pile-rank. *bot* `no-install` `offline` `match` `phrases` `pile` · near: pile-rank, pile-serve, fuse-judge
- <a id="pile-sweep"></a>[**pile-sweep**](adapters/stdlib/pile-sweep/) \
  Finds the passage length that suits your folder, by asking your answered questions at several lengths and naming the one finding the most. \
  Uses batch-ask, pile-gold, pile-rank. *bot* `no-install` `offline` `pile` · near: pile-store, pile-gold, pile-rank
- <a id="quote-check"></a>[**quote-check**](adapters/stdlib/quote-check/) \
  Is this exact quote in my files, and where? For writers, journalists and students. \
  *box* `no-install` `offline` `quote` · near: quotes, claim-check, ref-check
- <a id="quotes"></a>[**quotes**](adapters/stdlib/quotes/) \
  Every quote in a document checked against your files: as written, almost (and what it adds, drops or changes), or not there. \
  Uses misquote, quote-check. *new* `no-install` `offline` `quote` `dropped` · near: misquote, quote-check, many-boxes
- <a id="record-sql"></a>[**record-sql**](adapters/deps/record-sql/) \
  SQL straight over your record, in place: 'how many answers did I approve in March?' \
  Needs DuckDB; MIT. *box* `needs-install` `offline` `count` · near: mcp, static-search, noised-count
- <a id="ripgrep"></a>[**ripgrep**](adapters/deps/ripgrep/) \
  Exact search through ripgrep, much faster on a big folder, its hits checked against the kernel's hashes. \
  Needs the ripgrep program, from the ripgrep wheel on PyPI or your own rg; MIT or Unlicense. *new* `needs-install` `offline` `search` · near: manifests, pdf,
  ocr
- <a id="route"></a>[**route**](adapters/stdlib/route/) \
  A question sent to the step whose job it is: money owed to debts and invoices, a date to what's coming up, the rest to the ask. \
  *new* `no-install` `offline` `coming` `owes` · near: run-answer, debts, coming-up
- <a id="rules"></a>[**rules**](adapters/stdlib/rules/) \
  A game's or a house's rules, approved one section at a time, so asking what a rule says gives back that exact section, word for word. \
  *bot* `no-install` `offline` `waiting` · near: session-seal, seals-waiting, interview-prep
- <a id="run-answer"></a>[**run-answer**](adapters/stdlib/run-answer/) \
  One question sent to the step whose job it is, and answered by the lines that step's kept run holds; your own notes by the kernel. \
  Uses route. *new* `no-install` `offline` `step` `owes` · near: route, stack-row, one-step
- <a id="sort"></a>[**sort**](adapters/stdlib/sort/) \
  Your files sorted into your own categories, by the phrases you gave each: what's where, and what nothing of yours reached. \
  *new* `no-install` `offline` `phrases` `sorted` `categories` · near: land, sort-ask, pile-rungs
- <a id="typos"></a>[**typos**](adapters/stdlib/typos/) \
  Forgives misspellings in questions. \
  *new* `no-install` `offline` · near: accents, abbreviations, stems
- <a id="why-not"></a>[**why-not**](adapters/stdlib/why-not/) \
  When the answer is 'not enough to say', which words found nothing, and what kind of file would have answered. \
  *new* `no-install` `offline` `found` · near: latent, nicknames, daily-word

#### Tools you run yourself: ideas, not built yet

- <a id="bm25"></a>**bm25** (idea) \
  BM25 over a box in one go, with no index to build first: the rank scan --rank bm25 gives, for a folder you ask once. \
  *new* `no-install` `offline` `index` `scan` · near: batch-ask, by-index, index-cache
- <a id="by-index"></a>**by-index** (idea) \
  claim-check, all and first-mention asked of scan's index, so a folder too big to hold in memory is still checked passage by passage. \
  Uses batch-ask. *new* `no-install` `offline` `index` `scan` · near: batch-ask, claim-check, first-mention
- <a id="code-first"></a>**code-first** (idea) \
  Questions code can answer exactly (counts, dates, ids) answered by code before any model, with a wrong answer counted as a defect. \
  *bot* `no-install` `offline` · near: model-exam, sigmap, install-scripts
- <a id="hit-kinds"></a>**hit-kinds** (idea) \
  Every place some text appears, sorted by what it sits inside: on its own, a number, a date, a hash, a path, a name, each with its count. \
  *new* `no-install` `offline` `sorted` `hash` · near: place-names, repo-kinds, sort
- <a id="kiwix"></a>**kiwix** (idea) \
  An offline Wikipedia (or Stack Exchange, or Gutenberg) as a source after your own files, cited by article. \
  Needs libzim, and a ZIM file you download; GPL-3.0. *new* `needs-install` `offline` `gutenberg` `wikipedia` · near: pageviews, codeowners, code-comments
- <a id="my-lessons"></a>**my-lessons** (idea) \
  Your own lesson plans by grade, subject and standard: what did I teach on fractions last year? \
  *new* `no-install` `offline` `lesson` `grade` · near: lessons, lesson-time, standards
- <a id="next-question"></a>**next-question** (idea) \
  The question to ask you next: the one fact about what you're after that would cut what's left the most, with the count each answer leaves. \
  *new* `no-install` `offline` `fact` `count` · near: pile-build, forecast-ask, capture
- <a id="promises"></a>**promises** (idea) \
  What a candidate or a council said, by date and source, from the documents you saved. \
  *new* `no-install` `offline` `saved` `council` · near: who-said, timeline, thesis
- <a id="standards"></a>**standards** (idea) \
  Curriculum standards beside your lessons: which standard each lesson meets, each cited. \
  *new* `no-install` `offline` `lesson` `standard` · near: my-lessons, lesson-time, grant-report
- <a id="symbols"></a>**symbols** (idea) \
  Exact definitions and references for Python code: where a name is defined, and every place it's used. \
  Needs scip-python; MIT. *new* `needs-install` `offline` `reference` · near: place-names, hook-impact, hit-kinds
- <a id="upgrade-notes"></a>**upgrade-notes** (idea) \
  Before an upgrade: the changelog lines between the version you lock and the one you'd move to, from the package's own files. \
  Goes online: the registry (PyPI, npm or crates.io), to fetch the newer version's changelog. *new* `no-install` `online` `package` `version` · near:
  lockfiles, package-contents, typosquat

## Your own words

The blind tests' biggest gap: on day one, a person's words aren't their files' words.

### What words it knows, a to w

- <a id="abbreviations"></a>[**abbreviations**](adapters/stdlib/abbreviations/) \
  Your own shorthand, written down once (appt, Rx, w/c), so a question finds either form. \
  *new* `no-install` `offline` `form` · near: accents, stems, synonyms
- <a id="accents"></a>[**accents**](adapters/stdlib/accents/) \
  A word typed without its accent read as your files write it, and the words-list lines that make it last. \
  *new* `no-install` `offline` · near: abbreviations, stems, typos
- <a id="hosted-by"></a>[**hosted-by**](adapters/stdlib/hosted-by/) \
  Which club or group put on an event on record, in a member's own word or its name: each group's events, and series still to say. \
  *new* `no-install` `offline` `event` · near: which-event, memoir, consent-register
- <a id="memoir"></a>[**memoir**](adapters/stdlib/memoir/) \
  A question a week about your life, answered in your own words and kept, so your story is in your files. \
  *new* `no-install` `offline` `story` · near: hosted-by, consent-register, play-quiz
- <a id="nicknames"></a>[**nicknames**](adapters/stdlib/nicknames/) \
  The names you call people, mapped to who they are, so 'Mum' finds Margaret. \
  *new* `no-install` `offline` · near: starter-words, abbreviations, notes
- <a id="starter-words"></a>[**starter-words**](adapters/stdlib/starter-words/) \
  A first-day words list to copy and edit (owes = invoice, outstanding; doctor = dr, physician, clinic). \
  *new* `no-install` `offline` `copy` `starter` · near: first-run, snapshot, pdf
- <a id="stems"></a>[**stems**](adapters/deps/stems/) \
  Word forms for 20+ languages, so "häuser" finds "haus" and "книги" finds "книга". \
  Needs snowballstemmer; BSD-3-Clause. *new* `needs-install` `offline` `form` · near: accents, abbreviations, ocr
- <a id="synonyms"></a>[**synonyms**](adapters/stdlib/synonyms/) \
  Words-list lines for a word no file holds: the dictionary's other words that your files do hold. \
  Reaches this machine only. *new* `no-install` `this-machine` · near: abbreviations, accents, decisions
- <a id="word-layers"></a>[**word-layers**](adapters/stdlib/word-layers/) \
  One words list made from several: a master of what is true in every box and a layer for each matter, remade when any of them changes. \
  *new* `no-install` `offline` `stack` `true` · near: words-later, stack, stack-share
- <a id="words-ar"></a>[**words-ar**](adapters/stdlib/words-ar/) \
  Arabic common words ("في", "من", "على"). \
  *new* `no-install` `offline` `common` `arabic` · near: words-it, words-pl, words-pt
- <a id="words-cy"></a>[**words-cy**](adapters/stdlib/words-cy/) \
  Welsh common words ("a", "y", "yn"). \
  *new* `no-install` `offline` `common` `welsh` · near: words-it, words-es, words-pl

#### What words it knows, w to w

- <a id="words-de"></a>[**words-de**](adapters/stdlib/words-de/) \
  German common words, so questions aren't matched on "der" and "und". \
  *new* `no-install` `offline` `common` `german` · near: words-nl, words-pl, words-it
- <a id="words-es"></a>[**words-es**](adapters/stdlib/words-es/) \
  Spanish common words ("el", "y"). \
  *new* `no-install` `offline` `common` `spanish` · near: words-it, words-pt, words-cy
- <a id="words-fr"></a>[**words-fr**](adapters/stdlib/words-fr/) \
  French common words ("le", "et"). \
  *new* `no-install` `offline` `common` `french` · near: words-it, words-pl, words-pt
- <a id="words-it"></a>[**words-it**](adapters/stdlib/words-it/) \
  Italian common words ("il", "e"). \
  *new* `no-install` `offline` `common` `italian` · near: words-pt, words-tlh, words-es
- <a id="words-nl"></a>[**words-nl**](adapters/stdlib/words-nl/) \
  Dutch common words ("de", "en"). \
  *new* `no-install` `offline` `common` `dutch` · near: words-de, words-it, words-pl
- <a id="words-pl"></a>[**words-pl**](adapters/stdlib/words-pl/) \
  Polish common words ('i', 'w'). \
  *new* `no-install` `offline` `common` `polish` · near: words-it, words-de, words-pt
- <a id="words-pt"></a>[**words-pt**](adapters/stdlib/words-pt/) \
  Portuguese common words ("o", "e"). \
  *new* `no-install` `offline` `common` `portuguese` · near: words-it, words-tlh, words-es
- <a id="words-ru"></a>[**words-ru**](adapters/stdlib/words-ru/) \
  Russian common words ("и", "в", "на"). \
  *new* `no-install` `offline` `common` `russian` · near: words-it, words-pl, words-pt
- <a id="words-sv"></a>[**words-sv**](adapters/stdlib/words-sv/) \
  Swedish common words ('och', 'att'). \
  *new* `no-install` `offline` `common` `swedish` · near: words-it, words-pl, words-pt
- <a id="words-tlh"></a>[**words-tlh**](adapters/stdlib/words-tlh/) \
  Klingon common words ("'ej", "nuq"). \
  *new* `no-install` `offline` `common` `klingon` · near: words-it, words-pt, words-pl
- <a id="words-tr"></a>[**words-tr**](adapters/stdlib/words-tr/) \
  Turkish common words ("ve", "bir"). \
  *new* `no-install` `offline` `common` `turkish` · near: words-it, words-pl, words-pt

#### What words it knows: ideas, not built yet

- <a id="tatoeba"></a>**tatoeba** (idea) \
  A question in one language finds the same idea in another, through Tatoeba's sentence pairs, downloaded once. \
  *new* `no-install` `offline` `pairs` `language` · near: why-not, stems, latent
- <a id="vocab"></a>**vocab** (idea) \
  The words you're learning, from your notes and the texts you read, with where you met each one. \
  *new* `no-install` `offline` · near: oracle-text, equations, apple-notes
- <a id="words-hi"></a>**words-hi** (idea) \
  Hindi common words ('और', 'है'). \
  *new* `no-install` `offline` `common` · near: words-ja, words-it, words-zh
- <a id="words-ja"></a>**words-ja** (idea) \
  Japanese, which has no spaces: a small segmenter of its own and a common-words list. \
  *new* `no-install` `offline` `common` `segmenter` · near: words-zh, words-hi, words-it
- <a id="words-later"></a>**words-later** (idea) \
  A box made again with a words list it lacked, its record kept as it was, since a box takes its words only when it is made. \
  *new* `no-install` `offline` · near: word-layers, starter-words, ask-later
- <a id="words-zh"></a>**words-zh** (idea) \
  Chinese, which has no spaces: words found by a small segmenter of its own, and a common-words list. \
  *new* `no-install` `offline` `common` `small` · near: words-ja, words-hi, copies

### What runs on your page

- <a id="dialect"></a>[**dialect**](adapters/deps/dialect/) \
  The words you use far more than the world does: your own dialect, from your files against wordfreq's counts. \
  Needs wordfreq; Apache-2.0, its data CC BY-SA 4.0. *new* `needs-install` `offline` `dialect` `far` · near: dialect-dates, code-shape, stems
- <a id="dialect-dates"></a>[**dialect-dates**](adapters/deps/dialect-dates/) \
  The words your folder uses far more than the world does, each dated by its first and last appearance, with the passage that first says it. \
  Needs wordfreq; Apache-2.0, its data CC BY-SA 4.0. Uses dialect, first-mention. *new* `needs-install` `offline` `dialect` `far` · near: dialect, code-shape,
  transcripts

### Tools you run yourself

- <a id="fuzzy-people"></a>[**fuzzy-people**](adapters/stdlib/fuzzy-people/) \
  Names in your files that may be one person (Hazel, Aunt Hazel, Hazel Acorn), births weighed with their doubt; you seal which are. \
  Uses consent-register, fuzzy-dates, people, place-names. *new* `no-install` `offline` `people` `person` · near: consent-register, interview-prep, retire
- <a id="interview-prep"></a>[**interview-prep**](adapters/stdlib/interview-prep/) \
  Questions for an interview from a curator's folder (its photos, places, people, disagreements), sealed by the curator before they're asked. \
  Uses contradictions, fuzzy-people, people, place-names. *new* `no-install` `offline` `narrator` `propose` · near: consent-register, narrator-review,
  fuzzy-people

#### Tools you run yourself: ideas, not built yet

- <a id="misheard"></a>**misheard** (idea) \
  A spoken question's misheard words corrected against your own folder's words before it is asked, each change shown. \
  From: shape of [toverainc/willow-autocorrect](https://github.com/toverainc/willow-autocorrect), Apache-2.0. *new* `no-install` `offline` `spoken` · near:
  pile-build, forecast-ask, batch-ask

## Keeping track

### Exports from apps and services

- <a id="robinhood"></a>[**robinhood**](adapters/deps/robinhood/) \
  Your Robinhood account as dated files (positions, orders, portfolio, watchlists), read through Robinhood's own MCP server, never traded on. \
  Needs mcp (Python SDK); MIT. Goes online: agent.robinhood.com and Robinhood's sign-in, to read your account; this machine, for the sign-in's return. *new*
  `needs-install` `online` `mcp` · near: photos, mcp, pdf

### What runs on your page, a to h

- <a id="asked-again"></a>[**asked-again**](adapters/stdlib/asked-again/) \
  Questions you keep asking: "asked 4 times; approve an answer?" \
  *bot* `no-install` `offline` `count` · near: pile-gold, export-answers, record-history
- <a id="attendance"></a>[**attendance**](adapters/stdlib/attendance/) \
  Attendance for a class, club or group, from your register, by week. \
  Uses habits. *new* `no-install` `offline` `week` · near: gradebook, symptoms, syllabus
- <a id="baby-log"></a>[**baby-log**](adapters/stdlib/baby-log/) \
  Feeds, sleeps and nappies from your notes, by day: when was the last one? \
  Uses habits. *new* `no-install` `offline` `log` · near: milestones, mood, syllabus
- <a id="budget"></a>[**budget**](adapters/stdlib/budget/) \
  Spending against the budget you wrote down, month by month, from your statements. \
  Uses habits. *new* `no-install` `offline` `month` `statements` · near: mood, reading-log, baby-log
- <a id="car"></a>[**car**](adapters/stdlib/car/) \
  Your car's services, repairs and inspection dates, from receipts and notes: what's due, and what it cost. \
  Uses habits. *new* `no-install` `offline` `due` `receipts` · near: home-upkeep, pets, subscriptions
- <a id="coming-up"></a>[**coming-up**](adapters/stdlib/coming-up/) \
  Dates written in your files in the next N days: appointments, renewals, deadlines. \
  Uses renewals. *box* `no-install` `offline` `coming` `event` · near: calendar-out, on-this-day, which-event
- <a id="debts"></a>[**debts**](adapters/stdlib/debts/) \
  Who owes whom, from the IOUs in your notes and messages, each cited. \
  Uses amounts. *new* `no-install` `offline` `debts` `money` · near: amounts, todo, route
- <a id="digest"></a>[**digest**](adapters/stdlib/digest/) \
  One page of what your folder needs from you: suggestions waiting, approvals gone stale, dates coming up, questions that find nothing. \
  *bot* `no-install` `offline` `waiting` `coming` `everyday` · near: hook-start, renewals, hook-compact
- <a id="foia"></a>[**foia**](adapters/stdlib/foia/) \
  Freedom-of-information requests: what you asked, when, and when the answer is due by law. \
  Uses habits. *new* `no-install` `offline` `due` · near: home-upkeep, subscriptions, reading-log
- <a id="food-log"></a>[**food-log**](adapters/stdlib/food-log/) \
  What you ate, from your notes, by day. \
  Uses habits, log-kit. *new* `no-install` `offline` `log` · near: log-kit, gaps, sent-log
- <a id="gaps"></a>[**gaps**](adapters/stdlib/gaps/) \
  Where a log you keep stops: the days a daily note, reading or diary skipped, said as gaps, not left out. \
  *new* `no-install` `offline` `gaps` `daily` `journal` · near: consent-register, folder-card, on-this-day
- <a id="garden"></a>[**garden**](adapters/stdlib/garden/) \
  What you planted, where and when, and how it did, season by season. \
  Uses habits. *new* `no-install` `offline` · near: home-upkeep, pets, mileage
- <a id="gradebook"></a>[**gradebook**](adapters/stdlib/gradebook/) \
  A teacher's gradebook, kept on this machine: each student's marks by assignment, and who is falling behind. \
  Uses habits. *new* `no-install` `offline` `assignments` · near: syllabus, attendance, reading-log
- <a id="habits"></a>[**habits**](adapters/stdlib/habits/) \
  Streaks from the lines you write each day: how many days in a row, and which you missed. \
  *new* `no-install` `offline` · near: pets, renewals, car
- <a id="home-upkeep"></a>[**home-upkeep**](adapters/stdlib/home-upkeep/) \
  Home upkeep: the boiler service, the filters, the gutters, what's due and when it was last done. \
  Uses car. *new* `no-install` `offline` `due` `service` · near: car, pets, garden

#### What runs on your page, h to w

- <a id="hours"></a>[**hours**](adapters/stdlib/hours/) \
  Hours worked or volunteered, per client or group, from your notes. \
  Uses habits. *new* `no-install` `offline` `group` · near: symptoms, mood, home-upkeep
- <a id="job-hunt"></a>[**job-hunt**](adapters/stdlib/job-hunt/) \
  Applications sent, replies and interviews, by date: who you're still waiting on. \
  Uses habits. *new* `no-install` `offline` · near: mood, warranties, pets
- <a id="lending"></a>[**lending**](adapters/stdlib/lending/) \
  Things you lent, to whom and when, and which are still out. \
  *new* `no-install` `offline` · near: on-this-day, licenses, nightstand
- <a id="lesson-time"></a>[**lesson-time**](adapters/stdlib/lesson-time/) \
  Lesson plans whose timed parts don't add up to the time the plan says it takes, each part's minutes shown beside the total. \
  *new* `no-install` `offline` `lesson` `plan` `teaching` · near: my-lessons, test-impact, lessons
- <a id="livestock"></a>[**livestock**](adapters/stdlib/livestock/) \
  Each animal's births, treatments and sales, from your farm records. \
  Uses habits. *new* `no-install` `offline` · near: place-names, gather, calendar-out
- <a id="mileage"></a>[**mileage**](adapters/stdlib/mileage/) \
  Miles driven for work, from your trips and notes, totalled for a tax year. \
  Uses habits. *new* `no-install` `offline` `work` · near: garden, home-upkeep, subscriptions
- <a id="minutes"></a>[**minutes**](adapters/stdlib/minutes/) \
  Meeting minutes: who decided what and when, and which actions are still open. \
  Uses habits. *new* `no-install` `offline` `minutes` `due` · near: syllabus, foia, symptoms
- <a id="mood"></a>[**mood**](adapters/stdlib/mood/) \
  Mood scores you write in a journal, over weeks and months. \
  Uses habits, log-kit. *new* `no-install` `offline` `week` · near: job-hunt, foia, symptoms
- <a id="pets"></a>[**pets**](adapters/stdlib/pets/) \
  Each pet's vet visits, vaccines and medicines, from your records: what's due next. \
  Uses car. *new* `no-install` `offline` `due` · near: home-upkeep, car, garden
- <a id="reading-log"></a>[**reading-log**](adapters/stdlib/reading-log/) \
  A child's reading log: books, pages and minutes, week by week. \
  Uses habits. *new* `no-install` `offline` `week` `minutes` · near: foia, attendance, baby-log
- <a id="renewals"></a>[**renewals**](adapters/stdlib/renewals/) \
  Passports, licences, insurance and memberships: when each expires, from your documents. \
  *new* `no-install` `offline` · near: warranties, symptoms, attendance
- <a id="subscriptions"></a>[**subscriptions**](adapters/stdlib/subscriptions/) \
  What you pay for every month, found in bank statements and emails, and when each renews. \
  Uses habits. *new* `no-install` `offline` `month` `statements` · near: foia, pets, home-upkeep
- <a id="syllabus"></a>[**syllabus**](adapters/stdlib/syllabus/) \
  A course syllabus as dates: readings, assignments and exams due, each cited. \
  Uses habits. *new* `no-install` `offline` `assignments` `due` · near: gradebook, minutes, symptoms
- <a id="todo"></a>[**todo**](adapters/stdlib/todo/) \
  TODO, FIXME and "need to" lines across the folder, oldest first. \
  *box* `no-install` `offline` · near: debts, budget, sort
- <a id="warranties"></a>[**warranties**](adapters/stdlib/warranties/) \
  Receipts and warranties: when the dishwasher's cover ends, and where its receipt is. \
  Uses car. *new* `no-install` `offline` `receipts` · near: job-hunt, renewals, baby-log

#### What runs on your page: ideas, not built yet

- <a id="ask-later"></a>**ask-later** (idea) \
  A question with no answer yet kept on a list, and asked again whenever a new file arrives. \
  *new* `no-install` `offline` · near: asked-again, pile-gold, words-later
- <a id="care"></a>**care** (idea) \
  For caregivers: medications, vitals and appointments from a care log, what's due and what moved. \
  *box* `no-install` `offline` `due` `car` · near: car, practice, coming-up
- <a id="contracts"></a>**contracts** (idea) \
  The dates that matter in your contracts: renewals, notice periods and break clauses, each cited. \
  *new* `no-install` `offline` `contracts` `breaks` · near: clauses, mutants, support-plan
- <a id="cycle"></a>**cycle** (idea) \
  A menstrual cycle log that never leaves this machine: dates, what's next, and what changed. \
  *new* `no-install` `offline` `log` · near: practice, coming-up, next-question
- <a id="gifts"></a>**gifts** (idea) \
  Gifts given and received, and who likes what, so nobody gets the same scarf twice. \
  *new* `no-install` `offline` `twice` · near: repro, hook-replay, daily-word
- <a id="grant-report"></a>**grant-report** (idea) \
  For charities and groups: what you promised a funder and what you did, side by side, each cited. \
  *new* `no-install` `offline` · near: second-opinion, contradictions, which-one
- <a id="inventory"></a>**inventory** (idea) \
  What you own, where it is, and where its papers are, for insurance or a will. \
  *new* `no-install` `offline` `paper` `insurance` · near: renewals, paper-key, past-papers
- <a id="lab-notebook"></a>**lab-notebook** (idea) \
  A lab notebook's dated entries, by sample and experiment: what was done to what, and when. \
  *new* `no-install` `offline` `entry` `sampling` · near: joplin, mcp-sampling, journiv
- <a id="practice"></a>**practice** (idea) \
  One page a child can read of what they're practising: sums missed, cards due, the reading log, what's next. About the work, never the child. \
  Uses digest, flashcards, reading-log. *new* `no-install` `offline` `log` `child` · near: reading-log, emergency-card, digest
- <a id="rubric"></a>**rubric** (idea) \
  Marking against a rubric you wrote: each mark cites the criterion and the line of work it's for. \
  *new* `no-install` `offline` `marks` `citing` · near: model-exam, gradebook, symptoms
- <a id="school"></a>**school** (idea) \
  School letters and emails for parents: trips, forms due, term dates, and what to bring. \
  *new* `no-install` `offline` `trips` `parent` · near: trips, month-first, support-plan
- <a id="support-plan"></a>**support-plan** (idea) \
  An IEP or support plan's goals, accommodations and review dates, each cited, for a parent or teacher. \
  *new* `no-install` `offline` `plan` `teacher` · near: contracts, lessons, standards
- <a id="tax-year"></a>**tax-year** (idea) \
  One tax year's receipts and statements gathered in one place, each with the file it came from. \
  *new* `no-install` `offline` `tax` `year` · near: mileage, todays-place, upstream-desk
- <a id="trips"></a>**trips** (idea) \
  Your trips from booking emails and tickets: where you went, when, and where you stayed. \
  *new* `no-install` `offline` `trips` `emails` · near: school, mileage, books

### What it makes for elsewhere

- <a id="policy-watch"></a>[**policy-watch**](adapters/stdlib/policy-watch/) \
  A terms or policy page fetched each time you run it, by snapshot, and what changed since last time, sentence by sentence, by clauses. \
  Uses clauses, snapshot. Goes online: the page you name, fetched each time you run it. *new* `no-install` `online` `snapshot` `clauses` `policies` · near:
  snapshot, clauses, wayback

### Tools you run yourself

- <a id="boxes-here"></a>[**boxes-here**](adapters/stdlib/boxes-here/) \
  The boxes already in a folder and what waits on each, so one that is there is opened, not made twice; and a list of the ones you choose. \
  Uses projects. *new* `no-install` `offline` `open` `waiting` · near: many-boxes, thesis, index-cache
- <a id="flashcards"></a>[**flashcards**](adapters/stdlib/flashcards/) \
  Approved question-and-answer pairs become cards, scheduled by spaced repetition. \
  *box* `no-install` `offline` · near: jeles, hook-compact, ask-later
- <a id="forecast-ask"></a>[**forecast-ask**](adapters/stdlib/forecast-ask/) \
  Write down what a question will come to before you ask it, and grade it after; the record counts how often it was right. \
  *bot* `no-install` `offline` `score` `down` · near: forecasts, pile-gold, market-calls
- <a id="forecasts"></a>[**forecasts**](adapters/stdlib/forecasts/) \
  Write a prediction before the outcome, settle it later with your seal, see your Brier score. \
  *bot* `no-install` `offline` `forecast` `brier` · near: forecast-ask, market-calls, weather-bet
- <a id="handover"></a>[**handover**](adapters/stdlib/handover/) \
  Where one project stands, to hand on: what waits on you, what each stack's last run said step by step, and where each line can be checked. \
  Uses projects, stack. *new* `no-install` `offline` `stack` `step` · near: projects, stack-row, red-on-main
- <a id="invoices"></a>[**invoices**](adapters/stdlib/invoices/) \
  For freelancers: invoices and payments matched by the id pattern you give, never guessed. \
  Uses amounts, bank. *new* `no-install` `offline` · near: share, approved-only, privacy
- <a id="log-kit"></a>[**log-kit**](adapters/stdlib/log-kit/) \
  The engine the logs share: your notes' dated lines read by a short spec of words, numbers and a period, so a new log is a spec, not code. \
  Uses habits. *new* `no-install` `offline` `log` `share` · near: food-log, post-stats, logs
- <a id="market-calls"></a>[**market-calls**](adapters/stdlib/market-calls/) \
  Market calls kept as wagers on the record ('SPY closes up on Friday'), settled later by your seal, with the losers kept. \
  Uses forecasts. *bot* `no-install` `offline` `forecast` `settle` · near: forecasts, forecast-ask, play-checkers
- <a id="milestones"></a>[**milestones**](adapters/stdlib/milestones/) \
  Your child's firsts, words and heights, from your notes, by age. \
  Uses habits. *new* `no-install` `offline` `child` · near: baby-log, syllabus, reading-log
- <a id="nightstand"></a>[**nightstand**](adapters/stdlib/nightstand/) \
  Set heavy things down at night and pick up just one small next step in the morning: at most one thing in hand, and nothing ever deleted. \
  *new* `no-install` `offline` `night` `step` · near: first-run, play-ten-thousand, play-hearts
- <a id="projects"></a>[**projects**](adapters/stdlib/projects/) \
  Every project under one folder: its records, its stacks, and each stack's runs, so you can see what there is to go back to. \
  Uses stack. *new* `no-install` `offline` `stack` `project` · near: handover, stack-share, table
- <a id="readings"></a>[**readings**](adapters/stdlib/readings/) \
  Two hints beside an answer: a number in your files that moved a lot lately, and a date in a log that passed with nothing written since. \
  *box* `no-install` `offline` `numbers` · near: sentences, privacy, bite-serve
- <a id="session-cost"></a>[**session-cost**](adapters/stdlib/session-cost/) \
  Tokens each agent session spent, by day and by repo, summed from its own session files and priced from a table you keep. \
  *new* `no-install` `offline` `agent` `session` · near: agent-transcript, corpus-lens, csv-rows
- <a id="symptoms"></a>[**symptoms**](adapters/stdlib/symptoms/) \
  A symptom diary over time, ready to show a doctor: what, when, how bad, each line cited. \
  *new* `no-install` `offline` · near: syllabus, hours, minutes

#### Tools you run yourself: ideas, not built yet

- <a id="forecast-crowd"></a>**forecast-crowd** (idea) \
  You against the crowd: a prediction market's question copied into your ledger, your probability beside theirs, both scored. \
  Goes online: the market's public API, to read the question and its resolution. *new* `no-install` `online` `forecast` `score` · near: forecasts, tides,
  market-calls
- <a id="mirror-sweep"></a>**mirror-sweep** (idea) \
  When a file is deleted, the copies of it that readers made are found and removed, so your folder stops answering from what is gone. \
  *new* `no-install` `offline` `deleted` `copy` · near: removed, copy-in, pile-sweep
- <a id="post-stats"></a>**post-stats** (idea) \
  Each post's views, upvote ratio and country shares from your notes' dated lines, by day or week, with the fewest people each share can mean. \
  Uses log-kit. *new* `no-install` `offline` `stats` `views` · near: screenshot-stats, reddit-pro, log-kit
- <a id="reddit-api"></a>**reddit-api** (idea) \
  Your own Reddit posts read through Reddit's API on a timer: score, ratio and comments each time, so the first fifteen minutes can be read. \
  Needs praw; BSD-2-Clause. Goes online: Reddit's API, with the credentials of an app you make, to read your own posts. *new* `needs-install` `online` `posts`
  `reddit` · near: reddit-history, reddit, reddit-pro
- <a id="upstream-desk"></a>**upstream-desk** (idea) \
  Your work in other people's projects, in one place: notifications sorted into what needs you, and your open pull requests there. \
  Goes online: GitHub, through gh, with your own login. *bot* `no-install` `online` `pull` `request` · near: contribute, against, restack-open

## Trust and proof

### What runs on your page

- <a id="box-health"></a>[**box-health**](adapters/stdlib/box-health/) \
  Is your willow all right? One line: files it can't read, readers out of date, and when its record was last checked. \
  *new* `no-install` `offline` · near: tip-pin, many-boxes, what-changed
- <a id="contradictions"></a>[**contradictions**](adapters/stdlib/contradictions/) \
  Two passages that disagree about the same date or amount, side by side. \
  *new* `no-install` `offline` `amounts` · near: duplicates, kept-clash, connect
- <a id="export-answers"></a>[**export-answers**](adapters/stdlib/export-answers/) \
  Approved answers, and the question log (counts only, never words), as Markdown or CSV. \
  *box* `no-install` `offline` `count` · near: pgp, asked-again, approved-only
- <a id="fixity"></a>[**fixity**](adapters/stdlib/fixity/) \
  Your folder's files hashed again now and then, the hashes kept on the record, and a file that changed with no edit of yours flagged as rot. \
  *new* `no-install` `offline` `flagged` `hash` · near: hook-replay, hook-pin, what-changed
- <a id="licenses"></a>[**licenses**](adapters/stdlib/licenses/) \
  The licence of every installed dependency, read from its own metadata on this machine: which are copyleft, and which file says so. \
  *new* `no-install` `offline` `dependency` · near: lending, on-this-day, browse
- <a id="outside-addresses"></a>[**outside-addresses**](adapters/stdlib/outside-addresses/) \
  Every outside address your pages load, link to or name, by file and line: what a page reaches for when someone opens it. \
  *new* `no-install` `offline` `link` · near: hosted-by, ref-check, jetbrains
- <a id="pair-drift"></a>[**pair-drift**](adapters/stdlib/pair-drift/) \
  Figures a summary says that its full text doesn't: a draft and its packet side by side, ranges and billions read as written. \
  *new* `no-install` `offline` `ranges` `drift` `writing` · near: contradictions, sheet-drift, connect
- <a id="record-history"></a>[**record-history**](adapters/stdlib/record-history/) \
  Your record in plain sentences: what was asked when, what found nothing, what you approved; places and counts, never the words. \
  *new* `no-install` `offline` `sentence` `count` `everyday` · near: asked-again, export-answers, which-event
- <a id="ref-check"></a>[**ref-check**](adapters/stdlib/ref-check/) \
  Every reference in your files checked: each link to another file, and each quoted line, still there and still saying it. \
  *bot* `no-install` `offline` `quote` `everyday` · near: quote-review, secrets-audit, quotes
- <a id="seals-waiting"></a>[**seals-waiting**](adapters/stdlib/seals-waiting/) \
  What waits on your seal, by subject, read from the record with no row added: what kernel.py out says, for a program that asks often. \
  *new* `no-install` `offline` · near: session-seal, indexed-bite, assistant-scores
- <a id="stale-answers"></a>[**stale-answers**](adapters/stdlib/stale-answers/) \
  Approved answers whose cited passage has changed or gone. Citations are content hashes, so it's exact. \
  *box* `no-install` `offline` · near: retire, test-impact, asked-again
- <a id="weakest-link"></a>[**weakest-link**](adapters/stdlib/weakest-link/) \
  Each answer's inputs marked measured, fitted or assumed, and the result worth its weakest input, never an average. \
  *new* `no-install` `offline` `link` · near: stale-answers, export-answers, retire
- <a id="what-changed"></a>[**what-changed**](adapters/stdlib/what-changed/) \
  What's new, edited or deleted in your folder since the last check, as fingerprint rows. \
  *bot* `no-install` `offline` `everyday` · near: my-installs, box-health, policy-watch
- <a id="world-ids"></a>[**world-ids**](adapters/stdlib/world-ids/) \
  Every file and passage given its Software Heritage ID and IPFS CID, names the rest of the world already uses. \
  *new* `no-install` `offline` `world` `copy` · near: dialect, a11y-check, land

#### What runs on your page: ideas, not built yet

- <a id="copies"></a>**copies** (idea) \
  Which file copies which, as the share of one file's words found in another, so two copies agreeing count as one source. \
  *new* `no-install` `offline` `found` `copy` · near: diverge, why-not, words-zh
- <a id="ocr-noise"></a>**ocr-noise** (idea) \
  Passages that look like OCR damage (stray marks, split words), so a hit on one is read with care before it is quoted. \
  *new* `no-install` `offline` `quote` `noised` · near: hook-shell, sheet-drift, noised-count
- <a id="odd-years"></a>**odd-years** (idea) \
  A year that does not fit its own subject (summer of 1561 in an 1860s account), a likely OCR misreading, listed by line. \
  *new* `no-install` `offline` `ocr` `odd` · near: my-lessons, transcript-redact, ocr

### Checking a model before you trust it

- <a id="narrator-review"></a>[**narrator-review**](adapters/stdlib/narrator-review/) \
  A narrator's corrections to their own transcript, each proposed against the line it fixes and sealed by them; the original stays. \
  *new* `no-install` `offline` `narrator` `propose` · near: consent-register, hosted-by, interview-prep
- <a id="sentence-check"></a>[**sentence-check**](adapters/stdlib/sentence-check/) \
  A sentence said about your boxes, checked by code: each cite served, each box cited, no word or number the boxes lack, your words exact. \
  From: code of [willow-memory/willows-grove](https://github.com/willow-memory/willows-grove), Apache-2.0. *new* `no-install` `offline` `sentence` `lack` ·
  near: model-sentence, sentences, ripgrep

#### Checking a model before you trust it: ideas, not built yet

- <a id="join-check"></a>**join-check** (idea) \
  A connection a model made between two passages, held to your files: each thing it says looked for, and the passage that backs it shown. \
  Uses claim-check, connect. *new* `no-install` `offline` `between` `join` · near: joins, connect, clauses
- <a id="still-kept"></a>**still-kept** (idea) \
  Whether a repo or package is still looked after: last commit, who is left, deprecation notices, and how issues get answered. \
  Goes online: api.github.com, to read public repositories and their recent activity. *new* `no-install` `online` `commit` `left` `upkeep` · near: git-notes,
  provenance, issue-answer

### What guards it


#### What guards it: ideas, not built yet

- <a id="sap-gate"></a>**sap-gate** (idea) \
  The mcp add-on's tool calls checked against SAP/1.0 grants before they run, through openclaw-sap-gate. \
  Needs openclaw-sap-gate; MIT. *new* `needs-install` `offline` `mcp` `tool` · near: stack-check, mcp-lite, cursor

### What it makes for elsewhere

- <a id="backup"></a>[**backup**](adapters/stdlib/backup/) \
  Your record in one zip, every byte and the chain checked before it's kept; never beside your key, and it never reads the key. \
  *new* `no-install` `offline` `chain` `backup` `everyday` · near: diverge, three-two-one, stack-row
- <a id="in-toto"></a>[**in-toto**](adapters/stdlib/in-toto/) \
  A sealed answer exported as an in-toto Statement, the envelope SLSA uses, so others can check it. \
  *new* `no-install` `offline` `envelope` `tool` · near: ro-crate, annotations, prov
- <a id="jeles"></a>[**jeles**](adapters/stdlib/jeles/) \
  Your approved answers as Jeles nuggets (question, answer, sources, who sealed it), and Jeles' own verified nuggets read back as passages. \
  *new* `no-install` `offline` `sources` · near: oakenscroll, pile-gold, almanac
- <a id="merkle"></a>[**merkle**](adapters/stdlib/merkle/) \
  A Merkle tree over the record, so one row can be proven with a handful of hashes, not the whole file. \
  *new* `no-install` `offline` `hash` · near: bite-serve, hook-replay, ci
- <a id="nestor"></a>[**nestor**](adapters/stdlib/nestor/) \
  Answers Nestor records a person has checked, read from a copy of its SQLite store, each citing who checked it and when. \
  *new* `no-install` `offline` `sqlite` `copy` · near: bookmarks, codebase-memory, zotero
- <a id="pgp"></a>[**pgp**](adapters/deps/pgp/) \
  Signs exports and reports with your PGP key, verifiable anywhere. \
  Needs the gpg program, run not linked, and python-gnupg; GPL, BSD-3-Clause. *new* `needs-install` `offline` · near: export-answers, pdf, mcp
- <a id="prov"></a>[**prov**](adapters/stdlib/prov/) \
  The record exported as W3C PROV: what came from what, by which step, sealed by whom. \
  *new* `no-install` `offline` `prov` `tool` · near: cloudevents, annotations, in-toto
- <a id="removed"></a>[**removed**](adapters/stdlib/removed/) \
  A file you are about to delete or archive written on the record first: its name, size and SHA-256, never its words, so the hole stays. \
  *new* `no-install` `offline` `sha` `deleted` · near: copy-in, hook-pin, index-cache
- <a id="ro-crate"></a>[**ro-crate**](adapters/stdlib/ro-crate/) \
  Your willow (the files it reads, its record, your approved answers) as an RO-Crate research object that Zenodo and other archives can read. \
  *new* `no-install` `offline` `tool` · near: in-toto, annotations, cloudevents
- <a id="timeline"></a>[**timeline**](adapters/stdlib/timeline/) \
  A dated timeline of one matter (a dispute, an illness, a tenancy), every line cited, to hand to a lawyer, doctor or council. \
  *new* `no-install` `offline` `timeline` · near: who-said, many-boxes, first-mention
- <a id="tip-pin"></a>[**tip-pin**](adapters/stdlib/tip-pin/) \
  Where your record ends, written somewhere willow can't reach, so rows cut off the end or rewritten are caught where verify can't. \
  *new* `no-install` `offline` `pin` `reach` · near: ci-memo, box-health, ci
- <a id="wayback"></a>[**wayback**](adapters/stdlib/wayback/) \
  The Wayback Machine's copy of a page from a window of days, saved beside your own snapshot and compared with it byte for byte. \
  Uses snapshot. Goes online: archive.org, to find the archived copy and fetch it. *new* `no-install` `online` `snapshot` `window` `sources` · near: snapshot,
  policy-watch, archivebox

#### What it makes for elsewhere: ideas, not built yet

- <a id="git-notes"></a>**git-notes** (idea) \
  Approved answers kept as git notes on the commits they cite, so they travel with the repo to any forge. \
  Needs the git program; GPL, called not linked. *new* `needs-install` `offline` `commit` `forge` · near: repo-mirrors, stale-answers, still-kept
- <a id="in-case"></a>**in-case** (idea) \
  A letter for the people you trust, if something happens to you: where things are and who to call, from your files, sealed by you. \
  *new* `no-install` `offline` `trust` `people` · near: things-ask, fuzzy-people, hook-guard
- <a id="paper-key"></a>**paper-key** (idea) \
  Your key printed as words on paper, to keep somewhere safe, and typed back in to restore it. \
  *new* `no-install` `offline` `prints` `key` · near: notation, print, first-run
- <a id="report"></a>**report** (idea) \
  A self-checking bundle: the record, the approved answers, and a script that re-verifies them on any machine. \
  *box* `no-install` `offline` `bundle` `verified` · near: datasette, redential, jeles

### Tools you run yourself

- <a id="claim-check"></a>[**claim-check**](adapters/stdlib/claim-check/) \
  A claim checked against your sources: the passages that hold all of its parts, the ones that hold only some, and the parts no file names. \
  *new* `no-install` `offline` `claim` `top` · near: thesis, all-passages, typosquat
- <a id="consent-register"></a>[**consent-register**](adapters/stdlib/consent-register/) \
  A narrator's grants, until when or after their death, and the say of each person their story names, sealed; an export refuses the rest. \
  Uses people. *new* `no-install` `offline` `narrator` `story` · near: narrator-review, interview-prep, memoir
- <a id="decisions"></a>[**decisions**](adapters/stdlib/decisions/) \
  A recorded no with its reason and the condition that would reopen it, so a rejection is kept, not forgotten. \
  *new* `no-install` `offline` · near: pile-sweep, synonyms, forecast-ask
- <a id="diverge"></a>[**diverge**](adapters/stdlib/diverge/) \
  Where two copies part, your record and its backup zip or two copies of a folder, down to the first row, file and line that differ. \
  *bot* `no-install` `offline` `copy` `backup` `everyday` · near: backup, three-two-one, restore-drill
- <a id="format-rot"></a>[**format-rot**](adapters/stdlib/format-rot/) \
  Files in formats that may stop opening (old office files, proprietary ones, ones no reader handles), flagged while you can convert them. \
  *new* `no-install` `offline` `office` `rot` · near: office, fixity, sheets
- <a id="kept-clash"></a>[**kept-clash**](adapters/stdlib/kept-clash/) \
  Sealed answers people sent you, side by side: one thing given two dates, times or amounts, or one word defined two ways. \
  Uses share, contradictions. *new* `no-install` `offline` `sent` `amounts` · near: contradictions, share, wasm
- <a id="out-of-scope"></a>[**out-of-scope**](adapters/stdlib/out-of-scope/) \
  How often the kernel rightly says "not in your files": CLINC150's 150 requests as a folder, asked 1,000 that none of them hold. \
  Uses batch-ask. Goes online: raw.githubusercontent.com, CLINC150's data (CC BY 3.0) downloaded once. *new* `no-install` `online` · near: run-answer,
  box-health, bench
- <a id="restore-drill"></a>[**restore-drill**](adapters/stdlib/restore-drill/) \
  A backup zip restored into scratch and verified there, chain and every file, so you know it restores before the day you need it. \
  Uses backup. *new* `no-install` `offline` `backup` `zip` · near: backup, diverge, ci
- <a id="retire"></a>[**retire**](adapters/stdlib/retire/) \
  Proposes setting aside approved answers that no longer hold, each one gone only when you seal it. \
  *bot* `no-install` `offline` `aside` · near: stale-answers, assistant-scores, approved-only
- <a id="session-seal"></a>[**session-seal**](adapters/stdlib/session-seal/) \
  One seal at the end of a session, over everything asked and approved in it: yes, these were my actions. \
  *bot* `no-install` `offline` `bite` `end` · near: rules, seals-waiting, bite-serve
- <a id="stack-row"></a>[**stack-row**](adapters/stdlib/stack-row/) \
  A stack's kept run put on your record as one row: which steps ran, how each ended, and the hash of what each printed, never the words. \
  Uses stack. *new* `no-install` `offline` `stack` `step` · near: stack, hosted-by, run-answer
- <a id="thesis"></a>[**thesis**](adapters/stdlib/thesis/) \
  A thesis's claims, each tied to the source that backs it, and a list of the ones with none. \
  Uses claim-check. *new* `no-install` `offline` `top` `claim` · near: claim-check, all-passages, boxes-here
- <a id="three-two-one"></a>[**three-two-one**](adapters/stdlib/three-two-one/) \
  How many verified copies of your record exist and where, held to three copies, on two kinds of storage, one away from home. \
  Uses backup. *new* `no-install` `offline` `zip` `copy` · near: diverge, backup, duplicates
- <a id="weights-pin"></a>[**weights-pin**](adapters/stdlib/weights-pin/) \
  A local model's weights file hashed before each run and refused when it differs from the hash on its model card. \
  Uses weights-card. *new* `no-install` `offline` `local` `weights` · near: weights-card, model-card, model-fit

#### Tools you run yourself: ideas, not built yet, b to n

- <a id="before-copy"></a>**before-copy** (idea) \
  A file beside its dated before-copy (plan.py.pre-2026-09-30, notes.md.bak) side by side: what changed since the copy was made. \
  *new* `no-install` `offline` · near: garden, policy-watch, milestones
- <a id="box-heir"></a>**box-heir** (idea) \
  A box handed to the person you name (an executor, a carer): read only, your seals kept, theirs their own. \
  *new* `no-install` `offline` `person` · near: consent-register, kept-clash, approved-only
- <a id="chain-check"></a>**chain-check** (idea) \
  A hash-chained JSONL log that isn't willow's own record, checked link by link: where its chain holds, and the first row where it breaks. \
  *new* `no-install` `offline` `chain` `hash` · near: merkle, record-sync, diverge
- <a id="encrypt"></a>**encrypt** (idea) \
  Keeps the record folder encrypted at rest. \
  Needs cryptography; Apache-2.0 or BSD. From: shape of [willow-memory/willow-data-vault](https://github.com/willow-memory/willow-data-vault), Apache-2.0.
  *new* `needs-install` `offline` `rest` · near: key-sentences, ci-memo, route
- <a id="family-box"></a>**family-box** (idea) \
  One box for a household: each person's own seal, and every answer showing whose it is. \
  *new* `no-install` `offline` `person` `family` · near: second-opinion, dialect, family-tree
- <a id="grant"></a>**grant** (idea) \
  Someone else allowed to ask part of your folder: a grant to their key for a path and a time, passed on only narrower, never your seal key. \
  Uses share. From: shape of [willowprotocol.org/specs/meadowcap](https://willowprotocol.org/specs/meadowcap/), none; shape of
  [Deln0r/willow-go](https://github.com/Deln0r/willow-go), MIT. *new* `no-install` `offline` `key` · near: gather, kept-clash, hook-compact
- <a id="line-origin"></a>**line-origin** (idea) \
  Which agent session wrote this line of code: git blame to the commit, then the transcript turn that made it. \
  Needs the git program; GPL, called not linked. *new* `needs-install` `offline` `transcript` `agent` · near: agent-transcript, session-cost,
  transcript-redact
- <a id="losc"></a>**losc** (idea) \
  Does a project pass the Local Only Servers Club's test: no accounts, no cloud, and your data your own? \
  *bot* `no-install` `offline` `local` `server` · near: model-quantized, robinhood, local-model
- <a id="model-recall"></a>**model-recall** (idea) \
  Every sealed answer a model suggested, listed for a second look once you mark its card as flawed; nothing is unsealed for you. \
  *new* `no-install` `offline` `suggests` `second` · near: openai-compatible, model-exam, sort-ask
- <a id="notary"></a>**notary** (idea) \
  The record's newest hash timestamped by an outside time server, so anyone can see it existed by then. \
  Goes online: an RFC 3161 time server you choose, sent only the hash. *new* `no-install` `online` `hash` `existed` · near: opentimestamps, dice-tower,
  persona-card

#### Tools you run yourself: ideas, not built yet, o to y

- <a id="opentimestamps"></a>**opentimestamps** (idea) \
  The record's newest hash anchored by OpenTimestamps, proof that it existed by a given block. \
  Goes online: the OpenTimestamps calendars, sent only the hash. *new* `no-install` `online` `hash` `existed` · near: notary, merkle, three-two-one
- <a id="provenance"></a>**provenance** (idea) \
  Checks a package's Sigstore provenance or PyPI attestation names the repo and commit it claims, before you trust it. \
  Needs sigstore; Apache-2.0. Goes online: the registry and Sigstore's log, to fetch the attestation. *new* `needs-install` `online` `trust` `package` · near:
  port-pypi, in-toto, record-sync
- <a id="quote-review"></a>**quote-review** (idea) \
  A review comment that quotes the repo, checked: does the quoted line still say that at the pull request's head? \
  Goes online: the forge, through the workflow's token, to read the review comments. *new* `no-install` `online` `pull` `request` · near: github-archive,
  ref-check, against
- <a id="record-sync"></a>**record-sync** (idea) \
  Your record kept on two devices through any synced folder, with the chain checked on each before it's trusted. \
  *new* `no-install` `offline` `chain` `trust` · near: chain-check, backup, provenance
- <a id="redential"></a>**redential** (idea) \
  The bundle redential-cli's scan makes, written to the record before you submit it, so what left your machine can be checked later. \
  Needs the redential program, run through npx; Apache-2.0. *new* `needs-install` `offline` `bundle` `left` · near: report, sent-log, tip-pin
- <a id="repo-mirrors"></a>**repo-mirrors** (idea) \
  Checks each mirror of a repo on another forge holds the same commits as the original, so losing a host loses nothing. \
  Needs the git program; GPL, called not linked. Goes online: each mirror's git URL, to read its refs. *new* `needs-install` `online` `commit` `forge` · near:
  repro, git-notes, provenance
- <a id="sheet-drift"></a>**sheet-drift** (idea) \
  A creature's or character's numbers that differ between two of your notes: six hits on one page, eight on another, side by side. \
  *new* `no-install` `offline` `drift` `between` · near: pair-drift, which-one, contradictions
- <a id="signed-commits"></a>**signed-commits** (idea) \
  Which commits are signed, and by whose key, checked on this machine against the keys you trust. \
  Needs the git program; GPL, called not linked. *new* `needs-install` `offline` `trust` `key` · near: provenance, pgp, connect
- <a id="time-capsule"></a>**time-capsule** (idea) \
  A note sealed now and opened on a date you choose, with the record proving it wasn't changed. \
  *new* `no-install` `offline` `open` `choose` · near: prov, hook-compact, fixity
- <a id="witness"></a>**witness** (idea) \
  A second person's seal beside yours, for answers that need two people to agree. \
  *new* `no-install` `offline` `people` `person` · near: fuzzy-people, second-opinion, kept-clash
- <a id="year-claims"></a>**year-claims** (idea) \
  The years your sources give for one event (platted 1868, organised 1865), lined up, so where they differ each side is shown, cited. \
  *new* `no-install` `offline` `claim` `sources` · near: thesis, claim-check, sheet-drift

## Privacy and safety

### What runs on your page

- <a id="a11y-check"></a>[**a11y-check**](adapters/stdlib/a11y-check/) \
  Your documents checked for screen-reader problems: images without descriptions, headings out of order. \
  *new* `no-install` `offline` `screen` `share` · near: skim, digest, key-sentences
- <a id="advisories"></a>[**advisories**](adapters/stdlib/advisories/) \
  Security advisories from a downloaded OSV or GitHub database, matched to your lockfiles: which dependency each names, and since when. \
  *new* `no-install` `offline` `dependency` `lock` · near: typosquat, outdated, risky-code
- <a id="install-scripts"></a>[**install-scripts**](adapters/stdlib/install-scripts/) \
  The install scripts the packages in node_modules would run (preinstall, install, postinstall), each cited by file and line. \
  *new* `no-install` `offline` `package` `install` · near: package-contents, package-docs, code-comments
- <a id="outdated"></a>[**outdated**](adapters/stdlib/outdated/) \
  How old each locked dependency is, and which are yanked, deprecated or two years without a release, from a registry index you downloaded. \
  Uses advisories. *new* `no-install` `offline` `dependency` · near: typosquat, unpinned, jrnl
- <a id="package-contents"></a>[**package-contents**](adapters/stdlib/package-contents/) \
  What's inside a wheel, sdist, npm tarball or .crate before you install it: every file, and any code it runs on install. \
  *new* `no-install` `offline` `install` `package` · near: install-scripts, secure-sum, launcher
- <a id="pii-audit"></a>[**pii-audit**](adapters/stdlib/pii-audit/) \
  Personal data sitting in your files (ID numbers, health details, card numbers), listed by file and line. \
  *new* `no-install` `offline` `numbers` `audit` · near: secrets-audit, contact-audit, privacy
- <a id="risky-code"></a>[**risky-code**](adapters/stdlib/risky-code/) \
  Code lines matching a known-dangerous pattern (command injection, eval, SQL concatenation, broken TLS and more), by file and line, as leads. \
  *new* `no-install` `offline` `command` `match` `security` · near: code-shape, install-scripts, sort
- <a id="secrets-audit"></a>[**secrets-audit**](adapters/stdlib/secrets-audit/) \
  Finds passwords, keys and card numbers sitting in plain files, by file and line, never showing the value. \
  Uses privacy. *bot* `no-install` `offline` `numbers` `key` `everyday` · near: contact-audit, pii-audit, hook-leaks
- <a id="sent-log"></a>[**sent-log**](adapters/stdlib/sent-log/) \
  Which of your passages went to which online model, read from the record by model card: what left this machine and where to. \
  Uses openai-compatible. *new* `no-install` `offline` `left` `log` · near: gaps, play-hearts, model-sentence
- <a id="typosquat"></a>[**typosquat**](adapters/stdlib/typosquat/) \
  Dependency names a letter off from a popular one (reqeusts, lodahs), checked against a list of top packages you downloaded. \
  Uses advisories. *new* `no-install` `offline` `dependency` `package` · near: outdated, advisories, unpinned

#### What runs on your page: ideas, not built yet

- <a id="contact-audit"></a>**contact-audit** (idea) \
  Phone numbers and emails in your files, by file and line, never showing the value; pii-audit reads only numbers it can check. \
  *new* `no-install` `offline` `numbers` `audit` · near: secrets-audit, pii-audit, privacy

### What guards it

- <a id="privacy"></a>[**privacy**](adapters/stdlib/privacy/) \
  Hides phone numbers, home addresses, emails, card, bank and ID numbers, and API keys in what a question prints, and says what it hid. \
  *bot* `no-install` `offline` `numbers` · near: sentences, readings, pii-audit

#### What guards it: ideas, not built yet

- <a id="my-installs"></a>**my-installs** (idea) \
  The skills, plugins, extensions and hooks installed here: what each can touch, and what changed since you last looked. \
  *new* `no-install` `offline` `hook` `skills` `installed` · near: what-changed, policy-watch, skill-picks

### What it makes for elsewhere

- <a id="scrub"></a>[**scrub**](adapters/stdlib/scrub/) \
  Strips the hidden details (EXIF, author, edit history) from a file before you share it. \
  *new* `no-install` `offline` `history` `edit` · near: photos, transcript-redact, bookmarks
- <a id="transcript-redact"></a>[**transcript-redact**](adapters/stdlib/transcript-redact/) \
  An agent transcript with keys, home paths and emails taken out before you share it, each removal listed by line. \
  Uses privacy. *new* `no-install` `offline` `transcript` `agent` · near: scrub, agent-transcript, gather

### Tools you run yourself

- <a id="noised-count"></a>[**noised-count**](adapters/deps/noised-count/) \
  A count of yours, noised by OpenDP before you seal and send it, so your one number doesn't say what your folder holds. \
  Needs opendp; MIT. Uses kart, share. *new* `needs-install` `offline` `job` `count` · near: wasm, wasi-python, kart
- <a id="secure-sum"></a>[**secure-sum**](adapters/deps/secure-sum/) \
  A total of everyone's counts, by Shamir's secret sharing: the one who asked learns the sum, and no one's own count is in any package. \
  Needs shamirs; MIT. Uses kart, share. *new* `needs-install` `offline` `share` `count` · near: share, noised-count, wasi-python

#### Tools you run yourself: ideas, not built yet

- <a id="forget"></a>**forget** (idea) \
  Stops a file being searched, recorded on the chain, so what was taken out is known and nothing else is touched. \
  *new* `no-install` `offline` `known` `chain` · near: ro-crate, merkle, transcript-redact
- <a id="kids"></a>**kids** (idea) \
  A box for a child: answers only from the folder you choose for them, and nothing they can approve. \
  *new* `no-install` `offline` `choose` · near: student-records, export-answers, boxes-here
- <a id="student-records"></a>**student-records** (idea) \
  A box of student records that answers only the teacher who owns it, and logs every look. \
  *new* `no-install` `offline` `log` `student` · near: kids, gradebook, ci-why

## Assistants

Each hands in suggestions through propose. None can approve: every suggestion waits for your seal. Two ways in: MCP tools the host calls when it asks
([hosts](adapters/stdlib/hosts/), [mcp-lite](adapters/stdlib/mcp-lite/)), and a prompt hook that cites your passages at each prompt where the host allows it
([claude-code](adapters/stdlib/claude-code/); [hook-elsewhere](adapters/stdlib/hook-elsewhere/) for the rest).

### What runs on your page

- <a id="instruction-files"></a>[**instruction-files**](adapters/stdlib/instruction-files/) \
  For a folder, which instruction files each coding agent loads (AGENTS.md, CLAUDE.md, GEMINI.md, rules), in what order, with size and hash. \
  *box* `no-install` `offline` `claude` `gemini` · near: agent-transcript, agents-md-check, hook-read-first

### Models that suggest answers

- <a id="in-process"></a>[**in-process**](adapters/deps/in-process/) \
  Suggestions from a GGUF model loaded inside the add-on itself through llama-cpp-python: no server, no port, nothing listening. \
  Needs llama-cpp-python; MIT; licence of the model varies. Uses openai-compatible. *new* `needs-install` `offline` `cpp` `llama` · near: openai-compatible,
  llm-cli, night-batch
- <a id="layered"></a>[**layered**](adapters/deps/layered/) \
  Suggestions from a model bigger than this machine's memory, run here one layer at a time from disk through AirLLM: no server. \
  Needs airllm, and torch, transformers and accelerate through it; Apache-2.0, BSD-3-Clause; licence of the model varies. Uses openai-compatible, in-process.
  *new* `needs-install` `offline` `server` `suggests` · near: in-process, local-model, openai-compatible
- <a id="llm-cli"></a>[**llm-cli**](adapters/deps/llm-cli/) \
  Suggestions through the llm command, so any model its plugins reach (local or hosted) can hand one in, with llm's own log naming the model. \
  Needs llm and the plugin for your model; Apache-2.0. Uses openai-compatible. Goes online: the model its plugin reaches, to ask for suggestions. Hands on
  your question and the passages served, to the llm command and the model it runs. *new* `needs-install` `online` `local` `openai` · near: in-process,
  openai-compatible, night-batch
- <a id="local-model"></a>[**local-model**](adapters/stdlib/local-model/) \
  Suggestions from a model on this machine only, such as Ollama, llama.cpp's server, llamafile, KoboldCpp or Jan. \
  Uses openai-compatible, model-window. Reaches this machine only. From: code of [willow-memory/ratatosk](https://github.com/willow-memory/ratatosk),
  Apache-2.0. *new* `no-install` `this-machine` `cpp` `jan` · near: openai-compatible, in-process, model-shelf
- <a id="mcp-sampling"></a>[**mcp-sampling**](adapters/stdlib/mcp-sampling/) \
  Suggestions from whatever model your MCP client already runs, asked through MCP sampling, so willow needs no model or key of its own. \
  Uses openai-compatible. Hands on your question and the passages served, to the model your MCP client runs. *new* `no-install` `to-a-model` `mcp` `client` ·
  near: cursor, opencode, windsurf
- <a id="night-batch"></a>[**night-batch**](adapters/stdlib/night-batch/) \
  Questions waiting for suggestions batched into one local-model run overnight, stopped the moment you're back. \
  Uses local-model. Reaches this machine only. *new* `no-install` `this-machine` `local` · near: llm-cli, in-process, openai-compatible
- <a id="openai-compatible"></a>[**openai-compatible**](adapters/stdlib/openai-compatible/) \
  Suggestions from any OpenAI-compatible endpoint you choose (LM Studio, vLLM, LocalAI, OpenRouter, Groq, Mistral...), citing your passages. \
  Uses sentence-check, privacy. Goes online: the endpoint you configure, to ask for suggestions. *new* `no-install` `online` `cpp` `llama` · near: in-process,
  llm-cli, local-model
- <a id="translate"></a>[**translate**](adapters/stdlib/translate/) \
  An answer translated by a local model, the original kept beside it, the translation held until you seal it. \
  Uses local-model, openai-compatible. Reaches this machine only. *new* `no-install` `this-machine` `local` `held` · near: night-batch, in-process, llm-cli

#### Models that suggest answers: ideas, not built yet

- <a id="basic-memory"></a>**basic-memory** (idea) \
  Basic Memory's Markdown notes where an AI wrote them: each observation and relation handed in through propose, waiting for your seal. \
  *new* `no-install` `offline` `handed` `propose` · near: memory-import, hermes, hook-feedback
- <a id="bedrock"></a>**bedrock** (idea) \
  Suggestions from a model on Amazon Bedrock, under your own AWS account and region, citing your passages. \
  Needs boto3; Apache-2.0. Goes online: Amazon Bedrock's endpoint in your region, to ask for suggestions. *new* `needs-install` `online` `citing` · near:
  cite-honesty, claude, sort-ask
- <a id="browser-model"></a>**browser-model** (idea) \
  Suggestions from a model running in your browser, Chrome's built-in model or one run on WebGPU, through a page served on this machine. \
  Reaches this machine only. *new* `no-install` `this-machine` `browser` · near: mlx, night-batch, os-model
- <a id="claude"></a>**claude** (idea) \
  Suggestions from Claude through the Anthropic API, citing your passages. \
  Needs anthropic; MIT. Goes online: api.anthropic.com, to ask for suggestions. *new* `needs-install` `online` `citing` `claude` · near: claude-code,
  cite-honesty, bedrock
- <a id="hermes"></a>**hermes** (idea) \
  Hermes Agent asking your folder as a plugin, and its memories, and what its dreaming plugin consolidates, handed in through propose. \
  *new* `no-install` `offline` `handed` `propose` · near: basic-memory, memory-import, hook-feedback
- <a id="memory-import"></a>**memory-import** (idea) \
  An AI assistant's memory store, SQLite or Markdown, handed in through propose: one suggestion per memory, none trusted until you seal it. \
  *new* `no-install` `offline` `handed` `propose` · near: basic-memory, hermes, hook-feedback
- <a id="mlx"></a>**mlx** (idea) \
  Suggestions from a model run on Apple silicon through MLX, on this Mac alone. \
  Needs mlx-lm, on Apple silicon only; MIT; licence of the model varies. *new* `needs-install` `offline` `apple` `silicon` · near: browser-model, os-model,
  model-fit
- <a id="os-model"></a>**os-model** (idea) \
  Suggestions from the model built into the operating system, such as Apple's Foundation Models: nothing to download, nothing leaving it. \
  Needs macOS 26 with Apple Intelligence on, and a small Swift helper; Apple's terms. *new* `needs-install` `offline` `apple` `download` · near: mlx,
  browser-model, local-model
- <a id="plain-language"></a>**plain-language** (idea) \
  An approved answer rewritten in plain language by a model, the rewrite held until you seal it. \
  *new* `no-install` `offline` `held` · near: translate, hook-tiers, memory-import
- <a id="second-opinion"></a>**second-opinion** (idea) \
  Two assistants' suggestions for the same question side by side, each waiting for its own seal. \
  *new* `no-install` `offline` `assistant` `waiting` · near: assistant-scores, contradictions, kept-clash

### Checking a model before you trust it

- <a id="assistant-scores"></a>[**assistant-scores**](adapters/stdlib/assistant-scores/) \
  How often each assistant's suggestions were sealed or set aside, from the record. \
  Uses openai-compatible. *new* `no-install` `offline` `score` `aside` · near: retire, play-ten-thousand, seals-waiting
- <a id="connect"></a>[**connect**](adapters/stdlib/connect/) \
  What a model on this machine says connects two passages of yours, in a few sentences, each number and name it gives checked against them. \
  Uses model-sentence. Reaches this machine only. *new* `no-install` `this-machine` `sentence` `numbers` · near: model-sentence, contradictions, hosted-by
- <a id="fix-book"></a>[**fix-book**](adapters/stdlib/fix-book/) \
  Each fix you allowed, kept on the record by its shape, and tried again on the next failure of that shape before any model is asked. \
  *new* `no-install` `offline` `replayed` · near: hook-replay, hook-compact, asked-again
- <a id="model-card"></a>[**model-card**](adapters/stdlib/model-card/) \
  A card naming the model behind an assistant (version or weights hash, where it runs, licence, limits), on the record for each suggestion. \
  Uses weights-card. *new* `no-install` `offline` `hash` `weights` · near: weights-card, local-model, weights-pin
- <a id="model-drift"></a>[**model-drift**](adapters/stdlib/model-drift/) \
  Your frozen questions asked again of a model now and then, flagging when its answers change while its name and card stay the same. \
  Uses openai-compatible. Goes online: the endpoint you configure, to ask your questions again. *new* `no-install` `online` · near: model-card, same-way,
  model-exam
- <a id="model-exam"></a>[**model-exam**](adapters/stdlib/model-exam/) \
  Any model scored against the answers you sealed, your own questions as its exam, before you trust its suggestions. \
  Uses openai-compatible. Goes online: the endpoint you configure, to ask your sealed questions. *new* `no-install` `online` `score` · near: same-way,
  model-drift, night-batch
- <a id="model-fit"></a>[**model-fit**](adapters/stdlib/model-fit/) \
  Whether this machine's GPU, NPU or Apple silicon can run a local model, and about how fast, before you download one. \
  *new* `no-install` `offline` `local` `weights` · near: model-shelf, weights-card, model-quantized
- <a id="model-quantized"></a>[**model-quantized**](adapters/stdlib/model-quantized/) \
  Finds the smallest quantized local model that still gets your box's own questions right, so suggestions come faster. \
  Uses local-model, model-exam. Reaches this machine only. *new* `no-install` `this-machine` `local` · near: model-shelf, model-fit, local-model
- <a id="model-sentence"></a>[**model-sentence**](adapters/stdlib/model-sentence/) \
  One sentence a model on this machine says about your boxes, struck and left to code when it adds a word or number they lack. \
  Uses sentence-check. Reaches this machine only. From: code of [willow-memory/willows-grove](https://github.com/willow-memory/willows-grove), Apache-2.0.
  *new* `no-install` `this-machine` `lack` `sentence` · near: connect, sentence-check, hosted-by
- <a id="model-shelf"></a>[**model-shelf**](adapters/stdlib/model-shelf/) \
  Every model already on this machine (Ollama, LM Studio, Jan, GPT4All, the Hugging Face cache): its runtime, size, quantization and hash. \
  Uses weights-card. *new* `no-install` `offline` `jan` `ollama` · near: model-quantized, weights-card, model-fit
- <a id="model-window"></a>[**model-window**](adapters/stdlib/model-window/) \
  The context window a local model really runs with, read from its server, and a chat that won't fit it refused whole, never cut. \
  Reaches this machine only. From: code of [willow-memory/ratatosk](https://github.com/willow-memory/ratatosk), Apache-2.0. *new* `no-install` `this-machine`
  `local` `refuses` · near: local-model, model-fit, model-card
- <a id="same-way"></a>[**same-way**](adapters/stdlib/same-way/) \
  A local model asked each of your box's questions three times, and how often its answer flips: one that answers the same way can be built on. \
  Uses openai-compatible. Reaches this machine only. *new* `no-install` `this-machine` `local` · near: model-exam, model-drift, night-batch
- <a id="suspects"></a>[**suspects**](adapters/stdlib/suspects/) \
  Where a bug most likely is: the functions your failing tests ran and your passing tests mostly didn't, ranked, before anyone reads the code. \
  *new* `no-install` `offline` `function` `test` · near: hook-sequence, by-function, mutants
- <a id="weights-card"></a>[**weights-card**](adapters/stdlib/weights-card/) \
  A model card filled in from the weights file's own GGUF or safetensors header: architecture, quantization, context length, licence. \
  *new* `no-install` `offline` `weights` `quantization` · near: model-shelf, weights-pin, model-fit

#### Checking a model before you trust it: ideas, not built yet

- <a id="cassettes"></a>**cassettes** (idea) \
  Each exchange with a model kept as a row (what was asked and came back, the model, its seed), replayed later as a test, drift found by diff. \
  *bot* `no-install` `offline` `drift` `replayed` · near: hook-replay, lending, model-drift
- <a id="cite-honesty"></a>**cite-honesty** (idea) \
  How often each model's suggestions were refused at propose for citing a passage the last bite never returned, read from the record. \
  *new* `no-install` `offline` `citing` `refuses` · near: hook-cite, assistant-scores, sent-log
- <a id="ladder"></a>**ladder** (idea) \
  Your files first, then sources you trust such as Jeles and Nestor, then a model, stopping at the first that answers, kept for next time. \
  *bot* `no-install` `offline` `jeles` `nestor` · near: jeles, first-mention, nestor
- <a id="pool-fit"></a>**pool-fit** (idea) \
  How many passages a model on this machine can be handed at once, measured on your own questions, before its answers add what they lack. \
  Reaches this machine only. *new* `no-install` `this-machine` `fit` `lack` · near: model-sentence, model-exam, model-fit
- <a id="rat"></a>**rat** (idea) \
  ratatosk's coding seat and test fixer: code tries small fixes first, a local model one function at a time, nothing written without your y. \
  Needs willow-ratatosk, by version; Apache-2.0. Uses local-model. Reaches this machine only. *new* `needs-install` `this-machine` `local` `test` · near:
  translate, local-model, mutants
- <a id="schema-check"></a>**schema-check** (idea) \
  A model's answer held to a JSON schema before anything reads it, and a reply that doesn't fit recorded as a result, not lost as an error. \
  *box* `no-install` `offline` `fit` `result` · near: weights-pin, pool-fit, model-fit
- <a id="silence-log"></a>**silence-log** (idea) \
  A model that ran and said nothing kept as its own row, so silence is told apart from a model that never ran. \
  *bot* `no-install` `offline` `told` `ran` · near: cursor-chats, stack-row, who-said

### In your editor

- <a id="copilot"></a>[**copilot**](adapters/stdlib/copilot/) \
  GitHub Copilot, in VS Code and in its own CLI, asks your folder through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` `cli` · near: codex-cli, cursor, opencode
- <a id="cursor"></a>[**cursor**](adapters/stdlib/cursor/) \
  Cursor asks your folder and hands in suggestions, through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` · near: opencode, windsurf, zed
- <a id="windsurf"></a>[**windsurf**](adapters/stdlib/windsurf/) \
  Windsurf asks your folder and hands in suggestions, through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` · near: cursor, opencode, zed
- <a id="zed"></a>[**zed**](adapters/stdlib/zed/) \
  Zed's assistant asks your folder and hands in suggestions, through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` · near: cursor, opencode, windsurf

### With an AI assistant

- <a id="aider"></a>[**aider**](adapters/stdlib/aider/) \
  Aider reads answers from your folder with its /run command, file and line included. \
  Uses hosts. *new* `no-install` `offline` · near: launcher, emacs, browse
- <a id="claude-code"></a>[**claude-code**](adapters/stdlib/claude-code/) \
  Claude Code sees cited passages from your folder with each prompt, through its prompt hook. \
  Uses mcp-lite. Hands on the passages served for each prompt, to Claude Code's model. *bot* `no-install` `to-a-model` `hook` `prompt` · near: hook-elsewhere,
  gemini-cli, hook-impact
- <a id="codex-cli"></a>[**codex-cli**](adapters/stdlib/codex-cli/) \
  OpenAI's Codex CLI asks your folder and hands in suggestions, through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` `cli` · near: cursor, opencode, windsurf
- <a id="gemini-cli"></a>[**gemini-cli**](adapters/stdlib/gemini-cli/) \
  Google's Gemini CLI asks your folder and hands in suggestions, through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` `cli` · near: codex-cli, cursor, opencode
- <a id="hosts"></a>[**hosts**](adapters/stdlib/hosts/) \
  One table of the assistants that take an MCP server, printing the lines that register willow with any of them. \
  Uses mcp-lite, pipe. *new* `no-install` `offline` `mcp` `assistant` · near: hook-elsewhere, gemini-cli, claude-code
- <a id="mcp"></a>[**mcp**](adapters/deps/mcp/) \
  Lets any MCP client, such as an AI assistant or editor, ask your folder and hand in suggestions. \
  Needs mcp; MIT. Hands on the passages served for each ask, and what waits on you, to the MCP client's model. *new* `needs-install` `to-a-model` `mcp`
  `assistant` · near: mcp-lite, zed, cursor
- <a id="mcp-lite"></a>[**mcp-lite**](adapters/stdlib/mcp-lite/) \
  The mcp add-on's three tools with nothing to install: the protocol by hand, standard library only. \
  Hands on the passages served for each ask, and what waits on you, to the MCP client's model. *box* `no-install` `to-a-model` `mcp` · near: mcp, copilot,
  cursor
- <a id="opencode"></a>[**opencode**](adapters/stdlib/opencode/) \
  OpenCode asks your folder and hands in suggestions, through the mcp add-on. \
  Uses hosts. *new* `no-install` `offline` `mcp` · near: cursor, windsurf, zed

### What guards it, a to h

- <a id="approved-only"></a>[**approved-only**](adapters/stdlib/approved-only/) \
  The one file an AI model may read: only the passages you approved, under ids it can't guess, and nothing else. \
  *bot* `no-install` `offline` · near: retire, stack, consent-register
- <a id="hook-ask-first"></a>[**hook-ask-first**](adapters/stdlib/hook-ask-first/) \
  A PreToolUse hook that refuses reading by hand a file one of your boxes holds, until that box has been asked this session. \
  Uses hook-shell, stack. *new* `no-install` `offline` `pretooluse` `refuses` `hooks` · near: hook-read-first, hook-leaks, hook-cite
- <a id="hook-checks"></a>[**hook-checks**](adapters/stdlib/hook-checks/) \
  A PostToolUse hook that runs the repo's fast checks on the file just edited and hands back only what failed, the same for the same file. \
  Hands on whether the file just edited compiles, and what failed in the tests that reach it, to the assistant's model. *new* `no-install` `to-a-model`
  `fails` `edit` `hooks` · near: hook-errors, hook-pin, hook-impact
- <a id="hook-compact"></a>[**hook-compact**](adapters/stdlib/hook-compact/) \
  A PreCompact hook that prints what the record holds open (seals waiting, questions unanswered), so it survives the assistant's summary. \
  Uses digest. Hands on the waiting suggestions' text and reasons, to the assistant's model before it summarises. *box* `no-install` `to-a-model` `waiting`
  `assistant` `hooks` · near: digest, sort-ask, seals-waiting
- <a id="hook-elsewhere"></a>[**hook-elsewhere**](adapters/stdlib/hook-elsewhere/) \
  The prompt hook for Gemini CLI, Codex and opencode, wherever they take hooks, held to Claude Code's answer byte for byte. \
  Uses claude-code. Hands on the passages served for each prompt, to the model of the assistant it hooks (Gemini CLI, Codex, opencode). *box* `no-install`
  `to-a-model` `gemini` `claude` `hooks` · near: claude-code, gemini-cli, hook-fail-closed
- <a id="hook-errors"></a>[**hook-errors**](adapters/stdlib/hook-errors/) \
  Each failed command an assistant runs kept as a row of its hash and exit code, so the third time it fails it's named, not retried blind. \
  *new* `no-install` `offline` `assistant` `hash` `hooks` · near: hook-read-first, hook-handoff, hook-impact
- <a id="hook-fail-closed"></a>[**hook-fail-closed**](adapters/stdlib/hook-fail-closed/) \
  Wraps any hook so a crash, a timeout or output it can't read blocks the tool, where Claude Code, Gemini CLI, Codex and Cursor let it run. \
  *new* `no-install` `offline` `codex` `gemini` `hooks` · near: hook-fuzz, hook-errors, hook-elsewhere
- <a id="hook-feedback"></a>[**hook-feedback**](adapters/stdlib/hook-feedback/) \
  Your corrections to an assistant (no, wrong, I said) caught by fixed patterns at each prompt and handed in through propose, to keep or drop. \
  *new* `no-install` `offline` `handed` `propose` `hooks` · near: word-layers, hermes, memory-import
- <a id="hook-fuzz"></a>[**hook-fuzz**](adapters/stdlib/hook-fuzz/) \
  Throws empty, malformed, oversized and non-UTF-8 input at a hook and fails it if any crash it, since a crashed hook lets the tool run. \
  *new* `no-install` `offline` `crash` `fails` `hooks` · near: hook-fail-closed, fuzz, hook-replay

#### What guards it, h to h

- <a id="hook-guard"></a>[**hook-guard**](adapters/stdlib/hook-guard/) \
  A PreToolUse hook that blocks, by fixed rule, never judgment, a call that would read your key, seal with it, or write your record. \
  *box* `no-install` `offline` `pretooluse` `key` `hooks` · near: hook-impact, hook-ask-first, hook-leaks
- <a id="hook-handoff"></a>[**hook-handoff**](adapters/stdlib/hook-handoff/) \
  A Stop hook that writes where the session ended, and the next session's first prompt gets it back, so nothing rides on memory. \
  Hands on the session's id and the folder it ended in, never your files' words, to the next session's model. *new* `no-install` `to-a-model` `assistant`
  `prompt` `hooks` · near: hook-read-first, hook-errors, hook-impact
- <a id="hook-impact"></a>[**hook-impact**](adapters/stdlib/hook-impact/) \
  Before an edit, a hook hands the assistant every place in your files that names what it's about to change, by file and line. \
  Uses habits. Hands on the lines of your files that name a file before it is edited, to the assistant's model. *box* `no-install` `to-a-model` `assistant`
  `edit` `hooks` · near: hook-read-first, hook-handoff, hook-errors
- <a id="hook-leaks"></a>[**hook-leaks**](adapters/stdlib/hook-leaks/) \
  A PreToolUse hook that refuses a write or command holding a key, password or card number, by the privacy add-on's shapes, naming the kind. \
  Uses privacy. *box* `no-install` `offline` `pretooluse` `refuses` `hooks` · near: hook-read-first, hook-ask-first, hook-impact
- <a id="hook-pin"></a>[**hook-pin**](adapters/stdlib/hook-pin/) \
  A hook's SHA-256 and command, pinned once you seal them, so a hook that changed since is named before it runs, never trusted silently. \
  *new* `no-install` `offline` `sha` `pin` `hooks` · near: hook-replay, removed, ci-memo
- <a id="hook-read-first"></a>[**hook-read-first**](adapters/stdlib/hook-read-first/) \
  A PreToolUse hook that refuses an edit to a file the assistant hasn't read this session, or that changed since, each read kept as a hash. \
  *new* `no-install` `offline` `assistant` `session` `hooks` · near: hook-impact, hook-handoff, hook-errors
- <a id="hook-replay"></a>[**hook-replay**](adapters/stdlib/hook-replay/) \
  Every hook's answer kept as a row of the hashes of what it got and said; check runs it again to prove the same input gets the same answer. \
  *new* `no-install` `offline` `hash` `hooks` · near: hook-errors, hook-pin, ci
- <a id="hook-shell"></a>[**hook-shell**](adapters/stdlib/hook-shell/) \
  A command split as the shell will split it (quotes, variables, chained commands) before any rule judges it, so spelling can't dodge a rule. \
  *new* `no-install` `offline` `command` `judge` `hooks` · near: hook-errors, shell, hook-impact
- <a id="hook-start"></a>[**hook-start**](adapters/stdlib/hook-start/) \
  A SessionStart hook that hands the assistant what needs you, read the way digest reads it, so opening a session writes nothing. \
  Uses digest. Hands on what needs you, its dated lines and waiting suggestions included, to the assistant's model at the session's start. *bot* `no-install`
  `to-a-model` `assistant` `coming` `hooks` · near: digest, hook-impact, browse
- <a id="hook-stop"></a>[**hook-stop**](adapters/stdlib/hook-stop/) \
  A Stop hook that won't let an assistant's turn end while the record doesn't verify or its changes aren't committed, and says which. \
  *box* `no-install` `offline` `assistant` `end` `hooks` · near: hook-handoff, hook-read-first, hook-impact

#### What guards it: ideas, not built yet

- <a id="hook-cite"></a>**hook-cite** (idea) \
  A hook that refuses an assistant's claim citing a passage the box never served it, checked against the record by id. \
  *new* `no-install` `offline` `refuses` `assistant` `hooks` · near: hook-ask-first, claim-check, cite-honesty
- <a id="hook-sequence"></a>**hook-sequence** (idea) \
  Rules over what an assistant did before, not just this call: no push until the tests ran on this commit, so many deletions a session. \
  *new* `no-install` `offline` `session` `assistant` `hooks` · near: hook-ask-first, hook-read-first, hook-stop
- <a id="hook-tiers"></a>**hook-tiers** (idea) \
  Edits sorted into tiers by the paths they touch, and the top tier held as a proposal until you seal it, by a rule you can read. \
  *new* `no-install` `offline` `edit` `held` `hooks` · near: translate, plain-language, hook-read-first
- <a id="serve-piles"></a>**serve-piles** (idea) \
  serve's piles grouped on all four W's (who, when, what, where), not where alone, so a model meets a question from every box that touched it. \
  *new* `no-install` `offline` `served` `alone` · near: pile-serve, pile-rungs, words-pl

### What it makes for elsewhere

- <a id="folder-card"></a>[**folder-card**](adapters/stdlib/folder-card/) \
  A card for your folder itself (what the files are, their dates, the gaps you know of), made from your files and notes, as a model's context. \
  Uses gaps. *new* `no-install` `offline` `gaps` · near: gaps, persona-card, approved-only

### Tools you run yourself

- <a id="persona-card"></a>[**persona-card**](adapters/stdlib/persona-card/) \
  A persona written as a card and compiled into the same system-prompt bytes every time, with the prompt's hash on the record. \
  *box* `no-install` `offline` · near: folder-card, tip-pin, consent-register

#### Tools you run yourself: ideas, not built yet

- <a id="issue-answer"></a>**issue-answer** (idea) \
  A workflow that drafts an answer to a new issue from the repo's own docs, each line cited, posted only once a maintainer seals it. \
  Goes online: the forge, through the workflow's token, to post an answer once it is sealed. *new* `no-install` `online` `docs` `posts` · near:
  screenshot-stats, repo-index, pr-context
- <a id="mcp-by-hash"></a>**mcp-by-hash** (idea) \
  Your passages served as MCP resources named by their SHA-256, so an assistant cites the bytes it read; a changed one gets a new name. \
  *bot* `no-install` `offline` `sha` `assistant` · near: copy-in, model-card, bite-serve
- <a id="mex"></a>**mex** (idea) \
  mex's project memory for coding agents: its scaffold read as cited passages, and what an agent writes back held for your seal. \
  *new* `no-install` `offline` `memory` `agent` · near: instruction-files, hook-handoff, pieces

### Works on willow itself

- <a id="forge"></a>[**forge**](adapters/deps/forge/) \
  A sentence in, the add-ons it means out: a plan with its forks, for the Forge's checkpoint to settle and the person to seal before it runs. \
  Needs forge-play; Apache-2.0. Uses stack, similar. *new* `needs-install` `offline` `sentence` `forge` · near: stack-share, kart, sentences

## Ways to use it

### What runs on your page

- <a id="deep-links"></a>[**deep-links**](adapters/stdlib/deep-links/) \
  Each answer as a link that opens the file at the line (RFC 5147 lines, browser text fragments). \
  *new* `no-install` `offline` `link` `clicks` · near: jetbrains, browse, umami-clicks

### In your terminal

- <a id="first-run"></a>[**first-run**](adapters/stdlib/first-run/) \
  First run in one step: asks where your files are, sets up willow's record and your key, copies in a starter words list, prints a launcher. \
  *new* `no-install` `offline` `launcher` `starter` `everyday` · near: starter-words, nicknames, launcher
- <a id="pipe"></a>[**pipe**](adapters/stdlib/pipe/) \
  Questions in on standard input, answers out one per line: JSON lines, or file:line: text for grep and fzf. \
  *box* `no-install` `offline` `json` · near: vim, shell, emacs
- <a id="sentences"></a>[**sentences**](adapters/stdlib/sentences/) \
  Answers as sentences instead of JSON, each with its file and line. \
  *new* `no-install` `offline` `sentence` · near: readings, consent-register, privacy
- <a id="shell"></a>[**shell**](adapters/stdlib/shell/) \
  A willow command and tab completion for bash, zsh, fish and PowerShell, on Linux, macOS and Windows. \
  *new* `no-install` `offline` `shell` `bash` · near: pipe, shell-history, hook-shell

#### In your terminal: ideas, not built yet

- <a id="tui"></a>**tui** (idea) \
  A full-screen terminal view to ask, read passages and approve, in curses. \
  *new* `no-install` `offline` `full` `screen` · near: approved-only, browse, jeles
- <a id="warm"></a>**warm** (idea) \
  The kernel kept running between questions on this machine, so each question skips the start-up. \
  Reaches this machine only. *new* `no-install` `this-machine` `between` · near: run-answer, stack-row, pile-store

### In your editor

- <a id="emacs"></a>[**emacs**](adapters/stdlib/emacs/) \
  Answers in an Emacs compilation buffer, each a jump to its file and line. \
  Uses hosts. *new* `no-install` `offline` `jump` `command` · near: vim, vscode, pipe
- <a id="jetbrains"></a>[**jetbrains**](adapters/stdlib/jetbrains/) \
  An external tool for IntelliJ, PyCharm and the rest, with answers as links to file and line. \
  Uses hosts. *new* `no-install` `offline` `link` · near: vscode, privacy, deep-links
- <a id="vim"></a>[**vim**](adapters/stdlib/vim/) \
  Answers in Vim and Neovim's quickfix list, each a jump to its file and line. \
  Uses hosts. *new* `no-install` `offline` `jump` · near: emacs, pipe, vscode
- <a id="vscode"></a>[**vscode**](adapters/stdlib/vscode/) \
  A VS Code task whose answers land in the Problems panel, each a jump to its file and line. \
  Uses hosts. *new* `no-install` `offline` `jump` · near: emacs, vim, jetbrains

#### In your editor: ideas, not built yet

- <a id="obsidian"></a>**obsidian** (idea) \
  Ask from inside Obsidian, answers as links to the note and line. \
  Reaches this machine only. *new* `no-install` `this-machine` `link` `obsidian` · near: jetbrains, notes, deep-links

### In your browser or on your desktop

- <a id="browse"></a>[**browse**](adapters/stdlib/browse/) \
  Your folder in your web browser: ask, read each answer at its file and line, and approve suggestions with a click, from this machine only. \
  Reaches this machine only. *new* `no-install` `this-machine` `web` `everyday` · near: launcher, annotations, digest
- <a id="launcher"></a>[**launcher**](adapters/stdlib/launcher/) \
  Ask from Alfred, Raycast, KRunner or PowerToys Run, answers with file and line. \
  *new* `no-install` `offline` · near: profile, aider, browse
- <a id="static-search"></a>[**static-search**](adapters/deps/static-search/) \
  An exported page of approved answers with its own search built in, no server of its own, served from any static host. \
  Needs Pagefind, its Python package pagefind and its program pagefind-bin; MIT. *box* `needs-install` `offline` `search` · near: mcp, record-sql, wasm

#### In your browser or on your desktop: ideas, not built yet

- <a id="datasette"></a>**datasette** (idea) \
  Your record and approved answers browsable in Datasette, read only: tables, facets and SQL on this machine. \
  Needs Datasette; Apache-2.0. Reaches this machine only. *new* `needs-install` `this-machine` `sql` · near: record-sql, report, export-answers
- <a id="desktop"></a>**desktop** (idea) \
  A small window to ask and approve, with nothing to install: Python's own tkinter. \
  *new* `no-install` `offline` `window` · near: copilot, static-search, cursor
- <a id="kiosk"></a>**kiosk** (idea) \
  A shared machine in a library or classroom: one box, ask only, nobody's key on it. \
  Reaches this machine only. *new* `no-install` `this-machine` `share` `key` · near: share, secure-sum, videos

### From your phone, by voice or by email

- <a id="wake-gate"></a>[**wake-gate**](adapters/deps/wake-gate/) \
  Ask out loud after a wake word you chose: audio before it is never transcribed, kept or sent. \
  Needs onnxruntime, numpy and faster-whisper; MIT, BSD-3-Clause, MIT. A wake word model you give it, trained the openWakeWord way; openWakeWord's own are CC
  BY-NC-SA 4.0. From: code of [willow-memory/willow-mcp](https://github.com/willow-memory/willow-mcp), Apache-2.0; code of
  [dscripka/openWakeWord](https://github.com/dscripka/openWakeWord), Apache-2.0. *new* `needs-install` `offline` `loud` `transcribed` · near: dictate, pdf,
  ocr

#### From your phone, by voice or by email: ideas, not built yet

- <a id="dictate"></a>**dictate** (idea) \
  Ask out loud: your question spoken and turned to text on this machine. \
  Needs faster-whisper; MIT. Goes online: the model, downloaded once. *new* `needs-install` `online` `turns` `loud` · near: wake-gate, oakenscroll, misheard
- <a id="email-ask"></a>**email-ask** (idea) \
  Ask by emailing yourself; the answer comes back as a reply with its sources. \
  Goes online: your own mail server, over IMAP and SMTP, to read questions and reply. *new* `no-install` `online` `sources` `replies` · near: tower-math,
  jeles, bot-venv
- <a id="home-assistant"></a>**home-assistant** (idea) \
  Ask through Home Assistant's voice assistant, answered from your files. \
  Goes online: your Home Assistant, on your own network, to answer its voice assistant. *new* `no-install` `online` `voice` `home` · near: home-sensors,
  mcp-sampling, browse
- <a id="qr"></a>**qr** (idea) \
  An answer as a QR code on screen, to carry it to your phone without the network. \
  *new* `no-install` `offline` `carry` `network` · near: scrub, a11y-check, indexed-bite
- <a id="speak"></a>**speak** (idea) \
  Reads answers aloud. \
  Needs pyttsx3; MPL-2.0. *new* `needs-install` `offline` · near: willow-box, aider, debts
- <a id="telegram-bot"></a>**telegram-bot** (idea) \
  Ask from your phone through a Telegram bot only you can talk to. \
  Goes online: api.telegram.org, to receive your questions and send answers. *new* `no-install` `online` `telegram` `bot` · near: bot-venv, contact-audit,
  chats

### Several add-ons at once

- <a id="many-boxes"></a>[**many-boxes**](adapters/stdlib/many-boxes/) \
  One page from several willow records at once (each one's digest, export, timeline or readings), every line still cited where it came from. \
  *new* `no-install` `offline` `timeline` `digest` `everyday` · near: stack, repo-digest, timeline
- <a id="stack"></a>[**stack**](adapters/stdlib/stack/) \
  One page made from several add-ons run in the order you list them, their results grouped so the biggest come first. \
  *new* `no-install` `offline` `stack` `several` · near: many-boxes, word-layers, stack-bridges
- <a id="stack-share"></a>[**stack-share**](adapters/stdlib/stack-share/) \
  A stack you sealed with the Forge, written out to share: your sentence, each choice and why, each step's promises, and the stack to run. \
  Uses forge, stack. *new* `no-install` `offline` `stack` `forge` · near: forge, stack, kart

### Other ways in


#### Other ways in: ideas, not built yet

- <a id="pr-context"></a>**pr-context** (idea) \
  On a pull request, the passages in the repo's docs that name the files it changes, posted as one comment. \
  Goes online: the forge, through the workflow's token, to post the comment. *new* `no-install` `online` `pull` `request` · near: against, quote-review,
  github-archive
- <a id="safe-app"></a>**safe-app** (idea) \
  willow as a SAFE app: installed from the SAFE App Store, authorized per session, and deleted clean. \
  *new* `no-install` `offline` `store` `safe` · near: vectors, memory-import, session-cost
- <a id="socratic"></a>**socratic** (idea) \
  Asks you questions about your own notes instead of answering, each citing the passage it asked from. \
  *new* `no-install` `offline` `citing` · near: equations, run-answer, oakenscroll
- <a id="willow-box"></a>**willow-box** (idea) \
  Ask from a Willow voice box on your counter: its application server sends your words here and reads the answer back. \
  Goes online: your Willow Application Server, on your own network, to answer what the box heard. From: shape of
  [HeyWillow/willow-application-server](https://github.com/HeyWillow/willow-application-server), Apache-2.0. *new* `no-install` `online` `voice` · near:
  aider, shell, speak

### What it makes for elsewhere

- <a id="annotations"></a>[**annotations**](adapters/stdlib/annotations/) \
  Approved answers as W3C Web Annotations, so any annotation tool can show what your files say about a page. \
  *new* `no-install` `offline` `web` · near: rss-out, in-toto, browse
- <a id="badge"></a>[**badge**](adapters/stdlib/badge/) \
  A badge for a page: these answers came from these files and were approved, linked to the check anyone can run. \
  *new* `no-install` `offline` `link` · near: in-toto, annotations, prov
- <a id="braille"></a>[**braille**](adapters/stdlib/braille/) \
  Answers as braille-ready files (BRF) for a braille display or embosser. \
  *new* `no-install` `offline` `character` · near: text, annotations, rss-out
- <a id="calendar-out"></a>[**calendar-out**](adapters/stdlib/calendar-out/) \
  Dates coming up as an .ics file your calendar app can subscribe to. \
  Uses coming-up. *new* `no-install` `offline` `coming` `calendar` · near: coming-up, digest, calendar
- <a id="capture"></a>[**capture**](adapters/stdlib/capture/) \
  A note written into your folder in one line, with its type and tags, so the next question can find it. \
  *new* `no-install` `offline` `tags` · near: memoir, coming-up, consent-register
- <a id="cloudevents"></a>[**cloudevents**](adapters/stdlib/cloudevents/) \
  Record rows in the CloudEvents envelope, for any tool that already reads them. \
  *new* `no-install` `offline` `envelope` `tool` · near: prov, ro-crate, in-toto
- <a id="llms-txt"></a>[**llms-txt**](adapters/stdlib/llms-txt/) \
  An llms.txt for your folder, written to the spec's version 2 from what's in it, and any llms.txt you saved checked against that spec. \
  *new* `no-install` `offline` `llm` · near: markdown, typosquat, approved-only
- <a id="make-it-so"></a>[**make-it-so**](adapters/stdlib/make-it-so/) \
  Write down what you want done and the passages it rests on; it checks they still hold, and never does it for you. \
  *new* `no-install` `offline` `down` · near: decisions, forecast-ask, ref-check
- <a id="print"></a>[**print**](adapters/stdlib/print/) \
  An answer as a printable page with its sources, to take to an appointment; --large for big, high-contrast type. \
  *new* `no-install` `offline` `prints` `everyday` · near: web-pages, pipe, many-boxes
- <a id="repo-pile"></a>[**repo-pile**](adapters/stdlib/repo-pile/) \
  Public repositories you list, cloned and made askable, keeping only those under a licence an Apache-2.0 project can use. \
  Uses asked-again, backup, batch-ask, digest, export-answers, privacy, quote-check, record-history, ref-check, secrets-audit, stale-answers, todo,
  what-changed. Goes online: github.com (or the --source you give), to clone the repositories you list. *new* `no-install` `online` `research` · near:
  repo-kinds, repo-digest, gather
- <a id="rss-out"></a>[**rss-out**](adapters/stdlib/rss-out/) \
  New approved answers as an RSS feed file, for any feed reader. \
  *new* `no-install` `offline` `feed` · near: annotations, in-toto, opml
- <a id="share"></a>[**share**](adapters/stdlib/share/) \
  Sealed answers sent to someone, checkable by them and by whoever they pass them on to, without giving anyone the folder. \
  Uses privacy. From: shape of [willow-memory/willow-gate](https://github.com/willow-memory/willow-gate), Apache-2.0. *new* `no-install` `offline` `sent`
  `people` · near: secure-sum, kept-clash, fuzzy-people

#### What it makes for elsewhere: ideas, not built yet

- <a id="anki"></a>**anki** (idea) \
  Approved answers as an Anki deck, built without Anki installed. \
  *new* `no-install` `offline` · near: static-search, stale-answers, export-answers
- <a id="emergency-card"></a>**emergency-card** (idea) \
  One page of your medicines, allergies and contacts, from your files, to print or keep on your phone. \
  *new* `no-install` `offline` `contacts` `phone` · near: contact-audit, practice, repo-digest

### Tools you run yourself

- <a id="kart"></a>[**kart**](adapters/deps/kart/) \
  A job someone sent you, run in a sandbox over your own folder only once you seal it, its result yours to seal before it goes back. \
  Needs kartikeya, and the bwrap program (bubblewrap), run not linked; Apache-2.0, LGPL-2.0-or-later. Uses share. *new* `needs-install` `offline` `job` `sent`
  · near: wasm, wasi-python, noised-count
- <a id="stack-bridges"></a>[**stack-bridges**](adapters/stdlib/stack-bridges/) \
  Which steps of a stack take what an earlier step made, the order that leaves them in, and a step that takes what none before it made. \
  Uses stack. *new* `no-install` `offline` `stack` `step` · near: stack, new-kinds, stack-check
- <a id="wasi-python"></a>[**wasi-python**](adapters/deps/wasi-python/) \
  A job someone sent you as a Python script, run on CPython for WebAssembly over your folder read-only: one runtime, the same answer anywhere. \
  Needs wasi-python; Apache-2.0. Uses kart, share. *new* `needs-install` `offline` `job` `sent` · near: wasm, kart, secure-sum
- <a id="wasm"></a>[**wasm**](adapters/deps/wasm/) \
  A job someone sent you as WebAssembly, run by Wasmtime over your folder read-only: the same bytes, so the same answer, on every machine. \
  Needs wasmtime; Apache-2.0 WITH LLVM-exception. Uses kart, share. *new* `needs-install` `offline` `job` `sent` · near: wasi-python, kart, noised-count

#### Tools you run yourself: ideas, not built yet

- <a id="one-step"></a>**one-step** (idea) \
  One step of a kept run run again alone, its new output kept in its place, and the steps after it marked as resting on the old one. \
  Uses stack. *new* `no-install` `offline` `step` · near: run-answer, stack-row, first-run
- <a id="stack-check"></a>**stack-check** (idea) \
  A stack file read through before anything runs: each add-on is here, each option is one it takes, each file it names is there. \
  Uses stack. *new* `no-install` `offline` `stack` · near: stack, stack-bridges, mutants

## Play

### Other readers


#### Other readers: ideas, not built yet

- <a id="game-baselines"></a>**game-baselines** (idea) \
  A game's measured self-play results as lines, each with its count of games and the policy every seat played: a run, never an estimate. \
  *new* `no-install` `offline` `count` `measured` · near: play-liars-dice, hit-kinds, weakest-link

### What runs on your page

- <a id="verse"></a>[**verse**](adapters/stdlib/verse/) \
  Verse from the word pairs your own files use most, in your own dialect. \
  Uses play-tarot. *new* `no-install` `offline` `dialect` `pairs` · near: dialect, pair-drift, second-opinion

### What it makes for elsewhere


#### What it makes for elsewhere: ideas, not built yet

- <a id="movie"></a>**movie** (idea) \
  Your record as a Gource film: every question, approval and miss growing like a tree. \
  Needs the gource program; GPL-3.0, called not linked. *new* `needs-install` `offline` `tree` `film` · near: bench, family-tree, vectors

### Tools you run yourself, c to p

- <a id="carry-sheet"></a>[**carry-sheet**](adapters/stdlib/carry-sheet/) \
  What each character carries, uses up and is hurt by, written in plain words a line at a time, read back as a sheet night to night. \
  Uses lines-veils. From: shape of [rudi193-cmd/die-namic-games](https://github.com/rudi193-cmd/die-namic-games), Apache-2.0. *new* `no-install` `offline`
  `night` `down` · near: coming-up, abbreviations, table
- <a id="daily-word"></a>[**daily-word**](adapters/stdlib/daily-word/) \
  A five-letter word game drawn from your own files' words: a new word each day, the same for anyone asking the same folder. \
  *new* `no-install` `offline` `game` · near: play-quiz, game-canon, hosted-by
- <a id="dice-tower"></a>[**dice-tower**](adapters/stdlib/dice-tower/) \
  A die dropped in a tower: only a hash on the record until it's out, so no roll is foreseen, steered or shopped for. \
  Uses play-dice, play-dice5e. *new* `no-install` `offline` `roll` `dice` · near: play-fight, play-dice, play-fight5e
- <a id="exhaustion"></a>[**exhaustion**](adapters/stdlib/exhaustion/) \
  What a level of exhaustion does to a roll, a speed and a hit point maximum, by SRD 5.1 or 5.2, kept apart. \
  From: shape of [rudi193-cmd/die-namic-games](https://github.com/rudi193-cmd/die-namic-games), Apache-2.0. *new* `no-install` `offline` `roll` · near:
  digest, play-fight5e, carry-sheet
- <a id="game-canon"></a>[**game-canon**](adapters/stdlib/game-canon/) \
  What a game's table holds true, a heads-up when a new word meets it, and the GM's choice kept: replace it, keep both, take a yes back. \
  Uses game-master, table, contradictions. From: shape of [rudi193-cmd/die-namic-games](https://github.com/rudi193-cmd/die-namic-games), Apache-2.0. *new*
  `no-install` `offline` `game` `table` · near: game-master, story-ideas, daily-word
- <a id="game-master"></a>[**game-master**](adapters/stdlib/game-master/) \
  A tabletop game's rolls and rulings as rows on the record, with the game master's calls sealed. \
  Uses dice-tower, play-dice, play-odds. *bot* `no-install` `offline` `dice` `roll` · near: play-dice, play-odds, play-checkers
- <a id="lines-veils"></a>[**lines-veils**](adapters/stdlib/lines-veils/) \
  What never happens at your table and what happens off-screen, checked before a part is read; the X-card kept with no one named. \
  From: shape of [rudi193-cmd/die-namic-games](https://github.com/rudi193-cmd/die-namic-games), Apache-2.0. *new* `no-install` `offline` `screen` · near:
  backup, pile-store, skim
- <a id="oracle-text"></a>[**oracle-text**](adapters/stdlib/oracle-text/) \
  Readings written by a Tracery grammar, every branch picked by the seeded stream, so each one can be replayed. \
  Uses play-tarot. *new* `no-install` `offline` `branch` `replayed` · near: hook-replay, restack, ink-story
- <a id="play-backgammon"></a>[**play-backgammon**](adapters/stdlib/play-backgammon/) \
  Backgammon on the record, every throw dice's own row: the rules held whole, gammons and backgammons scored. \
  Uses play-dice. *new* `no-install` `offline` `dice` `throw` · near: play-liars-dice, play-checkers, play-ten-thousand
- <a id="play-bureau"></a>[**play-bureau**](adapters/stdlib/play-bureau/) \
  bureau, the Bureaucracy homage at UTETY, on the record: the deadlock proved, every visit a row, and Gerald's napkin the only way out. \
  *new* `no-install` `offline` · near: play-hearts, play-backgammon, play-crazy-eights
- <a id="play-catgrid"></a>[**play-catgrid**](adapters/stdlib/play-catgrid/) \
  A seeded logic grid with one cat in every row, column and colour region and a unique answer, replayed from its moves. \
  *new* `no-install` `offline` `seeded` · near: play-life, play-checkers, play-backgammon
- <a id="play-checkers"></a>[**play-checkers**](adapters/stdlib/play-checkers/) \
  Checkers played on the record: the code holds the rules, and a draw is only the one who holds the key sealing it. \
  *new* `no-install` `offline` `rules` `draw` · near: play-backgammon, play-catgrid, play-hearts
- <a id="play-crazy-eights"></a>[**play-crazy-eights**](adapters/stdlib/play-crazy-eights/) \
  Crazy Eights on the record, hands open and the deck seeded by the record's tip: every card, draw and pass held to the rules. \
  *new* `no-install` `offline` `rules` `tip` · near: play-hearts, play-dominoes, play-liars-dice
- <a id="play-dice"></a>[**play-dice**](adapters/stdlib/play-dice/) \
  Seeded dice rolls as rows: every roll replayable and checkable. \
  *bot* `no-install` `offline` `dice` `roll` · near: play-dice5e, play-liars-dice, play-backgammon

#### Tools you run yourself, p to t

- <a id="play-dice5e"></a>[**play-dice5e**](adapters/stdlib/play-dice5e/) \
  Full tabletop dice notation (4d6kh3, advantage), rolled on the record and checkable like dice. \
  Uses play-dice. *bot* `no-install` `offline` `dice` `roll` · near: play-dice, play-backgammon, play-ten-thousand
- <a id="play-dominoes"></a>[**play-dominoes**](adapters/stdlib/play-dominoes/) \
  All Fives dominoes on the record, shuffled by the record's tip: the first double a spinner, every multiple of five scored, to 250. \
  *new* `no-install` `offline` `tip` `score` · near: play-crazy-eights, play-hearts, play-ten-thousand
- <a id="play-fight"></a>[**play-fight**](adapters/deps/play-fight/) \
  A fight blow by blow on dice dropped in the tower, every blow a row, played again from the record to check it. \
  Needs dndwright, which brings pydantic and PyYAML; MIT. Uses dice-tower. From: dep of [sligara7/dndwright](https://github.com/sligara7/dndwright), MIT;
  shape of [rudi193-cmd/die-namic-games](https://github.com/rudi193-cmd/die-namic-games), Apache-2.0. *new* `needs-install` `offline` `dice` `tower` · near:
  play-fight5e, dice-tower, ripgrep
- <a id="play-fight5e"></a>[**play-fight5e**](adapters/deps/play-fight5e/) \
  Tabletop combat run from stat blocks on dice5e's rolls, every attack on the record and replayable. \
  Needs dice, which brings pyparsing; MIT. Uses dice-tower, play-dice, play-dice5e. From: code of
  [rudi193-cmd/die-namic-games](https://github.com/rudi193-cmd/die-namic-games), Apache-2.0; code of
  [willow-memory/willow-bot](https://github.com/willow-memory/willow-bot), Apache-2.0. *new* `needs-install` `offline` `roll` `dice` · near: play-fight,
  dice-tower, play-dice5e
- <a id="play-hearts"></a>[**play-hearts**](adapters/stdlib/play-hearts/) \
  Hearts on the record, hands open and every deal seeded by the record's tip: the passes, the tricks and the moon held to the rules. \
  *new* `no-install` `offline` `rules` `tip` · near: play-crazy-eights, play-dominoes, play-liars-dice
- <a id="play-horoscope"></a>[**play-horoscope**](adapters/stdlib/play-horoscope/) \
  A daily horoscope keyed on your name and the date: same name, same day, same reading, always. \
  *bot* `no-install` `offline` `daily` `key` · near: daily-word, play-checkers, play-ten-thousand
- <a id="play-liars-dice"></a>[**play-liars-dice**](adapters/stdlib/play-liars-dice/) \
  Liar's Dice on the record, every cup dice's own throw: the bids, the wild ones and every call counted as the dice give. \
  Uses play-dice. *new* `no-install` `offline` `throw` `dice` · near: play-backgammon, play-hearts, play-ten-thousand
- <a id="play-life"></a>[**play-life**](adapters/stdlib/play-life/) \
  Conway's Game of Life as rows: a fully deterministic world on the record. \
  *bot* `no-install` `offline` `game` `seeded` · near: play-catgrid, play-hearts, game-master
- <a id="play-odds"></a>[**play-odds**](adapters/stdlib/play-odds/) \
  Exact odds, as fractions, for a game's dice and tables: what each outcome's chance really is. \
  *bot* `no-install` `offline` `dice` `roll` · near: play-dice, game-master, play-liars-dice
- <a id="play-quiz"></a>[**play-quiz**](adapters/stdlib/play-quiz/) \
  A quiz from your own files: a passage with a word missing, and you fill it in. \
  *new* `no-install` `offline` `life` `score` · near: memoir, play-life, play-backgammon
- <a id="play-tarot"></a>[**play-tarot**](adapters/stdlib/play-tarot/) \
  A seeded tarot draw on the record, replayable by anyone with the seed. \
  *new* `no-install` `offline` `seeded` `draw` · near: play-hearts, play-crazy-eights, play-checkers
- <a id="play-ten-thousand"></a>[**play-ten-thousand**](adapters/stdlib/play-ten-thousand/) \
  10,000 on the record, five dice and your luck: set aside what scores, throw again or keep, and lose the turn on a throw of nothing. \
  Uses play-dice. *new* `no-install` `offline` `dice` `throw` · near: play-backgammon, play-liars-dice, play-dominoes
- <a id="story-ideas"></a>[**story-ideas**](adapters/stdlib/story-ideas/) \
  Story ideas between sessions, dealt from a game box's own words, with what was set up and never played and what's still open. \
  Uses game-master, oracle-text, random-passage. *box* `no-install` `offline` `game` `story` · near: game-master, game-canon, random-passage
- <a id="table"></a>[**table**](adapters/stdlib/table/) \
  One way to sit at any game on the record: whose seat it is, the moves it may make, one move; so a GM, a bot or a person plays them all. \
  *new* `no-install` `offline` `game` `table` · near: game-master, play-dominoes, play-checkers

#### Tools you run yourself: ideas, not built yet, a to p

- <a id="art-of-the-day"></a>**art-of-the-day** (idea) \
  An artwork from the Met's public-domain collection, drawn for the day or for each sealed session. \
  Goes online: collectionapi.metmuseum.org, to read the artwork. *new* `no-install` `online` `domain` `drawn` · near: todays-place, gutenberg, session-seal
- <a id="beacon"></a>**beacon** (idea) \
  Draws seeded by a public randomness beacon (drand), so nobody could have picked the result in advance. \
  Goes online: api.drand.sh, to read a beacon round's randomness. *bot* `no-install` `online` `seeded` `beacon` · near: play-tarot, oracle-text,
  forecast-beacon
- <a id="blind-deal"></a>**blind-deal** (idea) \
  Cards or dice only one seat can read: each seat's share sealed to it, its hash on the record, opened when the hand ends and checked. \
  Uses play-dice. *new* `no-install` `offline` `open` `hash` · near: play-hearts, dice-tower, persona-card
- <a id="chess-puzzle"></a>**chess-puzzle** (idea) \
  A Lichess puzzle a day, drawn by a seed: predict whether you'll solve it, then solve it. \
  Goes online: lichess.org, to read the puzzle. *new* `no-install` `online` `drawn` `chess` · near: forecast-ask, daily-word, art-of-the-day
- <a id="connect-four"></a>**connect-four** (idea) \
  Connect Four as rows on the record, held to the solved result: the first player wins. \
  *new* `no-install` `offline` `held` `connect` · near: connect, schema-check, cloudevents
- <a id="forecast-beacon"></a>**forecast-beacon** (idea) \
  Twelve yes-or-no questions about random data, forecast now and answered by a beacon round later, with your Brier score. \
  Goes online: api.drand.sh, to read a beacon round's randomness. *bot* `no-install` `online` `forecast` `score` · near: forecasts, horoscope-grades, tides
- <a id="front-page"></a>**front-page** (idea) \
  Which new posts will make the Hacker News front page? Wager, and let its search settle it. \
  Goes online: hn.algolia.com, to read the front page. *new* `no-install` `online` `settle` `front` · near: spurious, readme, quake-bets
- <a id="gutenberg"></a>**gutenberg** (idea) \
  A paragraph from a public-domain book beside one of yours, for serendipity. \
  Goes online: gutenberg.org, each book fetched once. *new* `no-install` `online` `book` `domain` · near: todays-place, art-of-the-day, scripture
- <a id="horoscope-grades"></a>**horoscope-grades** (idea) \
  Every horoscope logged as a forecast and settled against the day, so the stars get a Brier score. \
  *new* `no-install` `offline` `forecast` `score` · near: forecasts, weather-bet, forecast-beacon
- <a id="ink-story"></a>**ink-story** (idea) \
  A branching ink story where every choice made for you comes from a seed on the record. \
  Needs inkjs; MIT. *new* `needs-install` `offline` `seeded` `choice` · near: oracle-text, story-ideas, game-canon
- <a id="joins"></a>**joins** (idea) \
  Two passages from two different folders, drawn by chance, for you to say what joins them. \
  *bot* `no-install` `offline` `join` `drawn` · near: join-check, contradictions, connect
- <a id="lore"></a>**lore** (idea) \
  For a world you're writing: each fact about it sealed one at a time, so a story can be checked against its canon. \
  *bot* `no-install` `offline` `fact` `story` · near: mutants, next-question, story-ideas
- <a id="ninety-percent"></a>**ninety-percent** (idea) \
  The calibration drill: give a range you're 90% sure of for a real number, and see how many hold. \
  Goes online: Our World in Data, its numbers downloaded once. *new* `no-install` `online` `ranges` `drill` · near: oakenscroll, restore-drill, unpinned
- <a id="pageviews"></a>**pageviews** (idea) \
  Two Wikipedia articles drawn at random: which gets more views tomorrow? \
  Goes online: the Wikimedia pageviews API, to settle it. *new* `no-install` `online` `article` `drawn` · near: random-passage, kiwix, joins

#### Tools you run yourself: ideas, not built yet, p to w

- <a id="play-hanoi"></a>**play-hanoi** (idea) \
  Towers of Hanoi as rows: each move, n discs in 2^n - 1. \
  *new* `no-install` `offline` `move` `tower` · near: play-fight, play-reversi, tic-tac-toe
- <a id="play-lunatic"></a>**play-lunatic** (idea) \
  The moon's real phase sets how far typos are forgiven: everything at full moon, nothing at new. \
  Needs Skyfield; MIT. *new* `needs-install` `offline` `moon` `typos` · near: play-hearts, play-dice5e, typos
- <a id="play-mastermind"></a>**play-mastermind** (idea) \
  Mastermind with the secret's hash at the open: each guess and score on the record. \
  *new* `no-install` `offline` `open` `score` · near: play-quiz, blind-deal, assistant-scores
- <a id="play-nim"></a>**play-nim** (idea) \
  Nim as rows: the heaps and each take, a position lost exactly when the heaps' XOR is 0. \
  *new* `no-install` `offline` `position` · near: tic-tac-toe, play-catgrid, play-odds
- <a id="play-reversi"></a>**play-reversi** (idea) \
  Reversi as rows: every move, each flip following from the board. \
  *new* `no-install` `offline` `move` · near: tic-tac-toe, play-catgrid, play-hanoi
- <a id="play-sokoban"></a>**play-sokoban** (idea) \
  Sokoban levels and moves on the record, a solution checked by replaying it. \
  *new* `no-install` `offline` `replayed` `move` · near: play-catgrid, hook-replay, play-checkers
- <a id="quake-bets"></a>**quake-bets** (idea) \
  Will there be a magnitude 6 this week? Bet, then let the USGS feed settle it against the base rate. \
  Goes online: earthquake.usgs.gov, to read the week's earthquakes. *new* `no-install` `online` `bet` `settle` · near: horoscope-grades, ci-bets, weather-bet
- <a id="real-sky"></a>**real-sky** (idea) \
  A horoscope from where the planets really are, computed offline from a JPL ephemeris. \
  Needs Skyfield; MIT. Goes online: the ephemeris file, downloaded once. *new* `needs-install` `online` `horoscope` `computed` · near: play-horoscope,
  horoscope-grades, play-odds
- <a id="roll-for-merge"></a>**roll-for-merge** (idea) \
  A d20 for every pull request, green runs added and red streaks taken away, against a DC the bot calls. \
  *new* `no-install` `offline` `pull` `request` · near: red-on-main, ci-bets, against
- <a id="spurious"></a>**spurious** (idea) \
  Everything joined on time and place (CI reds, earthquakes, rain, front pages) to hunt correlations that mean nothing. \
  *new* `no-install` `offline` `front` `red` · near: front-page, ci-why, readme
- <a id="tic-tac-toe"></a>**tic-tac-toe** (idea) \
  Tic-tac-toe as rows: every move, and the solver's value of each position; perfect play draws. \
  *new* `no-install` `offline` `move` `draw` · near: play-reversi, play-nim, play-checkers
- <a id="tides"></a>**tides** (idea) \
  Tide predictions as a control: if your Brier score on tides isn't near zero, the forecasting plumbing is broken. \
  Goes online: NOAA's tides API, to read predictions and what happened. *new* `no-install` `online` `forecast` `score` · near: forecasts, forecast-beacon,
  horoscope-grades
- <a id="todays-place"></a>**todays-place** (idea) \
  One place a day drawn from Natural Earth's public-domain list, for the day's questions and bets. \
  *new* `no-install` `offline` `public` `domain` · near: art-of-the-day, gutenberg, tax-year
- <a id="tower-math"></a>**tower-math** (idea) \
  Guess while the die is in the tower; the tray shows the faces, not the total, till you've added them. Misses come back, not a tally of you. \
  Uses dice-tower, play-odds, flashcards, forecasts. *new* `no-install` `offline` `tower` `die` · near: dice-tower, email-ask, play-fight
- <a id="weather-bet"></a>**weather-bet** (idea) \
  Wager on rain tomorrow before you look, against Open-Meteo's own forecast, and see whose Brier score wins. \
  Goes online: api.open-meteo.com, to read the forecast and the outcome. *new* `no-install` `online` `forecast` `score` · near: forecasts, horoscope-grades,
  ci-bets

## For maintainers

### What runs on your page

- <a id="agents-md-check"></a>[**agents-md-check**](adapters/stdlib/agents-md-check/) \
  Commands and paths named in AGENTS.md, CLAUDE.md, GEMINI.md or copilot-instructions.md that no longer exist in the repo. \
  *new* `no-install` `offline` `gemini` `claude` · near: instruction-files, skim, hook-impact
- <a id="unpinned"></a>[**unpinned**](adapters/stdlib/unpinned/) \
  Version ranges in package.json, pyproject.toml or Cargo.toml that no lockfile holds. \
  Uses advisories. *new* `no-install` `offline` `package` `cargo` · near: lockfiles, typosquat, outdated

### What it makes for elsewhere


#### What it makes for elsewhere: ideas, not built yet

- <a id="port-crates"></a>**port-crates** (idea) \
  A Rust port of kernel.py on crates.io, held to the same vectors as the other four. \
  Goes online: crates.io, to publish a release a maintainer tags. *new* `no-install` `online` `vectors` `port` · near: port-swift, port-mypyc, port-pypi
- <a id="port-maven"></a>**port-maven** (idea) \
  The Java port on Maven Central, built from this repo and checked against the vectors. \
  Goes online: Maven Central, to publish a release a maintainer tags. *new* `no-install` `online` `vectors` `port` · near: port-nuget, port-npm, port-pypi
- <a id="port-npm"></a>**port-npm** (idea) \
  The TypeScript port on npm, built from this repo, checked against the vectors, and published with provenance; npx runs it. \
  Goes online: registry.npmjs.org, to publish a release a maintainer tags. *new* `no-install` `online` `vectors` `port` · near: port-nuget, port-maven,
  port-pypi
- <a id="port-nuget"></a>**port-nuget** (idea) \
  The C# port on NuGet, built from this repo and checked against the vectors. \
  Goes online: nuget.org, to publish a release a maintainer tags. *new* `no-install` `online` `vectors` `port` · near: port-maven, port-npm, port-pypi
- <a id="port-pypi"></a>**port-pypi** (idea) \
  kernel.py on PyPI as a package with no dependencies, built from this repo, checked against the vectors and attested; uvx and pipx run it. \
  Goes online: upload.pypi.org, to publish a release a maintainer tags. *new* `no-install` `online` `vectors` `port` · near: port-npm, port-nuget, port-maven
- <a id="repo-index"></a>**repo-index** (idea) \
  This repository as its own deterministic box: its cards, docs and code as dated passages, the same each build, so willow can answer of it. \
  *new* `no-install` `offline` `index` `repositories` · near: indexed-bite, repo-pile, issue-answer

### Tools you run yourself

- <a id="bench"></a>[**bench**](adapters/stdlib/bench/) \
  How fast the kernel answers on boxes of set sizes, per release, so a slowdown is seen. \
  *new* `no-install` `offline` `bite` `release` · near: profile, bite-serve, pile-store
- <a id="bot-venv"></a>[**bot-venv**](adapters/stdlib/bot-venv/) \
  Where your venvs are, in willow-bot or out, their locks and the services running them; and which one has what CI needs, and how to run it. \
  *bot* `no-install` `offline` `test` · near: ci, fast-tests, ci-why
- <a id="ci-cache"></a>[**ci-cache**](adapters/stdlib/ci-cache/) \
  CI caches pip, npm, .NET and Maven downloads keyed on their lockfiles, so a run skips the installs. \
  *new* `no-install` `offline` `install` `npm` · near: ci-memo, ci, package-contents
- <a id="ci-why"></a>[**ci-why**](adapters/stdlib/ci-why/) \
  Why CI went red: the failing block pulled out of the job's log, plain, put where people look. \
  *bot* `no-install` `offline` `fails` `pull` · near: ci, red-on-main, build-logs
- <a id="fast-tests"></a>[**fast-tests**](adapters/deps/fast-tests/) \
  The test suite across every core with pytest-xdist, the same tests in a fraction of the time. \
  Needs pytest-xdist; MIT. *new* `needs-install` `offline` `core` `fraction` · near: parallel-read, wasi-python, wasm
- <a id="mutants"></a>[**mutants**](adapters/stdlib/mutants/) \
  Breaks each add-on's code on purpose and checks its tests notice. \
  *new* `no-install` `offline` `test` · near: ways-live, slow-tests, ci
- <a id="profile"></a>[**profile**](adapters/stdlib/profile/) \
  Where a question's time goes, function by function, from cProfile, per release. \
  *new* `no-install` `offline` `release` · near: launcher, bench, pile-store
- <a id="slow-tests"></a>[**slow-tests**](adapters/stdlib/slow-tests/) \
  Each test's time kept per run, with the slowest named and any that got slower flagged. \
  *new* `no-install` `offline` `test` · near: test-shards, mutants, profile
- <a id="test-shards"></a>[**test-shards**](adapters/stdlib/test-shards/) \
  The CI test jobs split by each test's past time, so every job finishes about together. \
  *new* `no-install` `offline` `test` · near: slow-tests, ci, parallel-read

#### Tools you run yourself: ideas, not built yet, c to g

- <a id="ci-baseline"></a>**ci-baseline** (idea) \
  Is your CI normal? How often pull requests everywhere go green first time, from GH Archive. \
  Goes online: data.gharchive.org, its hours downloaded once. *new* `no-install` `online` `pull` `request` · near: ci-bets, welcome, red-on-main
- <a id="ci-bets"></a>**ci-bets** (idea) \
  Bet on your own CI: forecasts on each pull request going green, scored against the model's. \
  *new* `no-install` `offline` `pull` `request` · near: ci-baseline, red-on-main, roll-for-merge
- <a id="code-stats"></a>**code-stats** (idea) \
  Lines, code and complexity per language, per release, as rows the list can answer from. \
  Needs the scc program; MIT. *new* `needs-install` `offline` `release` `language` · near: profile, bench, plain-language
- <a id="contribute"></a>**contribute** (idea) \
  For anyone on GitHub, what they can do next in the projects they work on: open pull requests, reviews asked of them, issues assigned. \
  Goes online: GitHub, through gh, with your own login. *bot* `no-install` `online` `pull` `request` · near: upstream-desk, github-archive, quote-review
- <a id="contributions"></a>**contributions** (idea) \
  A ledger of who contributes to the repo: first-timers and outside contributors called out, bots known by type, never by name. \
  Goes online: GitHub, through gh, with your own login. *bot* `no-install` `online` `contributor` `known` · near: bot-venv, removed, welcome
- <a id="docs-i18n"></a>**docs-i18n** (idea) \
  The README in other languages, each checked for drift against the English one. \
  *new* `no-install` `offline` `readme` `drift` · near: readme, against, llms-txt
- <a id="forgejo"></a>**forgejo** (idea) \
  What willow's repo needs from Forgejo, Gitea or Codeberg: its host.json and an Actions file, so the repo can move there. \
  Goes online: the Forgejo instance's API, to read the author of a pull request a security report points to. *new* `no-install` `online` `forgejo` `host` ·
  near: gitlab, sourcehut, forgejo-dump
- <a id="fuzz"></a>**fuzz** (idea) \
  Random and broken inputs thrown at the kernel's commands, every crash kept as a test. \
  *new* `no-install` `offline` `command` `fuzz` · near: hook-fuzz, property-tests, hook-replay
- <a id="gitlab"></a>**gitlab** (idea) \
  What willow's repo needs from GitLab, as github does for GitHub: its host.json and CI file, so the repo can move there. \
  Goes online: GitLab, through glab, to read the author of a merge request a security report points to. *new* `no-install` `online` `github` `host` · near:
  forgejo, github, sourcehut

#### Tools you run yourself: ideas, not built yet, n to w

- <a id="novelty"></a>**novelty** (idea) \
  Before a new add-on merges, whether its combination of pieces has been assembled before, scanned the way a study checks its own novelty. \
  *new* `no-install` `offline` `merge` `scan` · near: similar, redential, restack
- <a id="port-mypyc"></a>**port-mypyc** (idea) \
  kernel.py compiled with mypyc for speed, held to the same vectors byte for byte. \
  Needs mypyc; MIT. *new* `needs-install` `offline` `vectors` `port` · near: port-swift, port-crates, repro
- <a id="port-pypy"></a>**port-pypy** (idea) \
  The kernel and its tests run under PyPy too, and timed against CPython. \
  *new* `no-install` `offline` `test` `port` · near: slow-tests, test-shards, port-pypi
- <a id="port-swift"></a>**port-swift** (idea) \
  A Swift port of kernel.py for iPhone and Mac apps, held to the same vectors. \
  *new* `no-install` `offline` `vectors` `port` · near: port-crates, port-mypyc, port-pypi
- <a id="property-tests"></a>**property-tests** (idea) \
  Thousands of odd inputs (combining marks, empty strings, huge seeds) thrown at the byte rules by Hypothesis. \
  Needs Hypothesis; MPL-2.0. *new* `needs-install` `offline` `inputs` `empty` · near: fuzz, hook-fuzz, model-shelf
- <a id="reconciler"></a>**reconciler** (idea) \
  willow-reconciler run on this repo's idea list and git history: how much of what was proposed has landed. \
  Needs willow-reconciler; Apache-2.0. From: dep of [willow-memory/willow-reconciler](https://github.com/willow-memory/willow-reconciler), Apache-2.0. *new*
  `needs-install` `offline` `git` `history` · near: git-history, hook-checks, git-notes
- <a id="repro"></a>**repro** (idea) \
  A release built twice from the same commit, byte for byte the same. \
  *new* `no-install` `offline` `byte` `twice` · near: port-mypyc, repo-mirrors, gifts
- <a id="sourcehut"></a>**sourcehut** (idea) \
  What willow's repo needs from SourceHut: its host.json for patches by email and a builds.sr.ht manifest. \
  Goes online: sr.ht, through hut, to read the author of a patch a security report points to. *new* `no-install` `online` `host` `build` · near: forgejo,
  gitlab, repo-digest
- <a id="summary-check"></a>**summary-check** (idea) \
  How close key-sentences comes to a person's summary: the words its picks share with Multi-News editors' summaries. \
  Uses key-sentences. Goes online: the Multi-News test set, downloaded once from where its authors publish it, for research use under their agreement. *new*
  `no-install` `online` `sentence` `share` · near: key-sentences, stack-share, sentence-check
- <a id="welcome"></a>**welcome** (idea) \
  One plain thank-you on a first-time contributor's first pull request, once per person, and only where it's turned on. \
  Goes online: the forge, through the workflow's token, to post the thank-you. *bot* `no-install` `online` `pull` `request` · near: ci-baseline, against,
  restack-open

### Works on willow itself

- <a id="against"></a>[**against**](adapters/stdlib/against/) \
  A pull request held to the other open ones: a name both add fails, a file both change is said. \
  Uses similar, restack. *new* `no-install` `offline` `pull` `request` · near: test-impact, red-on-main, pr-ready
- <a id="ci"></a>[**ci**](adapters/stdlib/ci/) \
  This repo's checks as verdict rows on a kernel record, the same every run. \
  Uses readme, skim, stack, test-shards, ways-live. Goes online: PyPI, to read each dependency floor's release date; GitHub, through gh, to find main's last
  records (main_run.py, times.py). *box* `no-install` `online` `verdict` · near: ci-memo, bot-venv, ci-why
- <a id="ci-memo"></a>[**ci-memo**](adapters/stdlib/ci-memo/) \
  A CI gate whose inputs' bytes are unchanged keeps its recorded verdict: pin a run's per-gate keys, and run only what a change can reach. \
  Uses ci. *new* `no-install` `offline` `pin` `reach` · near: ci-cache, ci, test-impact
- <a id="github"></a>[**github**](adapters/stdlib/github/) \
  What willow's repo needs from GitHub, kept in one folder so it can be taken away. \
  Uses ci, pr-ready, readme, stack. Goes online: GitHub, through gh, to read the author of a pull request a security report points to, and for create_pr.py to
  list the open pull requests and open yours. *box* `no-install` `online` `branch` `github` · near: pr-ready, gitlab, ci
- <a id="pr-ready"></a>[**pr-ready**](adapters/stdlib/pr-ready/) \
  A branch made ready for its pull request, on no host: the repo's own steps run in order, what they make committed, and the body written. \
  Uses ci, stack, restack, test-impact, against. *new* `no-install` `offline` `pull` `request` · near: github, against, restack-open
- <a id="readme"></a>[**readme**](adapters/stdlib/readme/) \
  Builds ADDONS.md, and the README's one feature, from the add-ons' own cards. \
  Uses similar, skim. *new* `no-install` `offline` `build` · near: repo-digest, similar, skim
- <a id="red-on-main"></a>[**red-on-main**](adapters/stdlib/red-on-main/) \
  A pull request's failing checks held to main's last run: red there too is not the pull request's, green there is. \
  *new* `no-install` `offline` `pull` `request` · near: against, ci-bets, ci-baseline
- <a id="repo-digest"></a>[**repo-digest**](adapters/stdlib/repo-digest/) \
  One page of what this repo needs from you: files nothing declares, a ring in what add-ons use, ideas waiting, and the order they build in. \
  Uses repo-kinds. *new* `no-install` `offline` `digest` `build` · near: repo-kinds, readme, many-boxes
- <a id="repo-kinds"></a>[**repo-kinds**](adapters/stdlib/repo-kinds/) \
  Every file of this repo sorted by what it is (code, a card, a test, made by a script, made-up, an idea) and the ones nothing declares. \
  *new* `no-install` `offline` `kinds` `declares` · near: repo-digest, gather, hit-kinds
- <a id="restack"></a>[**restack**](adapters/stdlib/restack/) \
  Main merged into your branches, conflicts in the files the repo makes or only adds to settled by its own tools, and any other left to you. \
  *new* `no-install` `offline` `branch` `conflicts` `git` · near: restack-open, oracle-text, similar
- <a id="restack-open"></a>[**restack-open**](adapters/stdlib/restack-open/) \
  Every open pull request that conflicts with its base, merged up to it by restack's rules and pushed, or named for a person. \
  Uses restack. Goes online: github.com, to fetch and push the open pull requests' branches, and to ask again for auto-merge on one that had it. *new*
  `no-install` `online` `pull` `request` · near: restack, red-on-main, against
- <a id="similar"></a>[**similar**](adapters/stdlib/similar/) \
  What's already on the add-on list near a new idea, by the kernel's own search. \
  Uses pile-rank, readme. *box* `no-install` `offline` · near: pr-ready, readme, restack
- <a id="skim"></a>[**skim**](adapters/stdlib/skim/) \
  The lists this repo makes held to how a person reads them: a heading each screen, no line too long, each add-on and folder a name to find. \
  *new* `no-install` `offline` `screen` `held` · near: against, agents-md-check, mutants
- <a id="test-impact"></a>[**test-impact**](adapters/stdlib/test-impact/) \
  Only the tests a change can reach run first, from the import graph; the full suite still runs after. \
  Uses ci. *new* `no-install` `offline` `suite` `reach` · near: against, ci-memo, stale-answers
- <a id="ways-live"></a>[**ways-live**](adapters/stdlib/ways-live/) \
  Each way-in add-on run through the real program it's for, a shell, an editor or an AI tool: works, fails, or not here. \
  Uses mcp-lite, pipe. Goes online: only what the programs it starts reach on their own; it reaches nothing itself. *new* `no-install` `online` `tests` ·
  near: mutants, github, ci
<!-- /willow:list -->

Back to the [README](README.md).
