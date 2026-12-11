<!-- willow-addon
section: Play
line: A wagon trip west on the record: supplies, rivers, hunts and sickness from a seeded stream, every day kept, played again to check.
source: new
added: 2026-12-11
version: 0.1.0
writes: record
network: none
role: tools
-->
# play-trail

A wagon trip west, 2000 miles from Independence to the Willamette Valley,
on the record: supplies to buy, rivers to cross, hunts, sickness and the
weather, and snow that closes the trail on 1 December. Every chance on the
road is drawn from a seeded stream, so nobody can say the road was different.

    python adapters/stdlib/play-trail/play_trail.py --box DIR play --moves buy/oxen=4+food=900+ammo=100+parts=3+medicine=3,go,go,hunt
    python adapters/stdlib/play-trail/play_trail.py --box DIR play --seed "my road" --moves ...
    python adapters/stdlib/play-trail/play_trail.py --box DIR check

**The start:** five in the party (the leader first, named from the seed),
$800, no supplies, and 1 March. Independence and each fort have a store.

**How a road is seeded:** by `--seed`, or without one by the record's tip,
the hash of the row before, so nobody picks it. The draws come from
willow-bot's seeded stream, sha256-stream v1 (see [play-dice](../play-dice/)):
the same seed and moves give the same game on every Python.

**Moves:** `--moves` are what you do, in order, separated by commas.

| Move | Does |
|---|---|
| `buy/oxen=4+food=900` | buy at a store: oxen, food (lb), ammo (rounds), parts, medicine; a fort asks a quarter more than Independence |
| `go/<pace>/<rations>` | travel up to 14 days, or to the next fort or river; `<pace>` is steady, strenuous or grueling, `<rations>` filling, meager or bare; `go` alone is steady and filling |
| `rest/<rations>` | three days without travel |
| `hunt` | a day's hunt with up to ten rounds |
| `ford`, `ferry`, `wait` | at a river, the only thing you may do: ford it (the deeper, the likelier to swamp the wagon), pay $20 for the ferry, or wait a day for the depth to change |

A faster pace and thinner rations make more miles and more sickness. A day
draws, in a fixed order: hunger, sickness, and on the road a broken wheel (a
spare part mends it), a dead ox, a storm and a thief. Medicine cures four
times in five, and is spent either way; it is food that runs short, since a
hunt brings back meat only seven times in ten. The
leader dying, the whole party dead, snow, or no oxen and no way to buy one
ends it lost; the Willamette Valley wins, and what it says is how many of the
five are alive. A move after the end is refused, and no moves writes the game
still open.

`play` prints what you are told and writes one `play-trail` row through the
kernel's own `append`: the seed, the moves, what each move told, and where
the trip stands (day, miles, who is alive, food, ammo, oxen, cash) and how it
ended (won, lost or open).

`check` plays every game on the record again from its own seed. What each
move told and every figure must be what the seed gives, and a seed taken from
the tip must be the hash of the row before it. The first game that doesn't
hold is named.

**Where it comes from:** the idea of the trip is a classroom game of the
1970s; the rules, the numbers and every line it prints are written here, and
nothing is taken from any game's code. No package on PyPI runs it without a
model server or a ledger, or is licensed for an Apache-2.0 project.

**Never:** plays without writing the row, or rewrites a game.
