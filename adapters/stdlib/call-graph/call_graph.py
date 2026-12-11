"""call_graph.py: your Python code as a call graph, read with no install:
each function, its signature, what it calls and what calls it, by file and
line. Python 3.9+.

    python adapters/stdlib/call-graph/call_graph.py mirror --from FOLDER --to MIRROR

Reads every `.py` file under FOLDER with Python's own `ast` (hidden folders
and files skipped; one that doesn't parse is skipped and counted), and
writes, for each, MIRROR/<same path>.txt: one paragraph a function or
method.

    formatyear (method)
    file: calendar.py:368
    name: TextCalendar.formatyear
    signature: formatyear(self, theyear, w=2, l=1, c=6, m=3)
    calls: TextCalendar.formatweekheader at calendar.py:333
    called by: TextCalendar.pryear at calendar.py:390

A call is named only when the code itself says what it reaches: a function
of the same file or one it imports from FOLDER, a class (its __init__), a
method through self, cls, super() or the class's name, a function through a
module's name. `obj.method()` on anything else, and what Python itself
provides, is left out, never guessed. Lines are kept under the kernel's
500 characters and a file under its megabyte (in parts, as
codebase-memory's are), so the kernel reads all of it. The originals are
only read.

    wrote 12 files to MIRROR; skipped 0

From Python, `graph(FOLDER)` gives the same as {"<path>:<line>": Fn}.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused.
"""

from __future__ import annotations

import ast
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = "usage: call_graph.py mirror --from FOLDER --to MIRROR"
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


@dataclass
class Fn:
    """One function or method: where it is, what it is, and its edges, each
    another Fn's key."""

    path: str
    line: int
    end: int
    name: str  # qualified within its file: Class.method, outer.inner
    kind: str  # function or method
    signature: str
    calls: list[str] = field(default_factory=list)
    callers: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.path}:{self.line}"


def module_of(rel: str) -> str:
    """calendar.py is calendar; pkg/__init__.py is pkg; pkg/a.py is pkg.a."""
    parts = rel[: -len(".py")].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


class File:
    """One parsed file: its functions, its classes and their bases, and
    what each imported name stands for."""

    def __init__(self, rel: str, tree: ast.Module):
        self.rel, self.mod = rel, module_of(rel)
        self.package = (
            self.mod if rel.endswith("__init__.py") else self.mod.rpartition(".")[0]
        )
        self.fns: dict[str, Fn] = {}  # qualified name -> Fn
        self.nodes: dict[str, ast.AST] = {}
        self.classes: dict[str, list[ast.expr]] = {}  # qualified name -> bases
        self.names: dict[str, tuple[str, str]] = {}  # name -> (module, name or "")
        self.walk(tree, "", None)

    def walk(self, node: ast.AST, prefix: str, cls: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                q = prefix + child.name
                self.classes[q] = list(child.bases)
                self.walk(child, q + ".", q)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = prefix + child.name
                sig = f"{child.name}({ast.unparse(child.args)})"
                if child.returns is not None:
                    sig += f" -> {ast.unparse(child.returns)}"
                self.fns[q] = Fn(self.rel, child.lineno, child.end_lineno or child.lineno,
                                 q, "method" if cls else "function", sig)  # fmt: skip
                self.nodes[q] = child
                self.walk(child, q + ".", None)
            elif isinstance(child, ast.Import) and not prefix:
                for a in child.names:
                    if a.asname:
                        self.names[a.asname] = (a.name, "")
                    else:
                        top = a.name.split(".")[0]
                        self.names[top] = (top, "")
            elif isinstance(child, ast.ImportFrom) and not prefix:
                base = self.absolute(child.module or "", child.level)
                for a in child.names:
                    if a.name != "*":
                        self.names[a.asname or a.name] = (base, a.name)
            elif not isinstance(child, SCOPES):
                self.walk(child, prefix, cls)

    def absolute(self, module: str, level: int) -> str:
        if not level:
            return module
        up = self.package.split(".") if self.package else []
        up = up[: len(up) - (level - 1)] if level > 1 else up
        return ".".join([*up, module] if module else up)


class Graph:
    def __init__(self, files: dict[str, File]):
        self.files = files
        self.by_mod = {f.mod: f for f in files.values()}
        self.fns = {fn.key: fn for f in files.values() for fn in f.fns.values()}

    def module(self, name: str) -> File | None:
        return self.by_mod.get(name)

    def named(self, f: File, name: str, depth: int = 0) -> tuple[str, File, str] | None:
        """What NAME, a top-level name of file F, is: ("fn" | "class" |
        "module", the file, the qualified name there)."""
        if depth > 5:
            return None
        if name in f.fns:
            return "fn", f, name
        if name in f.classes:
            return "class", f, name
        if name in f.names:
            mod, attr = f.names[name]
            if not attr:
                m = self.module(mod)
                return ("module", m, "") if m else None
            m = self.module(mod)
            if m is not None:
                return self.named(m, attr, depth + 1)
            sub = self.module(f"{mod}.{attr}")
            return ("module", sub, "") if sub else None
        return None

    def method(self, f: File, cls: str, name: str, depth: int = 0) -> Fn | None:
        """NAME looked up on class CLS of F, then on its bases found in FOLDER."""
        if depth > 10:
            return None
        if f"{cls}.{name}" in f.fns:
            return f.fns[f"{cls}.{name}"]
        for b in f.classes.get(cls, []):
            got = self.dotted(f, b)
            if got and got[0] == "class":
                hit = self.method(got[1], got[2], name, depth + 1)
                if hit:
                    return hit
        return None

    def dotted(self, f: File, e: ast.expr) -> tuple[str, File, str] | None:
        """What a name or a.b.c expression names, through F's own names."""
        if isinstance(e, ast.Name):
            return self.named(f, e.id)
        if isinstance(e, ast.Attribute):
            got = self.dotted(f, e.value)
            if got and got[0] == "module":
                return self.named(got[1], e.attr)
            if got and got[0] == "class" and f"{got[2]}.{e.attr}" in got[1].classes:
                return "class", got[1], f"{got[2]}.{e.attr}"
        return None

    def target(self, f: File, q: str, call: ast.Call) -> Fn | None:
        """The function CALL reaches, from function Q of F, when the code says."""
        e = call.func
        cls = q.rpartition(".")[0] if f.fns[q].kind == "method" else ""
        if isinstance(e, ast.Name):
            inner = f"{q}.{e.id}"
            if inner in f.fns:
                return f.fns[inner]
        if isinstance(e, ast.Attribute) and cls:
            v = e.value
            if isinstance(v, ast.Name) and v.id in ("self", "cls"):
                return self.method(f, cls, e.attr)
            if (isinstance(v, ast.Call) and isinstance(v.func, ast.Name)
                    and v.func.id == "super"):  # fmt: skip
                for b in f.classes.get(cls, []):
                    got = self.dotted(f, b)
                    if got and got[0] == "class":
                        hit = self.method(got[1], got[2], e.attr)
                        if hit:
                            return hit
                return None
        if isinstance(e, ast.Attribute):
            got = self.dotted(f, e.value)
            if got and got[0] == "class":
                return self.method(got[1], got[2], e.attr)
        got = self.dotted(f, e)
        if got is None:
            return None
        kind, where, name = got
        if kind == "fn":
            return where.fns[name]
        if kind == "class":
            return self.method(where, name, "__init__")
        return None

    def link(self) -> None:
        for f in self.files.values():
            for q, node in f.nodes.items():
                me = f.fns[q]
                for call in own_calls(node):
                    hit = self.target(f, q, call)
                    if hit is not None and hit.key not in me.calls:
                        me.calls.append(hit.key)
                        hit.callers.append(me.key)
        for fn in self.fns.values():
            fn.callers.sort(
                key=lambda k: (k.rpartition(":")[0], int(k.rpartition(":")[2]))
            )


def own_calls(fn: ast.AST) -> list[ast.Call]:
    """The calls in FN's own body, not in a function or class inside it."""
    out, todo = [], list(ast.iter_child_nodes(fn))
    while todo:
        n = todo.pop()
        if isinstance(n, SCOPES):
            continue
        if isinstance(n, ast.Call):
            out.append(n)
        todo.extend(ast.iter_child_nodes(n))
    return sorted(out, key=lambda c: (c.lineno, c.col_offset))


def _goes_out(p: Path, folder: Path) -> bool:
    """Whether `p` is a link to a file outside `folder`: a clone or an unpacked
    archive can hold one to a key or a history. It is named on stderr and left
    unread; a link that stays inside is read as a file is."""
    if not p.is_symlink():
        return False
    if Path(os.path.realpath(p)).is_relative_to(Path(os.path.realpath(folder))):
        return False
    rel = p.relative_to(folder).as_posix()
    print(f"skipped {rel}: a link to a file outside the folder", file=sys.stderr)
    return True


def sources(folder: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if not name.startswith(".") and name.endswith(".py") and p.is_file():
                found.append(p)
    found.sort(key=lambda p: p.relative_to(folder).as_posix())
    return [p for p in found if not _goes_out(p, folder)]


def parsed(folder: Path) -> tuple[dict[str, File], int]:
    files, skipped = {}, 0
    for p in sources(folder):
        rel = p.relative_to(folder).as_posix()
        try:
            files[rel] = File(rel, ast.parse(p.read_bytes(), filename=rel))
        except (OSError, SyntaxError, ValueError, RecursionError):
            skipped += 1
    return files, skipped


def graph(folder: Path) -> dict[str, Fn]:
    """Every function under FOLDER by "<path>:<line>", its edges filled in."""
    g = Graph(parsed(Path(folder))[0])
    g.link()
    return g.fns


def fitted(line: str, most: int | None = None) -> list[str]:
    """LINE as lines of at most MOST characters (the kernel's chunk),
    broken at spaces where it can be, the rest indented two."""
    most = most or kernel.MAX_CHUNK
    out = []
    while len(line) > most:
        cut = line.rfind(" ", 0, most)
        cut = cut if cut > most // 2 else most
        out.append(line[:cut])
        line = "  " + line[cut:].lstrip()
    return [*out, line]


def paragraph(fn: Fn, fns: dict[str, Fn]) -> str:
    lines = [f"{fn.name.rpartition('.')[2]} ({fn.kind})", f"file: {fn.path}:{fn.line}"]
    if "." in fn.name:
        lines.append(f"name: {fn.name}")
    lines.append(f"signature: {' '.join(fn.signature.split())}")
    lines += [f"calls: {fns[k].name} at {k}" for k in fn.calls]
    lines += [f"called by: {fns[k].name} at {k}" for k in fn.callers]
    return "\n".join(x for line in lines for x in fitted(line)) + "\n"


def text_of(rel: str, f: File, fns: dict[str, Fn]) -> str:
    ps = [paragraph(fn, fns) for fn in sorted(f.fns.values(), key=lambda x: x.line)]
    n = len(ps)
    return f"call graph of {rel}: {n} function{'s' if n != 1 else ''}\n\n" + "\n".join(
        ps
    )


def parts(text: str, most: int | None = None) -> list[str]:
    """TEXT as one file when the kernel reads one that long, else cut between
    paragraphs into parts that each fit, every part saying which it is. Where
    the kernel's files are too small for that, the parts say only their
    number, or nothing, the head goes first in the first part, and a
    paragraph too long for a part of its own is cut between its lines."""
    most = most or kernel.MAX_FILE
    if len(text.encode("utf-8")) <= most:
        return [text]
    head, _, body = text.partition("\n\n")

    def size(s: str) -> int:
        return len(s.encode("utf-8"))

    longest = max(size(x) for x in text.split("\n")) + 2
    paras = [p.split("\n") for p in body.strip("\n").split("\n\n")]
    full = head + ", part 9999 of 9999"
    if len(full) <= kernel.MAX_CHUNK and most - size(full) - 2 >= longest:
        label = head + ", part {} of {}"
    else:
        short = "part 9999 of 9999"
        fits = len(short) <= kernel.MAX_CHUNK and most - size(short) - 2 >= longest
        label = "part {} of {}" if fits else ""
        paras.insert(0, fitted(head))
    room = most - (size(label.format(9999, 9999)) + 2 if label else 0)
    # each part a list of paragraphs, each paragraph a list of lines
    out: list[list[list[str]]] = [[]]
    used = 0
    for para in paras:
        n = size("\n".join(para)) + 2
        if out[-1] and used + n > room and n <= room:
            out.append([])
            used = 0
        if used + n <= room:
            out[-1].append(para)
            used += n
            continue
        out[-1].append([])
        for line in para:
            if out[-1][-1] and used + size(line) + 1 > room:
                out.append([[]])
                used = 2
            out[-1][-1].append(line)
            used += size(line) + 1
    out = [part for part in out if part]
    return [
        (label.format(i, len(out)) + "\n\n" if label else "")
        + "\n\n".join("\n".join(para) for para in part if para).rstrip("\n")
        + "\n"
        for i, part in enumerate(out, 1)
    ]


def within(inner: Path, outer: Path) -> bool:
    return inner == outer or outer in inner.parents


def mirror(src: Path, dst: Path) -> tuple[int, int]:
    files, skipped = parsed(src)
    g = Graph(files)
    g.link()
    wrote = 0
    for rel, f in files.items():
        cut = parts(text_of(rel, f, g.fns))
        r = Path(rel)
        try:
            for i, part in enumerate(cut, 1):
                name = f"{r.name}.txt" if len(cut) == 1 else f"{r.name}.{i}.txt"
                target = dst.joinpath(r.parent, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(part.encode("utf-8"))
        except OSError:
            skipped += 1
            continue
        wrote += 1
    return wrote, skipped


def main(argv: list[str]) -> int:
    opts = dict(zip(argv[1::2], argv[2::2])) if argv[:1] == ["mirror"] else {}
    if len(argv) != 5 or sorted(opts) != ["--from", "--to"]:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    if not Path(opts["--from"]).is_dir():
        print(f"refused: not a folder: {opts['--from']}", file=sys.stderr)
        return kernel.REFUSED
    src, dst = Path(opts["--from"]).resolve(), Path(opts["--to"]).resolve()
    if within(dst, src) or within(src, dst):
        print(
            "refused: MIRROR and FOLDER must not be inside one another", file=sys.stderr
        )
        return kernel.REFUSED
    wrote, skipped = mirror(src, dst)
    print(f"wrote {wrote} files to {opts['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
