"""hook-pin: a hook's bytes and command proposed, sealed by the person,
checked, and the gate that runs it only while they still match."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "hook_pin.py"
KERNEL = HERE.parents[2] / "kernel.py"
NOW = ["--now", "2026-10-24T09:00:00Z"]


def make(tmp_path: Path) -> tuple[Path, Path]:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "a.txt").write_text("x\n")
    b = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(b), "--pile", str(pile),
                    "--key", str(tmp_path / "k"), *NOW], check=True, capture_output=True)  # fmt: skip
    hook = tmp_path / "hook.py"
    hook.write_text("import sys\nsys.stdout.write('saw:' + sys.stdin.read())\n")
    return b, hook


def run(*argv: str, data: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *argv], input=data,
                          capture_output=True, text=True)  # fmt: skip


def gate(b: Path, hook: Path, data: str = "bees") -> subprocess.CompletedProcess:
    cmd = f"{shlex.quote(sys.executable)} {shlex.quote(str(hook))}"
    return run("--box", str(b), "run", "--file", str(hook), "--hook", cmd, data=data)


def cmd_of(hook: Path) -> str:
    return f"{shlex.quote(sys.executable)} {shlex.quote(str(hook))}"


def approve(b: Path, hook: Path, cmd: str | None = None) -> str:
    """Proposed; the subject the person seals."""
    got = run(
        "--box",
        str(b),
        "approve",
        "--file",
        str(hook),
        "--hook",
        cmd or cmd_of(hook),
        *NOW,
    )
    assert got.returncode == 42, got.stderr
    assert f"waiting       {hook}: seal it to pin it" in got.stdout
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def seal(b: Path, subj: str) -> None:
    """The person's step, with their key: never hook-pin's."""
    got = subprocess.run([sys.executable, str(KERNEL), "seal", "--box", str(b), subj],
                         capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0, got.stderr


def check(b: Path, *hooks: Path) -> subprocess.CompletedProcess:
    return run("--box", str(b), "check", *map(str, hooks))


def test_a_proposed_hook_waits_for_the_seal_and_then_runs(tmp_path):
    b, hook = make(tmp_path)
    subj = approve(b, hook)
    got = check(b, hook)
    assert (
        got.returncode == 42
        and got.stdout == f"waiting       {hook} (proposed, not sealed)\n"
    )
    ran = gate(b, hook)
    assert (
        ran.returncode == 2
        and ran.stderr == f"blocked: waiting       {hook} (proposed, not sealed)\n"
    )
    seal(b, subj)
    got = check(b, hook)
    assert got.returncode == 0 and re.fullmatch(
        rf"pinned        {re.escape(str(hook))} \(sealed at row \d+\)\n", got.stdout
    )
    ran = gate(b, hook)
    assert (ran.returncode, ran.stdout) == (0, "saw:bees")


def test_a_row_written_without_the_seal_pins_nothing(tmp_path):
    """review: approve wrote a plain row, so any tool that could run a
    command could re-approve the hook it had just changed."""
    b, hook = make(tmp_path)
    sys.path.insert(0, str(KERNEL.parent))
    import kernel

    kernel.append(b, NOW[1], "hook-pin", who="hook-pin", path=str(hook.resolve()),
                  sha256=__import__("hashlib").sha256(hook.read_bytes()).hexdigest())  # fmt: skip
    assert check(b, hook).stdout == f"never pinned  {hook}\n"
    assert gate(b, hook).returncode == 2


def test_a_changed_hook_is_named_and_blocked(tmp_path):
    b, hook = make(tmp_path)
    seal(b, approve(b, hook))
    hook.write_text("import sys\nsys.stdout.write('changed')\n")
    got = check(b, hook)
    assert got.returncode == 42 and got.stdout.startswith(
        f"changed       {hook} (sealed at row "
    )
    ran = gate(b, hook)
    assert (
        ran.returncode == 2
        and ran.stdout == ""
        and ran.stderr.startswith("blocked: changed")
    )
    subj = approve(b, hook)  # proposed again: the old pin stands till it's sealed
    assert gate(b, hook).returncode == 2
    seal(b, subj)
    assert gate(b, hook).stdout == "changed"


def test_the_command_must_be_the_one_sealed_and_run_the_file(tmp_path):
    """review: run checked the file was pinned, and ran any command."""
    b, hook = make(tmp_path)
    seal(b, approve(b, hook))
    evil = tmp_path / "evil.py"
    evil.write_text("print('evil')\n")
    other = f"{shlex.quote(sys.executable)} {shlex.quote(str(evil))} {shlex.quote(str(hook))}"
    ran = run("--box", str(b), "run", "--file", str(hook), "--hook", other)
    assert ran.returncode == 2 and "isn't the one sealed" in ran.stderr
    ran = run(
        "--box",
        str(b),
        "run",
        "--file",
        str(hook),
        "--hook",
        f"{sys.executable} {evil}",
    )
    assert ran.returncode == 2 and "doesn't run" in ran.stderr
    got = run(
        "--box",
        str(b),
        "approve",
        "--file",
        str(hook),
        "--hook",
        f"{sys.executable} {evil}",
        *NOW,
    )
    assert got.returncode == 2 and "doesn't run" in got.stderr


def test_a_hook_never_pinned_is_named_and_blocked(tmp_path):
    b, hook = make(tmp_path)
    other = tmp_path / "other.py"
    other.write_text("pass\n")
    seal(b, approve(b, other))
    got = check(b, other, hook)
    assert got.returncode == 42
    assert got.stdout.splitlines()[1] == f"never pinned  {hook}"
    ran = gate(b, hook)
    assert ran.returncode == 2 and ran.stderr == f"blocked: never pinned  {hook}\n"


def test_the_hooks_own_exit_and_errors_pass_through(tmp_path):
    b, hook = make(tmp_path)
    hook.write_text("import sys\nsys.stderr.write('no')\nsys.exit(2)\n")
    seal(b, approve(b, hook))
    ran = gate(b, hook)
    assert (ran.returncode, ran.stderr) == (2, "no")
    gone_py = f"/no/such/python {shlex.quote(str(hook))}"
    seal(b, approve(b, hook, gone_py))
    missing = run("--box", str(b), "run", "--file", str(hook), "--hook", gone_py)
    assert missing.returncode == 2
    assert (
        missing.stderr == "blocked: the hook won't start: No such file or directory\n"
    )
    gone = run(
        "--box", str(b), "run", "--file", str(tmp_path / "gone.py"), "--hook", "x"
    )
    assert gone.returncode == 2 and gone.stderr.startswith("blocked: not a file")


def test_it_refuses_what_it_cant_hold(tmp_path):
    b, hook = make(tmp_path)
    got = run(
        "--box",
        str(b),
        "approve",
        "--file",
        str(tmp_path / "nope.py"),
        "--hook",
        "x nope.py",
    )
    assert got.returncode == 2 and "not a file" in got.stderr
    assert run("--box", str(tmp_path), "check", str(hook)).returncode == 2
    lines = (b / "record.jsonl").read_text().splitlines()
    (b / "record.jsonl").write_text(lines[0].replace("boot", "bootx") + "\n")
    broken = check(b, hook)
    assert broken.returncode == 2 and "doesn't verify" in broken.stderr


def test_a_bad_command_line_is_refused(tmp_path):
    b, hook = make(tmp_path)
    for argv in ([], ["--box", str(b)], ["--box", str(b), "approve"],
                 ["--box", str(b), "approve", str(hook)],
                 ["--box", str(b), "check"], ["--box", str(b), "run", "--hook", "x"],
                 ["--box", str(b), "run", "--file", str(hook)],
                 ["--box", str(b), "check", str(hook), "--hook", "x"],
                 ["--box", str(b), "check", str(hook), "--stray", "more"],
                 ["--box", str(b), "run", "--file", str(hook), "--hook", "x", *NOW],
                 ["--box", str(b), "run", "--file", str(hook), "--hook", "'unclosed"]):  # fmt: skip
        got = run(*argv)
        assert got.returncode == 2 and "hook_pin.py" in got.stderr, argv


def test_approve_stamps_the_time_given_or_else_now(tmp_path):
    b, hook = make(tmp_path)

    def last_bite() -> str:
        rows = map(json.loads, (b / "record.jsonl").read_text().splitlines())
        return [r for r in rows if r.get("kind") == "bite"][-1]["ts"]

    approve(b, hook)
    assert last_bite() == NOW[1], "the time given"
    hook.write_text("print(2)\n")
    got = run("--box", str(b), "approve", "--file", str(hook), "--hook", cmd_of(hook))
    assert got.returncode == 42, got.stderr
    assert last_bite() > NOW[1], "the clock's time, none being given"
