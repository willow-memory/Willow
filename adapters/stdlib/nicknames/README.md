<!-- willow-addon
section: Your own words
line: The names you call people, mapped to who they are, so 'Mum' finds Margaret.
source: new
added: 2026-10-29
version: 0.2.1
writes: to
network: none
role: words
-->
# nicknames

"When is Mum's appointment" finds the note that says Margaret.

A question matches words as written, so "Mum" holds nothing in files that
only ever say "Margaret". A words list teaches the kernel that one word is
another (see [starter-words](../starter-words/)). This writes one from what
your own files say about who is who.

    python adapters/stdlib/nicknames/nicknames.py --from FOLDER --to FILE
    python adapters/stdlib/nicknames/nicknames.py --box DIR --to FILE --both

    mum = margaret    family/notes.txt:1  (3 mentions)
    wrote FILE: 1 nickname

and FILE, the kernel's words list, with where each line came from:

    # family/notes.txt:1 (3 mentions) mum = margaret
    mum = margaret

Where a family word (mum, mom, dad, gran, nana, grandad, auntie, uncle, sis,
bro, hubby and their kin) sits beside a capitalised name, the nickname is read
as the name. The shapes:

| Written as | Read as |
|---|---|
| Mum (Margaret) | mum = margaret |
| Margaret (Mum) | mum = margaret |
| Margaret, my mum | mum = margaret |
| my mum Margaret, my mum is Margaret | mum = margaret |
| Auntie Jean, Grandad was Albert | auntie = jean, grandad = albert |

**A scene's nickname**, in quotes beside the name, is read the same way:

| Written as | Read as |
|---|---|
| Rowan "Bird" Hart | bird = rowan |
| Ines ("Sparky") | sparky = ines |

kept only where the files write the nickname capitalized at least as often
as lowercase, so a quoted "Okay" after a name, which is speech, is none. A
nickname of several words (Odette "Big Wheel" Marsh) is said on standard
error, with where it was, and not written: the words list holds one word a
side. Words in a thing's title are no nickname: where a field gives a title
(`title: Mummy Mayhem`, or name, event, rally), a pair whose words sit in it
names a rally, not a mum. Built for NASA, a scooter-rally archive in the
SAFE App Store, whose scene goes by its nicknames; on NASA's own files it
now writes nothing, where it wrote "mummy = mayhem" before.

A day, a month, a word like "The" and a chat's speaker label ("Dad: Thank
you") is no name, and father, mother, brother and sister are left out since
they are often a title, as in Father Liam. With `--both` the list also reads
the name as the nickname, so "Margaret" finds what is written "Mum".

A nickname that two names claim is kept with both and said on standard error,
since it may be two people or a slip. Everything it writes is a lead: it
copies what you wrote and cannot know who a nickname *is*, so read the list
before you use it. A place name beside a family word ("Brookhollow (Dad)")
reads as one too, and the evidence line shows why.

FILE is the kernel's words list: keep it outside the box, readable only by
you. It is written once, that way, never over a file that exists, and only
after the kernel has read it. Your files are only read, hidden folders and
binary files left out. On a box laid with `init --from`, every place it reads
is read, and a mention is cited by its source's name, a slash and its path.

Exit codes, the kernel's: 0 written; 42 no nickname found, nothing written;
2 refused.

**Uses:** the kernel's `parse_words`, and its limits on a file read.

**Never:** changes your files, or writes anywhere but FILE.
