<!-- willow-addon
section: Play
line: Hunt the Wumpus in a cave of twenty rooms: pits, bats and a crooked arrow, the cave drawn from a seed and every move played again to check.
source: new
added: 2026-12-11
version: 0.1.0
writes: record
network: none
role: tools
-->
# play-wumpus

Hunt the Wumpus in a cave of twenty rooms: you can't see the wumpus, the
pits or the bats, only smell, feel and hear them from the next room over,
and every move you make is on the record, so nobody can say it was
different.

    python adapters/stdlib/play-wumpus/play_wumpus.py --box DIR play --moves m2,m3,s4-8
    python adapters/stdlib/play-wumpus/play_wumpus.py --box DIR play --seed "my cave"
    python adapters/stdlib/play-wumpus/play_wumpus.py --box DIR check

**The cave** is a dodecahedron: twenty rooms, three tunnels out of each. The
seed puts you, the wumpus, two bottomless pits and two colonies of giant bats
in six different rooms. From a room next to one you are told: *You smell a
wumpus*, *You feel a draught* (a pit), *You hear bats*.

**How a cave is seeded:** by `--seed`, or without one by the record's tip,
the hash of the row before, so nobody picks it. The draws come from
willow-bot's seeded stream, sha256-stream v1 (see [play-dice](../play-dice/)):
the same seed and moves give the same game on every Python.

**Moves:** `--moves` are what you do, in order, separated by commas.

| Move | Does |
|---|---|
| `m5` | walk to room 5, which must be down a tunnel from where you are |
| `s4-8-12` | shoot one of your five arrows through up to five rooms; it follows the tunnels, and where the next room isn't down a tunnel from it, it goes down one at random |

Walking into the wumpus wakes it: three times in four it hurries off down a
tunnel, otherwise it eats you. A pit ends the game. Bats carry you to a room
at random, which may be a worse one. An arrow that finds the wumpus wins; one
that finds you ends the game; one that misses wakes the wumpus, which three
times in four moves down a tunnel, and eats you if it comes to your room. No
arrows left loses. A move after the end is refused, and no moves writes the
game still open.

`play` prints what you are told and writes one `play-wumpus` row through the
kernel's own `append`: the seed, the moves, what each move told, the arrows
left, where you ended and how it ended (won, lost or open). Where the hazards
are is never written; it is what the seed gives.

`check` plays every game on the record again from its own seed. What each
move told, the arrows, the room and the ending must be what the seed gives,
and a seed taken from the tip must be the hash of the row before it. The
first game that doesn't hold is named.

**Where it comes from:** Gregory Yob's *Hunt the Wumpus* (1973), a game whose
rules are an idea, not a text; the code and every line it prints are written
here. The PyPI package `pywumpus` is GPL-3 and a program that reads its
moves from a person at a keyboard, so it isn't built on.

**Never:** shows or writes where the hazards are, plays without writing the
row, or rewrites a game.
