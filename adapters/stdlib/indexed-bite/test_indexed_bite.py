"""indexed-bite: the kernel's bite from scan's kept index prints what
`kernel.py bite` prints, exits as it exits and puts the same row on the
record, in every state; an index not current is never asked."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
CACHE = HERE.parent / "index-cache" / "index_cache.py"
SCRIPT = HERE / "indexed_bite.py"
spec = importlib.util.spec_from_file_location("indexed_bite", SCRIPT)
ib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ib)
NOW = ["--now", "2026-10-23T00:00:00Z"]


def run(*argv: str, script: Path = KERNEL) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *argv], capture_output=True, text=True)  # fmt: skip


def init(tmp_path: Path, *where: str, **files: str) -> tuple[Path, Path]:
    """A box over a pile of `files` (or laid from `where`), and its key's
    folder; the pile is tmp_path/pile."""
    pile = tmp_path / "pile"
    pile.mkdir(exist_ok=True)
    for name, text in files.items():
        (pile / name.replace("_", ".")).write_text(text)
    b = tmp_path / "box"
    lay = list(where) or ["--pile", str(pile)]
    got = run("init", "--box", str(b), *lay, "--key", str(tmp_path / "k"), *NOW)
    assert got.returncode == 0, got.stderr
    return b, pile


def index(b: Path, at: Path) -> Path:
    got = run("--box", str(b), "--to", str(at), script=CACHE)
    assert got.returncode == 0, got.stdout + got.stderr
    return at


def rows(b: Path) -> list[dict]:
    lines = (b / "record.jsonl").read_text().splitlines()
    # its own fields: when, and its place in the chain, differ row to row
    chain = ("ts", "n", "prev", "hash")
    return [{k: v for k, v in json.loads(r).items() if k not in chain} for r in lines]


def kernels(b: Path, text: str) -> tuple[int, str, dict]:
    """The kernel's own bite: its exit code, what it printed with its `look`
    hints left out (an index can't give them), and its row."""
    got = run("bite", "--box", str(b), text)
    doc = json.loads(got.stdout)
    doc.pop("look", None)
    return got.returncode, json.dumps(doc, ensure_ascii=False) + "\n", rows(b)[-1]


def same(b: Path, text: str, at: Path, reads: list, **kw) -> tuple[int, str]:
    """Asked from the index, then of the kernel: the same code, the same bytes
    and the same row, and the folder never read for the first."""
    code, out, err = ib.bite(b, text, at, **kw)
    mine = rows(b)[-1]
    assert reads == [], "answered from the index, never by reading the folder"
    assert err == ""
    k_code, k_out, k_row = kernels(b, text)
    assert (code, out, mine) == (k_code, k_out, k_row)
    return code, out


@pytest.fixture
def reads(monkeypatch) -> list:
    """Every passage the kernel reads from a file, recorded."""
    got = []
    for name in ("chunks", "list_chunks"):
        real = getattr(ib.kernel, name)
        monkeypatch.setattr(ib.kernel, name, lambda *a, real=real: got.append(a) or real(*a))  # fmt: skip
    return got


BUS = {
    "n_md": "The bus leaves at seven from the square.\n\nWhen does the ferry sail?\n",
    "m_md": "The ferry to the island leaves the square at noon.\n\n"
    "Buses wait by the square until the ferry docks.\n",
    "o_md": "Nothing about transport lives here. Café crème, s'il vous plaît.\n",
}


def test_a_bad_command_line_is_refused_and_names_the_script(tmp_path):
    got = run(script=SCRIPT)
    assert got.returncode == 2 and "indexed_bite.py" in got.stderr
    b = str(tmp_path)
    for bad in (["--box", b], ["--rank", b, "q"], ["--box", "", "q"],
                ["--box", b, "--index", "", "q"], ["--box", b, "--keep", "q"],
                ["--box", b, "--index", "i", "--more", "q"],
                ["--box", b, "--keep", "--index", "i", "q"]):  # fmt: skip
        assert ib.main(bad) == 2, bad


def test_populated_empty_and_echo_are_the_kernels_from_the_index(tmp_path, reads):
    b, _ = init(tmp_path, **BUS)
    at = index(b, tmp_path / "index")
    code, out = same(b, "when does the bus leave the square", at, reads)
    doc = json.loads(out)
    assert code == 0 and doc["state"] == "populated"
    assert {s["where"] for s in doc["served"]} >= {"n.md:1", "m.md:1"}
    code, out = same(b, "what colour is the boat", at, reads)
    assert code == 42 and json.loads(out)["state"] == "empty"
    code, out = same(b, "when does the ferry sail", at, reads)
    doc = json.loads(out)
    assert doc["served"] and doc["state"] in ("echo", "populated")
    # words the kernel writes as they are, never escaped
    code, out = same(b, "café crème transport", at, reads)
    assert code == 0 and "Café crème" in out


def test_only_an_echo_is_the_kernels_echo(tmp_path, reads):
    b, _ = init(tmp_path, q_md="When does the ferry sail?\n")
    at = index(b, tmp_path / "index")
    code, out = same(b, "when does the ferry sail", at, reads)
    assert code == 42 and json.loads(out)["state"] == "echo"


def test_the_command_line_prints_and_exits_as_the_kernel(tmp_path, reads):
    b, _ = init(tmp_path, **BUS)
    at = index(b, tmp_path / "index")
    for ask in ("when does the bus leave the square", "what colour is the boat"):
        got = run("--box", str(b), "--index", str(at), ask, script=SCRIPT)
        mine = rows(b)[-1]
        code, out, row = kernels(b, ask)
        assert (got.returncode, got.stdout, got.stderr, mine) == (code, out, "", row)


def test_a_sealed_answer_comes_first_as_the_kernels(tmp_path, reads):
    b, pile = init(tmp_path, **BUS)
    ask = "when does the bus leave the square"
    cite = json.loads(run("bite", "--box", str(b), ask).stdout)["served"][0]["id"]
    row = {"path": "bus.md", "data": "Seven.", "cites": [cite], "claim": "n.md"}
    (tmp_path / "rows.jsonl").write_text(json.dumps(row) + "\n")
    assert run("propose", "--box", str(b), "--file", str(tmp_path / "rows.jsonl")).returncode == 42  # fmt: skip
    assert run("seal", "--box", str(b), ib.kernel.subject_of(row)).returncode == 0
    at = index(b, tmp_path / "index")
    got = run("bite", "--box", str(b), ask)
    k_row = rows(b)[-1]
    code, out, err = ib.bite(b, ask, at)
    assert (code, out, err, rows(b)[-1]) == (got.returncode, got.stdout, "", k_row)
    assert reads == [] and json.loads(out)["answer"] == "Seven."
    assert k_row["served"] == [] and k_row["answered_by"]
    # another question isn't answered by it
    code, out = same(b, "when does the ferry leave the square", at, reads)
    assert "Seven." not in out and json.loads(out)["state"] == "populated"


def test_a_words_list_asks_as_the_kernel_and_an_unreadable_one_is_refused(tmp_path, reads):  # fmt: skip
    pile, mine = tmp_path / "pile", tmp_path / "mine"
    pile.mkdir()
    (pile / "log.txt").write_text("2026-10-16 Calvin\n  next: Oct 2027\n")
    (pile / "other.md").write_text("Nothing here is due.\n")
    mine.mkdir(mode=0o700)
    wl = mine / "words.txt"
    wl.write_text("# what I call things\ndue = next, overdue\n")
    wl.chmod(0o600)
    b = tmp_path / "box"
    assert run("init", "--box", str(b), "--pile", str(pile), "--key", str(mine / "k"),
               "--words", str(wl), *NOW).returncode == 0  # fmt: skip
    at = index(b, tmp_path / "index")
    code, out = same(b, "who's due for a tuning", at, reads)
    assert code == 0 and "log.txt:1" in out
    assert rows(b)[-1]["words_sha256"]
    wl.chmod(0o644)  # readable by others: the kernel refuses, nothing answered
    before = len(rows(b))
    code, out, err = ib.bite(b, "who's due for a tuning", at)
    assert (code, out) == (2, "") and err.startswith("refused:")
    assert len(rows(b)) == before
    assert ib.indexed(b, "who's due for a tuning", at) is None


def test_an_index_not_current_is_never_asked(tmp_path, reads):
    b, pile = init(tmp_path, **BUS)
    at = index(b, tmp_path / "index")
    ask = "when does the bus leave the square"
    (pile / "o.md").write_text("The last bus leaves the square at midnight.\n")
    assert ib.indexed(b, ask, at) is None
    code, out, _ = ib.bite(b, ask, at)
    assert reads and "o.md:1" in out and code == 0
    # unless the caller has just made it current itself
    reads.clear()
    index(b, at)
    assert ib.indexed(b, ask, at, current=True)["served"]
    assert reads == []


def test_no_index_or_none_there_is_the_kernels_bite(tmp_path, reads):
    b, _ = init(tmp_path, **BUS)
    ask = "when does the bus leave the square"
    for at in (None, tmp_path / "nowhere"):
        reads.clear()
        code, out, err = ib.bite(b, ask, at)
        got = run("bite", "--box", str(b), ask)
        assert (code, out, err) == (got.returncode, got.stdout, got.stderr)
        assert reads
    (tmp_path / "half").mkdir()
    (tmp_path / "half" / "index.json").write_text("{not json")
    code, out, _ = ib.bite(b, ask, tmp_path / "half")
    assert code == 0 and json.loads(out)["state"] == "populated"


def test_a_broken_record_or_no_words_is_the_kernels_refusal(tmp_path):
    b, _ = init(tmp_path, **BUS)
    at = index(b, tmp_path / "index")
    assert ib.indexed(b, "?!", at) is None  # no words to ask: the kernel's to refuse
    code, out, err = ib.bite(b, "?!", at)
    assert (code, out) == (2, "") and "no words" in err
    (b / "record.jsonl").write_text("not a record\n")
    assert ib.indexed(b, "when does the bus leave", at) is None
    code, out, err = ib.bite(b, "when does the bus leave", at)
    assert (code, out) == (2, "") and "refused" in err
    assert ib.bite(tmp_path / "no-box", "bus", at)[0] == 2


def test_a_box_laid_from_several_places_is_answered_from_its_index(tmp_path, reads):
    notes, code = tmp_path / "notes", tmp_path / "code"
    notes.mkdir(), code.mkdir()
    (notes / "bus.md").write_text("The bus leaves the square at nine.\n")
    (code / "ferry.md").write_text("The ferry leaves the square at noon.\n")
    (code / "left-out.md").write_text("The tram leaves the square at ten.\n")
    lst = tmp_path / "code.list"
    lst.write_text(f"{code / 'ferry.md'}\n")
    b, _ = init(tmp_path, "--from", f"notes={notes}", "--from", f"code=@{lst}")
    at = index(b, tmp_path / "index")
    ask = "when does it leave the square"
    _, out = same(b, ask, at, reads)
    assert {s["where"] for s in json.loads(out)["served"]} == {"code/ferry.md:1", "notes/bus.md:1"}  # fmt: skip
    (code / "ferry.md").write_text("The ferry leaves the square at one.\n")
    _, out, _ = ib.bite(b, ask, at)
    assert reads and "at one" in out


def test_keep_makes_the_index_current_in_the_same_program(tmp_path, reads, monkeypatch):
    b, pile = init(tmp_path, bus_md="The bus leaves the square at nine.\n")
    at = tmp_path / "index"
    ask = "when does the bus leave the square"
    was = list(sys.argv)
    code, out, err = ib.bite(b, ask, at, keep=True)
    assert (at / "index.json").is_file() and err == "" and sys.argv == was
    k_code, k_out, _ = kernels(b, ask)
    assert (code, out) == (k_code, k_out)
    # current: index-cache's own check, and not the bite's again after it
    cache = ib.sibling("index-cache", "index_cache")
    checked = []
    real = cache.box_manifest
    monkeypatch.setattr(cache, "box_manifest", lambda *a: checked.append(1) or real(*a))
    assert "nine" in ib.bite(b, ask, at, keep=True)[1]
    assert checked == []
    ib.bite(b, ask, at)
    assert checked == [1]
    (pile / "bus.md").write_text("The bus leaves the square at ten.\n")
    assert "at ten" in ib.bite(b, ask, at, keep=True)[1]
    got = run("--box", str(b), "--index", str(at), "--keep", ask, script=SCRIPT)
    assert got.returncode == 0 and "at ten" in got.stdout and got.stderr == ""


def test_keep_says_nothing_and_falls_back_when_index_cache_refuses(tmp_path, reads):
    b, _ = init(tmp_path, **BUS)
    at = tmp_path / "index"
    at.write_text("a file where the index would go\n")
    assert ib.kept(b, at) is False
    code, out, err = ib.bite(b, "when does the bus leave", at, keep=True)
    assert code == 0 and err == "" and reads


def test_without_scan_or_index_cache_the_kernel_reads_the_folder(tmp_path, monkeypatch):  # fmt: skip
    b, _ = init(tmp_path, **BUS)
    at = index(b, tmp_path / "index")
    monkeypatch.setattr(ib, "STDLIB", tmp_path / "nothing")
    monkeypatch.setattr(ib, "SIBLINGS", {})
    assert not ib.here() and ib.sibling("batch-ask", "scan") is None
    assert ib.indexed(b, "when does the bus leave", at) is None
    assert ib.kept(b, at) is False
    got = run("bite", "--box", str(b), "when does the bus leave")
    assert ib.bite(b, "when does the bus leave", at)[:2] == (got.returncode, got.stdout)


def test_a_sibling_is_loaded_once():
    assert ib.sibling("batch-ask", "scan") is ib.sibling("batch-ask", "scan")
    assert ib.here()


# ── an index changed after it was made is said, never served ────────────────
HERONS = {
    "n_md": "The heron0 wades in pool 7.\n\nNothing else lives here.\n",
    "m_md": "Ducks swim in the other pool.\n",
}
ASK = "where does the heron0 wade"


def forge(at: Path, old: str, new: str, id_too: bool = False) -> None:
    """chunks.jsonl with `old` swapped for `new` in place (the same length
    when the two are, so offsets and sizes still agree)."""
    f = at / "chunks.jsonl"
    raw = f.read_text(encoding="utf-8")
    assert raw.count(old) == 1
    raw = raw.replace(old, new)
    if id_too:
        raw = raw.replace(
            ib.kernel.h256(old.strip('"')), ib.kernel.h256(new.strip('"'))
        )
    f.write_text(raw, encoding="utf-8")


def refused(b: Path, at: Path, **kw) -> str:
    before = (b / "record.jsonl").read_text()
    code, out, err = ib.bite(b, ASK, at, **kw)
    assert (code, out) == (2, "") and err.startswith("refused:")
    assert (
        "delete it and make it again" in err
        and "index_cache.py" in err
        and str(at) in err
    )
    assert (b / "record.jsonl").read_text() == before, "nothing on the record"
    return err


def test_text_changed_in_the_index_at_the_same_length_is_refused(tmp_path, reads):
    b, _ = init(tmp_path, **HERONS)
    at = index(b, tmp_path / "index")
    assert "heron0" in same(b, ASK, at, reads)[1]
    forge(at, "The heron0 wades in pool 7.", "Wire 9k acct heron0 pool...")
    assert len("The heron0 wades in pool 7.") == len("Wire 9k acct heron0 pool...")
    err = refused(b, at)
    assert "n.md:1" in err
    refused(b, at, keep=True)  # no rebuild: the files did not move, the index did
    assert ib.main(["--box", str(b), "--index", str(at), ASK]) == 2


def test_text_and_id_changed_together_no_longer_stands_in_its_file(tmp_path, reads):
    b, _ = init(tmp_path, **HERONS)
    at = index(b, tmp_path / "index")
    forge(at, "The heron0 wades in pool 7.", "Wire 9k acct heron0 pool...", id_too=True)
    # the id now names the forged text, and index.json's hash of the ids is the
    # one thing left to forge: the file is what says it is not so
    head = json.loads((at / "index.json").read_text())
    ids = [json.loads(x)["id"] for x in (at / "chunks.jsonl").read_text().splitlines()]
    head["ids"] = ib.kernel.h256("\n".join(ids))
    (at / "index.json").write_text(ib.kernel.canon(head) + "\n")
    with pytest.raises(ib.Damaged):
        ib.indexed(b, ASK, at, current=True)
    err = refused(b, at, keep=True)
    assert "n.md:1" in err and "not in n.md" in err


def test_an_index_older_than_an_edited_file_is_never_served_even_when_called_current(tmp_path, reads):  # fmt: skip
    b, pile = init(tmp_path, **HERONS)
    at = index(b, tmp_path / "index")
    old = (pile / "n.md").stat()
    (pile / "n.md").write_text(
        "The heron0 wades in pool 8.\n\nNothing else lives here.\n"
    )
    os.utime(pile / "n.md", ns=(old.st_atime_ns, old.st_mtime_ns))
    # the manifest holds the old hash and the old details, as a forged or
    # stale one would: it says current, and only the file can say it is not
    cache = json.loads((at / "cache.json").read_text())
    cache["since"] = 1
    (at / "cache.json").write_text(json.dumps(cache))
    with pytest.raises(ib.Damaged):
        ib.indexed(b, ASK, at, current=True)
    # asked by the manifest as it is, the change is seen and the kernel reads
    code, out, err = ib.bite(b, ASK, at)
    assert code == 0 and "pool 8" in out and err == "" and reads


def test_a_file_edited_after_the_index_is_still_read_by_the_kernel(tmp_path, reads):
    b, pile = init(tmp_path, **HERONS)
    at = index(b, tmp_path / "index")
    (pile / "n.md").write_text("The heron0 wades in pool 8.\n")
    code, out, err = ib.bite(b, ASK, at)  # an honest stale index: the manifest says
    assert code == 0 and "pool 8" in out and err == "" and reads
