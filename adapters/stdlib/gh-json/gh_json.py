r"""gh_json.py: What gh prints with --json, saved to a file: issues, pull requests and runs. Python 3.9+.

    python adapters/stdlib/gh-json/gh_json.py mirror --from FOLDER --to MIRROR

Walks FOLDER for .json files that are the output of `gh issue list --json ...`,
`gh pr list --json ...` or `gh run list --json ...` (a list of objects; hidden
folders and files skipped; other JSON skipped and counted) and writes each item,
oldest first, as a dated passage:

    issue #12 (open) 2024-03-02 ana: Tomatoes want more sun [bug, garden]
      The bed by the fence is shaded after noon.
      comment 2024-03-03 ben: Move them to bed 2.
    pull request #14 (merged) 2024-03-04 ben: Move tomatoes to bed 2 (branch bed-2)
    run 1234 (failure) 2024-03-04 ci on main: Move tomatoes to bed 2

An issue or pull request is a list item with a `number` and a `title`; it is a
pull request when it has a `headRefName`, `mergedAt` or `isDraft`. A pull
request that has a merge time is "merged"; otherwise its state is the state gh
gave, in lower case. Body and comments are kept as written, whitespace
collapsed. A run has a `databaseId` and a workflow or conclusion. Fields gh
was not asked for are simply absent; a field it was asked for is used, and the
others are never invented.

Each file is written to MIRROR at the same relative path with `.txt` added.
FOLDER is only read.

Exit codes, the kernel's: 0 wrote some; 42 nothing readable; 2 refused (FOLDER
is not a folder, or MIRROR and FOLDER are inside one another).
"""

from __future__ import annotations

import os
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402


def text(v: object) -> str:
    return " ".join(v.split()) if isinstance(v, str) else ""


def day(v: object) -> str:
    return v[:10] if isinstance(v, str) and re.match(r"\d{4}-\d{2}-\d{2}", v) else ""


def login(v: object) -> str:
    return text(v.get("login")) if isinstance(v, dict) else ""


def item(i: dict) -> str:
    number, title = i["number"], text(i["title"])
    is_pr = any(k in i for k in ("headRefName", "mergedAt", "isDraft"))
    state = (
        "merged"
        if is_pr and i.get("mergedAt")
        else text(i.get("state")).lower() or "unknown"
    )
    labels = (
        [
            text(lab.get("name"))
            for lab in i.get("labels", [])
            if isinstance(lab, dict) and text(lab.get("name"))
        ]
        if isinstance(i.get("labels"), list)
        else []
    )
    who = login(i.get("author"))
    head = f"{'pull request' if is_pr else 'issue'} #{number} ({state})"
    head += "".join(
        " " + x for x in (day(i.get("createdAt")), f"{who}:" if who else "") if x
    )
    head += " " + title + (f" [{', '.join(labels)}]" if labels else "")
    if is_pr and text(i.get("headRefName")):
        head += f" (branch {text(i['headRefName'])})"
    lines = [head]
    if text(i.get("body")):
        lines.append("  " + text(i["body"]))
    for c in i.get("comments", []) if isinstance(i.get("comments"), list) else []:
        if isinstance(c, dict) and text(c.get("body")):
            lines.append(
                "  comment "
                + " ".join(
                    x
                    for x in (
                        day(c.get("createdAt")),
                        f"{login(c.get('author'))}:" if login(c.get("author")) else "",
                    )
                    if x
                )
                + " "
                + text(c["body"])
            )
    return "\n".join(lines)


#: the branch GitHub's merge queue runs a pull request on, merged up to its base
QUEUED = re.compile(r"gh-readonly-queue/(.+)/pr-(\d+)-[0-9a-f]{7,40}")


def branch(name: str) -> str:
    """Where a run ran, as a person says it: a merge queue's branch is the
    pull request it holds and the base it goes into, not its machine name."""
    m = QUEUED.fullmatch(name)
    return (
        f" in the merge queue for pull request #{m[2]}, into {m[1]}"
        if m
        else f" on {name}"
    )


def run(r: dict) -> str:
    what = text(r.get("workflowName")) or text(r.get("name"))
    result = text(r.get("conclusion")) or text(r.get("status")) or "unknown"
    where = branch(text(r["headBranch"])) if text(r.get("headBranch")) else ""
    line = f"run {r['databaseId']} ({result}) " + " ".join(
        x for x in (day(r.get("createdAt")), (what + where).strip()) if x
    )
    line = line.rstrip()
    return line + (
        f": {text(r.get('displayTitle'))}" if text(r.get("displayTitle")) else ""
    )


#: where GitHub's REST API (and an MCP server over it) puts a list in its answer
WRAPPED = ("issues", "pull_requests", "workflow_runs", "items")


def gh_shape(i: dict) -> dict:
    """An item as gh prints it: GitHub's REST names (user, created_at,
    head.ref, merged_at, draft, a label by its name alone, a run's id and
    head_branch) put under gh's, when gh's own is absent. gh's are kept."""
    out = dict(i)

    def put(name: str, value: object) -> None:
        if name not in out and value is not None:
            out[name] = value

    put("author", i.get("user") if isinstance(i.get("user"), dict) else None)
    put("createdAt", i.get("created_at"))
    head, pr = i.get("head"), i.get("pull_request")
    if isinstance(head, dict) and isinstance(head.get("ref"), str):
        put("headRefName", head["ref"])
    put(
        "mergedAt",
        i.get("merged_at") or (pr.get("merged_at") if isinstance(pr, dict) else None),
    )
    if isinstance(i.get("draft"), bool):
        put("isDraft", i["draft"])
    if isinstance(pr, dict):  # the issues list marks a pull request this way
        put("isDraft", bool(i.get("draft")))
    if isinstance(i.get("labels"), list):
        out["labels"] = [
            {"name": lab} if isinstance(lab, str) else lab for lab in i["labels"]
        ]
    if (
        "number" not in i
        and isinstance(i.get("id"), int)
        and isinstance(i.get("head_branch"), str)
    ):
        put("databaseId", i["id"])  # a workflow run
        put("headBranch", i["head_branch"])
        put("displayTitle", i.get("display_title"))
    return out


def convert(data: bytes) -> str | None:
    doc = json.loads(data.decode("utf-8-sig"))
    if isinstance(doc, dict):  # the REST API's answer: the list under its name
        doc = next((doc[k] for k in WRAPPED if isinstance(doc.get(k), list)), None)
    if not isinstance(doc, list):
        return None
    rows = []
    for i in doc:
        if not isinstance(i, dict):
            continue
        i = gh_shape(i)
        if (
            "number" in i
            and isinstance(i.get("title"), str)
            and isinstance(i["number"], int)
            and not isinstance(i["number"], bool)
        ):
            rows.append((day(i.get("createdAt")), item(i)))
        elif "databaseId" in i and (
            "conclusion" in i or "workflowName" in i or "status" in i
        ):
            rows.append((day(i.get("createdAt")), run(i)))
    return (
        "\n".join(t for _d, t in sorted(rows, key=lambda r: r[0])) + "\n"
        if rows
        else None
    )


EXTS = (".json",)
ERRORS = (OSError, UnicodeDecodeError, ValueError)

USAGE = "usage: gh_json.py mirror --from FOLDER --to MIRROR"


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


def _sources(folder: Path) -> list[Path]:
    """Files under `folder` this reads, sorted by relative path. Hidden folders
    and files are skipped; symlinked folders are not followed."""
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in filenames:
            p = Path(dirpath) / name
            if not name.startswith(".") and name.lower().endswith(EXTS) and p.is_file():
                found.append(p)
    found.sort(key=lambda p: p.relative_to(folder).as_posix())
    return [p for p in found if not _goes_out(p, folder)]


def _within(inner: Path, outer: Path) -> bool:
    return inner == outer or outer in inner.parents


def wrap(line: str, width: int = kernel.MAX_CHUNK) -> list[str]:
    """`line` broken at spaces into pieces of at most `width` characters; a
    run with no space that long is cut where it reaches it."""
    out = []
    while len(line) > width:
        cut = line.rfind(" ", 1, width + 1)
        if cut <= 0:
            cut = width
        out.append(line[:cut].rstrip())
        line = line[cut:].lstrip(" ")
    return out + [line]


def fit(
    text: str, places: dict[str, str] | None = None, limit: int = kernel.MAX_FILE
) -> list[tuple[str, dict[str, str]]]:
    """`text` as the files the kernel reads whole: each line broken at spaces
    to the kernel's chunk (`wrap`), and the lines cut into parts of at most
    `limit` bytes as UTF-8, where a passage ends (a blank line, or a line the
    map places) in the second half of a part, else between two lines. Each
    part comes with its own map of places, by its own line numbers: a line's
    place goes with its first piece, and a part that opens inside a passage
    says the place that passage is at."""
    found = places or {}
    ends = text.endswith("\n")
    rows = [(w, k, j) for k, ln in enumerate((text[:-1] if ends else text).split("\n"), 1)
            for j, w in enumerate(wrap(ln))]  # fmt: skip
    out: list[list[tuple[str, int, int]]] = []
    piece: list[tuple[str, int, int]] = []
    size = cut = 0
    for row in rows:
        raw = len(row[0].encode("utf-8")) + 1
        if piece and size >= limit // 2 and (not piece[-1][0].strip() or (row[2] == 0 and str(row[1]) in found)):  # fmt: skip
            cut = len(piece)
        if piece and size + raw > limit:
            out.append(piece[: cut or len(piece)])
            piece = piece[cut or len(piece) :]
            size = sum(len(r[0].encode("utf-8")) + 1 for r in piece)
            cut = 0
        piece.append(row)
        size += raw
    out.append(piece)
    done = []
    for i, part in enumerate(out):
        while i and part and not part[0][0].strip():
            part = part[1:]
        while i < len(out) - 1 and part and not part[-1][0].strip():
            part = part[:-1]
        mine = {}
        for n, (line, k, j) in enumerate(part, 1):
            if j == 0 and str(k) in found:
                mine[str(n)] = found[str(k)]
            elif line.strip() and (n == 1 or not part[n - 2][0].strip()):
                before = [int(x) for x in found if int(x) <= k]
                if before:
                    at = max(before)
                    mine[str(n)] = found[str(at)]
                    if mine[str(n)] == f"line {at}":  # a line its own place
                        mine[str(n)] = f"line {k}"
        body = "\n".join(line for line, _, _ in part)
        done.append((body + ("\n" if ends or i < len(out) - 1 else ""), mine))
    return done


def write_parts(
    dst: Path, rel: str, text: str, places: dict[str, str] | None = None
) -> None:
    """Write `text` as `MIRROR/<rel>.txt` and, when the kernel would not read
    it whole, as its parts, `<rel>.part2.txt` and on; with `places`, each
    file's map in `MIRROR/.places/`, as the mirror contract says. Parts an
    earlier, longer run left behind are removed."""
    pieces = fit(text, places)
    for n, (piece, found) in enumerate(pieces, 1):
        name = f"{rel}.txt" if n == 1 else f"{rel}.part{n}.txt"
        (dst / name).parent.mkdir(parents=True, exist_ok=True)
        (dst / name).write_bytes(piece.encode("utf-8", "replace"))
        if places is not None:
            doc = {"source": rel, "places": found}
            (dst / ".places" / (name + ".json")).parent.mkdir(
                parents=True, exist_ok=True
            )
            (dst / ".places" / (name + ".json")).write_bytes(
                (json.dumps(doc, ensure_ascii=False) + "\n").encode("utf-8")
            )
    n = len(pieces) + 1
    while (dst / f"{rel}.part{n}.txt").is_file():
        (dst / f"{rel}.part{n}.txt").unlink()
        (dst / ".places" / f"{rel}.part{n}.txt.json").unlink(missing_ok=True)
        n += 1


def mirror(src: Path, dst: Path) -> tuple[int, int]:
    """Write the mirror of `src` into `dst`. Returns (written, skipped)."""
    wrote = skipped = 0
    for path in _sources(src):
        rel = path.relative_to(src)
        try:
            text = convert(path.read_bytes())
            if text is None:
                skipped += 1
                continue
            write_parts(dst, rel.as_posix(), text)
        except ERRORS:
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
    src = Path(opts["--from"]).resolve()
    dst = Path(opts["--to"]).resolve()
    if _within(dst, src) or _within(src, dst):
        print(
            "refused: MIRROR and FOLDER must not be inside one another", file=sys.stderr
        )
        return kernel.REFUSED
    wrote, skipped = mirror(src, dst)
    print(f"wrote {wrote} files to {opts['--to']}; skipped {skipped}")
    return kernel.ALIVE if wrote else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
