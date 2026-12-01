<!-- willow-addon
section: Play
line: Yacht on the record, the old five-dice game: three throws a turn, each dice's own, and a card of twelve boxes scored as the dice give.
source: new
added: 2026-12-01
version: 0.1.0
from: code, https://github.com/exercism/problem-specifications, MIT
writes: record
network: none
role: tools
uses: play-dice
-->
# play-yacht

Yacht, the old five-dice game, where every throw is one nobody picked and
every box on the card is scored from it.

    python adapters/stdlib/play-yacht/play_yacht.py --box DIR new [SEATS]
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR show
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR roll [FACE ...]
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR score BOX
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR check

**The seats.** One to four, north, east, south and west (two unless
`new` says), a card of twelve boxes each. One seat plays alone for a score.

**A turn** is up to three throws of five dice, then one box.

- The first throw is all five, thrown at once when the turn comes round.
- `roll 6 6` keeps two sixes and throws the other three again; `roll` alone
  throws all five again. A die kept is one the seat has.
- `score full-house` writes the turn in a box of the seat's card that is
  still empty, for what the dice give there: nothing, if they don't make it.
- Each throw is [play-dice](../play-dice/)'s own roll row (`5d6`, then
  fewer), seeded by the record's tip, thrown straight before the row that
  names it.

**The card.**

| Box | Scores |
|---|---|
| ones, twos, threes, fours, fives, sixes | the sum of that face |
| full-house | three of one face and two of another: the sum of the dice |
| four-of-a-kind | four times the face (five of a kind counts) |
| little-straight | 1 2 3 4 5: 30 |
| big-straight | 2 3 4 5 6: 30 |
| choice | the sum of the dice |
| yacht | five of a kind: 50 |

When every card is full, the most points wins; seats level at the top tie.

`show` prints every card, the totals, the dice on the table and how many
throws are left.

**Rows**, each through the kernel's own `append`: `yacht-open` (how many
seats, the boxes), `yacht-throw` (the seat, the round, which throw, the
dice kept, dice's row, the five dice now on the table) and `yacht-score`
(the box, the dice, the score, the seat's total, how the game stands).

`check` plays every game on the record again from its first row: dice's own
check throws every roll again from its seed; every throw is dice's row
straight before it, as many dice as weren't kept, the kept ones dice the
seat had; every box empty until then and scored as the dice give. The first
that isn't is named, and while one doesn't hold, nothing else is played.

Exit codes, the kernel's: 0 done, or every game holds; 2 refused.

**Where it comes from:** the folk game Yacht, as
[Exercism's yacht exercise](https://github.com/exercism/problem-specifications/tree/main/exercises/yacht)
writes its card. The 29 cases in `cases.json` are that exercise's own,
taken with its licence beside them, and every box scores what each says.
Past those, all 7,776 rolls of five dice are scored against each box's rule
written a second way. The turn, the cards and the record are written here.
It is built for a family's table in
[Die-Namic](https://github.com/rudi193-cmd/die-namic-games): no bonus for
the number boxes and none for a second yacht, as the folk game has none.

**Never:** throws without writing the row, lets a seat pick a face, scores
a box any way but the dice's, reads the key, or writes the record except
through the kernel and dice.
