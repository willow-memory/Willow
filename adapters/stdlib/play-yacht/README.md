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

    python adapters/stdlib/play-yacht/play_yacht.py --box DIR new [SEATS] [--said | --written]
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR show
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR roll [FACE ...] [--said FACES]
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR score BOX
    python adapters/stdlib/play-yacht/play_yacht.py --box DIR write BOX SCORE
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

**The table's own dice.** A table that throws real dice opens its game with
`new --said`. Then nothing is thrown for it. Each throw is made at the
table and said: `roll --said 4,6,1,2,2` for the first, `roll 6 6 --said
1,2,3` keeping two sixes and saying the three thrown again. play-dice
keeps each as said, a roll with no seed, marked so, and the card is scored
from it like any other. Nothing on the record chose those faces and
nothing can throw them again: their honesty is the table watching. A game
is one or the other from its first row to its last; said dice in a game
thrown on the record, or the other way, don't hold.

**Written a turn at a time.** A table keeping score the paper way opens
its game with `new --written`. The dice are thrown and nobody says them:
each turn is one line, the box and what was scored in it, `write full-house
28`. The box must be empty, and the score one five dice can make there: a
full house is never 25, sixes come in sixes, a yacht is 50 or nothing. What
it can't know is whether the dice made it, and neither can a notebook: the
table was watching.

| A game opened with | Its dice | A turn is |
|---|---|---|
| `new` | thrown on the record, seeded | `roll` and `score` |
| `new --said` | thrown at the table, each throw said | `roll --said` and `score` |
| `new --written` | thrown at the table, never said | `write` |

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
seats, whose dice, the boxes), `yacht-throw` (the seat, the round, which throw, the
dice kept, dice's row, the five dice now on the table), `yacht-score`
(the box, the dice, the score, the seat's total, how the game stands) and
`yacht-write` (a turn written: the box, the score, the total, how it stands).

`check` plays every game on the record again from its first row: dice's own
check throws every roll again from its seed; every throw is dice's row
straight before it, thrown on the record or said as its game says, as many
dice as weren't kept, the kept ones dice the
seat had; every box empty until then and scored as the dice give, or, written, holding
a score five dice can make there. The first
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

**Never:** throws without writing the row, lets a seat pick a face in a game
thrown on the record, passes dice said off as thrown, scores
a box any way but the dice's, reads the key, or writes the record except
through the kernel and dice.
