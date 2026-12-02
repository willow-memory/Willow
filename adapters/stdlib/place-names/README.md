<!-- willow-addon
section: Finding things
line: Every place your files name, and every line each is mentioned, known by what the files do with a name, not a gazetteer.
source: new
added: 2026-12-02
version: 0.2.0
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

**Where each is, with `--at FILE`.** FILE is a GeoJSON file of points, or
a JSON array of records with a `lat` and a `lng` (or `lon`, `latitude`,
`longitude`), as a site's map data often is. A record whose value names a
place whole ("Moab", in any case) gives that place its point, and the list
says where each is:

```
  203  Moab        in 18 files; at 38.5735, -109.5482 (11 points)
  134  California  in 54 files, 2026-03-15 to 2026-03-15; a region: 49 points across 738 km
   79  Chicago     in 15 files; at 41.8774, -87.6283 (7 points)
   18  Illinois    in 10 files; a region: 8 points, holding Chicago's
```

No field is taken to be the city: a place is a point where its points lie
within 25 km of their center, as a town's do, and a region where they lie
wider (across, the farthest two apart), or where its records hold every one
of another place's and more, as Illinois's hold Chicago's. Records the same
for two places can't tell them apart, and both get the point. A place no
record names gets none: the file says nothing of it. On NASA's
map data (its web folder's geo.json), 98 places get a point and 23 are regions, and the
regions show where the map is wrong: New York spans 3,100 km, because a
New York rally's record carries Garden City, Utah's point.

`--json` gives the list and every place's lines at once, as one
[report](../ci/README.md#the-report-contract): a group a place, a row a
mention, and with `--at` the file's say on the place as its first row.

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
refused, or an `--at` file that isn't JSON or holds no point.

**Uses:** the people add-on's `mentions`, `drill`, `report`, `shown`,
`written_as_name` and its name shape; the kernel's `pile_of_box`, `config`
and `FUNCTION`.

**Never:** changes your files; writes anything, even the record; keeps a
list of places; looks a place up, or reads a point anywhere but the file you
name.
