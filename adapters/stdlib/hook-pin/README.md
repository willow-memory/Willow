<!-- willow-addon
section: Assistants
line: A hook's SHA-256 and command, pinned once you seal them, so a hook that changed since is named before it runs, never trusted silently.
source: new
added: 2026-10-24
version: 0.2.0
writes: record
network: none
role: guards
tags: hooks
-->
# hook-pin

A hook runs only as the bytes, and the command, you sealed.

    python adapters/stdlib/hook-pin/hook_pin.py --box DIR approve --file FILE --hook "COMMAND"
    python adapters/stdlib/hook-pin/hook_pin.py --box DIR check FILE...
    python adapters/stdlib/hook-pin/hook_pin.py --box DIR run --file FILE --hook "COMMAND"

A hook file can change after you read it: an update, a merge, a tool
rewriting its own settings. `approve` proposes a pin through the kernel
(a bite and a proposal): where the file is, the SHA-256 of its bytes, and
the command that runs it. It is no pin until you seal it with your key,
`python kernel.py seal --box DIR SUBJECT`, the subject it prints: a tool
that can run commands can propose, never pin. Approving again after a change
is a new proposal; the pin you sealed before stands till you seal the new one.

| Verb | What it does |
|---|---|
| `approve` | proposes a pin of FILE as it is now, with COMMAND, for your seal (exit 42) |
| `check` | each file: `pinned` (the seal's row named), `changed` since that seal, `waiting` on your seal, or `never pinned` (exit 42 unless all are pinned) |
| `run` | the gate: runs COMMAND only if FILE is pinned and unchanged, COMMAND is the one sealed with it, and FILE is one of its words; otherwise blocks (exit 2) and says why. The hook's input, output and exit code pass through |

Put `run` where the hook's command was in settings.json, with the hook's own
command in `--hook` and its file in `--file`.

**What it can't catch:** FILE is hashed just before COMMAND runs, and
COMMAND reads it again: a file swapped in that moment runs. Running a
private copy instead would break a hook that finds its neighbours from its
own path.

**Never:** seals, reads the key, or runs a hook whose file or command
changed since you sealed it.
