<!-- willow-addon
section: Trust and proof
line: A narrator's corrections to their own transcript, each proposed against the line it fixes and sealed by them; the original stays.
source: new
added: 2026-12-06
version: 0.1.0
writes: record, to
network: none
role: suggests
output: report
-->
# narrator-review

A narrator's corrections to their own transcript, each proposed against
the line it fixes and sealed by them; the original stays. For an oral
history read back to the person who told it, or anyone's words a machine
wrote down.

    python adapters/stdlib/narrator-review/narrator_review.py fix    --box DIR --file PATH --line N --was TEXT --to TEXT --by WHO [--why TEXT] [--now TS]
    python adapters/stdlib/narrator-review/narrator_review.py list   --box DIR [--json]
    python adapters/stdlib/narrator-review/narrator_review.py mirror --box DIR --from FOLDER --to MIRROR
    python adapters/stdlib/narrator-review/narrator_review.py forget --box DIR --file PATH [--json]

**A correction is one line's words.** `fix` names the file as the box names
its passages, the line, the words it says now and the words it should
say. The line must hold `--was` once, so a correction names exactly what
it changes; refused, it prints the line as it reads. `--to ""` takes words
out. `--by` is who asked for it (the narrator, or the volunteer who read
the transcript back to them), and `--why` their reason, kept with it:

    narrator_review.py fix --box ada-box --file narrators/ada/tape-1.txt \
        --line 3 --was "joined an 80" --to "joined the Navy" --by "Ada Okafor" --why misheard
    waiting  Ada Okafor's correction to narrators/ada/tape-1.txt, line 3:
             “joined an 80” → “joined the Navy”: python kernel.py seal --box ada-box proposal:…

It asks the kernel about the file (`review narrators/ada/tape-1.txt`),
never the line's words, then hands the kernel the correction, which waits
on the seal like any other suggestion. **Lay the box over the narrator's own
folder**, with their key (kept outside that folder, never in it), and the one
who seals each correction is them:
nothing anyone else proposes changes their words until they say yes. A
correction already waiting, sealed or declined is offered once: the same
file, line and words, whoever asks.

**`list`** prints each correction, sealed, waiting on the seal, or declined,
with who asked and why.

**`mirror`** writes each file under FOLDER to MIRROR (a folder that is
there) with the sealed corrections made, in the order they were sealed.
FOLDER is never written: the original stays as the machine heard it, and
the record keeps what each line said before. A reader that comes next,
such as turns, reads MIRROR:

    transcripts mirror --from TAPES --to HEARD
    narrator_review.py mirror --box ada-box --from HEARD --to CORRECTED
    turns mirror --from CORRECTED --to TURNS

A sealed correction is made where its line still says `--was` once. When
the transcript was made again and the line moved, it is made where one
line in the file says it once, and said (`now line 4`); when no line says
it, or more than one does, it is not made, and said, and nothing is
guessed. Corrections to files outside FOLDER are left for their own
mirror.

**Forgetting a narrator.** A narrator may ask for their words to go (in
Europe, the GDPR's right to erasure). The box's chain keeps each
correction's hash, never its words: the words are in the correction's own
files, its proposal and the copy the seal wrote, and deleting those leaves
the chain whole. Each correction carries a random `Salt:` line, so its hash
can't be rebuilt from guessed words once its files are gone, and the
question asked for it names the file, not the line. `forget --file PATH`
lists those files for every correction to PATH (a file, or a folder and
all under it), sealed, waiting or declined; it deletes nothing, the keeper
does. A correction made before salts were is counted, since its hash could
still be matched; a box laid again beside, without it, is the way past.
The transcript itself, and any mirror made from it, are the keeper's to
delete too, and the box's file names stay in the chain wherever a question
served them: name files by number, not by person.

**Not a find-and-replace.** A name the machine always mishears is better
given to Whisper beforehand (transcripts' `--words`); this is for what a
person heard wrong in their own words, line by line, on their word.

Exit codes, the kernel's: `fix` 42, a correction waits on the seal; `list`
0, or 42 while one waits; `mirror` 0, or 42 when a sealed correction
could not be made; `forget` 0; 2 refused, as when MIRROR can't be written
(a full disk is said, never passed over). It writes the record only through the kernel
(a bite and a proposal), and MIRROR; `forget` writes nothing; it never seals, and never reads the
key.
