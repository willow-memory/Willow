"""things-ask: each word people marks to weigh is asked about, a line at a
time, by a model on this machine; only lines that agree on a person or a
thing reach the door, the sealed answer is what people reads, and nothing is
asked twice or off this machine. The model here is a stand-in server on
127.0.0.1, so nothing needs a real one."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
PEOPLE = HERE.parent / "people" / "people.py"
SCRIPT = HERE / "things_ask.py"
NOW = ["--now", "2026-12-08T00:00:00Z"]
spec = importlib.util.spec_from_file_location("things_ask", SCRIPT)
ta = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ta)

DIARY = (
    "Mom said the tuner rang.\nPat said she'd call.\nGrandma said to come Sunday.\n"
    "Hammers came for Mom's Weiler. Beautiful.\n31 Oct - Mags & Pat's Helen\n"
    "Walked Grandma's Biscuit. She pulled at every squirrel.\n"
    "Made Grandma's Biscuit for the bake sale.\n"
)


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def model(replies: dict[str, str]):
    """A stand-in model: the first reply whose key is in what it was sent."""
    asked: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            user = body["messages"][-1]["content"]
            assert (body["temperature"], body["seed"]) == (0, 7), "its own seed"
            asked.append(user)
            text = next((r for k, r in replies.items() if k in user), "")
            out = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/v1", asked


def box(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "diary.txt").write_text(DIARY)
    b = tmp_path / "box"
    run(str(KERNEL), "init", "--box", str(b), "--pile", str(pile), "--key",
        str(tmp_path / "k"), *NOW)  # fmt: skip
    return b


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run(str(SCRIPT))
    assert got.returncode == 2 and "things_ask.py" in got.stderr


def test_a_model_off_this_machine_is_refused_before_anything_is_sent(tmp_path):
    got = run(str(SCRIPT), "--box", str(box(tmp_path)), "--model", "m",
              "--url", "http://203.0.113.9:11434/v1")  # fmt: skip
    assert got.returncode == 2 and "isn't on this machine" in got.stderr


def test_what_the_model_says_is_read_as_a_person_a_thing_or_unsure():
    for said, word, kind in (
        ("Helen is a woman.", "Helen", "person"),
        ("Tom is Jo's friend.", "Tom", "person"),
        ("Helen is Pat's wife", "Helen", "person"),
        ("Weiler is a piano.", "Weiler", "thing"),
        ("Weiler is a person's home.", "Weiler", "thing"),
        ("**Biscuit is a dog.**", "Biscuit", "thing"),
        ("Biscuit is.", "Biscuit", "unsure"),
        ("A piano.", "Weiler", "thing"),
        ("Her husband.", "Tom", "person"),
        ("Weiler", "Weiler", "unsure"),
        ("Weiler is Helen.", "Weiler", "unsure"),
        ("Mom's", "Helen", "unsure"),
        ("", "Helen", "unsure"),
    ):
        assert ta.answer(said, word)[0] == kind, said


def test_only_the_lines_around_it_are_sent():
    passage = {"text": "one\ntwo\nHammers came for Mom's Weiler.\nfour\nfive\n"}
    assert ta.around(passage, "Hammers came for Mom's Weiler.") == (
        "two\nHammers came for Mom's Weiler.\nfour"
    )


def test_an_answer_lines_agree_on_waits_for_your_seal_and_people_reads_it(tmp_path):
    b = box(tmp_path)
    srv, url, asked = model({"Pat's Helen,": "Helen is Pat's wife.",
                             "Mom's Weiler,": "Weiler is a piano.",
                             'line "Walked': "Biscuit is her grandson.",
                             'line "Made': "Biscuit is a recipe."})  # fmt: skip
    try:
        got = run(str(SCRIPT), "--box", str(b), "--model", "m", "--url", url, *NOW)
        assert got.returncode == 42, got.stderr
        assert got.stdout.splitlines() == [
            "things-ask: populated, 2 suggestions of 3 words asked about, by m",
            "## suggested",
            "  diary.txt:4  Mom's Weiler: a thing, said diary.txt:4: Weiler is a piano."
            "  (waits on your seal)",
            "  diary.txt:5  Pat's Helen: a person, said diary.txt:5: Helen is Pat's wife."
            "  (waits on your seal)",
            "## not suggested",
            "  diary.txt:6  Grandma's Biscuit: its lines disagree, said diary.txt:6:"
            " Biscuit is her grandson.; diary.txt:7: Biscuit is a recipe.",
        ]
        assert len(asked) == 4, "a question a line"
        weiler = next(a for a in asked if "Mom's Weiler," in a)
        assert weiler.startswith("THIS IS YOUR QUESTION. What is Mom's Weiler")
        assert ":\nGrandma said to come Sunday.\nHammers came" in weiler
        assert "Mom said" not in weiler, "only the lines around it"
        props = {}
        for p in (b / "proposals").glob("*.json"):
            row = json.loads(p.read_text())
            props[row["path"]] = row
            assert len(row["cites"]) == 1
        assert {k: v["data"] for k, v in props.items()} == {
            "things/helen.txt": "Word: Helen\nIs: person\n",
            "things/weiler.txt": "Word: Weiler\nIs: thing\n",
        }
        assert re.fullmatch(
            rf"m at {re.escape(url)} \(temperature 0, seed 7\) read Pat's Helen as a"
            r" person: diary.txt:5: Helen is Pat's wife\.",
            props["things/helen.txt"]["claim"],
        )
        things = [str(PEOPLE), "--box", str(b), "--things"]
        assert "Helen (?)" in run(*things).stdout, "waiting, it counts for nothing"
        for p in (b / "proposals").glob("*.json"):
            subj = "proposal:" + p.stem
            assert run(str(KERNEL), "seal", "--box", str(b), subj).returncode == 0
        assert run(*things).stdout.splitlines()[:2] == [
            "  Grandma  Biscuit (?)",
            "  Mom      Weiler",
        ]
        again = run(str(SCRIPT), "--box", str(b), "--model", "m", "--url", url, *NOW)
        assert len(asked) == 6, "only Biscuit, with no suggestion standing, again"
        assert again.stdout.startswith("things-ask: populated, 0 suggestions of 1 word")
    finally:
        srv.shutdown()


def test_unsure_is_said_and_proposed_to_no_one(tmp_path):
    b = box(tmp_path)
    srv, url, _ = model({"Biscuit,": "Biscuit is.", "Weiler,": "Weiler is Helen."})
    try:
        got = run(str(SCRIPT), "--box", str(b), "--model", "m", "--url", url,
                  "--limit", "2", *NOW, "--json")  # fmt: skip
        doc = json.loads(got.stdout)
        assert doc["said"] == "0 suggestions of 2 words asked about, by m"
        whats = [r["what"] for g in doc["groups"] for r in g["rows"]]
        assert whats == [
            "Grandma's Biscuit: unsure, said diary.txt:6: Biscuit is.; diary.txt:7:"
            " Biscuit is.",
            "Mom's Weiler: unsure, said diary.txt:4: Weiler is Helen.",
        ]
        assert not (b / "proposals").exists() or not list((b / "proposals").glob("*"))
    finally:
        srv.shutdown()


def test_nothing_to_weigh_is_empty(tmp_path):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "a.txt").write_text("Mom said hi.\nMom's quilt is upstairs.\n")
    b = tmp_path / "box"
    run(str(KERNEL), "init", "--box", str(b), "--pile", str(pile), "--key",
        str(tmp_path / "k"), *NOW)  # fmt: skip
    got = run(str(SCRIPT), "--box", str(b), "--model", "m",
              "--url", "http://127.0.0.1:9/v1")  # fmt: skip
    assert (got.returncode, got.stdout.split(",")[0]) == (0, "things-ask: empty")


def test_a_model_that_doesnt_answer_is_unreachable(tmp_path):
    got = run(str(SCRIPT), "--box", str(box(tmp_path)), "--model", "m",
              "--url", "http://127.0.0.1:9/v1", *NOW)  # fmt: skip
    assert got.returncode == 42
    assert got.stdout.startswith(
        "things-ask: unreachable, http://127.0.0.1:9/v1 didn't answer"
    )
