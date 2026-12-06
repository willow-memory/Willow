"""outside_addresses.py: every outside address your pages load, link to or name. Python 3.9+.

    python adapters/stdlib/outside-addresses/outside_addresses.py --box DIR [--allow HOST ...] [--json]
    python adapters/stdlib/outside-addresses/outside_addresses.py --from FOLDER [--allow HOST ...] [--json]

A page that is opened reaches for things: a stylesheet, a script, a font,
an address its script fetches. This reads the pages (.html, .htm, .js,
.mjs, .css, .svg) of a folder, or of everything a box reads, its folder
and each place it reads where it is kept, and lists every address that isn't in the
folder, by file and line, a group for each way it is reached:

    loads    fetched when the page is opened or its script runs: a src, a
             stylesheet's link, a srcset, a url() or @import, a form's
             action, a fetch, an XMLHttpRequest, a WebSocket, an import
    links    an <a href>: followed only when a person clicks it
    names    written in the file some other way; whether the page ever
             fetches it, this can't say

    outside-addresses: populated, 3 outside addresses in 2 of 5 files, to 2 hosts: cdn.example, fonts.example
    ## loads
      index.html:4   fonts.example  https://fonts.example/css2?family=Lora
      play.js:88     cdn.example    https://cdn.example/dice.js
    ## links
      index.html:30  cdn.example    https://cdn.example/about

An address is one with a host: http, https, ws, wss or ftp, or one that
starts `//host`. A place in the folder, a data: or blob: address, mailto:
and tel: aren't listed. An XML namespace (xmlns, createElementNS) names a
vocabulary and is never fetched: it is counted, not listed. `--allow HOST`
names a host you expect, as often as you like: its addresses are counted,
not listed, and a host under it (`--allow example.com` for `a.example.com`)
is allowed too.

It reads what is written: an address a script builds from pieces it can't
see, and it never opens a page or goes online to find out.

`--json` gives the same report as one JSON object. It only reads, and
writes nothing. Exit codes, the kernel's: 0 nothing outside, or only links
and names (empty or populated); 42 a page loads from a host you didn't
allow (populated), and waits on you; 2 refused.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

NAME = "outside-addresses"
PAGES = (".html", ".htm", ".js", ".mjs", ".css", ".svg")
#: an address with a host: a scheme and //, or // alone straight after a quote or a bracket
ADDRESS = re.compile(
    r"""(?:(?<![A-Za-z0-9+.\-])(?P<scheme>https?|wss?|ftp):|(?<=["'(=\s]))//(?P<host>[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?)*)(?P<rest>[^\s"'<>`\\)]*)"""
)
#: what stands straight before an address, a quote or a bracket between
BEFORE = re.compile(r"""(?:(?P<attr>[A-Za-z:\-]+)\s*=\s*|(?P<call>[A-Za-z_$.]+)\s*\(\s*(?:["'][A-Z]+["']\s*,\s*)?|(?P<word>@import|from|import)\s+)(?:url\(\s*)?["'`]?$""")  # fmt: skip
LOADS_ATTR = {"src", "srcset", "action", "poster", "data", "background", "content", "formaction", "ping", "manifest"}  # fmt: skip
LOADS_CALL = {"fetch", "open", "WebSocket", "EventSource", "sendBeacon", "import", "importScripts", "Worker", "url", "Request"}  # fmt: skip
LINK_TAGS = {"a", "area"}
TAG = re.compile(r"<([A-Za-z][A-Za-z0-9:\-]*)\b[^<>]*$")
KINDS = ("loads", "links", "names")
LONG = 100  # an address longer than this is cut short in a row


# ── the report: the shape every report add-on prints (ci/README.md) ─────────
def report(addon: str, state: str, said: str, groups: list) -> dict:
    """A report: its state, one line said, and each group's rows (where,
    what); a group named None comes first and has no heading."""
    return {"addon": addon, "state": state, "said": said,
            "groups": [{"name": g, "rows": [{"where": w, "what": x} for w, x in rows]}
                       for g, rows in groups if rows]}  # fmt: skip


def escaped(text: str) -> str:
    """Text taken from the person's files, safe to print: each control
    character (C0, DEL, C1) is shown as \\xNN, so a name can't move the cursor,
    set the window title or write the clipboard; the rest is left as it is."""
    out = []
    for c in text:
        n = ord(c)
        if 0xDC80 <= n <= 0xDCFF:  # a byte that isn't UTF-8, kept by the OS
            n -= 0xDC00
        elif not (n < 0x20 or 0x7F <= n < 0xA0):
            out.append(c)
            continue
        out.append(f"\\x{n:02x}")
    return "".join(out)


def report_text(doc: dict) -> str:
    """A report as every report add-on prints it: the same twenty lines each
    keeps, held to this one by test_contract.py."""
    rows = [r for g in doc["groups"] for r in g["rows"]]
    w = min(max((len(escaped(r["where"])) for r in rows), default=0), 60)
    out = [f"{doc['addon']}: {doc['state']}, {escaped(doc['said'])}"]
    for g in doc["groups"]:
        if g["name"] is not None:
            out.append(f"## {escaped(g['name'])}")
        out += [
            f"  {escaped(r['where']):<{w}}  {escaped(r['what'])}".rstrip()
            for r in g["rows"]
        ]
    return "\n".join(out)


def say(doc: dict, as_json: bool) -> None:
    print(json.dumps(doc, ensure_ascii=False) if as_json else report_text(doc))


def page_text(p: Path) -> str | None:
    """A page's text, read as the kernel reads a file, or None for one it
    would pass over."""
    try:
        raw = p.read_bytes()
        if len(raw) > kernel.MAX_FILE or b"\0" in raw[: kernel.SNIFF]:
            return None
        return raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def pages(pile: Path):
    """(relative path, text) for each page under a folder."""
    for p in sorted(pile.rglob("*")):
        rel = p.relative_to(pile)
        if (
            not p.is_file()
            or p.suffix.lower() not in PAGES
            or any(part.startswith(".") for part in rel.parts)
        ):
            continue
        text = page_text(p)
        if text is not None:
            yield rel.as_posix(), text


def box_pages(cfg: dict):
    """(name, text) for each page of everything a box reads, named as the
    kernel names its passages: the pile folder's paths as they are, then each
    source's as its name, a slash, and its path; a list's files from the
    folder they share."""
    if "pile" in cfg:
        yield from pages(Path(cfg["pile"]))
    for name, at in sorted(kernel.sources(cfg).items()):
        if not cfg["sources"][name].startswith("@"):
            yield from ((f"{name}/{rel}", text) for rel, text in pages(at))
            continue
        files = kernel.listed(at)
        top = (
            Path(os.path.commonpath([str(f.parent) for f in files]))
            if files
            else at.parent
        )
        for f in sorted(files):
            text = page_text(f) if f.is_file() and f.suffix.lower() in PAGES else None
            if text is not None:
                yield f"{name}/{f.relative_to(top).as_posix()}", text


def how(text: str, at: int) -> str:
    """How the address at this place is reached: loads, links, names, or
    namespace for one that is never fetched."""
    before = text[max(0, at - 400) : at]
    m = BEFORE.search(before)
    if m is None:
        return "loads" if re.search(r"url\(\s*[\"']?$", before) else "names"
    if m.group("word"):
        return "loads"
    if m.group("call"):
        call = m.group("call").split(".")[-1]
        if call.endswith("NS"):
            return "namespace"
        return "loads" if call in LOADS_CALL else "names"
    attr = m.group("attr").lower()
    if attr == "xmlns" or attr.startswith("xmlns:"):
        return "namespace"
    if attr in LOADS_ATTR:
        return "loads"
    if attr in ("href", "xlink:href"):
        tag = TAG.search(text[max(0, at - 2000) : at])
        return "links" if tag is None or tag.group(1).lower() in LINK_TAGS else "loads"
    return "names"


def addresses(text: str):
    """(line, how, host, address) for each outside address written in a page."""
    for m in ADDRESS.finditer(text):
        host = m.group("host").lower()
        if m.group("scheme") is None and "." not in host:
            continue  # //word after a quote: a comment's start, or a path, not a host
        yield (
            text.count("\n", 0, m.start()) + 1,
            how(text, m.start()),
            host,
            m.group(0).rstrip(".,;"),
        )


def allowed(host: str, allow: list[str]) -> bool:
    return any(host == a or host.endswith("." + a) for a in allow)


def look(found, allow: list[str]) -> dict:
    """{"rows": {kind: [(where, host, address)]}, "files": n, "with": n,
    "allowed": n, "namespaces": n}."""
    out = {
        "rows": {k: [] for k in KINDS},
        "files": 0,
        "with": 0,
        "allowed": 0,
        "namespaces": 0,
    }
    for rel, text in found:
        out["files"] += 1
        found = False
        for line, kind, host, address in addresses(text):
            if kind == "namespace":
                out["namespaces"] += 1
            elif allowed(host, allow):
                out["allowed"] += 1
            else:
                out["rows"][kind].append((f"{rel}:{line}", host, address))
                found = True
        out["with"] += found
    return out


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    opts, allow, args, it = {}, [], [], iter(argv)
    for a in it:
        if a in ("--box", "--from") and a not in opts:
            opts[a] = next(it, "")
        elif a == "--allow":
            allow.append(next(it, "").lower())
        else:
            args.append(a)
    if args or len(opts) != 1 or not next(iter(opts.values())) or not all(allow):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    if "--box" in opts:
        box = Path(opts["--box"])
        if not (box / "kernel.json").exists():
            print("refused: not a kernel box; init first", file=sys.stderr)
            return kernel.REFUSED
        found = box_pages(kernel.config(box))
    else:
        if not Path(opts["--from"]).is_dir():
            print(f"refused: {opts['--from']} isn't a folder", file=sys.stderr)
            return kernel.REFUSED
        found = pages(Path(opts["--from"]))
    got = look(found, allow)
    rows = [r for k in KINDS for r in got["rows"][k]]
    hosts = sorted({host for _, host, _ in rows})
    wide = max((len(h) for h in hosts), default=0)
    s = lambda n: "" if n == 1 else "es"  # noqa: E731
    said = f"{len(rows)} outside address{s(len(rows))} in {got['with']} of {got['files']} file{'s' if got['files'] != 1 else ''}"
    if hosts:
        said += f", to {len(hosts)} host{'s' if len(hosts) != 1 else ''}: {', '.join(hosts)}"
    if got["allowed"]:
        said += f"; {got['allowed']} to hosts you allow, not listed"
    if got["namespaces"]:
        said += f"; {got['namespaces']} XML namespace{'s' if got['namespaces'] != 1 else ''}, never fetched"
    short = lambda a: a if len(a) <= LONG else a[: LONG - 1] + "…"  # noqa: E731
    groups = [
        (
            k,
            [
                (where, f"{host:<{wide}}  {short(address)}")
                for where, host, address in got["rows"][k]
            ],
        )
        for k in KINDS
    ]
    say(report(NAME, "populated" if rows else "empty", said, groups), as_json)
    return kernel.ESCALATE if got["rows"]["loads"] else kernel.ALIVE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
