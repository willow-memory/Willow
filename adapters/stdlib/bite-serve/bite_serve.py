"""bite_serve.py: the kernel's bite, from one process that keeps a box's
record checked and its index found, over a Unix socket. Python 3.9+, where
the system has Unix sockets.

    python adapters/stdlib/bite-serve/bite_serve.py serve --box DIR --index INDEX
        --to SOCKET [--for SECONDS]
    python adapters/stdlib/bite-serve/bite_serve.py bite --at SOCKET QUESTION
    python adapters/stdlib/bite-serve/bite_serve.py status --at SOCKET
    python adapters/stdlib/bite-serve/bite_serve.py stop --at SOCKET

A bite in a program of its own reads the whole record and checks every row
of it, then looks at every file the box reads to see that its index is
current, then ranks. `serve` does that in one process that lives: the
kernel reads the record whole once, and after that holds those bytes to
their SHA-256 and checks only rows written since (the kernel's own `read`
and `append`); the index's look is index-cache's, at each bite.

`bite` prints what `indexed_bite.py --box DIR --index INDEX --keep QUESTION`
prints, the same JSON, the same exit code, and the same row on the record,
since the server runs indexed-bite's own `bite`. The server bites the box it
was started for and no other: a request names only the question.

`status` prints the box it serves, since when, how many bites it answered
and when it was last asked. `stop` stops it, as SIGTERM or Ctrl-C does, and
its socket is removed on the way out. With `--for`, it also stops by itself
once that many seconds pass with no request.

A request is one JSON line, `{"bite": QUESTION}`, `{"status": true}` or
`{"stop": true}`, on a socket only this user can open (mode 600). It writes
the box's record as the kernel's bite does, reads no key, and reaches no
network.

Exit codes, the kernel's: `bite` as the bite's own (0 an answer, 42 none, 2
refused); `serve`, `status` and `stop` 0 when done; 2 refused (a bad command
line, a `--box` with no record settings, a socket path over 100 bytes,
indexed-bite not beside it, or nothing serving at `--at`).
"""

from __future__ import annotations

import importlib.util
import json
import os
import signal
import socket
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import kernel  # noqa: E402

LONGEST = 100  # bytes in a socket's path: macOS allows 104, Linux 108
WAIT = 10.0  # seconds a connection may take to send its line
BIG = 1 << 16  # bytes in a request, at most
NOTHING = "nothing serves at "


def indexed_bite():
    """indexed-bite, beside this add-on, as a module; None when it isn't."""
    path = Path(__file__).resolve().parent.parent / "indexed-bite" / "indexed_bite.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("willow_indexed_bite", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Served:
    """The box this server bites, and what it has answered."""

    def __init__(self, box: Path, index: Path, ib) -> None:
        self.box, self.index, self.ib = box, index, ib
        self.since, self.bites, self.last = kernel.now(), 0, None

    def bite(self, question: str) -> dict:
        code, out, err = self.ib.bite(self.box, question, self.index, keep=True)
        self.bites += 1
        self.last = kernel.now()
        return {"code": code, "out": out, "err": err}

    def status(self) -> dict:
        return {"box": str(self.box), "since": self.since, "bites": self.bites,
                "last": self.last}  # fmt: skip


def request(line: bytes) -> tuple[dict | None, str | None]:
    """A request read, or why it can't be."""
    try:
        req = json.loads(line)
    except ValueError:
        return None, "a request is one JSON line"
    if not isinstance(req, dict) or len(req) != 1:
        return None, "a request is a JSON object of one thing"
    if req.get("stop") is True or req.get("status") is True:
        return req, None
    q = req.get("bite")
    if not isinstance(q, str) or not q.strip():
        return None, "a bite is a question, as text"
    return req, None


def read_line(conn: socket.socket) -> bytes:
    buf = b""
    while b"\n" not in buf and len(buf) < BIG:
        got = conn.recv(4096)
        if not got:
            break
        buf += got
    return buf.split(b"\n", 1)[0]


def answers(at: str) -> bool:
    """Whether a server answers at `at` now."""
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(2)
    try:
        s.connect(at)
        return True
    except OSError:
        return False
    finally:
        s.close()


def stopped(*_) -> None:
    raise KeyboardInterrupt  # SIGTERM stops it as Ctrl-C does: socket removed


def serve(served: Served, at: str, idle: float | None) -> int:
    old = os.umask(0o177)  # the socket is this user's alone
    server = socket.socket(socket.AF_UNIX)
    try:
        server.bind(at)
    except OSError as e:  # another server took the address first
        print(f"refused: {at} could not be served: {e.strerror}", file=sys.stderr)
        server.close()
        return kernel.REFUSED
    finally:
        os.umask(old)
    signal.signal(signal.SIGTERM, stopped)
    try:
        server.listen()
        # the record read whole once, before the first question, so it is warm
        kernel.read(served.box / "record.jsonl")
        server.settimeout(idle)  # None: until stopped
        print(f"serving the bite of {served.box} at {at}", flush=True)
        while True:
            try:
                conn, _ = server.accept()
            except (socket.timeout, BlockingIOError):
                break  # idle for --for seconds
            with conn:
                conn.settimeout(WAIT)
                try:
                    req, why = request(read_line(conn))
                    if req is not None and req.get("stop"):
                        conn.sendall(b'{"stopped": true}\n')
                        break
                    if why:
                        out = {"refused": why}
                    elif req.get("status"):
                        out = served.status()
                    else:
                        conn.settimeout(None)  # a bite takes what it takes
                        try:
                            out = served.bite(req["bite"])
                        except Exception as e:  # noqa: BLE001 — said, and the next one is served
                            out = {
                                "refused": f"the bite failed: {type(e).__name__}: {e}"
                            }
                    conn.sendall(json.dumps(out, ensure_ascii=False).encode() + b"\n")
                except OSError:
                    continue  # a client gone or too slow: the next one is served
    except KeyboardInterrupt:
        pass
    finally:
        server.close()
        Path(at).unlink(missing_ok=True)
    print("stopped", flush=True)
    return kernel.ALIVE


def send(at: str, req: dict, wait: float = 120) -> dict | None:
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(wait)
    try:
        s.connect(at)
        s.sendall(json.dumps(req).encode() + b"\n")
        got = b""
        while not got.endswith(b"\n"):
            part = s.recv(1 << 16)
            if not part:
                break
            got += part
        return json.loads(got)
    except (OSError, ValueError):
        return None
    finally:
        s.close()


def usage() -> int:
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return kernel.REFUSED


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("serve", "bite", "status", "stop"):
        return usage()
    verb, opts, words = argv[0], {}, []
    it = iter(argv[1:])
    for a in it:
        if a in ("--box", "--index", "--to", "--for", "--at"):
            opts[a] = next(it, "")
        elif a.startswith("--"):
            return usage()
        else:
            words.append(a)
    allowed = {"serve": {"--box", "--index", "--to", "--for"}, "bite": {"--at"},
               "status": {"--at"}, "stop": {"--at"}}[verb]  # fmt: skip
    need = {"serve": ("--box", "--index", "--to")}.get(verb, ("--at",))
    if set(opts) - allowed or any(not opts.get(k) for k in need):
        return usage()
    if any(not v for v in opts.values()) or (words and verb != "bite"):
        return usage()
    if not hasattr(socket, "AF_UNIX"):
        print("refused: this system has no Unix sockets", file=sys.stderr)
        return kernel.REFUSED
    at = opts.get("--to") or opts["--at"]
    if len(os.fsencode(at)) > LONGEST:
        print(f"refused: a socket's path is at most {LONGEST} bytes; use a "
              "shorter one", file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    if verb == "serve":
        box = Path(opts["--box"])
        if not (box / "kernel.json").is_file():
            print(f"refused: {opts['--box']} holds no kernel.json", file=sys.stderr)
            return kernel.REFUSED
        ib = indexed_bite()
        if ib is None:
            print("refused: indexed-bite is not beside bite-serve", file=sys.stderr)
            return kernel.REFUSED
        if os.path.lexists(at):
            if not stat.S_ISSOCK(os.lstat(at).st_mode):
                print(f"refused: {at} is there and is not a socket; it is left "
                      "as it is", file=sys.stderr)  # fmt: skip
                return kernel.REFUSED
            if answers(at):
                print(f"refused: a server already answers at {at}", file=sys.stderr)
                return kernel.REFUSED
            os.remove(at)  # left by a server that died
        try:
            idle = float(opts["--for"]) if "--for" in opts else None
        except ValueError:
            return usage()
        if idle is not None and not 0 <= idle < 1e9:
            return usage()
        served = Served(box.resolve(), Path(opts["--index"]).resolve(), ib)
        return serve(served, at, idle)
    if verb == "bite":
        question = " ".join(words)
        if not question.strip():
            return usage()
        got = send(at, {"bite": question})
    else:
        got = send(at, {verb: True}, wait=10)
    if got is None:
        print(f"refused: {NOTHING}{at}", file=sys.stderr)
        return kernel.REFUSED
    if "refused" in got:
        print(f"refused: {got['refused']}", file=sys.stderr)
        return kernel.REFUSED
    if verb == "bite":
        print(got["out"], end="")
        print(got["err"], end="", file=sys.stderr)
        return got["code"]
    print("stopped" if verb == "stop" else json.dumps(got))
    return kernel.ALIVE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
