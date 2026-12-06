"""The guard: every add-on held to its card's promises while its tests run.

Python loads `sitecustomize` at start-up from any folder on PYTHONPATH, so
with this folder there, every process an add-on's tests start, the tests
themselves and each script they run, carries one audit hook. It does
nothing unless WILLOW_GUARD_LOG names a file; `ci.py` sets both.

The hook sees each file opened for writing, made, removed or renamed, each
open of the key file, and each network connection or name lookup. A folder
made where something already is (os.makedirs(..., exist_ok=True) over one
that's there, say) is no write: that mkdir can only fail, and changes
nothing. It finds
whose code asked by walking the call stack to the first frame in the repo:

    an add-on's own code     judged against that add-on's card
    the kernel, called by    judged as that add-on writing through the
      an add-on's code       kernel
    a test, or anything      not judged: a test may build a folder or
      else in the repo         break a record on purpose

and an add-on is held to its card's header:

    network: none            no connection and no name lookup at all,
                             but a Unix socket, which is this machine
    network: loopback        only this machine: localhost, 127.0.0.1, ::1
    network: (anything else) what it reaches and why; not narrowed further
    writes: nothing          writes no file, but in a scratch folder it
                             made itself with tempfile
    writes: record           may write the record, only through the kernel
    writes: to               writes only under the path given to --to
    writes: beside           writes right beside a box: a file or folder
                             in the folder that holds the box, never in the
                             box, an original or the repo (a table's own
                             sheets, kept next to its box)
    writes: README.md        writes that one file of the repo; a pattern,
                             such as adapters/*/*/README.md, matches one
                             path segment per segment
                             (several, comma-separated)

and to the rules no card can loosen: it never changes an original (the
folder given to --from, or the pile of the box given to --box), never
writes a box but through the kernel, and never reads the key itself. No
add-on widens its own reach (CONSTITUTION.md, CONST-0-3 and CONST-III),
and what its card doesn't list, it can't do (CONST-II-1).

A breach raises PermissionError, so the add-on stops there, and is also
written to WILLOW_GUARD_LOG, so a breach the add-on catches and swallows is
still on the log. CI fails a run whose log isn't empty.

It sees what the tests run. A path an add-on's tests never take is a path
the guard never checks; that is the tests' coverage, and their job.
"""

from __future__ import annotations

import fnmatch
import importlib.util  # before any hook: from inside one, importlib kept no .util
import json
import os
import sys
import threading

LOG = os.environ.get("WILLOW_GUARD_LOG", "")
ROOT = os.path.realpath(
    os.environ.get("WILLOW_GUARD_ROOT")
    or os.path.join(os.path.dirname(os.path.abspath(__file__)), *[os.pardir] * 4)
)
HERE = os.path.realpath(__file__)
KERNEL = os.path.join(ROOT, "kernel.py")
TEMPFILE = os.path.realpath(__import__("tempfile").__file__)
ADAPTERS = os.path.join(ROOT, "adapters")
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
WRITES = {"os.remove", "os.rename", "os.rmdir", "os.mkdir", "shutil.rmtree",
          "os.truncate", "os.chmod", "os.symlink", "os.link"}  # fmt: skip
NETWORK = {"socket.connect", "socket.sendto", "socket.getaddrinfo"}
#: with WILLOW_GUARD_READS=1, what a test or an add-on reads or lists of the
#: repo is held to its reach (ci/reach.py), so a gate ci-memo keys on that
#: reach never read past what its key holds
READS = os.environ.get("WILLOW_GUARD_READS", "") == "1"
LISTS = {"os.listdir", "os.scandir", "glob.glob"}
LOOPBACK = {"localhost", "127.0.0.1", "::1"}

_busy = threading.local()
_kind: dict[str, tuple] = {}
_cards: dict[str, dict] = {}
_scratch: list[str] = []  # folders and files this process made with tempfile


def under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def repo_file(rel: str, pattern: str) -> bool:
    """A path of the repo against a `writes` file or pattern, segment by
    segment: `*` never crosses a /."""
    got, want = rel.split(os.sep), pattern.split("/")
    return len(got) == len(want) and all(
        fnmatch.fnmatchcase(g, w) for g, w in zip(got, want)
    )


def real(path, dir_fd=None) -> str | None:
    """The full path an event names. `dir_fd`: a name relative to an open
    folder, as shutil.rmtree removes a tree; found through /proc where there
    is one, and not judged where there isn't."""
    if isinstance(path, int) or path is None:
        return None
    try:
        path = os.fsdecode(os.fspath(path))
    except TypeError:
        return None
    if isinstance(dir_fd, int) and not os.path.isabs(path):
        try:
            path = os.path.join(os.readlink(f"/proc/self/fd/{dir_fd}"), path)
        except OSError:
            return None
    return os.path.realpath(path)


def classify(filename: str) -> tuple:
    """("addon", name) | ("kernel",) | ("test",) | ("repo",) | ("outside",)"""
    got = _kind.get(filename)
    if got is None:
        path = os.path.realpath(filename)
        base = os.path.basename(path)
        if path == TEMPFILE:
            got = ("test",)  # tempfile's own probing for a writable folder
        elif path == HERE or not under(path, ROOT):
            got = ("outside",)
        elif path == KERNEL:
            got = ("kernel",)
        elif base.startswith("test_") or base == "conftest.py":
            got = ("test",)
        else:
            parts = os.path.relpath(path, ADAPTERS).split(os.sep)
            if len(parts) >= 3 and parts[0] in ("stdlib", "deps"):
                got = ("addon", f"{parts[0]}/{parts[1]}")
            else:
                got = ("repo",)
        _kind[filename] = got
    return got


def actor() -> tuple[str | None, bool]:
    """(the add-on whose code asked, or None; whether through the kernel)."""
    via_kernel = False
    try:
        frame = sys._getframe(2)
    except ValueError:  # at start-up the stack can be shallower than that
        return None, False
    while frame is not None:
        got = classify(frame.f_code.co_filename)
        if got[0] == "addon":
            return got[1], via_kernel
        if got[0] == "kernel":
            via_kernel = True
        elif got[0] in ("test", "repo"):
            return None, via_kernel
        frame = frame.f_back
    return None, via_kernel


def card(addon: str) -> dict:
    """The header fields of an add-on's card, read once."""
    if addon not in _cards:
        fields = {}
        try:
            with open(
                os.path.join(ADAPTERS, addon, "README.md"), encoding="utf-8"
            ) as f:
                head = f.read().split("-->")[0]
        except OSError:
            head = ""
        for line in head.splitlines()[1:]:
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
        _cards[addon] = fields
    return _cards[addon]


def argv(flag: str) -> str | None:
    args = sys.argv
    for i, a in enumerate(args[:-1]):
        if a == flag:
            return os.path.realpath(args[i + 1])
    return None


def box_of(path: str) -> str | None:
    """The box a path is in: the nearest folder above it with kernel.json."""
    d = path if os.path.isdir(path) else os.path.dirname(path)
    while True:
        if os.path.isfile(os.path.join(d, "kernel.json")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def beside_a_box(path: str) -> bool:
    """Whether a path is right beside a box: the folder it is in holds a box
    (a folder of its own with kernel.json) next to it."""
    try:
        with os.scandir(os.path.dirname(path)) as it:
            return any(e.is_dir() and os.path.isfile(os.path.join(e.path, "kernel.json")) for e in it)  # fmt: skip
    except OSError:
        return False


def box_fields(box: str | None) -> dict:
    if not box:
        return {}
    try:
        with open(os.path.join(box, "kernel.json"), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return {}
    return (
        got if isinstance(got, dict) else {}
    )  # settings that aren't an object name nothing


def originals() -> list[str]:
    out = [p for p in (argv("--from"),) if p]
    cfg = box_fields(argv("--box"))
    pile = cfg.get("pile")
    if pile:
        out.append(os.path.realpath(pile))
    for at in (cfg.get("sources") or {}).values():  # read where they are kept
        if not at.startswith("@"):
            out.append(os.path.realpath(at))
            continue
        out.append(os.path.realpath(at[1:]))  # the list, and each file it names
        try:
            with open(at[1:], encoding="utf-8") as f:
                for line in f.read().splitlines():
                    line = line.strip()
                    if line and not line.startswith("#"):
                        here = os.path.join(os.path.dirname(at[1:]), line)
                        out.append(os.path.realpath(here))
        except (OSError, ValueError):
            pass
    return out


def breach(addon: str, what: str) -> None:
    line = f"{addon}: {what}"
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    finally:
        raise PermissionError(f"willow guard: {line}")


def judge_write(addon: str, via_kernel: bool, path: str) -> None:
    writes = {w.strip() for w in card(addon).get("writes", "").split(",") if w.strip()}
    for root in originals():
        if under(path, root):
            breach(addon, f"changed an original, {path}")
    box = box_of(path)
    if box or os.path.basename(path) == "kernel.json":
        if not via_kernel:
            breach(addon, f"wrote the box itself, not through the kernel: {path}")
        if "record" not in writes:
            breach(addon, f"wrote the record; its card says writes: {', '.join(sorted(writes)) or 'nothing'}")  # fmt: skip
        return
    if via_kernel:
        return
    to = argv("--to")
    if to and under(path, to):
        if "to" in writes:
            return
        breach(addon, f"wrote {path} under --to; its card says writes: {', '.join(sorted(writes)) or 'nothing'}")  # fmt: skip
    if under(path, ROOT) and any(
        repo_file(os.path.relpath(path, ROOT), w) for w in writes
    ):
        return
    if "beside" in writes and not under(path, ROOT) and beside_a_box(path):
        return
    if any(under(path, s) for s in _scratch):
        return  # its own scratch, made with tempfile
    breach(addon, f"wrote {path}; its card says writes: {', '.join(sorted(writes)) or 'nothing'}")  # fmt: skip


def judge_read(addon: str, via_kernel: bool, path: str) -> None:
    if via_kernel:
        return
    key = box_fields(argv("--box") or box_of(path)).get("key")
    if key and os.path.realpath(key) == path:
        breach(addon, f"read the key itself: {path}")


_reach: list = []
_owner: dict = {}


def reach_of(addon: str):
    """(the prefixes `addon` may read, or None for the whole tree; within)."""
    if not _reach:
        spec = importlib.util.spec_from_file_location(
            "willow_reach_for_guard",
            os.path.join(os.path.dirname(HERE), os.pardir, "reach.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _reach.append(mod)
    return _reach[0].reach(ROOT, addon), _reach[0].within


def reader() -> str | None:
    """The add-on whose folder holds the first frame of this repo's code that
    asked, its tests included ("stdlib/NAME"); None when that frame is a repo
    file outside the add-ons. The kernel and this guard are passed over."""
    frame = sys._getframe(1)
    while frame is not None:
        name = frame.f_code.co_filename
        got = _owner.get(name)
        if got is None:
            path = os.path.realpath(name)
            if path in (HERE, KERNEL) or not under(path, ROOT):
                got = ""
            else:
                parts = os.path.relpath(path, ADAPTERS).split(os.sep)
                ours = len(parts) >= 3 and parts[0] in ("stdlib", "deps")
                got = f"{parts[0]}/{parts[1]}" if ours else "-"
            _owner[name] = got
        if got == "-":
            return None
        if got:
            return got
        frame = frame.f_back
    return None


_given: list = []


def given() -> list[str]:
    """What this process was handed on its command line that is there: an
    add-on reading a folder it was given reads its caller's choice, not past
    its own reach (the caller's reach holds it)."""
    if not _given:
        _given.append([os.path.realpath(a) for a in sys.argv[1:]
                       if isinstance(a, str) and a and os.path.exists(a)])  # fmt: skip
    return _given[0]


def judge_reach(path: str) -> None:
    if not under(path, ROOT) or not os.path.lexists(path):
        return  # outside the repo, or nothing there to read
    if any(under(path, g) for g in given()):
        return
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    if rel.startswith("."):
        return
    folder, _, base = rel.rpartition("/")
    if folder == "__pycache__" or folder.endswith("/__pycache__"):
        # a module's cached bytecode is its source, read
        source = base.split(".")[0] + ".py"
        rel = folder[: -len("__pycache__")] + source
    addon = reader()
    if addon is None:
        return
    prefixes, within = reach_of(addon)
    if prefixes is None or within(rel, prefixes) or within(rel + "/", prefixes):
        return
    breach(addon, f"read {rel}, outside its reach: name what it reads on its card, or add it to WIDE in adapters/stdlib/ci/reach.py")  # fmt: skip


def hook(event: str, args: tuple) -> None:
    if getattr(_busy, "on", False):
        return
    if event in ("tempfile.mkdtemp", "tempfile.mkstemp"):
        _scratch.append(os.path.realpath(args[0]))
        return
    if READS and (event in LISTS or event == "open"):
        mode = args[1] if event == "open" else "r"
        flags = (args[2] if event == "open" else 0) or 0
        reading = (
            not any(c in mode for c in "wax+") if isinstance(mode, str)
            else not flags & WRITE_FLAGS
        )  # fmt: skip
        if reading and args and args[0] is not None:
            _busy.on = True
            try:
                path = real(args[0])
                if path is not None:
                    judge_reach(path)
            finally:
                _busy.on = False
    if event != "open" and event not in WRITES and event not in NETWORK:
        return
    _busy.on = True
    try:
        addon, via_kernel = actor()
        if addon is None:
            return
        if event in NETWORK:
            if event != "socket.getaddrinfo":
                sock = args[0]
                # AF_UNIX lives in socket, not os: a Unix socket is this machine
                unix = getattr(sys.modules.get("socket"), "AF_UNIX", object())
                if getattr(sock, "family", None) == unix:
                    return
            network = card(addon).get("network", "none")
            if network == "none":
                breach(addon, f"went online ({event}); its card says network: none")
            if network == "loopback":
                host = args[0] if event == "socket.getaddrinfo" else args[1]
                host = host[0] if isinstance(host, tuple) else host
                if isinstance(host, bytes):
                    host = host.decode("ascii", "replace")
                if host not in LOOPBACK:
                    breach(addon, f"reached {host!r} ({event}); its card says network: loopback")  # fmt: skip
            return
        if event == "open":
            path, mode, flags = args
            is_write = (
                any(c in mode for c in "wax+") if isinstance(mode, str)
                else bool((flags or 0) & WRITE_FLAGS)
            )  # fmt: skip
            path = real(path)
            if path is None:
                return
            (judge_write if is_write else judge_read)(addon, via_kernel, path)
            return
        if event == "os.rename":  # (src, dst, src_dir_fd, dst_dir_fd)
            paths = [real(args[0], args[2]), real(args[1], args[3])]
        elif event in ("os.link", "os.symlink"):
            paths = [real(args[0]), real(args[1])]
        elif event in ("os.remove", "os.rmdir"):  # (path, dir_fd)
            paths = [real(args[0], args[1])]
        elif event == "os.mkdir":  # (path, mode, dir_fd)
            paths = [real(args[0], args[2])]
            if paths[0] is not None and os.path.lexists(paths[0]):
                # something is there already, so mkdir can only fail
                # (FileExistsError) and nothing changes: not a write
                paths = []
        else:
            paths = [real(args[0])]
        for path in paths:
            if path is not None:
                judge_write(addon, via_kernel, path)
    finally:
        _busy.on = False


if LOG:
    sys.addaudithook(hook)

#: test-impact's rows record (`impact.py rows`) names its noter here while it
#: is made. Python loads one sitecustomize, and when a test runs a gate under
#: the guard this one is first, so it loads the noter too, unless the noter
#: came first and loaded this one.
_NOTED = os.environ.get("WILLOW_ROWS_NOTED", "")
if _NOTED and not getattr(sys.modules.get("sitecustomize"), "ROWS_NOTER", False):
    _spec = importlib.util.spec_from_file_location("sitecustomize_rows", _NOTED)
    _rows = importlib.util.module_from_spec(_spec)
    sys.modules["sitecustomize_rows"] = _rows
    _spec.loader.exec_module(_rows)
    _rows.start()
