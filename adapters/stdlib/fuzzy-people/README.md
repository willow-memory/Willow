<!-- willow-addon
section: Your own words
line: Names in your files that may be one person (Hazel, Aunt Hazel, Hazel Acorn), births weighed with their doubt; you seal which are.
source: new
added: 2026-12-06
version: 0.1.0
uses: consent-register, fuzzy-dates, people, place-names
writes: record, to
network: none
role: tools
-->
# fuzzy-people

Names in your files that may be one person, and why; the births written
beside them weighed with their doubt; and you seal which are.

    python adapters/stdlib/fuzzy-people/fuzzy_people.py find  --box DIR [--to FILE]
    python adapters/stdlib/fuzzy-people/fuzzy_people.py apart --box DIR --names "NAME; NAME" --said-by WHO [--now TS]

A family's papers call one woman Hazel, Aunt Hazel, H. Acorn and Hazel
Acorn, and the [people](../people/) roster gives each its own line. `find`
says which may be one person, and what it rests on:

    maybe one  Hazel Acorn; H. Acorn; Hazel; Aunt Hazel
               Hazel: only Hazel Acorn has that first name (papers/letter.md:1)
               Aunt Hazel: Hazel, with Aunt before (papers/letter.md:1)
               H. Acorn: H. for Hazel (papers/letter.md:4)
               born 1902 (papers/tree.md:1) fits born about 1900 (papers/letter.md:1)
    maybe one  Jonathon Reed; Jonathan Reed
               Jonathon Reed: one letter apart, the surname the same (papers/letter.md:6)
    not one    Rose Hill (1950-2011, papers/letter.md:8) and Aunt Rose (born about 1900, papers/letter.md:7): their births can't meet
    two named  Hazel Acorn: born 1902 (papers/tree.md:1), born 1951 (papers/tree.md:2)
    which      Hazel: Hazel Acorn or Hazel Fenn
    spelled    Lacepede · Lacépède
    4 may each be one person

**The names** are each person the people add-on finds, a run of two or
three capitalised words that starts or ends with one of them, a run with a
birth after it (a family tree's lines), and a name after a family word or a
title (Aunt, Uncle, Gran, Grandpa, Cousin, Mrs, Dr and their kin). It takes
what people takes, so a name people misses ("Alder" where a line has two
speakers and people reads the first) is missed here too, and a place people
takes for a person is here too, for the keeper to cut, unless
[place-names](../place-names/) reads it as a place: a place, and a run that
starts with one ("Seward Independent", a paper), is no one's name.

A run is not a name when it is longer than three words, or three people
one after another (a list of names); when a word in it is a month's or a
weekday's, or its short form ("Hamish Feb"), "I'm" ("Nell I'm here"), a
family word ("Dad Weds"), or one that names a business or a place (Fund,
Bank, Health, Street, County, Club and a few more); or in a file of code,
as people leaves those out.

**Two names may be one person** when:

- one is a first name only one full name has (Hazel, Hazel Acorn); a first
  name two full names have is asked, `which`, and never joined;
- one is the other with a family word or a title before it (Aunt Hazel);
- one has an initial for the other's first name, the surname the same
  (H. Acorn), and only one full name fits;
- a name is written with `née` and a surname (Hazel Fenn (née Acorn) is
  Hazel Acorn too);
- two full names are one letter apart in the first name, the surname the
  same and the first letter too, at four letters or more (Jonathon,
  Jonathan), or in the surname, at five or more, the first name the same.

A name written two ways an accent apart (Lacépède, Lacepede) is one name
here, and `spelled` says the files write it both ways.

**Births, with their doubt.** A birth written after a name, "born 1902",
"b. about 1880", "born in the 1890s", "(1902-1979)", or a tree's "(@I1@):
born 1902", is read as [fuzzy-dates](../fuzzy-dates/) reads it, and held as
the years it may be: an exact year is itself; about, circa or maybe five
years either side; a decade its ten; before or after open on one side.
Two names whose births can't share a year are never joined, whatever else
agrees, and are said to be two people (`not one`); births that can are
said to fit. One name with two births that can't meet is two people of one
name (`two named`). A birth said other ways ("a child was born to them in
1902") isn't read.

**Nothing is decided here.** `--to FILE` writes the groups as
[consent-register](../consent-register/)'s `known --from` file, a person a
line and the other names they go by, each under the reasons for it:

    # Hazel: only Hazel Acorn has that first name (papers/letter.md:1)
    # Aunt Hazel: Hazel, with Aunt before (papers/letter.md:1)
    # H. Acorn: H. for Hazel (papers/letter.md:4)
    # born 1902 (papers/tree.md:1) fits born about 1900 (papers/letter.md:1)
    Hazel Acorn; H. Acorn; Hazel; Aunt Hazel

The keeper cuts a name that is someone else and a line that isn't one
person, and gives the rest to `consent_register.py known --from FILE
--said-by WHO`, which proposes a listing for each, waiting on their seal.
Sealed, a grant, a death or a hold under any of the names is the person's
under all of them, by consent-register's own rules. No birth year is
written into the file: a listing born 110 years back counts as one who has
died, so `born YEAR` goes in only from a record the keeper trusts. A name
listed alone ("Hazel") stands for that person wherever it is written, and
`known --in PATH` keeps it to one folder.

**Two people, sealed.** `apart` puts the keeper's word that two names are
two people to their seal; sealed, `find` never suggests the pair again. A
pair a sealed listing already holds isn't suggested either, and the count
says how many were. The record's question to the kernel is "two people",
never a name; the names are only in the proposal and what it writes, with
a random line so the record's hash can't be had from a guessed name.

It reads the box's files and writes nothing beside them. `find --to`
writes that one file, in a folder that must exist. Exit codes, the
kernel's: 0 found, or written, or two people already; 42 nothing to
suggest, or `apart` waiting on the seal; 2 refused.

**Uses:** the kernel's `bite`, `propose`, `sealed`, `standing`,
`subject_of`, `pile_of_box`, `words`; people's `persons`, `file_lines`,
`shown`, `NEVER`, `CODE`; place-names' `places`; fuzzy-dates'
`SHAPES`, `edtf`; consent-register's
`grants`, `parse_known`, `names_of`, `fields`, `salted`, `offered`,
`death_text`, `slug`, `refuse`. `suggested` gives all of `find` as data,
for another add-on to use (interview-prep asks the narrator about them).
