<!-- willow-addon
section: Reading more kinds of files
line: Text out of PDFs.
source: new
added: 2026-10-23
version: 0.2.2
needs: pypdf; BSD-3-Clause
floor: pypdf 3.1.0; the 2020 rule names 1.9 from 2014, a Python 2 release under the same name, and 3.1.0 is the first since it was revived
writes: to
network: none
role: reads
reads: .pdf
-->
# pdf

Text out of PDFs, into a mirror folder the kernel can search. The first
add-on in `adapters/deps/`: it needs one package, pinned in
[requirements.txt](requirements.txt).

    pip install -r adapters/deps/pdf/requirements.txt
    python adapters/deps/pdf/pdf.py mirror --from FOLDER --to MIRROR
    python kernel.py init --box BOX --pile MIRROR --key KEY

A link to a file outside FOLDER is named on stderr, counted as skipped and never read;
a link that stays inside is read as the file it comes to.

Each .pdf becomes `MIRROR/<same path>.txt`, one paragraph per page, headed
`== page N`, so an answer says which page it came from.

**The reader contract** (shared with every file reader): hidden files and
folders are skipped; nothing is written inside FOLDER and no original changes;
MIRROR inside FOLDER, or the other way round, is refused; the same PDF always
gives the same bytes; a corrupt or password-protected PDF is skipped and
counted, never a crash.

**What was left out is said.** Each skipped PDF is named on stderr with the
reason in plain words, as the plain-text reader does:
`skipped old/cut.pdf: damaged or cut short, so it can't be read`, or
`password-protected`, `not a PDF (it does not start with %PDF)` (an HTML page
saved as .pdf), `empty file`. pypdf's own warnings are kept out. A name with a
control character in it (an escape sequence, say) is shown with each one as
`\x1b`-style text, never sent to the terminal as one.

**A filled-in form** (AcroForm): what a person typed lives in the form's
fields, not the page text, so each field's value is added as a `label: value`
line at the end of the page its widget sits on, the label being the field's
tooltip when it has one, else its name. Text fields (a multi-line one keeps
its lines), a checked box (`checked`; an unchecked one says nothing), the
chosen radio button (by its option text when the form lists them) and the
chosen list entries (by their shown text) are read. An empty field, a
password or file field, a push button and a hidden widget are left out. The
form's own XFA data (a different, older kind of form) is not read.

**Ligatures:** a writer like Chrome's "print to PDF" puts fi, fl, ff, ffi, ffl
and st in as single characters (U+FB00 to U+FB06), so "financial" is in the
file as "ﬁnancial" and a search for it finds nothing. Those characters are
read as their letters. The glyph names some fonts give them, which come
through as a slash and a name like f_inancing or uniFB00 and are bug #112, are
read as their letters too: the uniFB00 kind anywhere, and a font's f_i-style
name only at the start of a word and before a letter, so a web address with
f_ in its path stays as it is. Nothing else in the text is changed.

**Can't:** read a scanned page, which is a picture with no text in it (the
planned `ocr` add-on is for that). Columns and tables come out in the order
pypdf reads them.

**Without pypdf** it refuses and names the install: exit 2, never a quiet
skip.

**Uses:** the kernel's exit codes.

**Never:** writes inside your folder, changes an original, or goes online.

A line over the kernel's 500 characters is broken at spaces, and a mirror over its 1 MB is written in parts, `<same path>.part2.txt` and on (each with its own map of places, where this reader keeps one), so the kernel reads all of it: it drops a bigger file whole and cuts a longer line, without a word.
