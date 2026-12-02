"""test-impact's rows record: which rows of COMMANDS a test reads.

`impact.py rows` runs each test file that comes to test_contract.py with this
folder on PYTHONPATH, so every process the test starts loads this, and with
WILLOW_ROWS_LOG naming a folder. It does nothing without that.

Two ways a test reads the contract, and each is written to the log, one
line a row (each process its own file in that folder, made with tempfile,
so ci's guard counts it as the process's own scratch, as it is):

    through COMMANDS     test_contract.py hands its COMMANDS to `Noted`
                         (its last lines, with WILLOW_ROWS_NOTED naming this
                         file): a row looked up is that row's name; the
                         names listed, counted or iterated is `?` (which
                         rows there are); the rows taken whole, `*`
    as text              a test_contract.py opened by anything but the
                         import system is `*`: a reader of the file's text
                         may read any row of it

A test that starts a process with PYTHONPATH put back to nothing is one this
doesn't see into; `rows` says what it found, and a row it didn't see is a
row the plan can't skip by.

Python loads only the first sitecustomize on the path, so this one loads the
next one after it; and ci's guard, first on the path when a test runs a
gate under it, loads this one (`start`) while WILLOW_ROWS_NOTED is set.
"""

from __future__ import annotations

import importlib.util  # before the hook: from inside one, importlib kept no .util
import os
import sys
import tempfile

LOG = os.environ.get("WILLOW_ROWS_LOG", "")
#: how the guard knows this process already has it
ROWS_NOTER = True
CONTRACT = "adapters/stdlib/ci/test_contract.py"
#: the frames that open a .py to import it, not to read its text
IMPORTING = ("<frozen importlib", os.path.join("_pytest", "assertion", "rewrite.py"))
seen: set[str] = set()
mine: list[int] = []  # this process's own file in the log folder, once made


def note(name: str) -> None:
    """One row's name (or `?`, `*`) on the log, once a process: written as
    it is seen, so a process killed later has still said it."""
    if not LOG or name in seen:
        return
    seen.add(name)
    if not mine:
        mine.append(tempfile.mkstemp(prefix="rows-", dir=LOG)[0])
    os.write(mine[0], (name + "\n").encode("utf-8"))


class Noted(dict):
    """COMMANDS, the same dict, noting what is read of it."""

    def __getitem__(self, name):
        note(str(name))
        return super().__getitem__(name)

    def get(self, name, default=None):
        note(str(name))
        return super().get(name, default)

    def __contains__(self, name) -> bool:
        note(str(name))
        return super().__contains__(name)

    def __iter__(self):
        note("?")
        return super().__iter__()

    def keys(self):
        note("?")
        return super().keys()

    def __len__(self) -> int:
        note("?")
        return super().__len__()

    def items(self):
        note("*")
        return super().items()

    def values(self):
        note("*")
        return super().values()

    def copy(self):
        note("*")
        return dict(super().items())

    def __eq__(self, other) -> bool:
        note("*")
        return super().__eq__(other)

    __hash__ = None

    def __repr__(self) -> str:
        note("*")
        return super().__repr__()

    def __or__(self, other):
        note("*")
        return dict(super().items()) | other

    def __ror__(self, other):
        note("*")
        return other | dict(super().items())


def hook(event: str, args: tuple) -> None:
    if event != "open" or not isinstance(args[0], (str, bytes)):
        return
    path = os.fsdecode(args[0]).replace(os.sep, "/")
    if not path.endswith(CONTRACT):
        return
    frame = sys._getframe(1)
    while frame is not None:
        if frame.f_code.co_filename.startswith(IMPORTING[0]) or (
            frame.f_code.co_filename.endswith(IMPORTING[1])
        ):
            return
        frame = frame.f_back
    note("*")


def next_one() -> None:
    """The sitecustomize this one hides, if there is one further on the path."""
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in sys.path:
        at = os.path.join(folder or ".", "sitecustomize.py")
        if os.path.abspath(folder or ".") != here and os.path.isfile(at):
            spec = importlib.util.spec_from_file_location("sitecustomize_next", at)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["sitecustomize_next"] = mod
            spec.loader.exec_module(mod)
            return


def start() -> None:
    """The hook, in this process, while a record is being made."""
    if LOG:
        sys.addaudithook(hook)


if __name__ == "sitecustomize":
    start()
    next_one()
