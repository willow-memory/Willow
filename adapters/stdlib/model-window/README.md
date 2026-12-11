<!-- willow-addon
section: Assistants
line: The context window a local model really runs with, read from its server, and a chat that won't fit it refused whole, never cut.
source: new
added: 2026-12-04
version: 0.2.0
writes: nothing
network: loopback
role: suggests
from: code, https://github.com/willow-memory/ratatosk, Apache-2.0
-->
# model-window

How much a local model can read at once, asked of the model's own server,
and whether a chat fits in it. A chat that doesn't fit is never cut short:
a model given half your passages answers as if it had them all.

```
python adapters/stdlib/model-window/model_window.py window --url http://127.0.0.1:11434/v1 --model qwen3:8b
qwen3:8b: 8192 tokens, from Ollama's /api/ps, the model as it is loaded

python adapters/stdlib/model-window/model_window.py fit --url http://127.0.0.1:11434/v1 --model qwen3:8b --chat <chat.json>
{"state": "empty", "why": "the chat weighs about 9120 tokens and qwen3:8b's window holds 8192, 1024 of them kept for the answer: ask about less, never a cut chat", ...}
```

**`window`** asks the server at `--url` how many tokens `--model` runs with,
in this order:

1. Ollama's /api/ps, for a model it has loaded: the window it is running
   with now.
2. Ollama's /api/show, when the model's own settings name `num_ctx`.
3. llama.cpp's /props, its `n_ctx`.
4. llama-cpp-python's server (its /openapi.json says which it is), which
   says its window only when it refuses a chat too long for it: it is sent
   one longer than any window run on a machine like this (131072 words), and
   weighs a chat before reading it, so the refusal comes at once and names
   the window. No other server is sent that chat, since one that read it
   would be busy for minutes.

A model's name without its tag is its `:latest`. A server that won't say
is said so, and nothing is guessed. Ollama runs a model it hasn't loaded
with a window of its own choosing (its default, or `OLLAMA_CONTEXT_LENGTH`),
and says which only once the model is loaded, so load it first, or say the
window with `--ctx`. With `--ctx`, nothing is asked.

**`fit`** weighs the chat in `--chat` (a JSON list of messages, each a
`role` and its `content`, or `{"messages": [...]}` as a request carries
them; `-` reads standard input) against that window, holding back room for
the answer: a quarter of the window, at least 256 tokens and at most 1024,
or `--reserve`. When the chat fits, it prints it back whole, with
`"state": "populated"`; when it doesn't, `"state": "empty"` and why; when
no window was said, `"state": "unreachable"`. Each says the window, where it
was read, the chat's weight and the room it had.

**The count is high on purpose.** Tokens are counted, not asked of the
model's tokenizer: three characters of ASCII a token, a token for each
UTF-8 byte of anything else, and 64 for the frame around each message. Text
in another script then can't overflow the window unseen. A chat this calls
too big may have fitted; one it lets through does.

**Only this machine.** The URL must be 127.0.0.1 (or any loopback address),
`::1` or `localhost`, with or without its /v1: any other is refused before
anything is sent, and nothing goes through a proxy.

Exit codes, the kernel's: 0 the window said, or the chat fits; 42 the
server won't say its window, or the chat doesn't fit; 2 refused (a bad
command line, a URL off this machine, a chat that isn't one).

**From:** [ratatosk](https://github.com/willow-memory/ratatosk)'s
onescript.py, Apache-2.0: the high count, the room held for the answer,
and asking a running server for its window. What was taken and what changed
is in [NOTICE](NOTICE).

**Never:** sends anything off this machine, reads your box or your key,
writes a file, or cuts a chat to make it fit.
