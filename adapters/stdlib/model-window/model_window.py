"""model_window.py: the window a local model runs with, and whether a chat fits it. Python 3.9+.

    python adapters/stdlib/model-window/model_window.py window --url URL --model NAME [--ctx N]
    python adapters/stdlib/model-window/model_window.py fit --url URL --model NAME --chat FILE
                                                       [--ctx N] [--reserve N]

`window` asks the server on this machine at URL how many tokens NAME runs
with: Ollama's /api/ps for a model it has loaded (the window it is running
with now), else Ollama's /api/show `num_ctx` when the model's settings name
one, else llama.cpp's /props `n_ctx`, else, from llama-cpp-python's server
(its /openapi.json says which it is), the window its refusal names of a chat
longer than any window here, which it weighs before reading and refuses at
once. `--ctx` says it instead, and nothing is asked. A server that won't say
is said so, never guessed.

`fit` weighs a chat, as any asker sends one (FILE holds a list of
{"role", "content"} messages, or {"messages": [...]}; `-` is standard
input), against that window, with room held back for the answer, and prints
the chat back whole when it fits. When it doesn't, the chat is never cut: it
prints why, and the window, the chat's weight and the room it had.

The count is high on purpose: three characters of ASCII a token, and a token
for each UTF-8 byte of anything else, so text in another script can't
overflow the window unseen.

URL is this machine's (127.0.0.1, ::1 or localhost), with or without its
`/v1`; any other is refused before anything is sent, and nothing goes
through a proxy.

Exit codes, the kernel's: 0 the window said, or the chat fits; 42 the
server won't say its window, or the chat doesn't fit; 2 refused (a bad
command line, a URL off this machine, a chat that isn't one).
"""

from __future__ import annotations

import ipaddress
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

USAGE = (
    "usage: model_window.py window --url URL --model NAME [--ctx N]\n"
    "       model_window.py fit --url URL --model NAME --chat FILE [--ctx N] [--reserve N]"
)
CHARS_PER_TOKEN = 3  # high on purpose: JSON and code split finer than prose
MSG_OVERHEAD_TOKENS = 64  # the role markers and template around each message
_NUM_CTX = re.compile(r"^\s*num_ctx\s+(\d+)\s*$", re.MULTILINE)
#: llama-cpp-python's server, as its /openapi.json titles itself (after a llama)
LLAMA_CPP_PYTHON = "llama.cpp Python API"
#: words of a chat longer than any window run on this machine: llama-cpp-python
#: weighs a chat before it reads it, and refuses this one at once
PROBE = 131072
#: how llama-cpp-python's refusal names the window
_REFUSED = re.compile(r"maximum context length is (\d+) tokens")


def tokens(text: str) -> int:
    """A deliberately high count: ASCII at three characters a token, every
    other character at a token for each of its UTF-8 bytes."""
    if text.isascii():
        return -(-len(text) // CHARS_PER_TOKEN)
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    other_bytes = len(text.encode("utf-8", "surrogatepass")) - ascii_chars
    return -(-ascii_chars // CHARS_PER_TOKEN) + other_bytes


def reserve(window: int) -> int:
    """Tokens held back for the answer: a quarter of the window, at least
    256 and at most 1024."""
    return min(1024, max(256, window // 4))


def weight(chat: list[dict]) -> int:
    """The chat's tokens, each message's text and its overhead."""
    total = 0
    for m in chat:
        content = m.get("content", "")
        text = (
            content
            if isinstance(content, str)
            else json.dumps(content, ensure_ascii=False)
        )
        total += tokens(text) + MSG_OVERHEAD_TOKENS
    return total


def on_this_machine(url: str) -> bool:
    host = urllib.parse.urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _ask(url: str, body: dict | None, timeout: float) -> dict:
    """A JSON answer from URL (POST when there is a body), through no proxy."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _refused(url: str, body: dict, timeout: float) -> str:
    """What URL says to BODY, a refusal's own words too, through no proxy."""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})  # fmt: skip
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.read().decode("utf-8", "replace")


def _count(n) -> int | None:
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None


def _named(model: str, name: str) -> bool:
    return name == model or (":" not in model and name == f"{model}:latest")


def window(url: str, model: str, timeout: float = 3.0) -> tuple[int | None, str]:
    """(tokens, where that was read), or (None, why not): the server's word,
    asked in the order the module's docstring gives, never guessed."""
    root = url.rstrip("/")
    root = root[: -len("/v1")] if root.endswith("/v1") else root
    try:
        for m in _ask(f"{root}/api/ps", None, timeout).get("models", []):
            if _named(model, str(m.get("name") or m.get("model") or "")):
                n = _count(m.get("context_length"))
                if n:
                    return n, "Ollama's /api/ps, the model as it is loaded"
    except Exception:  # noqa: BLE001 - a server that isn't Ollama: ask the next way
        pass
    try:
        shown = _ask(f"{root}/api/show", {"model": model}, timeout)
        m = _NUM_CTX.search(str(shown.get("parameters", "")))
        if m:
            return int(
                m.group(1)
            ), "Ollama's /api/show, num_ctx in the model's settings"
        return None, (
            f"Ollama has {model} but names no window for it until it is loaded "
            "(it runs with the server's own default): load it, or say it with --ctx"
        )
    except Exception:  # noqa: BLE001 - not Ollama, or no such model: ask the next way
        pass
    try:
        props = _ask(f"{root}/props", None, timeout)
        n = _count(props.get("default_generation_settings", {}).get("n_ctx"))
        if n:
            return n, "llama.cpp's /props, n_ctx"
    except Exception:  # noqa: BLE001 - nothing answers there
        pass
    try:
        title = str(
            _ask(f"{root}/openapi.json", None, timeout).get("info", {}).get("title", "")
        )
        if title.endswith(LLAMA_CPP_PYTHON):
            said = _refused(f"{root}/v1/chat/completions", {
                "model": model, "max_tokens": 1,
                "messages": [{"role": "user", "content": "word " * PROBE}]}, timeout)  # fmt: skip
            m = _REFUSED.search(said)
            n = _count(int(m.group(1))) if m else None
            if n:
                return n, "llama-cpp-python's refusal of a chat longer than its window"
    except Exception:  # noqa: BLE001 - not llama-cpp-python, or it said nothing of use
        pass
    return (
        None,
        f"nothing at {root} says the window {model} runs with: say it with --ctx",
    )


def read_chat(path: str) -> list[dict] | None:
    """The messages in FILE (or standard input for `-`), or None."""
    try:
        text = (
            sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
        )
        doc = json.loads(text)
    except (OSError, ValueError):
        return None
    chat = doc.get("messages") if isinstance(doc, dict) else doc
    ok = (
        isinstance(chat, list)
        and chat
        and all(
            isinstance(m, dict) and isinstance(m.get("role"), str) and "content" in m
            for m in chat
        )
    )
    return chat if ok else None


def parse(argv: list[str]) -> dict | None:
    if not argv or argv[0] not in ("window", "fit"):
        return None
    opts: dict = {"verb": argv[0]}
    takes = {"--url", "--model", "--ctx"} | (
        {"--chat", "--reserve"} if argv[0] == "fit" else set()
    )
    it = iter(argv[1:])
    for a in it:
        value = next(it, None)
        if a not in takes or a in opts or value is None:
            return None
        opts[a] = value
    for n in ("--ctx", "--reserve"):
        if n in opts:
            if not opts[n].isdigit() or int(opts[n]) <= 0:
                return None
            opts[n] = int(opts[n])
    need = {"--url", "--model"} | ({"--chat"} if argv[0] == "fit" else set())
    return opts if need <= opts.keys() else None


def main(argv: list[str]) -> int:
    opts = parse(argv)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    url, model = opts["--url"], opts["--model"]
    if not on_this_machine(url):
        print(
            f"refused: {url} is not on this machine, so nothing was asked",
            file=sys.stderr,
        )
        return kernel.REFUSED
    chat = None
    if opts["verb"] == "fit":
        chat = read_chat(opts["--chat"])
        if chat is None:
            print(f"refused: {opts['--chat']} holds no chat: a list of messages, each a role "
                  "and its content", file=sys.stderr)  # fmt: skip
            return kernel.REFUSED
    if "--ctx" in opts:
        n, where = opts["--ctx"], "--ctx"
    else:
        n, where = window(url, model)
    if n is None:
        if opts["verb"] == "window":
            print(f"model-window: {where}")
        else:
            print(
                json.dumps({"state": "unreachable", "why": where}, ensure_ascii=False)
            )
        return kernel.ESCALATE
    if opts["verb"] == "window":
        print(f"{model}: {n} tokens, from {where}")
        return kernel.ALIVE
    held = opts.get("--reserve", reserve(n))
    heavy = weight(chat)
    said = {
        "window": n,
        "from": where,
        "reserve": held,
        "tokens": heavy,
        "room": n - held,
    }
    if heavy + held <= n:
        print(
            json.dumps(
                {"state": "populated", **said, "messages": chat}, ensure_ascii=False
            )
        )
        return kernel.ALIVE
    why = (f"the chat weighs about {heavy} tokens and {model}'s window holds {n}, "
           f"{held} of them kept for the answer: ask about less, never a cut chat")  # fmt: skip
    print(json.dumps({"state": "empty", "why": why, **said}, ensure_ascii=False))
    return kernel.ESCALATE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
