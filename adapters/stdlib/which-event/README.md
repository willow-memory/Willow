<!-- willow-addon
section: Finding things
line: Which event on record each photo or clip is from: the one that day, near where it was taken, every match cited.
source: new
added: 2026-12-08
version: 0.1.0
writes: nothing
network: none
role: page
tags: photos
-->
# which-event

Which event on record each photo or clip is from: a rally, a reunion, a
show. It puts what [photos](../../deps/photos/README.md) and
[videos](../videos/README.md) read from a phone's files beside the records
of events in the same box, by day, by place and by the folder they're kept in.

    python adapters/stdlib/which-event/which_event.py --box DIR [--days N] [--json]

    which-event: populated, 3 photos or clips, 2 with an event, 0 too many to tell, 1 with none
    ## Ides of March (2019-03-15 to 2019-03-17, Richmond, VA)
      media/dsc01.jpg.txt:1  2019-03-14 18:40:00, the day before, place not checked
      media/clip.mov.txt:1   2019-03-16 10:02:11, the day of it, 3 km away
    ## no event on record that day
      media/beach.jpg.txt:1  2019-08-02 12:00:00

**An event** is a record with a `title:` and a date on a line named for one
(`date_rally: 2011-03`, `date_start:` and `date_end:`, `date:`), as
[json-paths](../json-paths/README.md) writes a JSON record; `lat:` and
`lng:` place it, and `city:`, `state_province:` and `country:` are shown.
A date that is a year alone, or holds a `?`, is too loose, and passed over.

**A photo or clip goes with an event** taken on one of its days, or a day
either side (`--days N` for more: the ride there and back), or in its
month when the record has no day. What makes one surer than another, most
first:

- **its folder names it**: a photo kept in `IOW 2008/` or `Rides of March/`,
  or a file named `iow.jpg`: a word of the title that few titles share
  (not `rally`, `run`, `scooter`, `club`...), or the title's initials;
- **its day**, over its month;
- **near**: when both have a place, 50 km or less; more than 150 km away,
  the event is not the one, whatever the date.

A photo goes with its surest events. Two to five as sure, and it is listed
with each, `one of 2`; more, and it is under **too many events to tell**,
with how many: a scooter archive's August holds 25 rallies, and a photo
with only a date can't say which. Nothing is chosen for it.

**Can't:** name a place from coordinates or coordinates from a town (that
would need a map, or going online), so a record with a town and no `lat:`
is placed by its day and its folder only; read a calendar's events (only
`key: value` records).

**Uses:** the report every report add-on prints, `--json` the same as one
object. Exit codes: 0 a report (`populated`, or `empty` with no photo or
clip in the box); 2 refused.

**Never:** reads the photos or clips themselves, only what their readers
wrote into the box; writes anything.
