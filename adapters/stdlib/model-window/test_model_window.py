"""model-window's tests: a stand-in Ollama and llama.cpp on 127.0.0.1."""

from __future__ import annotations

import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "model_window.py"
sys.path.insert(0, str(HERE))
import model_window as mw  # noqa: E402


def run(*args: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin,
                          capture_output=True, text=True, timeout=60)  # fmt: skip


@pytest.fixture
def server():
    """A stand-in server: `routes` maps a path to the JSON it answers, or
    to (status, JSON) (a path it doesn't hold is a 404), and `heard` is
    every path asked; what a POST sent is kept in `routes` at ("POST", path)."""
    routes: dict[str, object] = {}
    heard: list[str] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def answer(self):
            heard.append(self.path)
            if self.command == "POST":
                sent = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                routes[("POST", self.path)] = json.loads(sent or b"null")
            body = routes.get(self.path)
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            status, body = body if isinstance(body, tuple) else (200, body)
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = answer

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/v1"
    yield url, routes, heard
    httpd.shutdown()


def closed_port() -> str:
    import socket

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{port}/v1"


# ── the window, from the server's own word ────────────────────────────────────


def test_a_loaded_ollama_model_says_the_window_it_runs_with(server):
    url, routes, heard = server
    routes["/api/ps"] = {"models": [{"name": "other:7b", "context_length": 2048},
                                    {"name": "qwen3:8b", "context_length": 8192}]}  # fmt: skip
    routes["/api/show"] = {"parameters": "num_ctx 32768"}
    got = run("window", "--url", url, "--model", "qwen3:8b")
    assert got.returncode == 0, got.stderr
    assert (
        got.stdout.strip()
        == "qwen3:8b: 8192 tokens, from Ollama's /api/ps, the model as it is loaded"
    )
    assert heard == ["/api/ps"]


def test_a_name_without_its_tag_is_the_latest(server):
    url, routes, _ = server
    routes["/api/ps"] = {"models": [{"model": "gemma3:latest", "context_length": 4096}]}
    assert mw.window(url, "gemma3") == (
        4096,
        "Ollama's /api/ps, the model as it is loaded",
    )
    assert mw.window(url, "gemma3:4b")[0] is None


def test_an_unloaded_model_says_num_ctx_from_its_settings(server):
    url, routes, heard = server
    routes["/api/ps"] = {"models": []}
    routes["/api/show"] = {
        "parameters": 'stop "<end>"\nnum_ctx      16384\ntemperature 0.7'
    }
    got = run("window", "--url", url, "--model", "qwen3:8b")
    assert got.returncode == 0, got.stderr
    assert "16384 tokens, from Ollama's /api/show, num_ctx" in got.stdout
    assert heard == ["/api/ps", "/api/show"]


def test_ollama_naming_no_window_is_said_so_never_guessed(server):
    url, routes, heard = server
    routes["/api/ps"] = {"models": []}
    routes["/api/show"] = {"parameters": "temperature 0.7"}
    routes["/props"] = {"default_generation_settings": {"n_ctx": 999}}
    got = run("window", "--url", url, "--model", "qwen3:8b")
    assert got.returncode == 42
    assert "names no window for it until it is loaded" in got.stdout
    assert "--ctx" in got.stdout and "999" not in got.stdout
    assert "/props" not in heard


def test_llama_cpp_says_n_ctx_from_props(server):
    url, routes, _ = server
    routes["/props"] = {"default_generation_settings": {"n_ctx": 12288}}
    got = run("window", "--url", url.removesuffix("/v1"), "--model", "any")
    assert got.returncode == 0, got.stderr
    assert got.stdout.strip() == "any: 12288 tokens, from llama.cpp's /props, n_ctx"


LLAMA = {"info": {"title": "\N{LLAMA} llama.cpp Python API", "version": "0.3.38"}}
REFUSED = {"error": {"message": "This model's maximum context length is 4096 tokens. However, "
                     "you requested 131103 tokens (131102 in the messages, 1 in the completion).",
                     "code": "context_length_exceeded"}}  # fmt: skip


def test_llama_cpp_python_names_its_window_when_it_refuses_a_longer_chat(server):
    url, routes, heard = server
    routes["/openapi.json"], routes["/v1/chat/completions"] = LLAMA, REFUSED
    got = run("window", "--url", url, "--model", "q")
    assert got.returncode == 0, got.stderr
    assert got.stdout.strip() == (
        "q: 4096 tokens, from llama-cpp-python's refusal of a chat longer than its window"
    )
    assert heard[-2:] == ["/openapi.json", "/v1/chat/completions"]
    sent = routes[("POST", "/v1/chat/completions")]
    assert sent["model"] == "q" and sent["max_tokens"] == 1, (
        "were it read, one token back"
    )
    assert sent["messages"][0]["content"].split() == ["word"] * mw.PROBE


def test_its_refusal_is_read_as_its_http_400_carries_it(server):
    url, routes, _ = server
    routes["/openapi.json"], routes["/v1/chat/completions"] = LLAMA, (400, REFUSED)
    assert mw.window(url, "q") == (
        4096,
        "llama-cpp-python's refusal of a chat longer than its window",
    )


def test_only_llama_cpp_python_is_sent_the_long_chat(server):
    url, routes, heard = server
    routes["/openapi.json"] = {"info": {"title": "FastAPI"}}
    routes["/v1/chat/completions"] = REFUSED
    assert mw.window(url, "q")[0] is None
    assert "/v1/chat/completions" not in heard, (
        "a server that might read it is never sent it"
    )


@pytest.mark.parametrize("said", [{"error": {"message": "busy"}}, {"choices": []}])
def test_a_refusal_naming_no_window_is_no_window(server, said):
    url, routes, _ = server
    routes["/openapi.json"], routes["/v1/chat/completions"] = LLAMA, said
    assert mw.window(url, "q")[0] is None


@pytest.mark.parametrize("n_ctx", [0, -5, "4096", True, None])
def test_a_window_that_isnt_a_count_is_no_window(server, n_ctx):
    url, routes, _ = server
    routes["/props"] = {"default_generation_settings": {"n_ctx": n_ctx}}
    routes["/api/ps"] = {"models": [{"name": "m", "context_length": n_ctx}]}
    assert mw.window(url, "m")[0] is None


def test_nothing_answering_is_said_so():
    got = run("window", "--url", closed_port(), "--model", "m")
    assert got.returncode == 42
    assert "nothing at http://127.0.0.1:" in got.stdout and "--ctx" in got.stdout


def test_ctx_says_it_and_nothing_is_asked(server):
    url, routes, heard = server
    routes["/api/ps"] = {"models": [{"name": "m", "context_length": 8192}]}
    got = run("window", "--url", url, "--model", "m", "--ctx", "2048")
    assert got.returncode == 0 and got.stdout.strip() == "m: 2048 tokens, from --ctx"
    assert heard == []


@pytest.mark.parametrize("url", ["http://10.0.0.2:11434/v1", "http://example.com/v1",
                                 "http://192.168.1.20:11434"])  # fmt: skip
def test_a_server_off_this_machine_is_refused_before_anything_is_sent(url):
    got = run("window", "--url", url, "--model", "m", "--ctx", "4096")
    assert got.returncode == 2 and "not on this machine" in got.stderr


@pytest.mark.parametrize("url", ["http://localhost:11434", "http://[::1]:8080/v1",
                                 "http://127.0.0.2:1"])  # fmt: skip
def test_this_machine_is_any_loopback(url):
    assert mw.on_this_machine(url)


# ── the count, high on purpose ────────────────────────────────────────────────


def test_ascii_counts_three_characters_a_token():
    assert [mw.tokens(t) for t in ("", "abc", "abcd", "abcdefg")] == [0, 1, 2, 3]


def test_every_other_character_counts_a_token_a_byte():
    assert mw.tokens("é") == 2  # two bytes
    assert mw.tokens("日本") == 6  # three bytes each
    assert mw.tokens("abc日") == 1 + 3
    assert mw.tokens("日本") > mw.tokens("ab")


def test_each_message_carries_its_overhead():
    assert mw.weight([{"role": "user", "content": "abc"}]) == 1 + 64
    assert (
        mw.weight(
            [{"role": "system", "content": ""}, {"role": "user", "content": "abcdef"}]
        )
        == 64 + 2 + 64
    )
    parts = [{"type": "text", "text": "hi"}]
    assert (
        mw.weight([{"role": "user", "content": parts}])
        == mw.tokens(json.dumps(parts)) + 64
    )


def test_the_answer_keeps_a_quarter_between_256_and_1024():
    assert [mw.reserve(n) for n in (400, 1024, 2000, 4096, 4100, 10000)] == [
        256,
        256,
        500,
        1024,
        1024,
        1024,
    ]


# ── fit: the chat whole, or why not ──────────────────────────────────────────


def chat_file(tmp_path: Path, chat) -> str:
    f = tmp_path / "chat.json"
    f.write_text(json.dumps(chat), encoding="utf-8")
    return str(f)


def test_a_chat_that_fits_comes_back_whole(tmp_path):
    chat = [{"role": "system", "content": "Answer only from the passages."},
            {"role": "user", "content": "[1] Tomatoes want sun.\n\nQuestion: sun?"}]  # fmt: skip
    got = run(
        "fit",
        "--url",
        closed_port(),
        "--model",
        "m",
        "--ctx",
        "1024",
        "--chat",
        chat_file(tmp_path, chat),
    )
    assert got.returncode == 0, got.stderr
    doc = json.loads(got.stdout)
    assert doc["state"] == "populated" and doc["messages"] == chat
    assert doc["window"] == 1024 and doc["reserve"] == 256 and doc["room"] == 768
    assert doc["tokens"] == mw.weight(chat) and doc["from"] == "--ctx"


def test_a_chat_that_doesnt_fit_is_never_cut(tmp_path):
    chat = {"messages": [{"role": "user", "content": "x" * 3000}]}  # 1000 tokens + 64
    got = run(
        "fit",
        "--url",
        closed_port(),
        "--model",
        "qwen3:8b",
        "--ctx",
        "1300",
        "--chat",
        chat_file(tmp_path, chat),
    )
    assert got.returncode == 42
    doc = json.loads(got.stdout)
    assert doc["state"] == "empty" and "messages" not in doc
    assert doc["tokens"] == 1064 and doc["reserve"] == 325 and doc["window"] == 1300
    assert (
        "qwen3:8b's window holds 1300" in doc["why"]
        and "never a cut chat" in doc["why"]
    )


def test_the_edge_fits_and_one_token_more_does_not(tmp_path):
    chat = [
        {"role": "user", "content": "x" * (3 * (1024 - 256 - 64))}
    ]  # exactly the room
    f = chat_file(tmp_path, chat)
    assert (
        run(
            "fit", "--url", closed_port(), "--model", "m", "--ctx", "1024", "--chat", f
        ).returncode
        == 0
    )
    f = chat_file(tmp_path, [{"role": "user", "content": chat[0]["content"] + "x"}])
    assert (
        run(
            "fit", "--url", closed_port(), "--model", "m", "--ctx", "1024", "--chat", f
        ).returncode
        == 42
    )


def test_reserve_holds_back_what_it_is_told(tmp_path):
    f = chat_file(tmp_path, [{"role": "user", "content": "x" * 300}])  # 100 + 64
    args = ["fit", "--url", closed_port(), "--model", "m", "--ctx", "400", "--chat", f]
    assert run(*args).returncode == 42  # 164 + the 256 held back is 420, over 400
    held = run(*args, "--reserve", "200")  # 164 + 200 is 364
    assert held.returncode == 0 and json.loads(held.stdout)["room"] == 200


def test_fit_reads_the_window_from_the_server(server, tmp_path):
    url, routes, _ = server
    routes["/api/ps"] = {"models": [{"name": "m:latest", "context_length": 512}]}
    f = chat_file(
        tmp_path, [{"role": "user", "content": "x" * 900}]
    )  # 300 + 64, room 256
    got = run("fit", "--url", url, "--model", "m", "--chat", f)
    assert got.returncode == 42 and json.loads(got.stdout)["window"] == 512


def test_fit_with_no_window_said_is_unreachable(tmp_path):
    f = chat_file(tmp_path, [{"role": "user", "content": "hi"}])
    got = run("fit", "--url", closed_port(), "--model", "m", "--chat", f)
    assert got.returncode == 42
    assert json.loads(got.stdout)["state"] == "unreachable"


def test_fit_reads_standard_input():
    chat = [{"role": "user", "content": "hi"}]
    got = run(
        "fit",
        "--url",
        closed_port(),
        "--model",
        "m",
        "--ctx",
        "1024",
        "--chat",
        "-",
        stdin=json.dumps(chat),
    )
    assert got.returncode == 0 and json.loads(got.stdout)["messages"] == chat


@pytest.mark.parametrize("chat", ["not json", "[]", '{"messages": "hi"}', '[{"content": "no role"}]',
                                  '[{"role": "user"}]', '"a string"'])  # fmt: skip
def test_a_chat_that_isnt_one_is_refused(tmp_path, chat):
    f = tmp_path / "chat.json"
    f.write_text(chat, encoding="utf-8")
    got = run(
        "fit", "--url", closed_port(), "--model", "m", "--ctx", "1024", "--chat", str(f)
    )
    assert got.returncode == 2 and "holds no chat" in got.stderr


def test_a_missing_chat_file_is_refused(tmp_path):
    got = run(
        "fit",
        "--url",
        closed_port(),
        "--model",
        "m",
        "--ctx",
        "1024",
        "--chat",
        str(tmp_path / "gone.json"),
    )
    assert got.returncode == 2 and "holds no chat" in got.stderr


# ── the command line ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("argv", [
    [], ["ask"], ["window"], ["window", "--url", "http://127.0.0.1:9"],
    ["window", "--model", "m"], ["window", "--url", "http://127.0.0.1:9", "--model", "m", "--chat", "x"],
    ["window", "--url", "http://127.0.0.1:9", "--model", "m", "--model", "n"],
    ["window", "--url", "http://127.0.0.1:9", "--model", "m", "--ctx", "0"],
    ["window", "--url", "http://127.0.0.1:9", "--model", "m", "--ctx", "big"],
    ["window", "--url", "http://127.0.0.1:9", "--model", "m", "--stray", "more"],
    ["window", "--url", "http://127.0.0.1:9", "--model"],
    ["fit", "--url", "http://127.0.0.1:9", "--model", "m"],
    ["fit", "--url", "http://127.0.0.1:9", "--model", "m", "--chat", "-", "--reserve", "-1"],
])  # fmt: skip
def test_a_bad_command_line_is_refused_and_names_the_script(argv):
    got = run(*argv)
    assert got.returncode == 2 and "model_window.py" in got.stderr
