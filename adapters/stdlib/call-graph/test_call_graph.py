"""call-graph: each function a paragraph naming what it calls and what
calls it, only where the code says so; the originals are only read."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "call_graph.py"
KERNEL = HERE.parents[2] / "kernel.py"
NOW = ["--now", "2026-12-06T00:00:00Z"]

sys.path.insert(0, str(HERE))
import call_graph  # noqa: E402

SHOP = {
    "shop/__init__.py": "",
    "shop/money.py": (
        "def cents(x):\n    return round(x * 100)\n\n\n"
        "class Price:\n    def __init__(self, x):\n        self.c = cents(x)\n\n"
        "    def show(self):\n        return self.fmt()\n\n"
        "    def fmt(self):\n        return str(self.c)\n"
    ),
    "shop/cart.py": (
        "from .money import Price, cents\nfrom . import money\nimport shop.money as m\n\n\n"
        "class Sale(Price):\n    def show(self):\n        return 'sale ' + super().show()\n\n\n"
        "def total(items, *, tax=0.0) -> int:\n"
        "    def one(i):\n        return cents(i)\n\n"
        "    p = Price(1)\n    q = money.Price(2)\n    m.cents(3)\n"
        "    items.sort()\n    len(items)\n    p.fmt()\n    Price.fmt(q)\n"
        "    return sum(one(i) for i in items)\n"
    ),
}


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *map(str, argv)], capture_output=True,
                          text=True, encoding="utf-8")  # fmt: skip


def lay(folder: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(text, encoding="utf-8")


def mirror(folder: Path, to: Path) -> subprocess.CompletedProcess:
    return run(SCRIPT, "mirror", "--from", folder, "--to", to)


def test_calls_and_callers_are_named_only_where_the_code_says(tmp_path):
    lay(tmp_path / "f", SHOP)
    g = call_graph.graph(tmp_path / "f")
    by = {f"{fn.path} {fn.name}": fn for fn in g.values()}

    def names(keys):
        return sorted(f"{g[k].path} {g[k].name}" for k in keys)

    assert names(by["shop/cart.py total"].calls) == [
        "shop/cart.py total.one",  # a function of its own, by name
        "shop/money.py Price.__init__",  # a class, by its import and its module
        "shop/money.py Price.fmt",  # a method by its class's name
        "shop/money.py cents",  # through `import shop.money as m`
    ], "p.fmt() and items.sort() say nothing of what p and items are; len is Python's"
    assert names(by["shop/cart.py total.one"].calls) == ["shop/money.py cents"]
    assert names(by["shop/cart.py Sale.show"].calls) == ["shop/money.py Price.show"]
    assert names(by["shop/money.py Price.show"].calls) == ["shop/money.py Price.fmt"]
    assert names(by["shop/money.py cents"].callers) == [
        "shop/cart.py total", "shop/cart.py total.one", "shop/money.py Price.__init__"
    ]  # fmt: skip
    assert by["shop/cart.py total"].signature == "total(items, *, tax=0.0) -> int"
    assert by["shop/cart.py total.one"].kind == "function"
    assert by["shop/money.py Price.fmt"].kind == "method"


def test_a_method_inherited_is_found_on_its_base(tmp_path):
    lay(tmp_path / "f", {"a.py": (
        "class Base:\n    def ping(self):\n        return 1\n\n\n"
        "class Kid(Base):\n    def go(self):\n        return self.ping()\n\n\n"
        "def use():\n    return Kid.ping(Kid())\n")})  # fmt: skip
    g = call_graph.graph(tmp_path / "f")
    ping = g["a.py:2"]
    assert sorted(g[k].name for k in ping.callers) == ["Kid.go", "use"]
    assert sorted(g[k].name for k in g["a.py:11"].calls) == ["Base.ping"], (
        "Kid() has no __init__ of its own in FOLDER, and object's isn't named"
    )


def test_each_file_mirrors_to_its_own_paragraphs(tmp_path):
    folder, to = tmp_path / "f", tmp_path / "m"
    lay(folder, SHOP)
    got = mirror(folder, to)
    assert got.returncode == 0, got.stderr
    assert got.stdout.strip() == f"wrote 3 files to {to}; skipped 0"
    text = (to / "shop" / "money.py.txt").read_text(encoding="utf-8")
    assert text.startswith("call graph of shop/money.py: 4 functions\n\n")
    assert (
        "cents (function)\nfile: shop/money.py:1\nsignature: cents(x)\n"
        "called by: __init__ at shop/money.py:6\n" not in text
    ), "a caller is named by its whole name"
    assert (
        "cents (function)\nfile: shop/money.py:1\nsignature: cents(x)\n"
        "called by: total at shop/cart.py:11\n"
        "called by: total.one at shop/cart.py:12\n"
        "called by: Price.__init__ at shop/money.py:6\n"
    ) in text
    assert "show (method)\nfile: shop/money.py:9\nname: Price.show\n" in text
    assert (to / "shop" / "__init__.py.txt").read_text(encoding="utf-8") == (
        "call graph of shop/__init__.py: 0 functions\n\n"
    )


def test_what_doesnt_parse_is_skipped_and_hidden_folders_left_out(tmp_path):
    folder, to = tmp_path / "f", tmp_path / "m"
    lay(folder, {"ok.py": "def a():\n    pass\n", "bad.py": "def (:\n",
                 ".venv/x.py": "def b():\n    pass\n", "notes.md": "hi\n"})  # fmt: skip
    got = mirror(folder, to)
    assert got.returncode == 0
    assert got.stdout.strip() == f"wrote 1 files to {to}; skipped 1"
    assert [p.name for p in to.rglob("*.txt")] == ["ok.py.txt"]


def test_nothing_readable_is_42(tmp_path):
    (tmp_path / "f").mkdir()
    got = mirror(tmp_path / "f", tmp_path / "m")
    assert got.returncode == 42 and "wrote 0 files" in got.stdout


def test_lines_and_files_fit_what_the_kernel_reads(tmp_path):
    args = ", ".join(f"argument_number_{i}=None" for i in range(60))
    line = f"signature: f({args})"
    cut = call_graph.fitted(line)
    assert len(cut) > 1 and all(len(x) <= 500 for x in cut)
    assert " ".join(x.strip() for x in cut) == line, "nothing lost"
    assert call_graph.fitted("x" * 1200) == [
        "x" * 500,
        "  " + "x" * 498,
        "  " + "x" * 202,
    ]
    text = "call graph of a.py: 3 functions\n\n" + "\n".join(f"f{i} (function)\n" + "y" * 40 + "\n"
                                                           for i in range(3))  # fmt: skip
    ps = call_graph.parts(text, most=120)
    assert len(ps) == 3 and all(len(p.encode()) <= 120 for p in ps)
    assert ps[1].startswith(
        "call graph of a.py: 3 functions, part 2 of 3\n\nf1 (function)"
    )
    assert call_graph.parts(text) == [text]


def test_a_big_file_is_written_in_parts(tmp_path, monkeypatch):
    folder, to = tmp_path / "f", tmp_path / "m"
    lay(folder, {"big.py": "".join(f"def f{i}():\n    pass\n\n" for i in range(40))})
    monkeypatch.setattr(call_graph.kernel, "MAX_FILE", 1000)
    saved = sys.argv
    sys.argv = [str(SCRIPT), "mirror", "--from", str(folder), "--to", str(to)]
    try:
        assert call_graph.mirror(folder, to) == (1, 0)
    finally:
        sys.argv = saved
    made = sorted(p.name for p in to.glob("*.txt"))
    assert len(made) > 1 and made[0] == "big.py.1.txt"
    assert all(p.stat().st_size <= 1000 for p in to.glob("*.txt"))


def test_two_runs_give_the_same_bytes_and_the_originals_are_only_read(tmp_path):
    folder = tmp_path / "f"
    lay(folder, SHOP)
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    a, b = tmp_path / "m1", tmp_path / "m2"
    assert mirror(folder, a).returncode == 0 and mirror(folder, b).returncode == 0
    for p in a.rglob("*.txt"):
        q = b / p.relative_to(a)
        assert (
            hashlib.sha256(p.read_bytes()).digest()
            == hashlib.sha256(q.read_bytes()).digest()
        )
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before


def test_the_kernel_answers_who_calls_a_function(tmp_path):
    folder, to, box, key = (
        tmp_path / "f",
        tmp_path / "m",
        tmp_path / "box",
        tmp_path / "k",
    )
    lay(folder, SHOP)
    assert mirror(folder, to).returncode == 0
    assert (
        run(KERNEL, "init", "--box", box, "--pile", to, "--key", key, *NOW).returncode
        == 0
    )
    got = run(KERNEL, "bite", "--box", box, *NOW, "cents function called by")
    assert got.returncode == 0, got.stderr
    assert "total at shop/cart.py:11" in got.stdout


def test_a_bad_command_line_is_refused(tmp_path):
    (tmp_path / "f").mkdir()
    for argv in ([], ["mirror"], ["mirror", "--from", tmp_path / "f"], ["go", "--from", tmp_path / "f",
                 "--to", tmp_path / "m"]):  # fmt: skip
        got = run(SCRIPT, *argv)
        assert got.returncode == 2 and "call_graph.py" in got.stderr
    got = mirror(tmp_path / "missing", tmp_path / "m")
    assert got.returncode == 2 and "not a folder" in got.stderr
    got = mirror(tmp_path / "f", tmp_path / "f" / "m")
    assert got.returncode == 2 and "inside one another" in got.stderr
    assert not (tmp_path / "m").exists()


def test_a_part_holds_every_function_that_fits_and_no_more():
    """Two functions fill a part to the byte: a third goes to the next."""
    head, para = "call graph of a.py: 4 functions", "f (function)\n" + "z" * 27
    text = head + "\n\n" + "\n\n".join([para] * 4)
    most = len(head + ", part 9999 of 9999") + 2 + 2 * (len(para) + 2)
    ps = call_graph.parts(text, most=most)
    assert [p.count("f (function)") for p in ps] == [2, 2], ps
    ps = call_graph.parts(text, most=most - 1)
    assert [p.count("f (function)") for p in ps] == [1, 1, 1, 1], (
        "a byte short holds one"
    )
    assert all(len(p.encode()) <= most for p in ps)
    assert [p.count("f (function)") for p in call_graph.parts(text, most=most - 1)] == [
        1,
        1,
        1,
        1,
    ]


def test_a_class_inside_a_class_is_reached_through_it(tmp_path):
    lay(tmp_path / "f", {"nest.py": (
        "class Outer:\n    class Inner:\n        def m(self):\n            return 1\n\n\n"
        "def use():\n    return Outer.Inner.m(None)\n")})  # fmt: skip
    g = call_graph.graph(tmp_path / "f")
    by = {fn.name: fn for fn in g.values()}
    assert [g[k].name for k in by["use"].calls] == ["Outer.Inner.m"]


def test_a_part_says_as_much_of_its_label_as_fits_to_the_byte():
    head, para = "call graph of a.py: 2 functions", "f (function)\n" + "z" * 60
    text = head + "\n\n" + para + "\n\n" + para
    longest = len("z" * 60) + 2
    whole = len(head + ", part 9999 of 9999") + 2 + longest
    short = len("part 9999 of 9999") + 2 + longest
    assert call_graph.parts(text, most=whole)[0].startswith(head + ", part 1 of")
    assert call_graph.parts(text, most=whole - 1)[0].startswith("part 1 of")
    assert call_graph.parts(text, most=short)[0].startswith("part 1 of")
    bare = call_graph.parts(text, most=short - 1)
    assert bare[0].startswith(head + "\n"), "no label fits: the head goes first"
