<!-- willow-addon
section: Play
line: 10,000 on the record, five dice and your luck: set aside what scores, throw again or keep, and lose the turn on a throw of nothing.
source: new
added: 2026-12-01
version: 0.1.0
writes: record
network: none
role: tools
uses: play-dice
-->
# play-ten-thousand

10,000 as one family plays it: five dice, set aside what scores, and either
throw what's left or stop and keep the turn. Every throw is one nobody
picked.

    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR new [SEATS] [--said | --written]
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR show
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR roll --said FACES
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR write POINTS
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR keep FACE [FACE ...]
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR bank [FACE ...]
    python adapters/stdlib/play-ten-thousand/play_ten_thousand.py --box DIR check

**The seats.** One to four, north, east, south and west (two unless `new`
says). One seat plays alone to 10,000.

**A turn** starts with all five dice thrown, at once when it comes round.

- From each throw the seat sets aside dice that score, at least one, and
  only dice in the throw.
- `keep 1 5` sets a 1 and a 5 aside and throws the other three.
- `bank 1 5` sets them aside and stops: the turn's points are the seat's.
  `bank` alone sets aside everything in the throw that scores.
- When all five have been set aside, all five are thrown again, and the
  turn's points go on counting.
- A throw with nothing in it that scores ends the turn, and the turn's
  points are lost. The next seat's five are thrown at once.
- Each throw is [play-dice](../play-dice/)'s own roll row, seeded by the
  record's tip, thrown straight before the row that names it.

**The table's own dice.** A table that throws real dice opens its game with
`new --said`. Then nothing is thrown for it. Each throw is made at the
table and said, `roll --said 1,5,2`, as many faces as the seat has dice
left, and play-dice keeps it as said, a roll with no seed, marked so. The
game is played from it like any other: what is set aside must be in it, a
throw with nothing in it loses the turn, and the points are what the dice
give. Nothing on the record chose those faces and nothing can throw them
again: their honesty is the table watching. A game is one or the other
from its first row to its last.

**Written a turn at a time.** Nobody says every throw of a game of 10,000.
A table keeping score the paper way opens its game with `new --written`,
and each turn is one line: the points the seat kept, `write 650`, or `write
0` when the turn made nothing. It is held to what a line can be held to:
points come in 50s, a seat's first are 500 or more, the adding is done, and
the game stops at 10,000. What it can't know is whether the dice made it,
and neither can a notebook: the table was watching.

| A game opened with | Its dice | A turn is |
|---|---|---|
| `new` | thrown on the record, seeded | `keep` and `bank` |
| `new --said` | thrown at the table, each throw said | `roll --said`, `keep` and `bank` |
| `new --written` | thrown at the table, never said | `write` |

**What scores.**

| Dice set aside | Points |
|---|---|
| a 1 | 100 |
| a 5 | 50 |
| three of a face | 100 times the face: three 6s are 600 |
| three 1s | 1,000 |
| all five in a row, 1 to 5 or 2 to 6 | 500 |

Past the three, only 1s and 5s score: four 6s are 600 with the fourth die
left to throw, and four 1s are 1,100.

**On the board.** A seat's first points must be 500 or more from one turn;
until then it can't keep less, and throws on. After that it keeps what it
likes.

**The end.** The first seat to 10,000 wins and the game stops there: nobody
gets a last turn.

`show` prints every seat's points, who isn't on the board yet, the throw on
the table and the turn's points so far.

**Rows**, each through the kernel's own `append`: `ten-thousand-open` (the
seats, whose dice, how many, the target, the points to get on the board),
`ten-thousand-throw` (the seat, dice's row, the faces, whether nothing
scored and what was lost), `ten-thousand-keep` (the dice set aside, their
points, the turn so far, the dice left), `ten-thousand-bank` (the same,
the seat's points, how the game stands) and `ten-thousand-write` (a turn
written: its points, the seat's points, how the game stands).

`check` plays every game on the record again from its first row: dice's own
check throws every roll again from its seed; every throw is dice's row
straight before it, thrown on the record or said as its game says, as many
dice as the seat had left; the dice set aside
are in the throw and every one scores; every point is what the dice give;
no seat is on the board with less than 500 from a turn. The first that
isn't is named, and while one doesn't hold, nothing else is played.

Exit codes, the kernel's: 0 done, or every game holds; 2 refused.

**Where it comes from:** the folk dice game called 10,000, Farkle, Zilch
and Dix Mille, here with the house rules of the family it was built for, in
[Die-Namic](https://github.com/rudi193-cmd/die-namic-games): five dice
where most tables throw six, so no three pairs; a straight for 500; nothing
more for a fourth or fifth of a kind. All 9,330 throws of one to five
dice, and every choice of dice from each, are scored against the rules
written a second way, and a thousand games thrown at random each end with
one seat at 10,000 and the rest under it.

**Never:** throws without writing the row, lets a seat pick a face in a game
thrown on the record, passes dice said off as thrown, sets
aside a die that wasn't thrown or doesn't score, reads the key, or writes
the record except through the kernel and dice.
