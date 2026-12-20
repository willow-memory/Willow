"""local-model: openai-compatible's ask, held to this machine, finding the
server and its model when they aren't named."""

from __future__ import annotations

import importlib.util
import json
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPT = HERE / "local_model.py"
NOW = ["--now", "2026-11-02T00:00:00Z"]
_spec = importlib.util.spec_from_file_location("willow_local_model_under_test", SCRIPT)
lm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lm)


class Server:
    """A stand-in local server on 127.0.0.1: lists `offered`, says `reply`;
    a model in `fail` answers with that HTTP status instead, or, for "drop",
    closes the connection unanswered, or, for "junk", says what isn't JSON."""

    def __init__(self, offered=("gemma3:4b", "qwen3:8b"), listing=None):
        self.reply, self.sent, self.fail = "Lard, not butter [1].", [], {}
        self.windows: dict = {}  # a model's window, as Ollama's /api/ps says it
        server = self

        class Handler(BaseHTTPRequestHandler):
            def send(self, code: int, body: bytes):
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/api/ps" and server.windows:
                    loaded = [
                        {"name": m, "context_length": n}
                        for m, n in server.windows.items()
                    ]
                    return self.send(200, json.dumps({"models": loaded}).encode())
                if self.path != "/v1/models":
                    return self.send(404, b"")
                doc = (
                    listing
                    if listing is not None
                    else {
                        "data": [{"id": m} for m in offered]
                        + ["stray", {"name": "no id"}]
                    }
                )
                self.send(200, json.dumps(doc).encode())

            def do_POST(self):
                n = int(self.headers["Content-Length"])
                asked = json.loads(self.rfile.read(n))
                if self.path != "/v1/chat/completions":  # Ollama's /api/show, say
                    return self.send(404, b"")
                server.sent.append(asked)
                fail = server.fail.get(asked.get("model"))
                if fail == "drop":
                    self.close_connection = True
                    self.connection.shutdown(socket.SHUT_RDWR)
                    return
                if fail == "junk":
                    return self.send(200, b"<html>not json</html>")
                if fail is not None:
                    return self.send(fail, b"{}")
                self.send(
                    200,
                    json.dumps(
                        {"choices": [{"message": {"content": server.reply}}]}
                    ).encode(),
                )

            def log_message(self, *a):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture
def server():
    s = Server()
    yield s
    s.http.shutdown()


@pytest.fixture
def box(tmp_path):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "recipes.txt").write_text(
        "Biscochitos: lard, not butter, and anise seed.\n"
    )
    b = tmp_path / "box"
    subprocess.run([sys.executable, str(ROOT / "kernel.py"), "init", "--box", str(b),
                    "--pile", str(pile), "--key", str(tmp_path / "key"), *NOW],
                   check=True, capture_output=True)  # fmt: skip
    return b


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, argv)],
                          capture_output=True, text=True, encoding="utf-8")  # fmt: skip


def kinds(box: Path) -> list[str]:
    return [
        json.loads(line)["kind"]
        for line in (box / "record.jsonl").read_text().splitlines()
    ]


def test_servers_says_what_runs_and_what_it_offers(server):
    closed = "http://127.0.0.1:9/v1"
    got = run("servers", "--url", server.url, "--url", closed)
    assert got.returncode == 0, got.stderr
    assert got.stdout == (
        f"given          {server.url}  gemma3:4b, qwen3:8b\n"
        f"given          {closed}  not running\n"
    )
    got = run("servers", "--url", closed)
    assert got.returncode == 42


def test_a_server_offering_nothing_or_answering_nonsense(tmp_path):
    empty, odd, flat = (
        Server(offered=()),
        Server(listing={"models": []}),
        Server(listing=[1]),
    )
    try:
        got = run("servers", "--url", empty.url, "--url", odd.url, "--url", flat.url)
        assert got.stdout.splitlines() == [
            f"given          {empty.url}  offers no model",
            f"given          {odd.url}  not running",
            f"given          {flat.url}  not running",
        ]
    finally:
        for s in (empty, odd, flat):
            s.http.shutdown()


def test_ask_takes_the_first_model_the_server_offers(box, server):
    got = run(
        "ask", "--box", box, "--url", server.url, *NOW, "what goes in biscochitos"
    )
    assert got.returncode == 0, got.stdout + got.stderr
    assert got.stdout.startswith("Lard, not butter [1].\n")
    assert server.sent[0]["model"] == "gemma3:4b"
    assert kinds(box)[-2:] == ["bite", "proposal"]


def test_ask_uses_the_model_named(box, server):
    got = run("ask", "--box", box, "--url", server.url, "--model", "qwen3:8b", *NOW,
              "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 0 and server.sent[0]["model"] == "qwen3:8b"


def test_a_named_model_is_asked_where_no_list_answers(box, server):
    bare = Server(listing={"nope": 1})
    try:
        got = run(
            "ask",
            "--box",
            box,
            "--url",
            bare.url,
            "--model",
            "m",
            *NOW,
            "what goes in biscochitos",
        )
        assert got.returncode == 0 and bare.sent[0]["model"] == "m"
        got = run(
            "ask", "--box", box, "--url", bare.url, *NOW, "what goes in biscochitos"
        )
        assert got.returncode == 42
        assert (
            got.stdout == f"no local model server is running (looked at {bare.url})\n"
        )
    finally:
        bare.http.shutdown()


def test_a_server_offering_no_model_is_refused_unless_one_is_named(box):
    empty = Server(offered=())
    try:
        got = run(
            "ask", "--box", box, "--url", empty.url, *NOW, "what goes in biscochitos"
        )
        assert got.returncode == 2 and "offers no model" in got.stderr
        assert kinds(box) == ["boot"], "nothing bitten before the refusal"
    finally:
        empty.http.shutdown()


def closed_port() -> int:
    """A port on 127.0.0.1 just bound and closed, so nothing listens there."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_the_usual_ports_in_the_order_they_are_tried():
    assert lm.known([]) == [
        ("ollama", "http://127.0.0.1:11434/v1"),
        ("lm-studio", "http://127.0.0.1:1234/v1"),
        ("llama.cpp", "http://127.0.0.1:8080/v1"),
        ("vllm", "http://127.0.0.1:8000/v1"),
        ("koboldcpp", "http://127.0.0.1:5001/v1"),
        ("jan", "http://127.0.0.1:1337/v1"),
        ("gpt4all", "http://127.0.0.1:4891/v1"),
    ]


def test_no_server_running_on_the_usual_ports_is_42(box, monkeypatch, capsys):
    """With no --url, the usual ports are tried; here they are ports nothing
    listens on, whatever runs on this machine, so no question is ever sent."""
    names = [name for name, _ in lm.KNOWN]
    usual = tuple((name, closed_port()) for name in names)
    monkeypatch.setattr(lm, "KNOWN", usual)
    urls = [f"http://127.0.0.1:{port}/v1" for _, port in usual]
    assert lm.main(["ask", "--box", str(box), *NOW, "what goes in biscochitos"]) == 42
    assert capsys.readouterr().out == (
        f"no local model server is running (looked at {', '.join(urls)})\n"
    )
    assert kinds(box) == ["boot"]
    assert lm.main(["servers"]) == 42
    assert capsys.readouterr().out == "".join(
        f"{name:<14} {url}  not running\n" for name, url in zip(names, urls)
    )


def test_ask_tries_each_url_in_turn(box, server):
    closed = "http://127.0.0.1:9/v1"
    got = run(
        "ask",
        "--box",
        box,
        "--url",
        closed,
        "--url",
        server.url,
        *NOW,
        "what goes in biscochitos",
    )
    assert got.returncode == 0, got.stdout + got.stderr
    assert server.sent[0]["model"] == "gemma3:4b"
    got = run("ask", "--box", box, "--url", closed, "--url", closed, "--model", "m", *NOW,
              "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 42
    assert (
        got.stdout
        == f"no local model server is running (looked at {closed}, {closed})\n"
    )


@pytest.mark.parametrize(
    "url", ["http://example.org/v1", "http://10.0.0.2:8080/v1", "x"]
)
def test_a_url_off_this_machine_is_refused_before_anything_is_sent(url, box):
    got = run(
        "ask",
        "--box",
        box,
        "--url",
        url,
        "--model",
        "m",
        *NOW,
        "what goes in biscochitos",
    )
    assert got.returncode == 2 and "not on this machine" in got.stderr
    assert kinds(box) == ["boot"]
    got = run("servers", "--url", url)
    assert got.returncode == 2 and "not on this machine" in got.stderr


def test_localhost_and_ipv6_loopback_are_this_machine(box):
    for url in ("http://localhost:9/v1", "http://[::1]:9/v1"):
        got = run("ask", "--box", box, "--url", url, *NOW, "what goes in biscochitos")
        assert got.returncode == 42 and got.stdout.startswith(
            "no local model server"
        ), url


def test_a_bad_command_line_is_refused(box, server):
    for argv in ([], ["talk"], ["servers", "stray"], ["servers", "--url"],
                 ["ask", "--box", box], ["ask", "--box", box, "--url", "", "q"],
                 ["ask", "--box", box, "--model", "a", "--model", "a", "q"],
                 ["ask", "--box", box, "q", "more"]):  # fmt: skip
        got = run(*argv)
        assert got.returncode == 2 and "local_model.py" in got.stderr, argv
    assert server.sent == []


def test_system_and_reasoning_go_to_openai_compatibles_ask(box, server, tmp_path):
    voice = tmp_path / "voice.txt"
    voice.write_text("Speak softly.\n")
    got = run("ask", "--box", box, "--url", server.url, "--system", voice,
              "--reasoning", "none", *NOW, "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 0, got.stdout + got.stderr
    (body,) = server.sent
    assert body["reasoning_effort"] == "none"
    assert body["messages"][0]["content"].startswith("Speak softly.\n\nAnswer only")
    got = run(
        "ask", "--box", box, "--url", server.url, *NOW, "what goes in biscochitos"
    )
    assert got.returncode == 0
    assert "reasoning_effort" not in server.sent[1]


def test_a_reasoning_effort_not_on_the_list_is_refused_before_any_server(box, server):
    got = run("ask", "--box", box, "--url", server.url, "--reasoning", "max", *NOW,
              "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 2 and "local_model.py" in got.stderr
    assert server.sent == [] and kinds(box) == ["boot"]


# ── the ladder: --model more than once ───────────────────────────────────────


def ladder_run(box, *argv):
    return run("ask", "--box", box, *argv, *NOW, "what goes in biscochitos")


def claims(box: Path) -> list[str]:
    rows = [json.loads(x) for x in (box / "record.jsonl").read_text().splitlines()]
    subjects = [
        r["subject"] for r in rows if r["kind"] == "proposal" and "subject" in r
    ]
    return [
        json.loads((box / "proposals" / f"{s[9:]}.json").read_text())["claim"]
        for s in subjects
    ]


@pytest.mark.parametrize("status", [429, 408, 413, 500, 502, 503, 504, 529])
def test_a_failure_that_passes_steps_to_the_next_model(box, server, status):
    server.fail["qwen3:8b"] = status
    bites = kinds(box).count("bite")
    got = ladder_run(
        box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b"
    )
    assert got.returncode == 0, got.stdout + got.stderr
    why = lm.STEP_STATUS[status]
    assert got.stdout.startswith(
        f"stepped: qwen3:8b at {server.url} {why}; asking gemma3:4b\nLard"
    )
    assert [s["model"] for s in server.sent] == ["qwen3:8b", "gemma3:4b"]
    assert kinds(box).count("bite") == bites + 1  # the bite is made once
    assert "gemma3:4b" in claims(box)[-1] and "qwen3:8b" not in claims(box)[-1]


@pytest.mark.parametrize("fail", [400, 404, 401, "junk"])
def test_a_failure_of_the_ask_itself_stops_the_ladder(box, server, fail):
    server.fail["qwen3:8b"] = fail
    got = ladder_run(
        box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b"
    )
    said = (  # a server that answered no is said as refusing, by its status
        f"refused by the server: {server.url} said {fail}"
        if isinstance(fail, int)
        else f"unreachable: {server.url}"
    )
    assert got.returncode == 42 and got.stdout.startswith(said)
    assert "stepped" not in got.stdout
    assert [s["model"] for s in server.sent] == ["qwen3:8b"]
    assert "proposal" not in kinds(box)


def test_a_server_gone_mid_ask_steps(box, server):
    server.fail["qwen3:8b"] = "drop"
    got = ladder_run(
        box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b"
    )
    assert got.returncode == 0, got.stdout + got.stderr
    assert got.stdout.startswith(
        f"stepped: qwen3:8b at {server.url} gone; asking gemma3:4b\n"
    )


def test_every_model_failing_ends_on_the_last_ones_word(box, server):
    server.fail.update({"qwen3:8b": 503, "gemma3:4b": 429})
    got = ladder_run(
        box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b"
    )
    assert got.returncode == 42
    assert got.stdout == (f"stepped: qwen3:8b at {server.url} overloaded; asking gemma3:4b\n"
                          f"refused by the server: {server.url} said 429\n")  # fmt: skip
    assert "proposal" not in kinds(box)


def test_each_model_is_asked_on_the_first_server_that_lists_it(box):
    one, two = Server(offered=("gemma3:4b",)), Server(offered=("qwen3:8b", "llama3:8b"))
    try:
        one.fail["gemma3:4b"] = 503
        got = ladder_run(box, "--url", one.url, "--url", two.url, "--model", "gemma3:4b",
                         "--model", "mistral:7b", "--model", "llama3:8b")  # fmt: skip
        assert got.returncode == 0, got.stdout + got.stderr
        assert got.stdout.startswith(
            "skipped: mistral:7b, no server here lists it\n"
            f"stepped: gemma3:4b at {one.url} overloaded; asking llama3:8b\n"
        )
        assert [s["model"] for s in one.sent] == ["gemma3:4b"]
        assert [s["model"] for s in two.sent] == ["llama3:8b"]
        assert f"at {two.url}" in claims(box)[-1]
    finally:
        one.http.shutdown()
        two.http.shutdown()


def test_a_ladder_no_server_lists_is_42(box, server):
    other = Server(offered=("phi3",))
    try:
        got = ladder_run(
            box, "--url", server.url, "--url", other.url, "--model", "a", "--model", "b"
        )
        assert got.returncode == 42
        assert got.stdout == ("skipped: a, no server here lists it\nskipped: b, no server here lists it\n"
                              "no server here lists any of those models\n")  # fmt: skip
        assert server.sent == other.sent == []
    finally:
        other.http.shutdown()


def test_one_server_named_asks_every_model_on_it(box, server):
    server.fail["not-listed"] = 503
    got = ladder_run(
        box, "--url", server.url, "--model", "not-listed", "--model", "qwen3:8b"
    )
    assert got.returncode == 0, got.stdout + got.stderr
    assert [s["model"] for s in server.sent] == ["not-listed", "qwen3:8b"]


def test_the_ladder_carries_the_reasoning_to_each_model(box, server):
    server.fail["qwen3:8b"] = 503
    got = ladder_run(box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b",
                     "--reasoning", "none")  # fmt: skip
    assert got.returncode == 0
    assert [s.get("reasoning_effort") for s in server.sent] == ["none", "none"]


def test_what_passes_and_what_does_not():
    import http.client
    import urllib.error

    def http_error(code):
        return urllib.error.HTTPError("u", code, "x", None, None)

    assert lm.passing(http_error(429)) == "rate limited"
    assert lm.passing(http_error(529)) == "overloaded"
    assert lm.passing(http_error(400)) is None and lm.passing(http_error(404)) is None
    assert lm.passing(TimeoutError()) == "timed out"
    assert lm.passing(urllib.error.URLError(TimeoutError())) == "timed out"
    assert lm.passing(urllib.error.URLError("refused")) == "gone"
    assert lm.passing(ConnectionResetError()) == "gone"
    assert lm.passing(http.client.RemoteDisconnected()) == "gone"
    assert lm.passing(ValueError("not json")) is None
    assert lm.passing(KeyError("choices")) is None


# ── the window: a chat no model can hold is sent to none ─────────────────────


def test_a_model_too_small_for_the_chat_is_stepped_past_unasked(box, server):
    server.windows = {"qwen3:8b": 300, "gemma3:4b": 8192}
    got = ladder_run(
        box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b"
    )
    assert got.returncode == 0, got.stdout + got.stderr
    first = got.stdout.splitlines()[0]
    assert first.startswith(
        f"stepped: qwen3:8b at {server.url} too small for this chat (about "
    )
    assert first.endswith(
        "its window holds 300, 256 of them kept for the answer); asking gemma3:4b"
    )
    assert [s["model"] for s in server.sent] == ["gemma3:4b"]
    assert "gemma3:4b" in claims(box)[-1]
    assert got.stderr == ""


def test_a_chat_the_last_model_cant_hold_is_sent_to_none(box, server):
    server.windows = {"qwen3:8b": 300, "gemma3:4b": 310}
    bites = kinds(box).count("bite")
    got = ladder_run(
        box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b"
    )
    assert got.returncode == 42
    last = got.stdout.splitlines()[-1]
    assert last.startswith(
        f"not asked: gemma3:4b at {server.url} is too small for this chat"
    )
    assert last.endswith("; ask about less, never a cut chat")
    assert server.sent == []
    assert kinds(box).count("bite") == bites + 1 and "proposal" not in kinds(box)


def test_one_model_too_small_is_sent_nothing(box, server):
    server.windows = {"gemma3:4b": 300}
    got = run("ask", "--box", box, "--url", server.url, "--model", "gemma3:4b", *NOW,
              "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 42 and got.stdout.startswith("not asked: gemma3:4b")
    assert server.sent == []


def test_a_window_nobody_says_is_said_and_asked_without_weighing(box, server):
    got = run("ask", "--box", box, "--url", server.url, "--model", "gemma3:4b", *NOW,
              "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 0, got.stdout + got.stderr
    assert got.stderr.startswith(
        f"window: nothing at {server.url[:-3]} says the window gemma3:4b"
    )
    assert got.stderr.endswith("; asked without weighing\n")
    assert [s["model"] for s in server.sent] == ["gemma3:4b"]


def test_ctx_says_the_window_and_nothing_is_asked_of_the_server(box, server):
    server.windows = {"gemma3:4b": 8192}
    got = run("ask", "--box", box, "--url", server.url, "--model", "gemma3:4b", "--ctx",
              "300", *NOW, "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 42 and "its window holds 300" in got.stdout
    assert server.sent == []
    got = run("ask", "--box", box, "--url", server.url, "--model", "gemma3:4b", "--ctx",
              "8192", *NOW, "what goes in biscochitos")  # fmt: skip
    assert got.returncode == 0 and got.stderr == ""


@pytest.mark.parametrize("ctx", [["0"], ["-5"], ["x"], ["4096", "--ctx", "8192"], []])
def test_a_bad_ctx_is_refused(box, server, ctx):
    got = run(
        "ask", "--box", box, "--url", server.url, "--ctx", *ctx, *NOW, "biscochitos"
    )
    assert got.returncode == 2 and got.stderr.startswith("usage:")
    assert server.sent == [] and kinds(box) == ["boot"]


def test_room_holds_the_answers_share_to_the_token():
    chat = [{"role": "user", "content": "x" * 300}]
    exact = (
        lm.mw.weight(chat) + 256
    )  # a small window keeps 256, the least, for the answer
    assert lm.mw.reserve(exact) == 256
    assert lm.room("u", "m", chat, ctx=exact) is None
    assert lm.room("u", "m", chat, ctx=exact - 1).startswith("too small for this chat")
    assert lm.room("u", "m", chat, ctx=8192) is None


def test_checked_goes_to_every_model_on_the_ladder(box, server):
    server.fail["qwen3:8b"] = 503
    server.reply = json.dumps(
        {"answer": "Lard, not butter, and anise seed.", "cites": [1]}
    )
    got = ladder_run(box, "--url", server.url, "--model", "qwen3:8b", "--model", "gemma3:4b",
                     "--checked")  # fmt: skip
    assert got.returncode == 0, got.stdout + got.stderr
    assert [s["response_format"]["type"] for s in server.sent] == ["json_schema"] * 2
    assert got.stdout.splitlines()[1] == "Lard, not butter, and anise seed. [1]"
    assert claims(box)[-1].endswith("held to them by sentence-check")
    assert "gemma3:4b" in claims(box)[-1]


def test_the_line_is_openai_compatibles_own():
    """local-model draws the line where openai-compatible draws it: the
    function itself, so the two can't part."""
    assert lm.on_this_machine is lm.oc.on_this_machine
