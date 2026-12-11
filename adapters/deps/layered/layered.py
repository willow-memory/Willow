"""layered.py: suggestions from a model bigger than this machine's memory,
run here one layer at a time from disk through AirLLM. Python 3.9+.

    python adapters/deps/layered/layered.py split --from MODEL --to LAYERS
    python adapters/deps/layered/layered.py ask --box DIR --model MODEL --layers LAYERS
        [--system FILE] [--now TS] "your question"

MODEL is a Hugging Face model's folder (its config, tokenizer and
safetensors). `split` cuts it once into one file per layer under LAYERS, a
new folder in a folder that exists, and ends by writing LAYERS/layered.json,
each file it made and its SHA-256. MODEL is read, never changed.

`ask` is in-process's ask with AirLLM in place of llama.cpp: the kernel
bites first, and when it serves passages, the model is run here, a layer at
a time, so the memory it needs is about one layer's, not the model's. It is
given the passages served, numbered, under the rule to answer only from
them, and answers greedily (temperature 0) for at most 512 tokens. A reply
is proposed through `kernel.py propose`, citing the passages its brackets
name, and waits for your seal; one that cites nothing, or cites and says
nothing else, is printed and proposed to no one. When nothing is served,
the model is never loaded.

`ask` hashes every file of LAYERS against layered.json before it loads
anything, and refuses a split that isn't whole or has changed: AirLLM would
otherwise cut it again, writing where `ask` doesn't. The claim names the
weights by the SHA-256 of that list, never by where they live.

    Lard, not butter, and a spoonful of anise seed [1].
    pass  proposal:cdd2…  waiting on your seal

Exit codes, the kernel's: 0 a split made, or a suggestion waits on your
seal; 42 nothing served, the model wouldn't load or answer, a reply citing
nothing, or a split that isn't whole; 2 refused (a bad command line, MODEL
not a folder, LAYERS already there or its folder missing, a --system file
that can't be read, AirLLM not installed).
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import kernel  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


oc = _load("willow_openai_compatible_for_layered",
           HERE.parents[1] / "stdlib" / "openai-compatible" / "openai_compatible.py")  # fmt: skip
ip = _load(
    "willow_in_process_for_layered", HERE.parent / "in-process" / "in_process.py"
)

USAGE = (
    "usage: layered.py split --from MODEL --to LAYERS\n"
    "       layered.py ask --box DIR --model MODEL --layers LAYERS"
    ' [--system FILE] [--now TS] "your question"'
)
OPTS = {
    "split": ("--from", "--to"),
    "ask": ("--box", "--model", "--layers", "--system", "--now"),
}
NEEDED = {"split": ("--from", "--to"), "ask": ("--box", "--model", "--layers")}
MANIFEST = "layered.json"
#: the longest prompt and reply together it runs a model with
CONTEXT = 4096
#: the longest reply it lets a model give
MOST = 512


def parse(argv: list[str]) -> tuple[str, dict, list[str]] | None:
    """(command, options, words), or None for a command line to refuse."""
    if not argv or argv[0] not in OPTS:
        return None
    cmd, opts, words, it = argv[0], {}, [], iter(argv[1:])
    for a in it:
        if a in OPTS[cmd]:
            if a in opts:
                return None
            opts[a] = next(it, "")
        elif a.startswith("--"):
            return None
        else:
            words.append(a)
    if any(not opts.get(k) for k in NEEDED[cmd]) or "" in opts.values():
        return None
    if cmd == "split" and words:
        return None
    if cmd == "ask" and (len(words) != 1 or not words[0].strip()):
        return None
    return cmd, opts, words


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(io.DEFAULT_BUFFER_SIZE), b""):
            h.update(block)
    return h.hexdigest()


def files_of(layers: Path) -> dict[str, str]:
    """{path under LAYERS: SHA-256} of every file but the list itself."""
    return {
        p.relative_to(layers).as_posix(): sha256_file(p)
        for p in sorted(layers.rglob("*"))
        if p.is_file() and p.relative_to(layers).as_posix() != MANIFEST
    }


def whole(layers: Path) -> str | None:
    """Why LAYERS isn't the split its list says, or None when it is."""
    try:
        listed = json.loads((layers / MANIFEST).read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError, TypeError):
        return f"{layers} has no {MANIFEST}: split it first"
    if not isinstance(listed, dict) or not listed:
        return f"{layers}/{MANIFEST} lists no files"
    if files_of(layers) != listed:
        return f"{layers} isn't the split {MANIFEST} lists: split it again"
    return None


def offline() -> None:
    """Hugging Face's libraries, kept from the network: a folder only."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def load(model: Path, layers: Path):
    """The model in MODEL, its layers in LAYERS, ready to run here a layer at
    a time; what AirLLM prints goes to standard error. ImportError when
    AirLLM isn't installed."""
    offline()
    from airllm import AutoModel

    with contextlib.redirect_stdout(sys.stderr):
        return AutoModel.from_pretrained(str(model), device="cpu", max_seq_len=CONTEXT,
                                         layer_shards_saving_path=str(layers),
                                         clean_memory_per_layer=False)  # fmt: skip


def answer(model, chat: list[dict], enough=None) -> str:
    """The reply's text, greedily (temperature 0), at most MOST tokens; with
    `enough`, a test of the reply so far, it stops at the first token after
    which the test holds (a caller that wants only a code block stops at its
    closing fence), since every token costs a pass through every layer."""
    tok = model.tokenizer
    text = tok.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
    ids = tok([text], return_tensors="pt").input_ids
    more = {}
    if enough is not None:
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList

        class Enough(StoppingCriteria):
            def __call__(self, input_ids, scores, **kw):
                said = tok.decode(
                    input_ids[0][ids.shape[1] :], skip_special_tokens=True
                )
                return torch.tensor([bool(enough(said))])

        more["stopping_criteria"] = StoppingCriteriaList([Enough()])
    with contextlib.redirect_stdout(sys.stderr):
        out = model.generate(
            ids, max_new_tokens=MOST, use_cache=True, do_sample=False, **more
        )
    seq = out.sequences if hasattr(out, "sequences") else out
    return tok.decode(seq[0][ids.shape[1] :], skip_special_tokens=True)


def refuse(why: str) -> int:
    print(f"refused: {why}", file=sys.stderr)
    return kernel.REFUSED


def split(model: Path, layers: Path) -> int:
    if (model / MANIFEST).exists() or not any(model.glob("*.safetensors")):
        return refuse(f"{model} is not a model's folder of safetensors")
    if layers.exists():
        return refuse(f"{layers} is already there; a split is made new")
    if not layers.parent.is_dir():
        return refuse(f"{layers.parent} is not a folder")
    try:
        load(model, layers)
    except (OSError, ValueError, KeyError, RuntimeError, TypeError) as e:
        print(f"couldn't split {model.name} ({e.__class__.__name__})")
        return kernel.ESCALATE
    made = files_of(layers)
    doc = {"model": model.name, "files": made}
    (layers / MANIFEST).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(f"split {model.name} into {sum(1 for f in made if f.endswith('.safetensors'))} "
          f"layer files in {layers}")  # fmt: skip
    return kernel.ALIVE


def ask(opts: dict, question: str) -> int:
    model, layers = Path(opts["--model"]), Path(opts["--layers"])
    voice = ""
    if opts.get("--system"):
        try:
            voice = Path(opts["--system"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return refuse(f"can't read {opts['--system']}")
    now = ["--now", opts["--now"]] if opts.get("--now") else []
    code, out = oc.kernel_says(["bite", "--box", opts["--box"], *now, question])
    try:
        doc = json.loads(out)
    except ValueError:  # a refusal: the kernel's words, untouched
        print(out, end="")
        return code
    if doc.get("state") == "sealed":
        print(f"sealed already: {doc['answer'].strip()}")
        return kernel.ALIVE
    served = [s for s in doc.get("served", []) if not s.get("echo")]
    if not served:
        print("nothing in your folder holds that; no model was loaded")
        return kernel.ESCALATE
    why = whole(layers)
    if why:
        print(f"the model didn't answer: {why}")
        return kernel.ESCALATE
    weights = hashlib.sha256((layers / MANIFEST).read_bytes()).hexdigest()
    try:
        reply = answer(load(model, layers), oc.messages(question, served, voice))
    except (ValueError, RuntimeError, OSError, KeyError, IndexError, TypeError) as e:
        print(f"the model didn't answer: {model.name} ({e.__class__.__name__})")
        return kernel.ESCALATE
    cites = oc.cited(reply, served)
    print(reply.strip())
    if not cites:
        print("cited no passage; proposed to no one")
        return kernel.ESCALATE
    if not ip.says_something(reply):
        print("cited a passage and said nothing else; proposed to no one")
        return kernel.ESCALATE
    row = {
        "path": f"answers/{oc.slug(question)}.md",
        "data": reply.strip() + "\n",
        "cites": cites,
        "claim": oc.claim(
            model.name,
            "in this process, a layer at a time",
            [("layers", f"sha256 {weights}"), *oc.settings(oc.SEED, "", voice)],
            f"answered from {len(cites)} of the {len(served)} passages served",
        ),
    }
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "suggestion.jsonl"
        f.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
        _, out = oc.kernel_says(
            ["propose", "--box", opts["--box"], *now, "--file", str(f)]
        )
    print(out, end="")
    return kernel.ALIVE if out.split()[:1] == ["pass"] else kernel.ESCALATE


def main(argv: list[str]) -> int:
    got = parse(argv)
    if got is None:
        print(USAGE, file=sys.stderr)
        return kernel.REFUSED
    cmd, opts, words = got
    model = Path(opts.get("--from") or opts["--model"])
    if not model.is_dir():
        return refuse(f"not a folder: {model}")
    if importlib.util.find_spec("airllm") is None:
        return refuse("AirLLM isn't installed; "
                      "pip install -r adapters/deps/layered/requirements.txt")  # fmt: skip
    if cmd == "split":
        return split(model, Path(opts["--to"]))
    return ask(opts, words[0])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
