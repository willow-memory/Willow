<!-- willow-addon
section: Reading more kinds of files
line: A codebase's comments and docstrings as passages, cited by file and line.
source: new
added: 2026-10-29
version: 0.1.2
writes: to
network: none
role: reads
output: mirror
reads: .c, .cc, .cpp, .cs, .go, .h, .hpp, .java, .js, .jsx, .kt, .mjs, .php, .py, .rb, .rs, .sh, .swift, .ts, .tsx
-->
# code-comments

Your code's comments and docstrings, searchable and cited by the source's own line numbers.

    python adapters/stdlib/code-comments/code_comments.py mirror --from FOLDER --to MIRROR

A link to a file outside FOLDER is named on stderr and left out, never read;
a link that stays inside is read as the file it comes to.

Each source file is written as a file of **the same number of lines**: line N holds
the comment text that was on line N of the source and is blank where there was
none. The kernel cites a passage by file and line, so a hit in the mirror is the
source's own line.

    A cache of parsed answers, kept for a minute.

    The seconds an entry lives before it is parsed again.

Python's `#` comments and docstrings are found with the language's own
tokenizer and parser, so a `#` in a string is not a comment. C, C++, Java,
JavaScript, TypeScript, Go, Rust, C#, Kotlin, Swift and PHP are read for `//`,
`///` and `/* ... */`, stepping over strings, template strings and character
literals; shell and Ruby for `#` (a `#!` line is not a comment). The comment
marks are taken off. A file with no comment, or a Python file that does not
parse, is skipped and counted.

Each file is written to MIRROR at the same relative path with .txt added.
FOLDER is only read: hidden folders and files are skipped, and nothing is
written inside it. A file that can't be read is skipped and counted, never a
crash:

    wrote 2 files to MIRROR; skipped 1

Point the kernel at MIRROR to ask questions of it: `kernel.py init --pile MIRROR`.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.

**Exit codes:** 0 wrote some; 42 nothing readable; 2 refused (FOLDER is not a
folder, or MIRROR and FOLDER are inside one another).

**Uses:** the kernel's exit codes (`ALIVE`, `ESCALATE`, `REFUSED`); Python's
standard library for the format.

**Where each passage came from** is in a hidden map beside its mirror,
`MIRROR/.places/<same path>.txt.json`, which the kernel never reads: each
passage's line, which is the source's own, as
[the mirror contract](../ci/README.md#the-mirror-contract) says.

**Never:** writes inside FOLDER, modifies an original, writes anything outside
MIRROR, or goes online.
