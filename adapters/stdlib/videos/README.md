<!-- willow-addon
section: Reading more kinds of files
line: When and where each video clip was recorded, and how long it runs, as dated lines.
source: new
added: 2026-12-06
version: 0.1.0
writes: to
network: none
role: reads
reads: .mp4, .mov, .m4v, .3gp, .3g2
-->
# videos

When and where each video clip was recorded, and how long it runs, read
from the details a phone or camera writes into the file's header, into a
mirror folder the kernel can search. Standard library only; the pictures
and sound are never read.

    python adapters/stdlib/videos/videos.py mirror --from FOLDER --to MIRROR
    python kernel.py init --box BOX --pile MIRROR --key KEY

Each clip (.mp4, .mov, .m4v, .3gp, .3g2) becomes `MIRROR/<same path>.txt`,
one passage:

    2024-07-14 09:32:10 rallies/clip.mov
    local time, UTC-05:00
    at 48.858400 N, 2.294500 E
    camera Apple iPhone 12
    runs 2 min 14 s

The date and time come first, so the kernel reads the passage as dated. A
phone's own creation date (an iPhone's, or an MP4's `©day`) carries its
clock's offset, and the second line says it; without one, the time is the
header's, which the format says is UTC, and the second line says that
instead. Some cameras set the header to their own clock, and nothing in the
file tells which. Then where, from any of the three places a device puts
it (QuickTime's ISO 6709 key, `©xyz`, or 3GPP's `loci`), in degrees,
minutes or seconds; the camera, when it names one; and how long it runs.

**With the rest of the house:** a clip's captions (.srt, .vtt) are read by
[subtitles](../subtitles/README.md), and its sound, taken out as audio, by
[transcripts](../../deps/transcripts/README.md). A copy downloaded from a
video site has usually lost the phone's date and place: the site
re-encodes it. The original from the phone or camera keeps them.

**The reader contract** (shared with every file reader): hidden files and
folders are skipped; a link to a file inside FOLDER is read, a link to one
outside it is named and left out, and a linked folder is never entered;
nothing is written inside FOLDER and
no original changes; MIRROR inside FOLDER, or the other way round, is
refused; the same clip always gives the same bytes; a header that can't be
read (cut off, a box past its end, none at all, or over 64 MB) is skipped
and counted, never a crash, and so is a clip with neither a date nor a
place. A header time of zero, or before 1970, is a clock never set: no
date.

**Can't:** guess a time zone the file doesn't give, name a place from its
coordinates (that would need a map, or going online), or read a format
outside the MP4 and QuickTime family (.mkv, .webm, .avi).

On clips muxed by ffmpeg 6.1 (an .mp4 with `loci`, a .mov with an iPhone's
keys, a fast-start .m4v) it gave each one's date, place and length as
ffprobe reads them. willow's four demo folders hold no video.

**Uses:** the kernel's exit codes: 0 wrote at least one file; 42 nothing
readable; 2 refused.

**Never:** writes inside your folder, changes an original, or goes online.
