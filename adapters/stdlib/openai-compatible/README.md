<!-- willow-addon
section: Assistants
line: Suggestions from any OpenAI-compatible endpoint you choose (LM Studio, vLLM, LocalAI, OpenRouter, Groq, Mistral...), citing your passages.
source: new
added: 2026-10-31
version: 0.1.2
writes: record
network: the endpoint you configure, to ask for suggestions
role: suggests
uses: privacy
output: suggestions
-->
# openai-compatible

A model suggests an answer from your folder, through any endpoint that
speaks OpenAI's chat JSON, and the suggestion waits for your seal. Point it
at a model on this machine (llama.cpp's server, Ollama, LM Studio, vLLM)
and nothing leaves it.

```
python adapters/stdlib/openai-compatible/openai_compatible.py ask --box DIR \
    --url http://127.0.0.1:8080/v1 --model gemma-3-4b-it "what goes in biscochitos"

Lard, not butter, and a spoonful of anise seed [1].
pass  proposal:cdd2…  waiting on your seal
```

**The kernel asks first.** The question is a bite, on the record like any
other, and only the passages it served go to the model, numbered, under
one rule: answer only from them, and cite each one used as [1], [2]. When
the kernel serves nothing, the model is never asked. A model with no
passage under it has nothing to say, and is not given the chance.

**What leaves this machine is scrubbed first.** When `--url` is not this
machine (anything but `localhost` or a loopback address; a host that can't be
read counts as off it), every passage goes through [privacy](../privacy/)'s
`scrub` before it is sent, so an email, a key, a password, a card number and
the rest of that add-on's shapes reach the endpoint as `[withheld: KIND]`. There
is no option to turn this off, and no admin's `--let` changes it. It prints
what it took out, by kind, before it asks:

```
withheld before sending: email 1, key 1
```

and ends its claim with it (`; scrubbed first, withheld email 1, key 1`, or
`withheld nothing`), which [sent-log](../sent-log/) shows. The model cites
passages by number, so a scrubbed passage is cited as the same one, and the
suggestion cites the same ids. A model on this machine (a loopback URL, as
[local-model](../local-model/) asks) is sent the passages as they are, since
nothing leaves. privacy lists what its shapes miss (a street address, a name on
its own); those go as they are. The whole chat is scrubbed, not only the passages: the question and a
`--system` voice too. `ask_model`, the function every add-on that asks a model by
URL goes through (sort-ask, model-exam, model-drift, model-quantized, same-way,
translate), does the same for any URL off this machine, so none of them can send
a passage unscrubbed; `scrub_chat` and `note` are there for a caller that
reaches a model some other way (llm-cli, mcp-sampling) and wants its claim to say
what was withheld.

**A reply is a suggestion, never an answer.** It goes to `kernel.py
propose`, citing the passages its brackets name, and waits there for your
seal. A reply whose brackets name no served passage is printed and
proposed to no one. Asked at temperature 0 with a fixed seed, which makes
a server's answers as alike as it can, not the same every time: how many
requests it batches together, what it has cached, and an update to the
runtime or the driver can each move an answer. It waits up to fifteen
minutes for a reply, since a model on a laptop's CPU can be slow.

**Its claim** says who answered, where, at what settings and what it did,
in the suggestions contract's one form
([ci/README.md](../ci/README.md#the-suggestions-contract)):
`gemma at http://127.0.0.1:8080/v1 (temperature 0, seed 0, reasoning low)
answered from 1 of the 2 passages served`. The reasoning is said when it was
asked for, and a `--system` voice by its SHA-256, since each can change the
reply.

`--system FILE` puts a voice before the rule (a persona, a tone), never in
place of it. An API key, when the endpoint wants one, comes from
`OPENAI_API_KEY`; on your own machine it needs none.

`--reasoning none|low|medium|high` asks a model that thinks before it
answers (qwen3, say) to think that much, by putting `reasoning_effort` in
the request; any other value is refused. Without it the request is the one
it always was, naming no effort. It is a request setting, and a server may
ignore it. On Ollama 0.40.14's OpenAI endpoint, `none` stopped qwen3:8b's
thinking (10 tokens, not 233); "/no_think" written in a `--system` file
didn't, and neither did Ollama's own `think: false`, which that endpoint
ignores.

Exit codes, the kernel's: 0 a suggestion is waiting on your seal; 42
nothing served, the endpoint unreachable, or a reply citing nothing; 2
refused (a bad command line, a `--system` file that can't be read).

**Uses:** the kernel's `bite` and `propose`, as the kernel's own commands;
privacy's `scrub`.

**Never:** sends an off-machine endpoint a passage unscrubbed; seals, declines or reads your key; sends the model a passage
the bite didn't serve; proposes a reply that cites nothing; asks a model
when your folder holds nothing.
