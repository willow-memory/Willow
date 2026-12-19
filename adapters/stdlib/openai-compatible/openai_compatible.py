"""openai_compatible.py: a model at an OpenAI-compatible endpoint suggests an
answer from the passages your folder served, and the kernel holds it for your seal.

    python adapters/stdlib/openai-compatible/openai_compatible.py ask --box DIR \\
        --url URL --model NAME [--system FILE] [--reasoning EFFORT] [--checked]
        [--now TS] "your question"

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

`--checked` asks for the reply in a shape, an answer and the numbers of the
passages it cites, at least one (`response_format`: OpenAI's json_schema,
or llama.cpp's own form when the server refuses that one by name), and holds
the answer to the passages it cites by sentence-check's own checks: every
word and number in it must be in a passage it cites. One that adds to them,
or cites a passage that doesn't hold what it says, is printed, struck, and
proposed to no one. A server that ignores the shape is read as a reply with
brackets, and held the same way.

An API key, when the endpoint wants one, is read from OPENAI_API_KEY.

Exit codes, the kernel's: 0 a suggestion is waiting on your seal; 42 nothing
served, the endpoint unreachable, the endpoint refusing (an HTTP error,
printed with its status and the server's own reason), a reply citing
nothing, or one struck; 2 refused.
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

_sc_spec = importlib.util.spec_from_file_location(
    "willow_sentence_check_for_oc",
    Path(__file__).resolve().parent.parent / "sentence-check" / "sentence_check.py",
)
sc = importlib.util.module_from_spec(_sc_spec)
_sc_spec.loader.exec_module(sc)
# privacy's scrub, loaded by path as add-ons load another add-on's code
_spec = importlib.util.spec_from_file_location(
    "willow_privacy_for_openai_compatible",
    Path(__file__).resolve().parents[1] / "privacy" / "privacy.py",
)
privacy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(privacy)

USAGE = (
    "usage: openai_compatible.py ask --box DIR --url URL --model NAME"
    " [--system FILE] [--reasoning none|low|medium|high] [--checked] [--now TS]"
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
        if a == "--checked":
            if a in opts:
                return None
            opts[a] = "yes"
        elif a in OPTS:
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


def shape(n: int) -> dict:
    """The JSON a `--checked` reply is asked for: an answer, and the numbers
    of the passages (1 to N) it cites, at least one and at most N, so a
    grammar ends the list where a small model would loop it."""
    return {
        "type": "object",
        "properties": {
            "answer": {"type": "string"},
            "cites": {"type": "array", "items": {"type": "integer", "enum": list(range(1, n + 1))},
                      "minItems": 1, "maxItems": n},
        },
        "required": ["answer", "cites"],
        "additionalProperties": False,
    }  # fmt: skip


def formats(n: int) -> list[dict]:
    """`response_format` for a shaped reply, in the order tried: OpenAI's
    json_schema (llama.cpp's server, Ollama, vLLM, LM Studio), then
    llama.cpp's own form (llama-cpp-python's server takes only that)."""
    return [
        {"type": "json_schema", "json_schema": {"name": "cited_answer", "strict": True,
                                                "schema": shape(n)}},
        {"type": "json_object", "schema": shape(n)},
    ]  # fmt: skip


def ask_model(
    url: str,
    model: str,
    chat: list[dict],
    reasoning: str = "",
    *,
    seed: int = SEED,
    shaped: int = 0,
    scrubbed: bool = False,
) -> str:
    """The reply's text from URL's /chat/completions, at temperature 0 and
    `seed` (this add-on's own unless another's is given: sort-ask's). With
    `reasoning`, the request asks for that `reasoning_effort`; without, it
    names none. With `shaped` (the passages served), the reply is asked for
    in `shape`, each of `formats` in turn while the server refuses
    `response_format` by name."""
    # always, whoever calls; `scrubbed` is only for a caller that has just done
    # it itself (privacy's scrub is not meant to run on its own output)
    if not scrubbed:
        chat, _ = outgoing(url, chat)
    if shaped:
        for i, fmt in enumerate(formats(shaped)):
            try:
                return _ask_model(url, model, chat, reasoning, seed, fmt)
            except urllib.error.HTTPError as e:
                said = e.read().decode("utf-8", "replace")
                e.said = said  # read once: kept for said_by, the reason printed
                if i + 1 == len(formats(shaped)) or "response_format" not in said:
                    raise
    return _ask_model(url, model, chat, reasoning, seed, None)


def _ask_model(url, model, chat, reasoning, seed, fmt) -> str:
    body = {"model": model, "messages": chat, "temperature": 0, "seed": seed}
    if reasoning:
        body["reasoning_effort"] = reasoning
    if fmt is not None:
        body["response_format"] = fmt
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


def read_shaped(reply: str, served: list[dict]) -> tuple[str, list[int]]:
    """(the answer as it is proposed, the numbers it cites): a shaped reply's
    answer with its cites written after it as [n]; any other reply as it is,
    with the numbers its brackets name. A number no passage has is no cite."""
    try:
        doc = json.loads(reply)
    except ValueError:
        doc = None
    if (
        isinstance(doc, dict)
        and isinstance(doc.get("answer"), str)
        and isinstance(doc.get("cites"), list)
    ):
        nums = list(
            dict.fromkeys(
                n
                for n in doc["cites"]
                if isinstance(n, int)
                and not isinstance(n, bool)
                and 1 <= n <= len(served)
            )
        )
        text = doc["answer"].strip()
        return (f"{text} " + "".join(f"[{n}]" for n in nums)).strip(), nums
    ids = cited(reply, served)
    return reply.strip(), [next(i for i, s in enumerate(served, 1) if s["id"] == c) for c in ids]  # fmt: skip


def struck(
    answer: str, nums: list[int], served: list[dict], question: str
) -> list[str]:
    """What sentence-check finds the answer adds to the passages it cites
    (the question's own words aside, when it quotes them): nothing when it
    holds."""
    boxes = [{"id": str(n), "text": served[n - 1]["text"]} for n in nums]
    out = [f"[{t}] was never served" for t in sc.unserved(answer, boxes)]
    lacks = sc.lacking(answer, boxes, question)
    if lacks == ["(no word)"]:
        out.append("it says nothing but its cites")
    elif lacks:
        out.append(
            f"{', '.join(lacks)} {'is' if len(lacks) == 1 else 'are'} in no passage it cites"
        )
    return out  # fmt: skip


def slug(question: str) -> str:
    words = re.findall(r"[a-z0-9]+", question.lower())
    return "-".join(words)[:60].strip("-") or "answer"


def kernel_says(argv: list[str]) -> tuple[int, str]:
    got = io.StringIO()
    with contextlib.redirect_stdout(got):
        code = kernel.main(argv)
    return code, got.getvalue()


def said_by(e: urllib.error.HTTPError) -> str:
    """The server's own reason for an HTTP error, on one line, as ": REASON",
    or "" when it gave none: an OpenAI-shaped {"error": {"message"}}, a plain
    {"error": "..."} (Ollama's own), or the body's text, 200 characters at
    most. A server that answered and refused is not one that can't be reached.
    The body ask_model already read, to see whether the shape was refused, is
    the one it kept."""
    body = getattr(e, "said", None)
    if body is None:
        try:
            body = e.read().decode("utf-8", "replace")
        except (OSError, ValueError):
            return ""
    try:
        doc = json.loads(body)
        err = doc.get("error", doc) if isinstance(doc, dict) else doc
        reason = err.get("message", "") if isinstance(err, dict) else err
    except ValueError:
        reason = body
    reason = " ".join(str(reason or "").split())[:200]
    return f": {reason}" if reason else ""


class NotAsked(Exception):
    """An asker's word that it sent the chat to no model, and why (local-model's
    window): printed as it is, and the exit is 42."""


def ask(opts: dict, question: str, asker=None) -> int:
    """The bite, the model's reply and the suggestion. `asker(chat, send)`,
    when given, chooses whom to ask in this add-on's place: `send(url, model)`
    asks one, as this add-on would (its reasoning and shape), and the asker
    returns (reply, url, model), the endpoint and model that answered, which
    the suggestion then names (local-model's ladder), or raises NotAsked to
    say why no model was sent the chat. Without one, URL's MODEL is asked."""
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
        # the shape is passed only when asked for; whether the chat was
        # scrubbed here is always passed, so ask_model doesn't scrub it twice
        more = {"shaped": len(served)} if opts.get("--checked") else {}

        def send(u: str, m: str) -> str:
            if opts.get("--reasoning"):
                return ask_model(u, m, chat, opts["--reasoning"], scrubbed=done, **more)
            return ask_model(u, m, chat, scrubbed=done, **more)

        url, model = opts["--url"], opts["--model"]
        if asker is not None:
            reply, url, model = asker(chat, send)
        else:
            reply = send(url, model)
    except NotAsked as e:
        print(e)
        return kernel.ESCALATE
    except urllib.error.HTTPError as e:  # the server answered, and said no
        print(f"refused by the server: {opts['--url']} said {e.code}{said_by(e)}")
        return kernel.ESCALATE
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        print(f"unreachable: {opts['--url']} ({e.__class__.__name__})")
        return kernel.ESCALATE
    checked = bool(opts.get("--checked"))
    if checked:
        reply, nums = read_shaped(reply, served)
        cites = [served[n - 1]["id"] for n in nums]
    else:
        cites = cited(reply, served)
    print(reply.strip())
    if not cites:
        print("cited no passage; proposed to no one")
        return kernel.ESCALATE
    if checked:
        why = struck(reply, nums, served, question)
        if why:
            print(f"struck: {'; '.join(why)}; proposed to no one")
            return kernel.ESCALATE
    did = f"answered from {len(cites)} of the {len(served)} passages served"
    row = {
        "path": f"answers/{slug(question)}.md",
        "data": reply.strip() + "\n",
        "cites": cites,
        "claim": claim(
            model,
            f"at {url}",
            settings(SEED, opts.get("--reasoning", ""), voice),
            did + (", held to them by sentence-check" if checked else "") + note(found),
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
