<!-- willow-addon
section: Finding things
line: Keeps one box's record checked in one background process, so the kernel's bite answers without reading it all again.
source: new
added: 2026-12-03
version: 0.1.0
writes: record, to
network: none
role: ways
uses: indexed-bite, index-cache, batch-ask
-->
# bite-serve

A bite in a program of its own reads the whole record and checks every row,
looks at every file the box reads to see that its index is current, and
only then ranks. `bite-serve` is one process that lives: the kernel reads
the record whole once, and from then on holds those bytes to their SHA-256
and checks only the rows written since, as the kernel's own `read` and
`append` do in a process that already read it.

    python adapters/stdlib/bite-serve/bite_serve.py serve --box DIR --index INDEX
        --to SOCKET [--for SECONDS]
    python adapters/stdlib/bite-serve/bite_serve.py bite --at SOCKET QUESTION
    python adapters/stdlib/bite-serve/bite_serve.py status --at SOCKET
    python adapters/stdlib/bite-serve/bite_serve.py stop --at SOCKET

`bite` prints what [indexed-bite](../indexed-bite/) prints for
`--box DIR --index INDEX --keep QUESTION`: the same JSON, the same exit
code, and the same row on the record, since the server runs indexed-bite's
own `bite`. A test holds the two to each other, row for row. A row another
program wrote meanwhile is checked and chained on; a record changed since
is refused in the kernel's own words.

On a record of 6,337 rows (17.9 MB) and a pile of 12,917 files, a bite in a
program of its own took 0.79 s; asked of the server, 0.24 to 0.44 s, most
of it the rank itself. A question whose words are common ranks longer
either way.

It bites the box it was started for and no other: a request names only the
question. `status` says which box, since when, how many bites it answered
and when it was last asked. `stop`, SIGTERM or Ctrl-C ends it and removes
its socket; with `--for`, it also stops by itself once that many seconds
pass with no request.

Binding a Unix socket makes a file, so its card says `writes: record, to`:
the record, as every bite writes it, and the socket at `--to`, mode 600 so
only you can ask, removed when it stops. It refuses a `--to` that is a file
and not a socket, and one where a server already answers; a socket a dead
server left is replaced. It reads no key and reaches no network: a Unix
socket is this machine. Systems without Unix sockets are refused.

Exit codes, the kernel's: `bite` as the bite's own (`0` an answer, `42`
none, `2` refused); `serve`, `status` and `stop` `0` when done; `2` refused
(a bad command line, a `--box` that holds no record's settings, a socket path over
100 bytes, indexed-bite not beside it, or nothing serving at `--at`).

**Uses:** [indexed-bite](../indexed-bite/)'s `bite`, which uses
[index-cache](../index-cache/) and [batch-ask](../batch-ask/)'s scan; the
kernel's `read`.

**Never:** opens a port or goes online, reads a key, or bites a box it
wasn't started for.
