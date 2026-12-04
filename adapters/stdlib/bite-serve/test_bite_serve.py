"""bite-serve: one process bites one box and answers on a Unix socket. Its
bite prints and exits as indexed-bite's and puts the same row on the
record; a row another process wrote meanwhile is chained on, and a record
changed since is refused as the kernel refuses it; the socket is this
user's alone; status says what it served; stop, SIGTERM and --for each end
it and remove the socket; a request names no other box; a bad request or
command line, a dead or live server's socket, a file that is not a socket,
and nothing serving are each handled as pile-serve handles them."""

from __future__ import annotations

import json
import os
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BSV = HERE / "bite_serve.py"
KERNEL = HERE.parents[2] / "kernel.py"
IB = HERE.parent / "indexed-bite" / "indexed_bite.py"
CACHE = HERE.parent / "index-cache" / "index_cache.py"
NOW = ["--now", "2026-12-03T00:00:00Z"]

pytestmark = pytest.mark.skipif(
    not hasattr(socket, "AF_UNIX"), reason="no Unix sockets here"
)


def run(*argv: str, script: Path = BSV) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *argv], capture_output=True, text=True
    )


@pytest.fixture
def short():
    """A folder with a short path: a socket's path has a length limit."""
    with tempfile.TemporaryDirectory(prefix="bs") as d:
        yield Path(d)


def a_box(tmp: Path) -> tuple[Path, Path]:
    """A box over a small pile, and where its index is kept."""
    pile = tmp / "pile"
    pile.mkdir()
    (pile / "loaf.md").write_text("2026-03-01 Baked sourdough bread on Sunday.\n")
    (pile / "again.md").write_text("More sourdough bread for the market stall.\n")
    (pile / "garden.md").write_text("Tomatoes want sun and a warm wall.\n")
    box = tmp / "box"
    got = run("init", "--box", str(box), "--pile", str(pile), "--key",
              str(tmp / "k"), *NOW, script=KERNEL)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return box, tmp / "ix"


def start(box: Path, index: Path, sock: Path, *more: str) -> subprocess.Popen:
    p = subprocess.Popen(
        [sys.executable, str(BSV), "serve", "--box", str(box), "--index",
         str(index), "--to", str(sock), *more],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    for _ in range(300):  # answering, not just there: a dead socket is there
        if p.poll() is not None:
            break
        s = socket.socket(socket.AF_UNIX)
        try:
            s.connect(str(sock))
            return p
        except OSError:
            time.sleep(0.05)
        finally:
            s.close()
    raise AssertionError(p.communicate(timeout=5))


def stop(p: subprocess.Popen, sock: Path) -> None:
    run("stop", "--at", str(sock))
    p.wait(timeout=10)


def raw(sock: Path, line: bytes) -> dict:
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(sock))
    s.sendall(line)
    got = b""
    while not got.endswith(b"\n"):
        got += s.recv(65536)
    s.close()
    return json.loads(got)


def rows(box: Path) -> list[dict]:
    chain = ("ts", "n", "prev", "hash")
    return [{k: v for k, v in json.loads(r).items() if k not in chain}
            for r in (box / "record.jsonl").read_text().splitlines()]  # fmt: skip


def test_its_bite_is_indexed_bites_own_and_its_row_the_same(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    try:
        for q in ("sourdough bread", "tomatoes sun", "nothing like this here", "bread"):
            mine = run("bite", "--at", str(sock), q)
            theirs = run("--box", str(box), "--index", str(ix), "--keep", q, script=IB)
            assert (mine.returncode, mine.stdout) == (
                theirs.returncode,
                theirs.stdout,
            ), q
            assert mine.returncode in (0, 42)
            two = rows(box)[-2:]
            assert two[0] == two[1] and two[0]["kind"] == "bite", q
    finally:
        stop(p, sock)
    assert run("bite", "--box", str(box), "x", script=KERNEL).returncode != 2


def test_a_row_written_meanwhile_is_chained_on(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    try:
        assert run("bite", "--at", str(sock), "bread").returncode == 0
        run("bite", "--box", str(box), "tomatoes", script=KERNEL)  # another process
        assert run("bite", "--at", str(sock), "sourdough").returncode == 0
    finally:
        stop(p, sock)
    got = run("verify", "--box", str(box), script=KERNEL)
    assert got.returncode == 0, got.stdout + got.stderr


def test_a_record_changed_since_is_refused_as_the_kernel_refuses(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    try:
        assert run("bite", "--at", str(sock), "bread").returncode == 0
        rec = box / "record.jsonl"
        was = rec.read_text()
        rec.write_text(was.replace("2026-12-03T00:00:00Z", "2026-12-03T00:00:01Z", 1))
        assert rec.read_text() != was
        mine = run("bite", "--at", str(sock), "sourdough")
        theirs = run("bite", "--box", str(box), "sourdough", script=KERNEL)
        assert mine.returncode == theirs.returncode == 2
        assert mine.stderr == theirs.stderr
    finally:
        stop(p, sock)


def test_status_says_what_it_served(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    try:
        run("bite", "--at", str(sock), "bread")
        got = run("status", "--at", str(sock))
        doc = json.loads(got.stdout)
        assert got.returncode == 0 and doc["box"] == str(box.resolve())
        assert doc["bites"] == 1 and doc["last"] and doc["since"]
    finally:
        stop(p, sock)


def test_a_request_names_no_other_box(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    try:
        got = raw(
            sock, json.dumps({"bite": "bread", "box": "/elsewhere"}).encode() + b"\n"
        )
        assert "refused" in got
        assert raw(sock, b"not json\n") == {"refused": "a request is one JSON line"}
        assert "refused" in raw(sock, b'{"bite": "  "}\n')
        assert run("bite", "--at", str(sock), "bread").returncode == 0  # it goes on
    finally:
        stop(p, sock)


def test_the_socket_is_this_users_alone(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    try:
        assert stat.S_IMODE(os.stat(sock).st_mode) == 0o600
    finally:
        stop(p, sock)
    assert not sock.exists()


def test_sigterm_and_idle_each_end_it_and_remove_the_socket(short):
    box, ix = a_box(short)
    sock = short / "s"
    p = start(box, ix, sock)
    p.send_signal(signal.SIGTERM)
    p.wait(timeout=10)
    assert not sock.exists()
    p = start(box, ix, sock, "--for", "0.5")
    p.wait(timeout=10)
    assert p.returncode == 0 and not sock.exists()


def test_a_dead_servers_socket_is_replaced_a_live_one_is_not(short):
    box, ix = a_box(short)
    sock = short / "s"
    dead = socket.socket(socket.AF_UNIX)
    dead.bind(str(sock))
    dead.close()  # a socket file nobody answers
    p = start(box, ix, sock)
    try:
        again = run("serve", "--box", str(box), "--index", str(ix), "--to", str(sock))
        assert again.returncode == 2 and "already answers" in again.stderr
    finally:
        stop(p, sock)


def test_what_it_refuses(short):
    box, ix = a_box(short)
    not_a_socket = short / "f"
    not_a_socket.write_text("mine")
    got = run("serve", "--box", str(box), "--index", str(ix), "--to", str(not_a_socket))
    assert got.returncode == 2 and not_a_socket.read_text() == "mine"
    got = run(
        "serve", "--box", str(short), "--index", str(ix), "--to", str(short / "s")
    )
    assert got.returncode == 2 and "kernel.json" in got.stderr
    long = str(short / ("x" * 120))
    got = run("serve", "--box", str(box), "--index", str(ix), "--to", long)
    assert got.returncode == 2 and "at most 100 bytes" in got.stderr
    got = run("bite", "--at", str(short / "none"), "bread")
    assert got.returncode == 2 and "nothing serves at" in got.stderr
    for bad in (["serve", "--box", str(box)], ["bite", "--at", str(short / "s")],
                ["status", "--at", str(short / "s"), "extra"], ["hum"], []):  # fmt: skip
        assert run(*bad).returncode == 2, bad
