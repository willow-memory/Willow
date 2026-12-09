<!-- willow-addon
section: Finding things
line: Every place your files name, and every line each is mentioned, known by what the files do with a name, not a gazetteer.
source: new
added: 2026-12-02
version: 0.2.0
writes: to
network: none
role: page
uses: people
looks-for: words-ar, words-cy, words-de, words-es, words-fr, words-it, words-nl, words-pl, words-pt, words-ru, words-sv, words-tr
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

**Which region each is in, with `--regions FILE`.** FILE is your own list
of places, one a line, each indented under the region it's in, its other
names after ` = `; `#` starts a note:

```
United States = US = USA
  West Coast
    California = CA
      Inland Empire
        Temecula
        Oak Glen
```

The list then says where each place on it is, a region counts every line
of the places under it as its own, and a region asked gives them all:

```
    6  Inland Empire  in 3 files; in California, West Coast, United States
    5  Temecula       in 2 files; in Inland Empire, California, West Coast, United States
```

The list is yours, not a gazetteer's, so a place it lacks is still a place,
with no region. Another name is the place's: a line that says "CA" is
California's. A name of four letters or fewer in capitals ("US", "CA",
"U.S.") is matched only in capitals, so "for us" and "Scooter Co." are no
places.

**A name in two places** goes on the list under each: Syracuse in New York
and in Utah, Niagara Falls in New York and in Ontario. A record's own word
settles which, its fields that say where it is (`state_province: Utah`,
`country: Canada`); where nothing in it does, its line says both ("Syracuse,
in New York or Utah") and counts in neither. Where a record names a region
the list doesn't have its place in, the line says both, and the roster
counts them:

```
   23  Gambier  in 8 files; in Ohio, Midwest, United States, North America; 5 lines the record puts elsewhere
Gambier, in Ohio, Midwest, United States, North America by the list, Ontario, Canada by the record: Gambier mini-rally 2002  (…/gambier2002/meta.json.txt:3)
```

That is NASA's: a model filled in the Gambier rallies' records as
Ontario's, and the list has Gambier in Ohio. Neither is taken over the
other: a model may have guessed the record's, and the list is only as right
as whoever wrote it. Of two passages with the same name, the one whose
record says where it is is written. A name inside a longer one on the list
is that one's: "West Virginia" is no mention of Virginia. A name given
twice in the same region is refused, with its line, and so is one of a
place's names given to another.

**Weird data from weird places**, a rally's scraped record, a family tree,
a grandmother's story, a contacts list, a folder of notes, each place in it
lands somewhere said, never dropped unsaid and never guessed:

| As written | Read as |
|---|---|
| "St Louis", "Saint Louis", "St. Louis"; "Ft.", "Mt.", "Co.", "Twp.", "Pt." | one place: a short word is its long one, in a name of two words or more |
| "Tábor" and "Tabor" | one place, accents aside; each line shown as written |
| "Milford, Iowa"; "Milford, Seward, Nebraska, USA"; "USA, Nebraska, Lancaster, Lincoln"; a row's "Seward,NE,68434" | the chain beside a name settles which Milford, for that line, whichever end it starts; a part only counts if the list has it as a region that could hold the place, so a list of towns ("Moab, Ogden, Provo") is no chain |
| "Seward, Seward, Nebraska" | the town, in the county: "Seward Co." and "Seward" are one county where a chain names one |
| `city: Gambier` and `country: Canada` | the record's region fields settle its own place (its `city:`, its title), not every name in its passage |
| "prob. Milford?", "[Milford]", "near Bend", "likely near Sacramento" | the place, said `(not sure)`, and counted on the roster: "2 lines not sure" |
| "born 12 MAR 1871 in Milford", "buried in Saint John's Cemetery" | a place by the event's shape, a date between or not, and the chain after it |
| "2 PLAC Gambier, Knox, Ohio, USA", as a family tree file (GEDCOM) writes one | a place by its shape, list or none, and the chain after it |
| "We should paris down the route"; "Lexington Ave"; a row's "Deb K,Columbus,OH,PX200" | no place: a lowercase word where the line capitalizes others, and not after in, at, to, from, near or via; a name before Ave, St, Rd and the like (not "St. Patrick's"); a table's row is no chain |
| "riding down from columbus lol"; "Back in moab" | the place: a line that capitalizes nothing, or a word where a place goes |
| "Peru, Ind.", "Mansfield, O." | the place a short name with its stop stands for on your list (`Indiana = Ind.`); one of three letters or more is that name without its stop too |
| "Co1umbus", "Cincinatti", "Clevland" | asked after, with `--draft`: "the same place?", never taken for it |
| "born in Unknown", "at sea" | no place |
| "Philly", "SoCal", "Ciudad de México" | nothing, until your list says so: `Philadelphia = Philly` |

**In your files' own languages, with `--lang de,fr`:** a language's words
add-on (words-de, words-fr, and the rest) gives its small words, which sit
inside a name and aren't capitalized there: "Frankfurt am Main", "Rio de
Janeiro", "Den Haag". Without it, only people's (the, of, de, da, del, van,
von, la, le) are. A language named that has no words add-on here is
refused. Whatever the language, a hyphen joins one name ("Trois-Rivières",
"Saint-Étienne"), and a name in a script with no capitals ("القاهرة") is
written as itself. What no words add-on does: a place in another
language's grammar ("w Krakowie", "в Москве") is a form of its name that
your list gives (`Kraków = Krakowie`), and a place found with no list is
found by English's shapes only ("born in", `city:`): another language's
places are found by your list, which `--draft` helps you write.

A record, with a title or of fields (`group:`, `when:`), is read as one
thing; other text (a tree, a list, notes) line by line, a bare path or link only where nothing else
names the place.

**What's theirs, with `--things`:** the things the files write as each
place's: a landmark, a rally named for its town, a patch, a dish.

| As written | Read as |
|---|---|
| "the Golden Gate Bridge in San Francisco", "Big Ben in London" | San Francisco's, London's: a name in or at the place |
| "St. Louis's Gateway Arch", "Seattle's Space Needle" | theirs: the place's 's |
| "the Gambier patch", "a Philly cheesesteak", "the Duluth Blister Run" | the place's: a thing it gives its name to |
| "the trophy from Gambier" | Gambier's: a thing from it |
| "a scooter rally held in Moab", "takes place in" | Moab's scooter rally: held, hosted, takes place and the like end the name |
| "Held in Paris", "the Oak Glen area", "the same as last year in Gambier", "in the United States 1390 photos" | no thing |

```
$ python adapters/stdlib/place-names/place_names.py --box DIR --regions r.txt --things
  Gambier        patch, trophy, scooter rally
  Paris          Eiffel Tower
  San Francisco  Golden Gate Bridge
9 places with things your files write as theirs

$ python adapters/stdlib/place-names/place_names.py --box DIR --regions r.txt California --things
    1  Golden Gate Bridge  trip.txt:1  (San Francisco)
1 thing your files write as California's, or a place's in it
```

A region's things are its places' too, each said with its place. No place
on the list, and no one ("Everyone in Paris"), is a thing. What is only
written in a place, with nothing to say it belongs ("we parked in
Gambier"), is not. On NASA, most rallies come out named for their towns:
Duluth's Blister Run, Temecula's Wine Ride, Whitby's Pre Season Rally.

**A list drafted from your files, with `--draft`:** the chains they write,
biggest first, each spelling of one place after ` = `, and every place
seen in no chain, so none goes unsaid. A tree's places are written as
chains, smallest first, so a family's tree drafts most of its own list; a
chain written the other way round is turned by where the others put its
places. With `--regions`, only what the list lacks, under what it has:

```
United States = USA  # on your list
  Nebraska = NE  # on your list
    Seward Co  # on your list
      Seward Twp
        Saint John's Cemetery

# seen as places, in no chain: where is each?
Saint John's
```

With a list, it ends by asking after each word of six letters or more
spelled within a letter or two of a place on it, as a scan or a hurried
hand writes one (not "Toronto's", nor "Canadian"):

```
# written nearly as a place on your list: the same place?
Co1umbus  # Columbus? (scan.txt:1)
Clevland  # Cleveland? (index.json:1537)
```

One that is, you give as a name of the place: `Cleveland = Clevland`.

It only prints: check it, then keep it as your list.

**And a file each, with `--to FOLDER`,** so a question asked of the box
finds the region: one file a place on the list that the files name, one
line a passage that mentions it, saying where it is and what the passage
is, by its title or its fullest line:

```
Oak Glen, in Inland Empire, California, West Coast, United States: Apple Ride, by “On up to Oak Glen for pie.”  (b.txt:2)
```

A region the files never name has no file; its places' lines carry it.
FOLDER must be a folder already, apart from what the box reads: a runtime
brings it in. Read back, its own lines are not taken for passages, so the
same box gives the same files. On NASA, a regions list of the places it
names makes "rallies in the Inland Empire" find Big Bear Lake and
Idyllwild, which no file of it calls the Inland Empire.

**A place is known by what the files do with a name**, not by a gazetteer.
At least once the files write it in a place's shape:

- as a field that says it holds a place: `city: Las Vegas`,
  `state_province: Utah`, `venue: Paliza` (city, town, village, county,
  state, province, region, country, location, venue, place, hometown);
- before a comma and a region's two capitals: "Jemez Mountains, NM";
- after held, hosted, based, located, born, raised, moved, resides, lodged
  or lodgings, and in, at, near or to: "hosted in Paliza", "moved to
  Tucson" (live, lives, lived and living too, in lowercase, since "9 Lives
  at the End of Days" is a title);
- after the city, town, village, parish, county, borough or hamlet of: "the
  parish of St. Mary Matfelon", "the City of London"; or after a name, its
  comma and of: "Messrs. Caldecott's, of Cheapside," as a trial or an
  obituary writes where someone is from;
- after in, at, near or outside, with a place after the comma: "Hosted by
  Ogden, Utah" where Utah is a place by another of these shapes, so "Up in
  Smoke, Down in Flames" is no place;
- on a city directory's entry, as [people](../people/) reads one, the
  street it lives on, near or at the corner of ("h 151 New Locust", "h
  Hamilton cor Sylvester"), where another entry gives that street too: a
  street a scan misread ("Lincoln Kip") is given once.

And as the people add-on asks of a name, it is written capitalized at least
as often as lowercase, and isn't a month's or a weekday's name, in full or
short ("Wed", "Sept"), a street's or a building's kind alone ("the Square",
"the Church") or a name led by a title ("living at Mr. Evans" is his house).
A code file's lines are never a place's shape. A name of several words is
kept whole ("San Luis Obispo", "Boffi Scooters"), a short word's stop inside
it ("St. Louis", "Mt. Hood"), and asked whole; a hyphen inside it is a
space, as older records write a street a word ("Drury-lane",
"East-Smithfield" are Drury Lane and East Smithfield, said either way).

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

It only reads, but for `--to`, and the same folder gives the same bytes.
Exit codes, the kernel's: 0 places found, or written; 42 none, or WHERE is
no place the files name, or no place on the list is; 2 refused, or an `--at`
file that isn't JSON or holds no point, or a regions list that can't be
read.

**Uses:** the people add-on's `mentions`, `drill`, `report`, `shown`,
`written_as_name` and its name shape; the kernel's `pile_of_box`, `config`
and `FUNCTION`.

**Never:** changes your files; writes anywhere but `--to`'s FOLDER, or
inside what the box reads; keeps a list of places or regions of its own;
looks a place up, or reads a point anywhere but the file you name.
