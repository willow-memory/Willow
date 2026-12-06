<!-- willow-addon
section: Reading more kinds of files
line: Recordings transcribed on this machine into lines by time, a track per speaker when each had their own mic.
source: new
added: 2026-12-06
version: 0.1.0
needs: faster-whisper and av (PyAV); MIT, BSD-3-Clause. A Whisper model folder you already have, in faster-whisper's form
floor: faster-whisper 1.2.1, av 13.0.0; the 2020 rule names faster-whisper's first, 0.2.0, and every faster-whisper before 1.2.1 pins av below 13, the first av with a wheel for Python 3.13; av is pinned here at 18.1.1 because av 19 drops the open() argument faster-whisper 1.2.1 passes when it decodes a file
writes: to
network: none
role: reads
output: mirror
reads: .wav, .mp3, .m4a, .flac, .ogg, .opus, .aac
-->
# transcripts

A recording made at a kitchen table, transcribed on the machine it's kept
on: one line a stretch of speech, its time first, and with a mic for each
person, each line under the name of who said it.

    pip install -r adapters/deps/transcripts/requirements.txt
    python adapters/deps/transcripts/transcripts.py mirror --from FOLDER --to MIRROR --model DIR \
        [--channels "NAME=left; NAME=right"] [--words FILE] [--language CODE]

    00:00:04  Interviewer: Where were you born?
    00:00:09  Hazel Acorn: In Cedar Grove.

**The model is a folder you have.** `--model` is a faster-whisper model
folder on this machine (one holding its `model.bin`, as faster-whisper
writes them: large-v3 or turbo for an interview, a small one to try). It is
loaded with `local_files_only`, so nothing is fetched and nothing is sent:
the recording, the words and the model stay where they are. A folder with
no model.bin, a model that won't load, or faster-whisper not installed is
refused, and says which. Pinning the model's own bytes is
[weights-pin](../../stdlib/weights-pin/)'s.

**A track per speaker.** Interviewers who can give each person their own
mic, the two into one stereo recorder, get speakers that are exact:
`--channels "Interviewer=left; Hazel Acorn=right"` splits each recording,
transcribes each side on its own, and merges the lines by time under each
side's name. No model guesses who spoke, so a short "uh-huh" is never put
in the wrong mouth. A recording whose two sides are the same samples (a
mono recording, or one mic copied to both) is skipped and said: one track
is not one a speaker. Each side's speech is found before it's transcribed
(faster-whisper's own voice detection), so the quiet side of a track isn't
heard as words. Without `--channels`, a recording is one voice's or many,
its lines with no speaker, and a pause of 0.7 seconds ends a line, so a
question and the answer a beat after it fall on lines of their own, for
the speakers to be marked on a read-through:
[turns](../../stdlib/turns/) reads a transcript whose speakers are labelled.

**The names the folder knows.** `--words FILE` gives Whisper the names to
spell as the papers do, shown to it before it listens: one a line, or by
`;`, a `#` line a note. So a list fuzzy-people writes (`find --to`), or a
listing for consent-register's `known`, is a words file as it stands. What
it still gets wrong is the narrator's to correct, never a find-and-replace
over their words.

**What is read.** .wav, .mp3, .m4a, .flac, .ogg, .opus and .aac files,
decoded by PyAV; one it can't read, or with no speech, is skipped and said
by name. Times are HH:MM:SS from the recording's start, the fraction
dropped. Hidden files and folders are never read. `--language` names the
language (`en`); without it Whisper finds it.

Each recording is written to MIRROR at the same relative path with .txt
added (hazel.wav as hazel.wav.txt), and beside it, where the kernel never
reads, the map [the mirror contract](../../stdlib/ci/README.md#the-mirror-contract)
asks for: each line to its `time` in the recording. FOLDER is only read.
Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.

**Consent.** A recording of a narrator is their words. It is transcribed
here, on the machine, and the transcript comes into a box the way their
written answers do: by their grant (osier's `bring --as narrators`), and
with turns' `--only` their words alone, apart from the questions put to
them.

**Never:** fetches a model or sends a recording; guesses a speaker; changes
your files; writes outside MIRROR.

**Uses:** the kernel's exit codes; faster-whisper's `WhisperModel` and
`decode_audio`; the mirror is for `chunks` to read.
