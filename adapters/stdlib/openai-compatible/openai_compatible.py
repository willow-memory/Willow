"""openai_compatible.py: a model at an OpenAI-compatible endpoint suggests an
answer from the passages your folder served, and the kernel holds it for your seal.

    python adapters/stdlib/openai-compatible/openai_compatible.py ask --box DIR \\
        --url URL --model NAME [--system FILE] [--reasoning EFFORT] [--now TS]
        "your question"

First the kernel bites: the question goes on the record and the passages that
hold it are served. When none are, the model is never asked: nothing in your
folder holds that, and a model with no passage has nothing to say.

Otherwise the served passages go to URL's `/chat/completions` (llama.cpp's
server, Ollama, LM Studio, vLLM, or any endpoint that speaks the same JSON),
numbered, with the rule that it answers only from them and cites each it uses
as [1], [2]. Asked at temperature 0 with a fixed seed: as alike each time as
the server can make it, not the same every time, since batching, its cache and
a runtime update can each move an answer. `--system FILE` puts the text of FILE
before that rule: a voice, a persona, never a way around the rule.
`--reasoning none|low|medium|high` asks the model to think that much before it
answers, as `reasoning_effort` in the request; without it, the request says
nothing about reasoning. It is a request setting, and a server may ignore it.

A passage that leaves this machine is scrubbed first, always: when URL is not
this machine (anything but localhost or a loopback address), each passage goes
through the privacy add-on's `scrub`, so an email, a key, a password and the
rest of its shapes reach the endpoint as `[withheld: KIND]`, with no option to
turn that off. What was withheld is printed, by kind and count, and said in the
suggestion's claim. The whole chat is scrubbed, the question and a `--system`
voice with the passages. A model on this machine is sent them as they are.
`ask_model`, which every add-on that asks a model by URL goes through, does the
same for any URL off this machine, so a caller that forgets still sends nothing
unscrubbed.

The reply goes to `kernel.py propose` as one suggestion, citing the passages
its brackets name. A reply that names none is printed and proposed to no one:
an answer with no passage under it isn't one. The suggestion then waits for
your seal; this add-on never seals, never reads your key, and sends the model
nothing but the passages this bite served and your question.

An API key, when the endpoint wants one, is read from OPENAI_API_KEY.

Exit codes, the kernel's: 0 a suggestion is waiting on your seal; 42 nothing
served, the endpoint unreachable, or a reply citing nothing; 2 refused.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import ipaddress
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import kernel  # noqa: E402

# privacy's scrub, loaded by path as add-ons load another add-on's code
_spec = importlib.util.spec_from_file_location(
    "willow_privacy_for_openai_compatible",
    Path(__file__).resolve().parents[1] / "privacy" / "privacy.py",
)
privacy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(privacy)

USAGE = (
    "usage: openai_compatible.py ask --box DIR --url URL --model NAME"
    " [--system FILE] [--reasoning none|low|medium|high] [--now TS]"
    ' "your question"'
)
RULE = (
    "Answer only from the numbered passages, which come from the person's own"
    " files. Cite each passage you use by its number in square brackets, like"
    " [1]. If the passages do not answer the question, say so in one sentence"
    " and cite nothing. Never add a fact the passages do not hold."
)
OPTS = ("--box", "--url", "--model", "--system", "--reasoning", "--now")
#: the values `--reasoning` takes, sent as the request's `reasoning_effort`
REASONING = ("none", "low", "medium", "high")
SEED = 0
#: the suggestions contract (adapters/stdlib/ci/README.md): every add-on that
#: proposes a model's reply for your seal says in its claim who answered,
#: where, at what settings and what it did, in this one form, so a person
#: reading the record, and sent-log, read each proposer's the same way:
#: "gemma at http://127.0.0.1:8080/v1 (temperature 0, seed 0) answered from
#: 1 of the 2 passages served". Where is `at URL`, `in this process`, or
#: `via NAME` (another program's, as llm or MCP sampling, which names no
#: address), the last only before its settings. A claim from before the
#: settings were said reads too, with none.
CLAIM = re.compile(
    r"(?P<who>\S.*?) (?P<where>at (?P<url>\S+)|in this process"
    r"|via (?P<via>[^()]+?)(?= \())"
    r"(?: \((?P<settings>[a-z]+ [^,()]+(?:, [a-z]+ [^,()]+)*)\))? (?P<did>\S.*)"
)


def on_this_machine(url: str) -> bool:
    """True only for `localhost` or a loopback address, the one line this
    add-on, local-model and sent-log draw: a host that is anything else, or
    that can't be read, is off this machine, so a passage sent there is
    scrubbed."""
    try:
        host = urllib.parse.urlsplit(url).hostname or ""
    except ValueError:
        return False
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def withheld_says(found: dict) -> str:
    """What was withheld as a line: `email 2, key 1`, or `nothing`."""
    return ", ".join(f"{k} {n}" for k, n in sorted(found.items())) or "nothing"


def scrubbed(served: list[dict]) -> tuple[list[dict], dict]:
    """The served passages with privacy's scrub applied, and the counts of
    what it withheld by kind. The ids and places are kept: only the text
    changes."""
    found: dict = {}
    out = []
    for s in served:
        listed = privacy.password_list(s["where"].rsplit(":", 1)[0])
        out.append({**s, "text": privacy.scrub(s["text"], found, listed)})
    return out, found


def scrub_chat(chat: list[dict]) -> tuple[list[dict], dict]:
    """The chat with privacy's scrub applied to every message (the rule, the
    voice, the passages and the question alike), and the counts of what it
    withheld by kind."""
    found: dict = {}
    return [{**m, "content": privacy.scrub(m["content"], found)} for m in chat], found


def outgoing(url: str, chat: list[dict]) -> tuple[list[dict], dict | None]:
    """What may be sent to URL: the chat as it is for a model on this machine
    (and None for what was withheld, since nothing was), else scrubbed with
    the counts. `ask_model` does this itself, so no caller can skip it."""
    if on_this_machine(url):
        return chat, None
    return scrub_chat(chat)


def note(found: dict | None) -> str:
    """The end of a claim that says what was scrubbed before sending: empty
    when nothing left this machine's reach (`found` is None)."""
    return "" if found is None else f"; scrubbed first, withheld {withheld_says(found)}"


def parse(argv: list[str]) -> tuple[dict, str] | None:
    """The options and the question, or None for a command line to refuse."""
    if argv[:1] != ["ask"]:
        return None
    opts, words, it = {}, [], iter(argv[1:])
    for a in it:
        if a in OPTS:
            if a in opts:
                return None
            opts[a] = next(it, "")
        else:
            words.append(a)
    need = ("--box", "--url", "--model")
    if not all(opts.get(k) for k in need) or len(words) != 1:
        return None
    if "--reasoning" in opts and opts["--reasoning"] not in REASONING:
        return None
    if words[0].startswith("--") or not words[0].strip():
        return None
    return opts, words[0]


def settings(seed: int, reasoning: str = "", voice: str = "") -> list[tuple[str, str]]:
    """What a reply was asked at, as a claim says it: the temperature and seed
    always, the reasoning when one was asked for, and the voice's SHA-256 when
    one was sent, since each can change what the model says."""
    out = [("temperature", "0"), ("seed", str(seed))]
    if reasoning:
        out.append(("reasoning", reasoning))
    if voice.strip():
        out.append(("system", f"sha256 {kernel.h256(voice)}"))
    return out


def claim(who: str, where: str, asked_at: list[tuple[str, str]], did: str) -> str:
    """A suggestion's claim in the contract's one form."""
    said = ", ".join(f"{k} {v}" for k, v in asked_at)
    return f"{who} {where} ({said}) {did}"


def read_claim(text: str) -> dict | None:
    """A claim in the contract's form as its parts (`settings` a dict, empty
    for a claim from before they were said), or None for any other claim."""
    m = CLAIM.fullmatch(text)
    if not m:
        return None
    pairs = (s.split(" ", 1) for s in (m["settings"] or "").split(", ") if s)
    return {"who": m["who"], "where": m["where"], "url": m["url"], "via": m["via"],
            "settings": dict(pairs), "did": m["did"]}  # fmt: skip


def messages(question: str, served: list[dict], voice: str = "") -> list[dict]:
    """The chat the model is sent: the rule (after a voice, if any), then the
    passages numbered from 1, each with where it is, then the question."""
    system = f"{voice.strip()}\n\n{RULE}" if voice.strip() else RULE
    passages = "\n\n".join(
        f"[{i}] ({s['where']})\n{s['text']}" for i, s in enumerate(served, 1)
    )
    user = f"Passages:\n\n{passages}\n\nQuestion: {question}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def cited(reply: str, served: list[dict]) -> list[str]:
    """The served passages' ids that the reply's [n] brackets name, in the
    order first named, each once; a number no passage has is not a cite."""
    out: list[str] = []
    for m in re.finditer(r"\[(\d+(?:\s*,\s*\d+)*)\]", reply):
        for n in re.split(r"\s*,\s*", m.group(1)):
            i = int(n)
            if 1 <= i <= len(served) and served[i - 1]["id"] not in out:
                out.append(served[i - 1]["id"])
    return out


def ask_model(
    url: str,
    model: str,
    chat: list[dict],
    reasoning: str = "",
    *,
    seed: int = SEED,
    scrubbed: bool = False,
) -> str:
    """The reply's text from URL's /chat/completions, at temperature 0 and
    `seed` (this add-on's own unless another's is given: sort-ask's). With
    `reasoning`, the request asks for that `reasoning_effort`; without, it
    names none."""
    # always, whoever calls; `scrubbed` is only for a caller that has just done
    # it itself (privacy's scrub is not meant to run on its own output)
    if not scrubbed:
        chat, _ = outgoing(url, chat)
    body = {"model": model, "messages": chat, "temperature": 0, "seed": seed}
    if reasoning:
        body["reasoning_effort"] = reasoning
    headers = {"Content-Type": "application/json"}
    if os.environ.get("OPENAI_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['OPENAI_API_KEY']}"
    req = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=900) as r:
        doc = json.loads(r.read().decode("utf-8"))
    return doc["choices"][0]["message"]["content"]


def slug(question: str) -> str:
    words = re.findall(r"[a-z0-9]+", question.lower())
    return "-".join(words)[:60].strip("-") or "answer"


def kernel_says(argv: list[str]) -> tuple[int, str]:
    got = io.StringIO()
    with contextlib.redirect_stdout(got):
        code = kernel.main(argv)
    return code, got.getvalue()


def ask(opts: dict, question: str) -> int:
    now = ["--now", opts["--now"]] if opts.get("--now") else []
    voice = ""
    if opts.get("--system"):
        try:
            voice = Path(opts["--system"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            print(f"refused: can't read {opts['--system']}", file=sys.stderr)
            return kernel.REFUSED
    code, out = kernel_says(["bite", "--box", opts["--box"], *now, question])
    try:
        doc = json.loads(out)
    except ValueError:  # a refusal: the kernel's words, untouched
        print(out, end="")
        return code
    served = [s for s in doc.get("served", []) if not s.get("echo")]
    if doc.get("state") == "sealed":
        print(f"sealed already: {doc['answer'].strip()}")
        return kernel.ALIVE
    if not served:
        print("nothing in your folder holds that; no model was asked")
        return kernel.ESCALATE
    found: dict | None = None  # None: the endpoint is this machine, nothing left
    done = False  # whether the chat was scrubbed here, so ask_model needn't
    try:
        chat = messages(question, served, voice)
        if not on_this_machine(opts["--url"]):
            # each part once (privacy's scrub is not meant to run on its own
            # output): the passages by their file's name, then the question
            # and the voice; ask_model is told it has been done
            served, found = scrubbed(served)
            words = {"question": question, "voice": voice}
            for k, v in words.items():
                words[k] = privacy.scrub(v, found)
            chat = messages(words["question"], served, words["voice"])
            done = True
            print(f"withheld before sending: {withheld_says(found)}")
        # the reasoning is passed only when asked for, so a call without
        # --reasoning is the call it always was, down to ask_model's arguments
        if opts.get("--reasoning"):
            reply = ask_model(opts["--url"], opts["--model"], chat, opts["--reasoning"],
                              scrubbed=done)  # fmt: skip
        else:
            reply = ask_model(opts["--url"], opts["--model"], chat, scrubbed=done)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        print(f"unreachable: {opts['--url']} ({e.__class__.__name__})")
        return kernel.ESCALATE
    print(reply.strip())
    cites = cited(reply, served)
    if not cites:
        print("cited no passage; proposed to no one")
        return kernel.ESCALATE
    row = {
        "path": f"answers/{slug(question)}.md",
        "data": reply.strip() + "\n",
        "cites": cites,
        "claim": claim(
            opts["--model"],
            f"at {opts['--url']}",
            settings(SEED, opts.get("--reasoning", ""), voice),
            f"answered from {len(cites)} of the {len(served)} passages served"
            + note(found),
        ),
    }
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "suggestion.jsonl"
        f.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        _, out = kernel_says(
            ["propose", "--box", opts["--box"], *now, "--file", str(f)]
        )
    print(out, end="")
    return kernel.ALIVE if out.split()[:1] == ["pass"] else kernel.ESCALATE


def main(argv: list[str]) -> int:
    got = parse(argv)
    if got is None:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    return ask(*got)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
