<!-- willow-addon
section: Reading more kinds of files
line: Your Python code as a call graph, read with no install: each function, its signature, what it calls and what calls it, by file and line.
source: new
added: 2026-12-06
version: 0.1.0
writes: to
network: none
role: reads
reads: .py
-->
# call-graph

Your Python code as a call graph, read with no install: each function, its
signature, what it calls and what calls it, by file and line. The shape of
[codebase-memory](../codebase-memory/)'s passages, for Python, with nothing
to install: Python's own `ast` reads the code.

    python adapters/stdlib/call-graph/call_graph.py mirror --from FOLDER --to MIRROR

    formatyear (method)
    file: calendar.py:407
    name: TextCalendar.formatyear
    signature: formatyear(self, theyear, w=2, l=1, c=6, m=3)
    calls: TextCalendar.formatweekheader at calendar.py:368
    calls: Calendar.yeardays2calendar at calendar.py:310
    called by: TextCalendar.pryear at calendar.py:444

Every Python file under FOLDER is written to MIRROR at the same relative path
with .txt added, one paragraph a function or method, in the order they
stand. Point the kernel at MIRROR to ask who calls what. Hidden folders and
files are skipped; a file that doesn't parse is skipped and counted.

**What a call is.** One named only where the code itself says what it
reaches:

- a function of the same file, or one inside the function calling it;
- a name imported from FOLDER (`from .money import cents`, `import
  shop.money as m`, then `m.cents`), relative imports included;
- a class, which is its `__init__` when FOLDER holds one;
- a method through `self`, `cls`, `super()` or the class's own name, looked
  for on the class and then on its bases found in FOLDER.

`p.fmt()` on anything else says nothing of what `p` is, and what Python
itself provides has no file here: both are left out, never guessed. So a
function with no callers named may still be called, through an object, by
a name passed around, or from outside FOLDER.

**What the kernel reads.** A line longer than its 500 characters (a long
signature) is broken at spaces, the rest indented; a file over its megabyte
is cut between functions into `<name>.1.txt`, `<name>.2.txt` and so on,
each part saying which it is. Over CPython's whole standard library (8,799
files) it read 102,050 functions and 66,359 named calls in a minute.

From Python, `call_graph.graph(FOLDER)` gives the same graph as
`{"<path>:<line>": Fn}`, each `Fn` with its `calls` and `callers` as keys.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.

**Uses:** the kernel's limits and exit codes.

**Never:** writes inside FOLDER, or runs the code it reads.
