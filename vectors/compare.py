"""Hold the ports to kernel.py: every vector, whole sessions, and each other's boxes.

    python3 compare.py [--port all|java|ts|csharp|go|rust] [--keep DIR]

Three checks for each port, each said as a count; "unexplained" is the
number to read:

1. **vectors.** The port answers `cases.json` (`<port> vectors cases.json
   results.json`); every answer is lined up against kernel.py's.
2. **sessions.** The same scripted session (init, bites, proposals, one with
   every line refused, a seal, a decline, out, verify, a forged seal and a
   forged decline, re-proposals refused at the door, an edit) run through kernel.py's command line
   and the port's, on the same paths with the same key, so each box is
   directly comparable: exit codes, what the person was shown, kernel.json,
   proposal files, and every record row but `version`, `hash`, `prev` and
   `tip` (`version` is each implementation's own hash, so every field made
   from a row hash differs by design).
3. **every way.** Each implementation's box is verified by every other
   implementation.

A port whose toolchain isn't on the machine is skipped and said so. Exit 0
when nothing is unexplained, 1 otherwise.

Toolchains: Java needs a JDK and a UTF-8 locale (the JVM can't name a
non-ASCII file without one; it runs here with LC_ALL=C.UTF-8). TypeScript
needs Node 18+ and npm (it installs `ports/ts/`'s two dev dependencies once).
C# needs the .NET 8 SDK. Go needs Go 1.15+ (`go build`, no packages). Rust
needs cargo (`cargo build --offline`, no crates).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parent / "kernel.py"
PORT_SRC = HERE.parent / "ports"
_spec = importlib.util.spec_from_file_location("kernel", KERNEL)
k = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(k)

TS = "2026-10-22T00:00:00Z"
KEY_HEX = "4b" * 32  # a throwaway, the same for both sides so their seals match
ENV = {
    **os.environ,
    "LC_ALL": "C.UTF-8",
    "LANG": "C.UTF-8",
    "KERNEL_TABLES": str(Path(__file__).resolve().parent / "kernel_tables.json"),
    "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
    "DOTNET_NOLOGO": "1",
}


# ── the ports ────────────────────────────────────────────────────────────────
TABLES = HERE / "kernel_tables.json"


def _build(cmd: list[str], cwd: Path | None = None) -> None:
    got = subprocess.run(cmd, capture_output=True, text=True, env=ENV, cwd=cwd)
    if got.returncode != 0:
        raise SystemExit(
            f"{' '.join(cmd)} failed:\n{got.stdout[-2000:]}{got.stderr[-2000:]}"
        )


class Java:
    name = "java"
    tools = ("javac", "java")

    def __init__(self, work: Path):
        self.out = work / "java-out"
        _build(
            [
                "javac",
                "-nowarn",
                "-d",
                str(self.out),
                str(PORT_SRC / "java" / "Kernel.java"),
            ]
        )

    def argv(self, *args: str) -> list[str]:
        return [
            "java",
            f"-Dkernel.tables={TABLES}",
            "-cp",
            str(self.out),
            "Kernel",
            *args,
        ]


class TypeScript:
    name = "ts"
    tools = ("node", "npm", "npx")

    def __init__(self, work: Path):
        src = PORT_SRC / "ts"
        if os.environ.get("KERNEL_TS_DIST"):  # a build made elsewhere (another tsc)
            self.out = Path(os.environ["KERNEL_TS_DIST"])
            return
        if not (src / "node_modules" / "typescript").exists():
            _build(["npm", "install", "--no-audit", "--no-fund"], cwd=src)
        self.out = work / "ts-dist"
        _build(
            ["npx", "tsc", "-p", str(src / "tsconfig.json"), "--outDir", str(self.out)],
            cwd=src,
        )

    def argv(self, *args: str) -> list[str]:
        return ["node", str(self.out / "kernel.js"), *args]


class CSharp:
    name = "csharp"
    tools = ("dotnet",)

    def __init__(self, work: Path):
        self.exe = os.environ.get(
            "KERNEL_CS_EXE"
        )  # a build made elsewhere (another .NET)
        if self.exe:
            return
        self.out = work / "cs-out"
        _build(
            [
                "dotnet",
                "build",
                str(PORT_SRC / "csharp" / "Kernel.csproj"),
                "-c",
                "Release",
                "-o",
                str(self.out),
                "-nologo",
            ]
        )

    def argv(self, *args: str) -> list[str]:
        if self.exe:
            return [self.exe, *args]
        return ["dotnet", str(self.out / "Kernel.dll"), *args]


class Go:
    name = "go"
    tools = ("go",)

    def __init__(self, work: Path):
        self.exe = os.environ.get("KERNEL_GO_EXE")  # a build made elsewhere
        if self.exe:
            return
        self.exe = str(work / "go-out" / "kernel")
        _build(["go", "build", "-o", self.exe, "."], cwd=PORT_SRC / "go")

    def argv(self, *args: str) -> list[str]:
        return [self.exe, *args]


class Rust:
    name = "rust"
    tools = ("cargo",)

    def __init__(self, work: Path):
        self.exe = os.environ.get("KERNEL_RS_EXE")  # a build made elsewhere
        if self.exe:
            return
        target = work / "rust-target"
        _build(
            [
                "cargo",
                "build",
                "--release",
                "--offline",
                "-q",
                "--target-dir",
                str(target),
            ],
            cwd=PORT_SRC / "rust",
        )
        self.exe = str(target / "release" / "kernel")

    def argv(self, *args: str) -> list[str]:
        return [self.exe, *args]


PORTS = {"java": Java, "ts": TypeScript, "csharp": CSharp, "go": Go, "rust": Rust}


class Python:
    name = "kernel.py"

    def argv(self, *args: str) -> list[str]:
        return [sys.executable, str(KERNEL), *args]


def run(impl, *args: str) -> tuple[int, str]:
    got = subprocess.run(impl.argv(*args), capture_output=True, text=True, env=ENV)
    out = "\n".join(x for x in got.stdout.splitlines() if not x.startswith("Picked up"))
    return got.returncode, out


# ── 1. vectors ───────────────────────────────────────────────────────────────
PARTS = {
    "canon": ["canon", "sha256"],
    "words": ["words", "bite_key"],
    "html": ["out"],
    "holds": ["out"],
    "echo": ["out"],
    "chunks": ["chunks"],
    "rank": ["ids"],
    "newest": ["newest"],
    "wordlist": ["alias", "why"],
    "stem": ["stem"],
    "look": ["look"],
    "door": ["why"],
    "subject": ["subject"],
}


def vectors(port, work: Path) -> int:
    cases = json.loads((HERE / "cases.json").read_text())["cases"]
    results = work / "results.json"
    code, out = run(port, "vectors", str(HERE / "cases.json"), str(results))
    if code != 0:
        print(f"  the port's vectors run failed (exit {code})\n{out}")
        return 1
    got = json.loads(results.read_text())
    flat = {**{p: (cases[p], got[p], ks) for p, ks in PARTS.items()}}
    flat["hmac rfc4231"] = (cases["hmac"]["rfc4231"], got["hmac"]["rfc4231"], ["mac"])
    flat["hmac seal"] = (cases["hmac"]["seal"], got["hmac"]["seal"], ["proof"])
    bad_total = 0
    for part, (want, have, keys) in flat.items():
        bad = [
            i
            for i, (w, h) in enumerate(zip(want, have))
            if any(w[x] != h.get(x) for x in keys)
        ]
        bad += list(range(len(have), len(want)))  # answers that never came
        bad_total += len(bad)
        mark = "ok" if not bad else f"UNEXPLAINED {len(bad)}, first at {bad[:3]}"
        print(f"  {part:<13} {len(want) - len(bad):>5}/{len(want):<5} {mark}")
        for i in bad[:2]:
            print(
                f"      case {i}: want {json.dumps({x: want[i][x] for x in keys})[:200]}"
            )
            if i < len(have):
                print(
                    f"              got  {json.dumps({x: have[i].get(x) for x in keys})[:200]}"
                )
    return bad_total


# ── 2. sessions ──────────────────────────────────────────────────────────────
def _pile(root: Path, files: dict[str, str]) -> None:
    root.mkdir(parents=True)
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")


#: one place secret for every side, as KEY_HEX is one key: each init makes
#: its own at random, and the session sets this in its place, so the rows
#: (which keep a place by its mark under it) can be compared byte for byte
PLACE_HEX = "5a" * 32


def _same_place(args: tuple) -> object:
    """After an init that made a box: whether it made a place secret of 32
    random bytes, and the session's own in its place."""
    box = Path(args[args.index("--box") + 1])
    cfg = json.loads((box / "kernel.json").read_text(encoding="utf-8"))
    made = cfg.get("place_key", "")
    ok = len(made) == 64 and all(c in "0123456789abcdef" for c in made)
    cfg["place_key"] = PLACE_HEX
    (box / "kernel.json").write_text(json.dumps(cfg, sort_keys=True) + "\n")
    return ["place_key", ok]


def _key(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True)
    path.write_text(KEY_HEX + "\n")
    path.chmod(0o600)


GARDEN = {
    # a log whose date has passed by the session's --now: today is the bite's
    "visits.md": "2026-01-02  raised bed\n  next bed check: Feb 2026\n",
    "garden.md": "Tomatoes want six hours of sun.\n\nWater at the root.\n",
    "lot.html": "<html><script>var lot = 1;</script>\n<p>The blue Civic, VIN 1HGEJ6672841, one owner.</p></html>\n",
    "faq.md": "Has the shed been painted this year?\n",
    "util.py": "def frost_date(zone):\n    return zone\n",
    "\u2028names \u0085 kept.md": "Tomatoes want shade by four.\n",  # a raw separator in a served where
}


def session(impl, root: Path) -> dict:
    """One whole session through `impl`'s command line. Returns what it showed
    and what it left. Steps that need a subject compute it the kernel's way."""
    pile, box, key = root / "pile", root / "box", root / "keys" / "me.key"
    _pile(pile, GARDEN)
    _key(key)
    b = ["--box", str(box), "--now", TS]
    shown: list = []

    def step(*args: str) -> int:
        code, out = run(impl, *args)
        if args[0] in (
            "init",
            "words",
            "move",
        ):  # a row's hash: its own version is in it
            out = re.sub(r"row (\d+) [0-9a-f]{16}", r"row \1 <hash>", out)
        try:
            body = json.loads(out)
        except ValueError:
            body = out
        shown.append([list(args[:1]), code, body])
        if args[0] == "init" and code == 0:
            shown.append(_same_place(args))
        return code

    mine = key.parent / "words.txt"  # their words list, kept like their key
    for text, mode, where in (
        ("sunlight = sun\n", 0o600, box / "words.txt"),  # inside the box
        ("sunlight = sun\n", 0o644, mine),  # readable by others
        ("sunlight sun\n", 0o600, mine),  # not a list line
    ):
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_text(text)
        where.chmod(mode)
        step("init", *b, "--pile", str(pile), "--key", str(key), "--words", str(where))
    shutil.rmtree(box)
    mine.write_text("# mine\nsunlight = sun, light\r\ncold = frost\n")
    step("init", *b, "--pile", str(pile), "--key", str(key), "--words", str(mine))
    step("bite", *b, "how much sunlight do tomatoes want")
    step("bite", *b, "when does the cold come")
    step("bite", *b, "when does the frost come")
    step("bite", *b, "what does this do")
    step("bite", *b, "the one ending 672841")
    step("bite", *b, "has the shed been painted this year")
    step("bite", *b, "frost_date")
    step("bite", *b, "how much sun do tomatoes want")
    rows = k.read(box / "record.jsonl")[0]
    cite = rows[-1]["served"][0]["id"]
    good = {
        "path": "notes/sun.md",
        "data": "Six hours.",
        "cites": [cite],
        "claim": "from garden.md",
    }
    rows_file = root / "rows.jsonl"
    rows_file.write_text(
        "\n".join(
            [
                json.dumps(good),
                json.dumps({**good, "cites": ["nope"]}),
                json.dumps({**good, "path": "../escape"}),
                "not json",
            ]
        )
        + "\n"
    )
    step("propose", *b, "--file", str(rows_file))
    none = root / "none.jsonl"  # every line refused: still not a yes
    none.write_text(json.dumps({**good, "cites": ["nope"]}) + "\nnot json\n")
    step("propose", *b, "--file", str(none))
    step("seal", *b, k.subject_of(good))
    step("bite", *b, "How much SUN do tomatoes want?!")  # sealed now
    step("bite", *b, "tomatoes want how much sun")  # other words: not sealed
    step("bite", *b, "the raised bed")
    step("bite", *b, "water them at the root?")
    rows = k.read(box / "record.jsonl")[0]
    water = rows[-1]["served"][0]["id"]
    unsealed = {
        **good,
        "path": "notes/water.md",
        "data": "At the root.",
        "cites": [water],
    }
    rows_file.write_text(json.dumps(unsealed) + "\n")
    step("propose", *b, "--file", str(rows_file))
    step("out", *b)
    step("verify", *b)
    step("seal", *b, "proposal:" + "0" * 64)  # not a proposal here
    step("decline", *b, k.subject_of(unsealed))  # the person's No
    step("out", *b)  # no longer waiting
    step("seal", *b, k.subject_of(unsealed))  # refused: declined
    step("decline", *b, k.subject_of(unsealed))  # refused: declined already
    step("decline", *b, k.subject_of(good))  # refused: sealed
    step("decline", *b, "proposal:" + "0" * 64)  # not a proposal here
    # offered once, counted once (CONST-V-11): sealed, declined and waiting
    # are refused at the door, and what waits is counted once
    step("bite", *b, "tomatoes want how much sun")  # serves the sealed one's cite
    rows_file.write_text(json.dumps(good) + "\n")
    step("propose", *b, "--file", str(rows_file))  # refused: approved
    step("bite", *b, "water them at the root?")
    deep = {**unsealed, "data": "Deep."}
    rows_file.write_text("".join(json.dumps(x) + "\n" for x in (unsealed, deep, deep)))
    step("propose", *b, "--file", str(rows_file))  # declined, pass, waiting
    step("out", *b)  # one waiting
    step("verify", *b)
    sources(root, step)
    relisted(root, step)
    pinned(root, step, shown)
    keyed(root, step)
    linked(root, step)
    return {"shown": shown, "box": box, "key": key}


def sources(root: Path, step) -> None:
    """A box of its pile and two sources, read where they are (CONST-VI-9):
    a folder, and a list of files (a comment, a blank, a relative path, an
    absolute one, one named twice, one beside them not listed). Each passage
    is named under its source; an edit after init is what the next bite
    reads; a bad source refuses the box."""
    pile, law, notes = root / "pile", root / "law", root / "notes"
    _pile(law, {"charter.md": "The shed is painted every fourth spring.\n"})
    _pile(notes, {"roof.md": "The roof estimate was 4200.\n",
                  "deck.md": "The deck was oiled in May.\n",
                  "skip.md": "The roof estimate was 9999.\n"})  # fmt: skip
    lst = root / "chosen.txt"
    lst.write_text(
        f"# the two asked for\n\nnotes/roof.md\n{notes / 'deck.md'}\nnotes/roof.md\n"
    )
    key = root / "keys" / "me.key"
    two = ["--box", str(root / "two"), "--now", TS]
    for bad in (["--from", "law"], ["--from", "a/b=" + str(law)],
                ["--from", f"law={law}", "--from", f"law={law}"],
                ["--from", f"law={root / 'none'}"], ["--from", f"law=@{root / 'none.txt'}"],
                ["--from", f"garden.md={law}"]):  # fmt: skip
        step("init", *two, "--pile", str(pile), *bad, "--key", str(key))
    step("init", *two, "--pile", str(pile), "--from", f"law={law}",
         "--from", f"chosen=@{lst}", "--key", str(key))  # fmt: skip
    step("bite", *two, "when is the shed painted")
    step("bite", *two, "what does the law charter say")  # a source's name is no word
    step("bite", *two, "what was the roof estimate")
    step("bite", *two, "when was the deck oiled")
    step("bite", *two, "how much sun do tomatoes want")
    (notes / "roof.md").write_text("The roof estimate is now 4300.\n")
    step("bite", *two, "what was the roof estimate")
    step("verify", *two)
    alone = ["--box", str(root / "alone"), "--now", TS]
    step("init", *alone, "--from", f"law={law}", "--key", str(key))
    step("bite", *alone, "when is the shed painted")
    step("bite", *alone, "--from", f"x={law}", "when is the shed painted")
    # a box can't live inside a folder it reads, nor hold one it reads
    for at, extra in ((pile / "box", ["--pile", str(pile)]),
                      (law / "box", ["--from", f"law={law}"]),
                      (root / "law-and-box", ["--from", f"law={root / 'law-and-box' / 'in'}"]),
                      (root / "holds", ["--from", f"x=@{root / 'holds' / 'l.txt'}"])):  # fmt: skip
        (root / "law-and-box" / "in").mkdir(parents=True, exist_ok=True)
        (root / "holds").mkdir(exist_ok=True)
        (root / "holds" / "n.md").write_text("The pump failed in June.\n")
        (root / "holds" / "l.txt").write_text("n.md\n")
        step("init", "--box", str(at), "--now", TS, *extra, "--key", str(key))
    # and a box laid inside its pile before init refused it is not read
    old = ["--box", str(root / "old"), "--now", TS]
    step("init", *old, "--pile", str(pile), "--key", str(key))
    cfg = json.loads((root / "old" / "kernel.json").read_text())
    cfg["pile"] = str(root)
    (root / "old" / "kernel.json").write_text(json.dumps(cfg, sort_keys=True) + "\n")
    step("bite", *old, "when is the shed painted")


def keyed(root: Path, step) -> None:
    """Their key where the box reads (CONST-0-3): refused at init in the pile,
    by a path that comes back in, in a source, and where a list names it; and
    a box that holds its key in a folder it reads, as one made before the
    refusal does, never serves it: not the file, nor a link to it."""
    pile, src = root / "keyed" / "pile", root / "keyed" / "src"
    _pile(pile, {"garden.md": "Tomatoes want six hours of sun.\n"})
    _pile(src, {"charter.md": "The shed is painted every fourth spring.\n"})
    at = ["--now", TS]
    box = lambda n: ["--box", str(root / "keyed" / n), *at]  # noqa: E731
    step("init", *box("a"), "--pile", str(pile), "--key", str(pile / "me.key"))
    step("init", *box("b"), "--pile", str(pile), "--key", str(pile / "sub" / ".." / "me.key"))  # fmt: skip
    step("init", *box("c"), "--from", f"s={src}", "--key", str(src / "me.key"))
    listed = root / "keyed" / "list.txt"
    inlist = src / "charter.md"
    listed.write_text(f"{inlist}\n")
    inlist.chmod(0o600)  # a file a list names, kept as a key is
    step("init", *box("d"), "--from", f"s=@{listed}", "--key", str(inlist))
    outside = root / "keyed" / "keys" / "me.key"
    _key(outside)
    step("init", *box("held"), "--pile", str(pile), "--from", f"s={src}", "--key", str(outside))  # fmt: skip
    kept = root / "keyed" / "held" / "kernel.json"
    inside = pile / "me.key"
    inside.write_text(KEY_HEX + "\n")
    inside.chmod(0o600)
    (src / "link.txt").symlink_to(outside)
    cfg = json.loads(kept.read_text())
    kept.write_text(json.dumps({**cfg, "key": str(inside)}))
    step("bite", *box("held"), KEY_HEX)  # nothing: not the file, not the link
    step("bite", *box("held"), "how much sun do tomatoes want")
    cfg["key"] = str(outside)
    kept.write_text(json.dumps(cfg))
    step("bite", *box("held"), KEY_HEX)  # the link to it, read from outside


def linked(root: Path, step) -> None:
    """Links in what a box reads (CONST-VI-9): a link is read only when the
    file it comes to lies in a folder the box reads; one that goes out is left
    out and named, never read. In the pile, in a source, in a source another
    source's link comes to, and in a list (by a link, or a path through one)."""
    base = root / "linked"
    pile, law, away = base / "pile", base / "law", base / "away"
    _pile(pile, {"garden.md": "Tomatoes want six hours of sun.\n"})
    (pile / "sub").mkdir()
    _pile(law, {"charter.md": "The shed is painted every fourth spring.\n"})
    _pile(away, {"id_ed25519": "SECRETTOKEN lives only at home\n"})
    (pile / "inside.md").symlink_to("garden.md")  # inside to inside
    (pile / "sub" / "up.md").symlink_to("../garden.md")
    (pile / "notes.md").symlink_to("../away/id_ed25519")  # out
    (pile / "sub" / "deep.md").symlink_to(away / "id_ed25519")  # out, by a full path
    (pile / "toshed.md").symlink_to("../law/charter.md")  # into a source: read
    (pile / "folder").symlink_to("../away")  # a folder link is never followed
    (pile / "broken.md").symlink_to("nowhere.md")
    (pile / ".hidden.md").symlink_to("../away/id_ed25519")  # hidden: not named
    (law / "leak.md").symlink_to(away / "id_ed25519")
    (law / "back.md").symlink_to("../pile/garden.md")  # into the pile: read
    pick = base / "pick.txt"
    pick.write_text(
        f"{pile}/inside.md\n{pile}/notes.md\n{law}/charter.md\n{pile}/toshed.md\n"
    )
    at = ["--now", TS]
    box = lambda n: ["--box", str(base / n), *at]  # noqa: E731
    step("init", *box("one"), "--pile", str(pile), "--key", str(base / "keys" / "one.key"))  # fmt: skip
    step("bite", *box("one"), "SECRETTOKEN lives only at home")
    step("bite", *box("one"), "how much sun do tomatoes want")
    step("init", *box("two"), "--pile", str(pile), "--from", f"law={law}", "--from", f"pick=@{pick}", "--key", str(base / "keys" / "two.key"))  # fmt: skip
    step("bite", *box("two"), "SECRETTOKEN lives only at home")
    step("bite", *box("two"), "when is the shed painted")
    step("init", *box("three"), "--from", f"law={law}", "--key", str(base / "keys" / "three.key"))  # fmt: skip
    step("bite", *box("three"), "SECRETTOKEN lives only at home")
    step("bite", *box("three"), "how much sun do tomatoes want")
    for gone in (
        "notes.md",
        "sub/deep.md",
        "folder",
        ".hidden.md",
    ):  # nothing left out: nothing said
        (pile / gone).unlink()
    (law / "leak.md").unlink()
    pick.write_text(f"{pile}/inside.md\n{law}/charter.md\n")
    step("bite", *box("two"), "how much sun do tomatoes want")


def relisted(root: Path, step) -> None:
    """A box given its words list after it was made (`words`): the same
    refusals as init's, a row by hash (never a word), the list it replaced
    as the record last read it, an edit in place named again, a list moved
    away, and a record that doesn't verify left as it was."""
    pile, key = root / "pile", root / "keys" / "me.key"
    later = ["--box", str(root / "later"), "--now", TS]
    step("init", *later, "--pile", str(pile), "--key", str(key))
    # no list yet: sun is not sunlight
    step("bite", *later, "how much sunlight do tomatoes want")
    first, second = key.parent / "first.txt", key.parent / "second.txt"
    for text, mode, where in (
        ("sunlight = sun\n", 0o600, root / "later" / "words.txt"),  # inside the box
        ("sunlight = sun\n", 0o644, first),  # readable by others
        ("sunlight sun\n", 0o600, first),  # not a list line
    ):
        where.write_text(text)
        where.chmod(mode)
        step("words", *later, "--words", str(where))
    (root / "later" / "words.txt").unlink()
    step("words", *later, "--words", str(key.parent / "none.txt"))  # not there
    first.write_text("# later\nsunlight = sun\n")
    step("words", *later)  # no list named
    step("words", *later, "--words", str(first), "stray")
    step("words", *later, "--words", str(first))  # given one: a row, no list before
    step("words", *later, "--words", str(first))  # the same, unedited: no row
    step("bite", *later, "how much sunlight do tomatoes want")  # read through it
    # edited in place
    first.write_text("# later\nsunlight = sun, light\ncold = frost\n")
    step("words", *later, "--words", str(first))  # the same file, new bytes: a row
    step("bite", *later, "when does the cold come")
    second.write_text("cold = frost\n")
    second.chmod(0o600)
    first.rename(key.parent / "moved.txt")  # the list it reads, gone
    step("bite", *later, "when does the cold come")  # refused
    step("words", *later, "--words", str(second))  # was: the list the record last read
    step("bite", *later, "when does the cold come")
    step("verify", *later)
    record = root / "later" / "record.jsonl"
    kept = record.read_text()
    record.write_text(kept.replace('"boot"', '"b00t"', 1))
    step("words", *later, "--words", str(key.parent / "moved.txt"))  # doesn't verify
    record.write_text(kept)
    step("verify", *later)


def pinned(root: Path, step, shown: list) -> None:
    """What a box was made with, pinned on its record (#436): settings edited
    to read another folder are refused until put back or moved with the
    person's key; a key swapped in proves nothing; a box from before is
    pinned at its first bite and its first seal. Every row is compared."""
    pile, key = root / "pile", root / "keys" / "me.key"
    law, elsewhere = root / "law", root / "elsewhere"
    _pile(elsewhere, {"id_like.md": "A private key block lives here.\n",
                      "garden.md": "Tomatoes want eight hours of sun.\n"})  # fmt: skip
    box = root / "pinned"
    b = ["--box", str(box), "--now", TS]
    step("init", *b, "--pile", str(pile), "--from", f"law={law}", "--key", str(key))

    def settings(**changed) -> None:
        cfg = k.config(box)
        cfg.update(changed)
        (box / "kernel.json").write_text(json.dumps(cfg, sort_keys=True) + "\n")

    step("bite", *b, "how much sun do tomatoes want")
    settings(pile=str(elsewhere.resolve()))
    step("bite", *b, "a private key block")  # refused: another folder
    step("verify", *b)
    settings(sources={"law": str(elsewhere.resolve())}, pile=str(pile.resolve()))
    step("bite", *b, "when is the shed painted")  # refused: another source
    for bad in ([], ["--pile", str(root / "none")], ["--pile"], ["stray"],
                ["--pile", str(pile), "--from", "law"],
                ["--pile", str(pile), "--from", f"garden.md={law}"],
                ["--pile", str(root / "keys")], ["--pile", str(root)]):  # fmt: skip
        step("move", *b, *bad)
    step("move", *b, "--pile", str(pile), "--from", f"law={law}")  # back: no row
    step("move", *b, "--pile", str(pile), "--from", f"law={law}")  # already
    step("bite", *b, "when is the shed painted")
    step("move", *b, "--pile", str(elsewhere))  # theirs, proved: a row
    step("bite", *b, "how much sun do tomatoes want")
    step("verify", *b)
    other = root / "keys" / "theirs.key"
    other.write_text("ab" * 32 + "\n")
    other.chmod(0o600)
    rows_file = root / "pinned.jsonl"
    cite = k.read(box / "record.jsonl")[0][-1]["served"][0]["id"]
    prop = {"path": "sun.md", "data": "Eight.", "cites": [cite], "claim": "garden.md"}
    rows_file.write_text(json.dumps(prop) + "\n")
    step("propose", *b, "--file", str(rows_file))
    settings(key=str(other))
    step("seal", *b, k.subject_of(prop))  # refused: another key
    step("decline", *b, k.subject_of(prop))  # refused: another key
    step("move", *b, "--pile", str(pile))  # refused: another key
    step("verify", *b)
    settings(key=str(key.resolve()))
    step("seal", *b, k.subject_of(prop))
    step("verify", *b)
    shown.append([["rows"], 0, rows_without_self(box)])
    # a box from before: its boot row with no key and no folders pinned
    old = root / "pinned-before"
    o = ["--box", str(old), "--now", TS]
    step("init", *o, "--pile", str(pile), "--key", str(key))
    rows = k.read(old / "record.jsonl")[0]
    for f in ("key_id", "pile_sha256"):
        rows[0].pop(f, None)
    rehash(old / "record.jsonl", rows)
    step("bite", *o, "how much sun do tomatoes want")  # pins its folders
    cite = k.read(old / "record.jsonl")[0][-1]["served"][0]["id"]
    prop = {"path": "sun.md", "data": "Six.", "cites": [cite], "claim": "garden.md"}
    rows_file.write_text(json.dumps(prop) + "\n")
    step("propose", *o, "--file", str(rows_file))
    step("seal", *o, k.subject_of(prop))  # pins its key
    step("bite", *o, "how much sun do tomatoes want")
    step("verify", *o)
    shown.append([["rows"], 0, rows_without_self(old)])


def rehash(path: Path, rows: list[dict]) -> None:
    """The record rewritten with every hash redone from the first row: what
    `verify` alone can't tell from the original."""
    prev, out = k.GENESIS, []
    for n, r in enumerate(rows):
        r = {x: v for x, v in r.items() if x != "hash"}
        r["n"], r["prev"] = n, prev
        r["hash"] = prev = k.h256(k.canon(r))
        out.append(k.canon(r))
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def tamper_with_proposals(impl, box: Path) -> list:
    """What a seal stands on (CONST-0-4): the sealed proposal's file changed
    under it, three ways, then put back; then its bytes proposed again under
    another question. Every implementation says the same of verify and of the
    bites: an answer is served as sealed only while its file hashes to the
    sealed subject, and only for the question the record sealed it for."""
    b = ["--box", str(box), "--now", TS]
    rows = k.read(box / "record.jsonl")[0]
    good = next(r["subject"] for r in rows if r["kind"] == "seal")
    f = box / "proposals" / f"{good[9:]}.json"
    held = f.read_text(encoding="utf-8")
    prop = json.loads(held)
    asked, other = "how much sun do tomatoes want", "tomatoes want how much sun"
    out = []
    for what, text in (
        ("data", json.dumps({**prop, "data": "Never."})),
        ("bite_key", json.dumps({**prop, "bite_key": "0" * 64})),
        ("gone", None),
    ):
        if text is None:
            f.unlink()
        else:
            f.write_text(text, encoding="utf-8")
        out.append([what, *run(impl, "verify", *b)])
        out.append([f"{what} bite", *run(impl, "bite", *b, asked)])
        f.write_text(held, encoding="utf-8")
    out.append(["put back", *run(impl, "verify", *b)])
    out.append(["other words", *run(impl, "bite", *b, other)])
    again = box.parent / "again.jsonl"
    again.write_text(
        json.dumps({x: prop[x] for x in ("path", "data", "cites", "claim")}) + "\n"
    )
    out.append(["proposed again", *run(impl, "propose", *b, "--file", str(again))])
    out.append(["bite after", *run(impl, "bite", *b, other)])
    out.append(["first still", *run(impl, "bite", *b, asked)])
    out.append(["verify after", *run(impl, "verify", *b)])
    # the seal names its question, and the key signs it: a record rewritten
    # and re-hashed can't change that question, strip it, or re-point it
    path = box / "record.jsonl"
    record, file_now = path.read_bytes(), f.read_text(encoding="utf-8")
    rows = k.read(path)[0]
    seal_n = next(r["n"] for r in rows if r["kind"] == "seal")
    for what in ("changed", "stripped"):
        edited = [dict(r) for r in rows]
        if what == "changed":
            edited[seal_n]["bite_key"] = "0" * 64
        else:
            edited[seal_n].pop("bite_key", None)
        rehash(path, edited)
        out.append([f"question {what}", *run(impl, "verify", *b)])
        out.append([f"question {what} bite", *run(impl, "bite", *b, asked)])
        path.write_bytes(record)
    n_other = max(
        r["n"]
        for r in rows
        if r["kind"] == "bite" and r["bite_key"] == k.bite_key(other)
    )
    edited = [dict(r) for r in rows]
    for r in edited:
        if r["kind"] == "proposal" and r.get("subject") == good:
            r["bite_row"] = n_other  # made for the other words, now
    rehash(path, edited)
    f.write_text(json.dumps({**prop, "bite_key": k.bite_key(other)}), encoding="utf-8")
    out.append(["re-pointed", *run(impl, "verify", *b)])
    out.append(["re-pointed bite", *run(impl, "bite", *b, other)])
    out.append(["re-pointed first", *run(impl, "bite", *b, asked)])
    path.write_bytes(record)
    f.write_text(file_now, encoding="utf-8")
    out.append(["put back again", *run(impl, "verify", *b)])
    return out


def forge_and_edit(impl, box: Path) -> list:
    """A forged seal (the right shape, the chain re-hashed), then an edit."""
    b = ["--box", str(box), "--now", TS]
    rows = k.read(box / "record.jsonl")[0]
    good = next(r["subject"] for r in rows if r["kind"] == "seal")
    fake = next(
        r["subject"]
        for r in reversed(rows)
        if r.get("verdict") == "pass" and r["subject"] != good
    )
    k.append(box, TS, "seal", who="human", subject=fake, proof="0" * 64)
    out = [["forged", *run(impl, "verify", *b)]]
    k.append(box, TS, "decline", who="human", subject=good, proof="0" * 64)
    out.append(["forged no", *run(impl, "verify", *b)])
    path = box / "record.jsonl"
    path.write_bytes(
        path.read_bytes().replace(b'"verdict":"pass"', b'"verdict":"fail"', 1)
    )
    out.append(["edited", *run(impl, "verify", *b)])
    out.append(["edited bite", *run(impl, "bite", *b, "how much sun do tomatoes want")])
    return out


#: What differs by design: each implementation's own `version` hash, and every
#: field made from a row hash (`hash`, `prev`, and `out`'s `tip`)
SELF = ("version", "hash", "prev", "tip")


def rows_without_self(box: Path) -> list[dict]:
    text = (box / "record.jsonl").read_text(encoding="utf-8")
    return [
        {x: v for x, v in json.loads(line).items() if x not in SELF}
        for line in text.split("\n")[:-1]
    ]


def files_of(box: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(box)): p.read_bytes()
        for p in sorted(box.rglob("*"))
        if p.is_file() and p.name not in ("record.jsonl", "record.lock")
    }


def sessions(ports: list, work: Path) -> int:
    """The same session through kernel.py and every port, one at a time on one
    path (so kernel.json and pile_sha256 agree). Each box, while it stands, is
    verified by every implementation."""
    root = work / "session"
    every = [Python(), *ports]
    sides = {}
    for impl in every:
        if root.exists():
            shutil.rmtree(root)
        got = session(impl, root)
        sides[impl.name] = {
            "shown": got["shown"],
            "rows": rows_without_self(got["box"]),
            "files": files_of(got["box"]),
            "verified_by": {
                v.name: run(v, "verify", "--box", str(got["box"]))[0] for v in every
            },
            "tamper": tamper_with_proposals(impl, got["box"]),
            "attacks": forge_and_edit(impl, got["box"]),
            "sources": [
                (rows_without_self(root / b), files_of(root / b))
                for b in ("two", "alone", "later")
            ],
        }
    py = sides["kernel.py"]
    bad = 0

    def check(what: str, a, b, who: str) -> None:
        nonlocal bad
        same = a == b
        bad += not same
        if not same:
            print(f"  {who:<7} {what:<46} UNEXPLAINED")
            print(f"      want: {str(a)[:300]}\n      got:  {str(b)[:300]}")

    for port in ports:
        side = sides[port.name]
        before = bad
        for i, (a, b2) in enumerate(zip(py["shown"], side["shown"])):
            check(
                f"step {i:>2} {a[0][0]}: exit and what was shown",
                a[1:],
                b2[1:],
                port.name,
            )
        check(
            "every record row (version, hash, prev, tip aside)",
            py["rows"],
            side["rows"],
            port.name,
        )
        check(
            "kernel.json, proposals and written files",
            py["files"],
            side["files"],
            port.name,
        )
        check(
            "the proposal file changed under the seal",
            py["tamper"],
            side["tamper"],
            port.name,
        )
        check(
            "the forged seal, the edit, the bite after",
            py["attacks"],
            side["attacks"],
            port.name,
        )
        check(
            "the boxes of sources: rows and kernel.json",
            py["sources"],
            side["sources"],
            port.name,
        )
        steps = len(py["shown"]) + 5
        print(f"  {port.name:<7} {steps - (bad - before)}/{steps} session checks ok")
    names = [i.name for i in every]
    print("  every box, verified by every implementation (0 = the chain holds):")
    print("  " + " " * 18 + "".join(f"{n:>11}" for n in names))
    for box_of in names:
        row = sides[box_of]["verified_by"]
        print(f"  {box_of + ' wrote':<18}" + "".join(f"{row[n]:>11}" for n in names))
        for n in names:
            if row[n] != 0:
                bad += 1
                print(f"      UNEXPLAINED: {n} won't verify {box_of}'s box")
    return bad


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", default="all", choices=["all", *PORTS])
    ap.add_argument("--keep", type=Path, help="keep the work folder here")
    a = ap.parse_args(argv)
    work = a.keep or Path(tempfile.mkdtemp(prefix="kernel-compare-"))
    work.mkdir(parents=True, exist_ok=True)
    wanted = list(PORTS) if a.port == "all" else [a.port]
    bad = 0
    try:
        ports = []
        for name in wanted:
            cls = PORTS[name]
            missing = [t for t in cls.tools if not shutil.which(t)]
            if missing:
                print(f"{name}: skipped, no {', '.join(missing)} on this machine")
                continue
            ports.append(cls(work))
        for port in ports:
            print(f"vectors ({port.name} against kernel.py):")
            bad += vectors(port, work)
        if ports:
            print(
                "sessions (the same session through every command line, the same paths):"
            )
            bad += sessions(ports, work)
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
    print(f"unexplained differences: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
