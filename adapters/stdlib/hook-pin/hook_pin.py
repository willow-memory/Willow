"""hook_pin.py: a hook runs only as the bytes, and the command, you sealed.
Python 3.9+.

    python adapters/stdlib/hook-pin/hook_pin.py --box DIR approve --file FILE --hook "COMMAND" [--now TS]
    python adapters/stdlib/hook-pin/hook_pin.py --box DIR check FILE...
    python adapters/stdlib/hook-pin/hook_pin.py --box DIR run --file FILE --hook "COMMAND"

A hook is a program that runs on every prompt or tool call, and a hook file
can change after you looked at it: an update, a merge, a tool rewriting its
own settings. `approve` proposes a pin through the kernel: where FILE is,
the SHA-256 of its bytes, and the COMMAND that runs it. It is no pin until
you seal it with your key (`python kernel.py seal --box DIR SUBJECT`, the
subject printed), so a tool that can run commands can propose, never pin.
Approving again after a change is a new proposal; the old pin stays on the
record, and the newest you sealed is the one that stands.

`check` holds each FILE to its pin:

    pinned           the same bytes you sealed (the seal's row is named)
    changed          different bytes since that seal
    waiting          proposed, not yet sealed by you
    never pinned     nothing proposed for it

`run` is the gate. FILE, the hook's own file, must be pinned and unchanged,
COMMAND must be the command sealed with it, and FILE must be one of its
words, or nothing runs and the tool is blocked (exit 2) with the reason.
When it holds, COMMAND (split as a shell splits words, run without a shell)
gets standard input, and its output and exit code pass through, so it can
stand where the hook stood in settings.json. FILE is hashed just before it
runs and read again by COMMAND: a file swapped in that moment isn't caught.

It never seals and never reads the key. Exit codes, the kernel's: 0 every
file pinned, or the hook's own 0; 42 proposed and waiting on your seal, or
a file changed, waiting, or never pinned; 2 refused, blocked, or the hook's
own 2.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

WHERE = "hook-pin/"  # where a pin's proposal sits in the box


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quiet(fn, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = fn(*args)
    return code, out.getvalue()


def proposal(path: Path, digest: str, hook: str) -> dict:
    where = str(path.resolve())
    return {
        "path": f"{WHERE}{hashlib.sha256(where.encode()).hexdigest()[:16]}.json",
        "data": kernel.canon({"file": where, "sha256": digest, "hook": hook}),
        "cites": [],
        "claim": f"run `{hook}` as {where} at sha256 {digest[:12]}",
    }


def pins(box: Path, rows: list[dict]) -> tuple[dict[str, dict], set[str]]:
    """(each file's pin you sealed, newest seal last: its file, sha256, hook
    and the seal's row; the files proposed and not sealed)."""
    sealed = kernel.sealed(box, rows)
    got: dict[str, dict] = {}
    for subj, seal in sorted(sealed.items(), key=lambda x: x[1]["n"]):
        prop, _, why = kernel.standing(box, rows, subj, seal)
        if why is None and prop["path"].startswith(WHERE):
            d = json.loads(prop["data"])
            got[d["file"]] = {**d, "n": seal["n"]}
    waiting = set()
    for r in rows:
        if r["kind"] == "proposal" and r.get("subject") and r["subject"] not in sealed:
            try:
                prop = json.loads(
                    (box / "proposals" / f"{r['subject'][9:]}.json").read_text()
                )
            except (OSError, ValueError):
                continue
            if str(prop.get("path", "")).startswith(WHERE):
                waiting.add(json.loads(prop["data"])["file"])
    return got, waiting


def state(path: Path, pinned: dict[str, dict], waiting: set[str]) -> tuple[str, str]:
    """(pinned | changed | waiting | never pinned, what to say)."""
    where = str(path.resolve())
    pin = pinned.get(where)
    if pin is None:
        if where in waiting:
            return "waiting", f"waiting       {path} (proposed, not sealed)"
        return "never pinned", f"never pinned  {path}"
    if pin["sha256"] != sha(path):
        return "changed", f"changed       {path} (sealed at row {pin['n']})"
    return "pinned", f"pinned        {path} (sealed at row {pin['n']})"


def runs(cmd: list[str], hook: Path) -> bool:
    """Whether FILE is one of COMMAND's words."""
    for w in cmd:
        try:
            if Path(w).resolve() == hook.resolve():
                return True
        except (OSError, ValueError):
            continue
    return False


def main(argv: list[str]) -> int:
    opts, args, it = {}, [], iter(argv)
    for a in it:
        if a in ("--box", "--now", "--hook", "--file"):
            opts[a] = next(it, "")
        elif a.startswith("--"):
            args = []
            break
        else:
            args.append(a)
    else:
        a = None
    verb = args[0] if args else ""
    try:
        cmd = shlex.split(opts.get("--hook", ""))
    except ValueError:
        cmd = []
    ok = (
        bool(opts.get("--box"))
        and a is None
        and (
            (verb == "check" and len(args) > 1 and not {"--hook", "--file", "--now"} & set(opts))
            or (verb in ("run", "approve") and len(args) == 1 and cmd and opts.get("--file")
                and (verb == "approve" or "--now" not in opts))
        )
    )  # fmt: skip
    if not ok:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return kernel.REFUSED
    box = Path(opts["--box"])
    if not (box / "kernel.json").exists():
        print("refused: not a kernel box; init first", file=sys.stderr)
        return kernel.REFUSED
    rows, breaks = kernel.read(box / "record.jsonl")
    if breaks:
        print(
            "refused: the record doesn't verify:", *breaks, sep="\n  ", file=sys.stderr
        )
        return kernel.REFUSED
    if verb in ("run", "approve"):
        hook = Path(opts["--file"])
        if not hook.is_file():
            print(f"{'blocked' if verb == 'run' else 'refused'}: not a file: {hook}",
                  file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
        if not runs(cmd, hook):
            print(f"{'blocked' if verb == 'run' else 'refused'}: the command doesn't "
                  f"run {hook}: it isn't one of its words", file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
    if verb == "approve":
        ts = opts.get("--now") or kernel.now()
        code, said = quiet(kernel.bite, box, f"hook pin {hook.name}", ts)
        if code == kernel.REFUSED:
            print(f"refused: the kernel wouldn't take the bite: {said.strip()}",
                  file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
        prop = proposal(hook, sha(hook), opts["--hook"])
        code, said = quiet(kernel.propose, box, [json.dumps(prop)], ts)
        if "pass  proposal:" not in said:
            print(f"refused: the kernel's door: {said.strip()}", file=sys.stderr)
            return kernel.REFUSED
        subj = kernel.subject_of(prop)
        print(f"waiting       {hook}: seal it to pin it:\n"
              f"    python kernel.py seal --box {box} {subj}")  # fmt: skip
        return kernel.ESCALATE
    pinned, waiting = pins(box, rows)
    if verb == "run":
        said = state(hook, pinned, waiting)
        if said[0] != "pinned":
            print(f"blocked: {said[1]}", file=sys.stderr)
            return kernel.REFUSED
        if pinned[str(hook.resolve())]["hook"] != opts["--hook"]:
            print(f"blocked: the command isn't the one sealed with {hook}",
                  file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
        try:
            p = subprocess.run(cmd, input=sys.stdin.buffer.read(), capture_output=True)
        except OSError as e:
            print(f"blocked: the hook won't start: {e.strerror or e}", file=sys.stderr)
            return kernel.REFUSED
        sys.stdout.buffer.write(p.stdout)
        sys.stderr.buffer.write(p.stderr)
        return p.returncode
    files = [Path(f) for f in args[1:]]
    missing = [str(f) for f in files if not f.is_file()]
    if missing:
        print(f"refused: not a file: {', '.join(missing)}", file=sys.stderr)
        return kernel.REFUSED
    said = [state(f, pinned, waiting) for f in files]
    for _, line in said:
        print(line)
    return kernel.ALIVE if all(s == "pinned" for s, _ in said) else kernel.ESCALATE


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
