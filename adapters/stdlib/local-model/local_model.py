"""local_model.py: suggestions from a model on this machine only.

    python adapters/stdlib/local-model/local_model.py servers [--url URL ...]
    python adapters/stdlib/local-model/local_model.py ask --box DIR [--url URL ...]
        [--model NAME ...] [--ctx N] [--system FILE] [--reasoning EFFORT]
        [--now TS] "your question"

`servers` says which local model servers are running, and the models each
offers, by asking each one's `/v1/models` on the port it listens on unless
told otherwise: Ollama (11434), LM Studio (1234), llama.cpp's server,
llamafile and LocalAI (8080), vLLM (8000), KoboldCpp (5001), Jan (1337)
and GPT4All (4891).

    ollama         http://127.0.0.1:11434/v1  gemma3:4b, qwen3:8b
    lm-studio      http://127.0.0.1:1234/v1   not running

`ask` is openai-compatible's ask, held to this machine: the kernel bites
first, only the passages served go to the model, and its reply is proposed
for your seal citing the passages its brackets name. The first server
answering among those `--url` names, or else in the order above, is asked;
without `--model`, the first model it lists. A URL off this machine (anything but a loopback
address or localhost) is refused before anything is sent.

`--model` given more than once is a ladder: each model, in the order given,
on the first of those servers that lists it, and the next asked when one
fails in a way that passes (rate limited, 429; overloaded, 500, 502, 503,
504 or 529; a timeout, or 408; too large for that model, 413; or the server
gone), each step said. Any other failure stops the ladder and is said, and
the suggestion names the model that answered. The bite is made once.

Before a model is sent the chat, the chat is weighed against the window
that model runs with, as its own server says it (model-window's count, high
on purpose, and its room kept for the answer). A model whose window can't
hold it is never sent it: the ladder steps past it, said as any step is,
and when it is the last, nothing is sent and the reason is printed: the
chat is refused whole, never cut. `--ctx N` says the window instead of
asking. A server that won't say its window is said so on stderr, and asked
without weighing. `--system FILE` and
`--reasoning none|low|medium|high` go to openai-compatible's ask as they are.

Exit codes, the kernel's: for `servers`, 0 one is running, 42 none; for
`ask`, openai-compatible's (0 a suggestion waits on your seal; 42 nothing
served, no server running, a chat no model named can hold, or a reply
citing nothing); 2 refused (a bad
command line, a URL off this machine, a server offering no model).
"""

from __future__ import annotations

import importlib.util
import ipaddress
import json
import sys
import http.client
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import kernel  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "willow_openai_compatible_for_local",
    HERE.parent / "openai-compatible" / "openai_compatible.py",
)
oc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(oc)
_spec = importlib.util.spec_from_file_location(
    "willow_model_window_for_local", HERE.parent / "model-window" / "model_window.py"
)
mw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mw)

USAGE = (
    "usage: local_model.py servers [--url URL ...]\n"
    "       local_model.py ask --box DIR [--url URL ...] [--model NAME ...]"
    " [--ctx N] [--system FILE] [--reasoning none|low|medium|high] [--now TS]"
    ' "your question"'
)
#: where each runtime listens unless told otherwise, in the order they are tried
KNOWN = (
    ("ollama", 11434),
    ("lm-studio", 1234),
    ("llama.cpp", 8080),
    ("vllm", 8000),
    ("koboldcpp", 5001),
    ("jan", 1337),
    ("gpt4all", 4891),
)


def on_this_machine(url: str) -> bool:
    host = urllib.parse.urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def models(url: str) -> list[str] | None:
    """The models URL's /models lists, or None when nothing answers there."""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/models", timeout=5) as r:
            doc = json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    data = doc.get("data") if isinstance(doc, dict) else None
    if not isinstance(data, list):
        return None
    return [str(m["id"]) for m in data if isinstance(m, dict) and m.get("id")]


def known(urls: list[str]) -> list[tuple[str, str]]:
    """(name, url) for each server to try: those given, or the usual ports."""
    if urls:
        return [("given", u) for u in urls]
    return [(name, f"http://127.0.0.1:{port}/v1") for name, port in KNOWN]


#: an HTTP status that passes, and its name: the next model is asked
STEP_STATUS = {429: "rate limited", 408: "timed out", 413: "too large for it",
               500: "overloaded", 502: "overloaded", 503: "overloaded",
               504: "overloaded", 529: "overloaded"}  # fmt: skip


def passing(e: BaseException) -> str | None:
    """Why the next model may be asked, or None when the failure is this
    ask's own (a reply out of shape, a request the server refused)."""
    if isinstance(e, urllib.error.HTTPError):
        return STEP_STATUS.get(e.code)
    if isinstance(e, TimeoutError) or isinstance(
        getattr(e, "reason", None), TimeoutError
    ):
        return "timed out"
    if isinstance(
        e, (urllib.error.URLError, ConnectionError, http.client.HTTPException)
    ):
        return "gone"
    return None


def room(url: str, model: str, chat: list[dict], ctx: int | None = None) -> str | None:
    """None when the chat fits the window MODEL runs with, or when that
    window can't be read (said on stderr); else why it doesn't fit."""
    n, where = (ctx, "--ctx") if ctx else mw.window(url, model)
    if n is None:
        print(f"window: {where}; asked without weighing", file=sys.stderr)
        return None
    held, heavy = mw.reserve(n), mw.weight(chat)
    if heavy + held <= n:
        return None
    return (f"too small for this chat (about {heavy} tokens; its window holds {n}, "
            f"{held} of them kept for the answer)")  # fmt: skip


def ladder(rungs: list[tuple[str, str]], reasoning: str = "", ctx: int | None = None):
    """An asker for openai-compatible's ask: each (url, model) in turn, the
    next asked only when one fails in a way that passes, or when the chat
    won't fit its window, in which case it is never sent the chat."""

    def one(url: str, model: str, chat: list[dict]) -> tuple[str, str, str]:
        if reasoning:
            return oc.ask_model(url, model, chat, reasoning), url, model
        return oc.ask_model(url, model, chat), url, model

    def asker(chat: list[dict]) -> tuple[str, str, str]:
        for i, (url, model) in enumerate(rungs):
            after = rungs[i + 1][1] if i + 1 < len(rungs) else None
            why = room(url, model, chat, ctx)
            if why is None:
                try:
                    return one(url, model, chat)
                except Exception as e:  # noqa: BLE001 - sorted by passing(), the rest raised
                    why = passing(e)
                    if why is None or after is None:
                        raise
            elif after is None:
                raise oc.NotAsked(f"not asked: {model} at {url} is {why}; ask about "
                                  "less, never a cut chat")  # fmt: skip
            print(f"stepped: {model} at {url} {why}; asking {after}")
        raise AssertionError(
            "a ladder has a rung"
        )  # never: the last one returns or raises

    return asker


def servers(urls: list[str]) -> int:
    running = 0
    for name, url in known(urls):
        got = models(url)
        if got is None:
            print(f"{name:<14} {url}  not running")
        else:
            running += 1
            print(f"{name:<14} {url}  {', '.join(got) or 'offers no model'}")
    return kernel.ALIVE if running else kernel.ESCALATE


def main(argv: list[str]) -> int:
    verb = argv[0] if argv else ""
    if verb == "servers":
        urls, it = [], iter(argv[1:])
        for a in it:
            if a != "--url":
                print(USAGE, file=sys.stderr)
                return kernel.REFUSED
            urls.append(next(it, ""))
        if "" in urls:
            print(USAGE, file=sys.stderr)
            return kernel.REFUSED
        off = [u for u in urls if not on_this_machine(u)]
        if off:
            print(f"refused: not on this machine: {', '.join(off)}", file=sys.stderr)
            return kernel.REFUSED
        return servers(urls)
    rest, urls, named, ctx = [], [], [], []
    it = iter(argv[1:])
    for a in it:
        if a == "--url":
            urls.append(next(it, ""))
        elif a == "--model":
            named.append(next(it, ""))
        elif a == "--ctx":
            ctx.append(next(it, ""))
        else:
            rest.append(a)
    bad_ctx = len(ctx) > 1 or any(not c.isdigit() or int(c) <= 0 for c in ctx)
    if (verb != "ask" or "" in urls or "" in named or len(set(named)) < len(named)
            or bad_ctx):  # fmt: skip
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    off = [u for u in urls if not on_this_machine(u)]
    if off:
        print(f"refused: not on this machine: {', '.join(off)}; local-model asks a local model",
              file=sys.stderr)  # fmt: skip
        return kernel.REFUSED
    # what openai-compatible would refuse, it refuses before any server is looked for
    if oc.parse(["ask", *rest, "--url", "u", "--model", "m"]) is None:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    tried = urls or [u for _, u in known([])]
    offered = {u: models(u) for u in tried}
    running = [u for u in tried if offered[u] is not None]
    if not running and not (len(urls) == 1 and named):
        print(f"no local model server is running (looked at {', '.join(tried)})")
        return kernel.ESCALATE
    if not named:
        if not offered[running[0]]:
            print(
                f"refused: {running[0]} offers no model; name one with --model",
                file=sys.stderr,
            )
            return kernel.REFUSED
        rungs = [(running[0], offered[running[0]][0])]
    elif len(named) == 1:
        # one server, one model named: asked though its list doesn't answer
        rungs = [(running[0] if running else urls[0], named[0])]
    else:
        rungs = []
        for model in named:
            at = (
                urls[0]
                if len(urls) == 1
                else next((u for u in running if model in (offered[u] or [])), None)
            )
            if at is None:
                print(f"skipped: {model}, no server here lists it")
            else:
                rungs.append((at, model))
        if not rungs:
            print("no server here lists any of those models")
            return kernel.ESCALATE
    opts, question = oc.parse(
        ["ask", *rest, "--url", rungs[0][0], "--model", rungs[0][1]]
    )
    window = int(ctx[0]) if ctx else None
    return oc.ask(opts, question, ladder(rungs, opts.get("--reasoning", ""), window))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
