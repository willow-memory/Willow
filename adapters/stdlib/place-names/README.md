<!-- willow-addon
section: Finding things
line: Every place your files name, and every line each is mentioned, known by what the files do with a name, not a gazetteer.
source: new
added: 2026-12-02
version: 0.1.0
writes: nothing
network: none
role: page
uses: people
-->
# place-names

Every place your files name, most mentioned first, and, named, any one of
them with every line it's mentioned on. The [people](../people/) add-on's
roster, for places.

```
$ python adapters/stdlib/place-names/place_names.py --box DIR
 1751  Larkfield     in 215 files, 2021-03-05 to 2026-10-20
  483  Harmon Ridge  in 30 files, 2021-03-15 to 2026-10-20
   13  Rivermouth    in 5 files, 2021-11-25 to 2026-06-19
10 places, by what the files do with a name

$ python adapters/stdlib/place-names/place_names.py --box DIR "harmon ridge"
```

`--json` gives the list and every place's lines at once, as one
[report](../ci/README.md#the-report-contract): a group a place, a row a
mention.

**A place is known by what the files do with a name**, not by a gazetteer.
At least once the files write it in a place's shape:

- as a field that says it holds a place: `city: Las Vegas`,
  `state_province: Utah`, `venue: Paliza` (city, town, village, county,
  state, province, region, country, location, venue, place, hometown);
- before a comma and a region's two capitals: "Jemez Mountains, NM";
- after held, hosted, based, located, born, raised or moved, and in, at,
  near or to: "hosted in Paliza", "moved to Tucson" (lives and lived too,
  in lowercase, since "9 Lives at the End of Days" is a title);
- after in, at, near or outside, with a place after the comma: "Hosted by
  Ogden, Utah" where Utah is a place by another of these shapes, so "Up in
  Smoke, Down in Flames" is no place.

And as the people add-on asks of a name, it is written capitalized at least
as often as lowercase, and isn't a month's or a weekday's name, in full or
short ("Wed", "Sept"). A code file's lines are never a place's shape. A name
of several words is kept whole ("San Luis Obispo", "Boffi Scooters"), a
short word's stop inside it ("St. Louis", "Mt. Hood"), and asked whole.

**A mention is a line** that writes the name, in any case, dated as the
people add-on dates one: by the line, the nearest date above it in its
file, or the file's name; undated mentions come last.

The list says what the files say, not where is real: NASA, a scooter-rally
archive in the SAFE App Store, names 176 places, Moab, Tucson, Ogden,
Paliza and the Jemez Mountains among them, and also Bella, Dam and Grange,
which its rally records give as a `city:` a model guessed from a rally's
name. Reading the list is how you'd notice. A place written only with a
street after its comma is missed ("at Ballarat Library, Camp Street"): a
place left out is cheaper than one invented.

It only reads, and the same folder gives the same bytes. Exit codes, the
kernel's: 0 places found; 42 none, or WHERE is no place the files name; 2
refused.

**Uses:** the people add-on's `mentions`, `drill`, `report`, `shown`,
`written_as_name` and its name shape; the kernel's `pile_of_box`, `config`
and `FUNCTION`.

**Never:** changes your files; writes anything, even the record; keeps a
list of places; looks a place up.
