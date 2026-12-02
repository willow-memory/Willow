<!-- willow-addon
section: Play
line: A game's score kept the paper way, a line a turn, on a card the table wrote in its own folder and sealed: it knows no game.
source: new
added: 2026-12-02
version: 0.1.0
writes: record
network: none
role: tools
uses: rules
-->
# score-sheet

The score of a game played at the table with its own pieces, kept the paper
way: a line a turn, on a card the table wrote.

    python adapters/stdlib/score-sheet/score_sheet.py --box DIR card NAME
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR new NAME [SEATS]
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR write BOX SCORE
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR show
    python adapters/stdlib/score-sheet/score_sheet.py --box DIR check

It knows no game. The dice are thrown and the cards are played where the
table can see them, and nobody tells it what they were. What it keeps to is
a card.

**The card** is a section of a page in your folder, the game as your table
plays it, that says what each box can hold:

    ## Five dice

    How we score it at our table.

    - ones: 0 to 5
    - sixes: 0 to 30 by 6
    - a pair of pairs: 0, or 10 to 26
    - the lot: 0 or 50
    - extra: 100 (any number of times)
    - top bonus: 35 when ones and sixes make 20

| A line says | Written as |
|---|---|
| a box, and the scores it takes | its name, a colon, then numbers or runs of them with commas or "or" between |
| a run | `5 to 30`, or `0 to 30 by 6` |
| a box written as often as it comes up | `(any number of times)` after its scores; every other box is written once |
| a bonus the sheet adds by itself | points, `when`, the boxes it counts, `make`, and the mark they must reach |

Any other line of the section is your own words and is left alone. A box is
typed as it is named, any case, with dashes or in quotes: `write "a pair of
pairs" 18`.

**Sealed before it is played on.** The card is a rule of your table, so it
is kept as one: [rules](../rules/) proposes the page's sections, and each
waits on your seal. Until the card is sealed there is no game on it, and
`card` and `new` say what waits and the command that seals it (exit 42).
`card NAME` reads a sealed card back as the sheet understands it, so you
see what it will hold a turn to before the first one.

**A game.** `new NAME` opens one for one to eight seats, north round to
northwest (two unless said), and writes the card as read into the game's
first row: a card sealed again later changes no game already begun. `write
BOX SCORE` is a turn, the seat whose turn it is writing one box. It is held
to what a line can be held to: the box is on the card, empty unless it is
written often, the score one the card allows, a bonus added when its boxes
reach its mark, and the adding right. When every write-once box of every
seat is full, the most points wins; seats level at the top tie. `show`
prints every seat's sheet, the bonuses made and the totals.

What it can't know is whether the dice made the score. Neither can a
notebook: the table was watching.

**Rows**, each through the kernel's own `append`: `score-sheet-open` (the
card's name, the rule it was sealed as, the seats, the card as read) and
`score-sheet-write` (the seat, the round, the box, the score, any bonus it
made, the seat's total, how the game stands).

`check` plays every game on the record again from its first row, each on
the card its own first row keeps: every turn the seat whose turn it was, a
box of that card, a score it takes, the bonuses and the adding as they
come. The first that isn't is named, and while one doesn't hold, nothing
else is kept.

Exit codes, the kernel's: 0 done, or every game holds; 2 refused; 42 the
card isn't proposed or isn't sealed yet, and waits on you.

**Where it comes from:** a family's table in
[Die-Namic](https://github.com/rudi193-cmd/die-namic-games), where the games
are played with real dice and real cards and what is wanted of a screen is
the notebook: "rules, official and house, and the score keeper." The game
on the card is whichever the table plays, written by the people who play
it; none comes with the sheet. [play-ten-thousand](../play-ten-thousand/)'s
written game is the same idea for a game with no card.

**Never:** seals a card, plays on one that isn't sealed, changes a card a
game was begun on, guesses a score, reads the key, or writes the record
except through the kernel.
