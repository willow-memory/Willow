<!-- willow-addon
section: Assistants
line: Suggestions from a model bigger than this machine's memory, run here one layer at a time from disk through AirLLM: no server.
source: new
added: 2026-12-04
version: 0.1.0
needs: airllm, and torch, transformers and accelerate through it; Apache-2.0, BSD-3-Clause; licence of the model varies
floor: airllm 4.0.1, the first release that takes clean_memory_per_layer, whose False makes decoding on a CPU several times faster; 3.0.0 also imports sentencepiece without naming it
writes: record, to
network: none
role: suggests
uses: openai-compatible, in-process
output: suggestions
-->
# layered

A model too big for this machine's memory suggests an answer from your
folder, run inside this add-on one layer at a time from disk by
[AirLLM](https://github.com/lyogavin/airllm). Nothing listens on a port and
nothing leaves the machine. The suggestion waits for your seal.

```
python adapters/deps/layered/layered.py split --from <model folder> --to <layers folder>

split Qwen2.5-Coder-7B-Instruct into 31 layer files in <layers folder>

python adapters/deps/layered/layered.py ask --box DIR --model <model folder> \
    --layers <layers folder> "what goes in biscochitos"

Lard, not butter, and a spoonful of anise seed [1].
pass  proposal:cdd2…  waiting on your seal
```

**What it is.** [in-process](../in-process/)'s ask with AirLLM in place of
llama.cpp, for a Hugging Face model's folder (its config, tokenizer and
safetensors) rather than a GGUF file. The kernel bites first; when it serves
nothing, the model is never loaded. Otherwise the model is built empty and
each layer is read from disk, run, and let go, so what it needs in memory
is about one layer's, not the whole model's. It is given only the passages
served, numbered, under the rule to answer only from them and cite each used
as [1], and answers greedily (temperature 0), at most 512 tokens. A reply
whose brackets name a served passage is proposed through `kernel.py
propose`; one that cites nothing, or cites and says nothing else, is printed
and proposed to no one.

**`split` first, once.** AirLLM cuts a model into one file per layer before
it can run it, and would otherwise do that beside the model the first time
it is asked. `split` does it where you say: `--to` is a new folder in a
folder that exists, and the model's own folder is read, never changed. It
ends by writing `<layers folder>/layered.json`, each file it made and its SHA-256.
`ask` hashes the folder against that list before it loads anything, and
refuses a split that isn't whole or has changed, so `ask` writes nothing but
the record. A split takes about the model's size again on disk.

**What it costs.** Every token reads every layer from disk. On this
repository's test machine (4 CPU threads, no GPU, about 9 GB of memory free),
Qwen2.5-Coder 7B Instruct at full precision, 15 GB of safetensors, answered a
one-function fix in 20 tokens in 193 seconds, at most 2.7 GB in memory, while
other models ran beside it. That is slow for a chat and fine for work left
to run: a model that doesn't fit at all, fitting.

**Its claim** names the model by its folder's name and the layers by the
SHA-256 of that list, never by where either lives:
`Qwen2.5-Coder-7B-Instruct in this process, a layer at a time (layers sha256
9c1e…, temperature 0, seed 0) answered from 1 of the 2 passages served`.
`--system FILE` puts a voice before the rule, never in place of it, and the
claim names it by its SHA-256.

**For code that calls it,** `answer(model, chat, enough)` stops at the first
token after which `enough(reply so far)` holds, since every token is a pass
through every layer: a caller that wants only a code block stops at its
closing fence, not at the 512th token.

**Hugging Face's libraries are kept offline** while it runs
(`HF_HUB_OFFLINE`), so a folder that isn't a model is refused, never looked
up online as a model's name.

**Its tests** split and run a model of a few kilobytes that
[conftest.py](conftest.py) writes from seeded weights (two Qwen2 layers, a
byte vocabulary), so AirLLM itself splits it and runs it a layer at a time,
the same way twice, with nothing downloaded. Its words are noise, so the
step from a reply to a proposal is tested with a stand-in where the loaded
model would be. `delete_original`, which would remove the model's own files
as it splits, is never passed: in 4.0.1 it removes each file twice and
fails on the second.

Exit codes, the kernel's: 0 a split made, or a suggestion waits on your
seal; 42 nothing served, the model wouldn't split, load or answer, a split
that isn't whole, or a reply citing nothing; 2 refused (a bad command line,
the model's folder not a folder or holding no safetensors, `--to` already
there or its folder missing, a `--system` file that can't be read, AirLLM
not installed).

**Uses:** the kernel's `bite` and `propose`, as its own commands;
[openai-compatible](../../stdlib/openai-compatible/)'s chat, its reading
of cites and its seed; [in-process](../in-process/)'s test of a reply that
says something.

**Never:** opens a port or goes online, sends a passage the bite didn't
serve, loads a model when the folder holds nothing, changes the model's
folder, seals, or reads your key.
