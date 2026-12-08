"""browse: a page on 127.0.0.1 that asks with the kernel's bite and approves
with its seal, reachable only with this start's secret, from this machine's
own address, never framed, and running no script but its own one file."""

from __future__ import annotations

import http.client
import importlib.util
import json
import re
import shlex
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlencode

import pytest

HERE = Path(__file__).resolve().parent
#: the front page's summary is digest's; without it the page says so
DIGEST = (HERE.parent / "digest").is_dir()
NO_DIGEST = "The digest add-on isn't here, so there's no summary."
KERNEL = HERE.parents[2] / "kernel.py"
spec = importlib.util.spec_from_file_location("browse", HERE / "browse.py")
br = importlib.util.module_from_spec(spec)
spec.loader.exec_module(br)
NOW = ["--now", "2026-10-24T00:00:00Z"]


def k(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *argv], capture_output=True, text=True
    )


def make_box(tmp_path: Path) -> Path:
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "dentist.txt").write_text(
        "The dentist is on Tuesday at 3pm. <b>Bring</b> the card.\n"
    )
    (pile / "termin.txt").write_text("Der Termin beim Zahnarzt ist am Dienstag.\n")
    b = tmp_path / "box"
    assert k("init", "--box", str(b), "--pile", str(pile), "--key", str(tmp_path / "key"), *NOW).returncode == 0  # fmt: skip
    return b


class Open:
    """A running browse for one box, and a client that holds its cookie."""

    def __init__(self, box: Path, lang: str | None = None):
        self.willow = br.Willow(box, lang)
        self.server = br.serve(self.willow)
        self.port = self.server.server_address[1]
        self.host = f"127.0.0.1:{self.port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.cookie = ""

    def req(self, method, path, form=None, headers=None, cookie=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        hdrs = {"Host": self.host, **(headers or {})}
        if cookie and self.cookie:
            hdrs["Cookie"] = self.cookie
        body = None
        if form is not None:
            body = urlencode(form)
            hdrs["Content-Type"] = "application/x-www-form-urlencoded"
        conn.request(method, path, body=body, headers=hdrs)
        r = conn.getresponse()
        text = r.read().decode()
        conn.close()
        return r, text

    def start(self):
        r, text = self.req("GET", f"/start?key={self.willow.token}", cookie=False)
        # a page that moves on itself, not a redirect: a phone's link from
        # another app is a cross-site start, and the cookie stays off a redirect
        assert r.status == 200 and r.getheader("Location") is None
        assert '<meta http-equiv=refresh content="0;url=/">' in text
        self.cookie = r.getheader("Set-Cookie").split(";")[0]
        return r

    def post(self, path, **form):
        return self.req("POST", path, {"token": self.willow.token, **form})

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def site(tmp_path):
    s = Open(make_box(tmp_path))
    yield s
    s.close()


def test_the_link_hands_over_a_cookie_no_other_site_can_send(site):
    r = site.start()
    cookie = r.getheader("Set-Cookie")
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie and "Path=/" in cookie
    r, text = site.req("GET", "/")
    assert r.status == 200 and "Ask your folder" in text
    assert ("Nothing is waiting" in text) == DIGEST and (NO_DIGEST in text) != DIGEST


def test_without_this_starts_secret_nothing_answers(site):
    for path in ("/", "/waiting", "/nope"):
        r, text = site.req("GET", path)
        assert r.status == 403 and "link browse.py printed" in text
    r, _ = site.req("GET", "/start?key=wrong", cookie=False)
    assert r.status == 403 and r.getheader("Set-Cookie") is None
    site.cookie = "willow=" + "x" * 43
    assert site.req("GET", "/")[0].status == 403


def test_a_page_reached_by_another_name_is_refused(site):
    site.start()
    for host in (
        "evil.example:%d" % site.port,
        "127.0.0.1",
        "localhost.evil:%d" % site.port,
    ):
        r, _ = site.req("GET", "/", headers={"Host": host})
        assert r.status == 403
    r, _ = site.req(
        "GET",
        f"/start?key={site.willow.token}",
        headers={"Host": "evil.example"},
        cookie=False,
    )
    assert r.status == 403 and r.getheader("Set-Cookie") is None
    assert (
        site.req("GET", "/", headers={"Host": f"localhost:{site.port}"})[0].status
        == 200
    )


def test_a_form_from_anywhere_else_is_refused(site):
    site.start()
    r, _ = site.req("POST", "/ask", {"q": "dentist"})  # no token in the form
    assert r.status == 403
    for origin in ("https://evil.example", "null"):  # null: a sandboxed frame's
        r, _ = site.req(
            "POST",
            "/ask",
            {"token": site.willow.token, "q": "dentist"},
            headers={"Origin": origin},
        )
        assert r.status == 403
    r, _ = site.req(
        "POST",
        "/ask",
        {"token": site.willow.token, "q": "dentist"},
        headers={"Origin": f"http://127.0.0.1:{site.port}"},
    )
    assert r.status == 200
    site.cookie = ""
    r, _ = site.req("POST", "/ask", {"token": site.willow.token, "q": "dentist"})
    assert r.status == 403  # the form's token alone isn't enough


def test_every_page_forbids_framing_outside_scripts_and_caching(site):
    site.start()
    for r, text in (
        site.req("GET", "/"),
        site.req("GET", "/nope"),
        site.req("GET", "/", cookie=False),
        site.req("GET", "/page.js"),
        site.req("GET", "/place?at=dentist.txt:1&part=1"),
    ):
        csp = r.getheader("Content-Security-Policy")
        assert "frame-ancestors 'none'" in csp
        assert "default-src 'none'" in csp
        # one script, the page's own file: none from elsewhere, none written
        # into a page, so a line of a file that reads as script never runs
        assert "script-src 'self';" in csp and "connect-src 'self';" in csp
        assert csp.count("unsafe-inline") == 1 and "style-src 'unsafe-inline'" in csp
        assert "unsafe-eval" not in csp
        assert not re.search(r"<script(?![^>]* src=\"/page\.js\")", text)
        assert not re.search(r"\son\w+=", text), "no handler written into a page"
        assert r.getheader("X-Frame-Options") == "DENY"
        assert r.getheader("Cache-Control") == "no-store"
        assert r.getheader("Referrer-Policy") == "same-origin"


def test_asking_shows_each_passage_with_its_file_and_line_escaped(site):
    site.start()
    r, text = site.post("/ask", q="when is the dentist")
    assert r.status == 200 and "Your files say" in text
    assert (
        "dentist.txt:1" in text
        and "&lt;b&gt;Bring&lt;/b&gt;" in text
        and "<b>Bring" not in text
    )
    rows = (site.willow.box / "record.jsonl").read_text().splitlines()
    assert (
        json.loads(rows[-1])["kind"] == "bite"
    )  # the kernel's own bite, on the record


def test_nothing_found_is_said_with_where_to_look(site):
    site.start()
    r, text = site.post("/ask", q="passport renewal office")
    assert "Nothing in your folder holds that" in text
    r, text = site.post("/ask", q="the and of")
    assert "name the thing you mean" in text


def test_a_suggestion_waits_with_its_sources_and_a_click_approves_it(site, tmp_path):
    b = site.willow.box
    served = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)[
        "served"
    ]
    row = {
        "path": "dentist.md",
        "data": "Tuesday at 3pm",
        "cites": [served[0]["id"]],
        "claim": "the dentist note",
    }
    (tmp_path / "s.jsonl").write_text(json.dumps(row) + "\n")
    assert (
        k(
            "propose", "--box", str(b), "--file", str(tmp_path / "s.jsonl"), *NOW
        ).returncode
        == 42
    )
    site.start()
    front = site.req("GET", "/")[1]
    assert ("1 suggestion waiting" in front) == DIGEST and (
        NO_DIGEST in front
    ) != DIGEST
    r, text = site.req("GET", "/waiting")
    assert r.status == 200 and (
        "Tuesday at 3pm" in text
        and "the dentist note" in text
        and "dentist.txt:1" in text
    )
    subject = text.split('name=subject value="')[1].split('"')[0]
    r, text = site.post("/approve", subject=subject)
    assert r.status == 200 and "Approved" in text
    seal = json.loads((b / "record.jsonl").read_text().splitlines()[-1])
    assert (
        seal["kind"] == "seal" and seal["who"] == "human" and seal["subject"] == subject
    )
    assert k("verify", "--box", str(b)).returncode == 0
    r, text = site.post("/ask", q="when is the dentist")
    assert "You approved this answer" in text and "Tuesday at 3pm" in text
    assert "Nothing is waiting" in site.req("GET", "/waiting")[1]
    r, text = site.post("/approve", subject="proposal:" + "0" * 64)
    assert "Not approved" in text and "not a proposal in this box" in text


def test_with_a_language_its_common_words_are_left_out(tmp_path):
    if not (
        HERE.parent / "words-de"
    ).is_dir():  # a copy without German: said, not guessed
        with pytest.raises(ValueError, match="the words-de add-on isn't here"):
            br.Willow(make_box(tmp_path), "de")
        return
    s = Open(make_box(tmp_path), "de")
    try:
        s.start()
        r, text = s.post("/ask", q="Wann ist der Termin beim Zahnarzt?")
        assert "termin.txt:1" in text and "dentist.txt" not in text
    finally:
        s.close()
    with pytest.raises(ValueError):
        br.Willow(s.willow.box, "xx")


def test_the_launcher_starts_browse_over_the_box_on_each_system(tmp_path, capsys):
    (tmp_path / "with space").mkdir()
    b = make_box(tmp_path / "with space")
    files = {system: text for system, _, text in br.launchers(b, "/usr/bin/python3")}
    mac = shlex.split(files["macOS"].splitlines()[1][len("exec ") :])
    assert mac == ["/usr/bin/python3", str(br.HERE), "--box", str(b.resolve())]
    assert files["macOS"].startswith("#!/bin/sh\n")
    assert (
        files["Windows"].startswith("@echo off\r\n")
        and f'"{b.resolve()}"' in files["Windows"]
    )
    assert "Exec=" in files["Linux"] and "Terminal=true" in files["Linux"]
    before = sorted(p.name for p in b.iterdir())
    assert br.main(["launcher", "--box", str(b)]) == 0
    out = capsys.readouterr().out
    assert out.count("save as") == 3 and sorted(p.name for p in b.iterdir()) == before


def test_a_bad_command_line_or_box_is_refused(tmp_path, capsys):
    b = make_box(tmp_path)
    for argv in (
        [],
        ["--box"],
        ["--box", str(b), "--port", "x"],
        ["--box", str(b), "--port", "70000"],
        ["--box", str(b), "--lang", "xx"],
        ["--box", str(b), "more"],
        ["launcher"],
        ["launcher", "--box"],
    ):
        assert br.main(argv) == 2, argv
    assert br.main(["--box", str(tmp_path)]) == 2
    assert br.main(["launcher", "--box", str(tmp_path)]) == 2
    assert "not a kernel box" in capsys.readouterr().err


def test_a_port_already_taken_is_refused(tmp_path, capsys):
    s = Open(make_box(tmp_path))
    try:
        assert (
            br.main(["--box", str(s.willow.box), "--port", str(s.port), "--no-open"])
            == 2
        )
        assert "refused" in capsys.readouterr().err
    finally:
        s.close()


def test_a_suggestion_you_declined_no_longer_waits(site, tmp_path):
    b = site.willow.box
    served = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)[
        "served"
    ]
    row = {
        "path": "dentist.md",
        "data": "Monday",
        "cites": [served[0]["id"]],
        "claim": "a guess",
    }
    (tmp_path / "s.jsonl").write_text(json.dumps(row) + "\n")
    k("propose", "--box", str(b), "--file", str(tmp_path / "s.jsonl"), *NOW)
    subject = next(r["subject"] for r in map(json.loads, (b / "record.jsonl").read_text().splitlines())
                   if r.get("verdict") == "pass")  # fmt: skip
    assert k("decline", "--box", str(b), subject, *NOW).returncode == 0
    site.start()
    assert "Nothing is waiting for your approval." in site.req("GET", "/waiting")[1]


# ── a card a person can read ─────────────────────────────────────────────────
CHOICE = {
    "card": {
        "line": "Commit messages as a dated pile.",
        "name": "git-history",
        "sha256": "d3" * 32,
    },
    "chose": "git-history",
    "decision_type": "willow-repos",
    "over": ["code-comments", "codebase-memory"],
    "why": "it is the only one with dates",
    "word": "repos",
}
STACK = "# read my repos\n\n## for “read my repos”\n- git-history -- mirror --from {box} --to {tmp}/gh\n- export -- --box {box}\n"


def prop(data: str, claim: str = "the claim") -> dict:
    return {"path": "p.md", "data": data, "cites": [], "claim": claim}


def test_rich_escapes_first_then_marks_bold_lists_and_headings():
    got = br.rich(
        "# A <b>title</b>\n**bold** and <i>not</i>\nsame line\n\n- one\n- two & more\nafter"
    )
    assert got == (
        "<p class=said><strong>A &lt;b&gt;title&lt;/b&gt;</strong></p>"
        "<p class=said><strong>bold</strong> and &lt;i&gt;not&lt;/i&gt; same line</p>"
        "<ul><li>one</li><li>two &amp; more</li></ul>"
        "<p class=said>after</p>"
    )
    assert br.rich("") == ""
    assert br.rich("text\n- item") == "<p class=said>text</p><ul><li>item</li></ul>"
    assert br.rich("a ** b") == "<p class=said>a ** b</p>"


def test_names_are_listed_as_a_person_lists_them():
    assert br.listed([]) == ""
    assert br.listed(["a"]) == "a"
    assert br.listed(["a", "b"]) == "a or b"
    assert br.listed(["a", "b", 3]) == "a, b or 3"


def test_a_choice_reads_as_a_sentence_with_its_own_reason():
    kind, head, body, why = br.reading(prop(json.dumps(CHOICE)))
    assert kind == "choice"
    assert head == "For “repos”, use git-history"
    assert body == (
        "<p>Not code-comments or codebase-memory.</p>"
        "<p class=muted>git-history: Commit messages as a dated pile.</p>"
    )
    assert why == "it is the only one with dates"
    bare = {"chose": "<a>", "word": "<w>", "over": []}
    assert br.reading(prop(json.dumps(bare), "its <claim>")) == (
        "choice",
        "For “&lt;w&gt;”, use &lt;a&gt;",
        "",
        "its &lt;claim&gt;",
    )
    assert br.reading(prop(json.dumps({**bare, "why": ""}), "c"))[3] == "c"
    assert br.reading(prop(json.dumps({**bare, "card": {"line": 3}})))[2] == ""


def test_only_the_shape_of_a_choice_is_read_as_one():
    for not_one in (
        ["chose"],
        {"chose": "a", "word": "w"},
        {"chose": "a", "over": []},
        {"word": "w", "over": []},
        {"chose": 1, "word": "w", "over": []},
        {"chose": "a", "word": 2, "over": []},
        {"chose": "a", "word": "w", "over": "b"},
    ):
        kind, head, body, _ = br.reading(prop(json.dumps(not_one)))
        assert (kind, head) == ("answer", "") and body.startswith("<p class=said>")


def test_a_stack_reads_as_its_title_and_steps():
    kind, head, body, why = br.reading(prop("\n" + STACK, "a <stack>"))
    assert (kind, head, why) == ("stack", "read my repos", "a &lt;stack&gt;")
    assert body == (
        "<ul><li>git-history -- mirror --from {box} --to {tmp}/gh</li>"
        "<li>export -- --box {box}</li></ul>"
    )
    assert br.reading(prop("# a title\n- no steps here"))[0] == "answer"
    assert br.reading(prop("- step -- --box {box}"))[0] == "answer"


def test_the_waiting_page_says_each_suggestion_in_words(site, tmp_path):
    b = site.willow.box
    rows = [
        {
            "path": "forge/decisions/willow-repos.json",
            "data": json.dumps(CHOICE),
            "cites": [],
            "claim": "for repos",
        },
        {"path": "forge/stack.md", "data": STACK, "cites": [], "claim": "a stack"},
    ]
    served = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)[
        "served"
    ]
    rows.append(
        {
            "path": "dentist.md",
            "data": "**Tuesday** at 3pm",
            "cites": [served[0]["id"]],
            "claim": "the note",
        }
    )
    (tmp_path / "s.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert (
        k(
            "propose", "--box", str(b), "--file", str(tmp_path / "s.jsonl"), *NOW
        ).returncode
        == 42
    )
    site.start()
    text = site.req("GET", "/waiting")[1]
    assert "<strong>3 waiting.</strong>" in text
    one, two, three = text.split("<div class=card><p class=kick>")[1:]
    assert one.startswith(
        "A suggested choice <span class=pill>forge/decisions/willow-repos.json</span>"
    )
    assert "<h2>For “repos”, use git-history</h2>" in one
    assert "It cites nothing from your folder." in one and "It cites 0" not in one
    assert "<button>Approve this choice</button>" in one
    # what the seal signs is still there to read, escaped and folded away
    assert "Exactly what you'd be approving</summary><pre>{&quot;card&quot;" in one
    assert "proposal:" in one.split("</pre>")[1].split("</details>")[0]
    assert (
        "<h2>read my repos</h2>" in two and "<button>Approve this stack</button>" in two
    )
    assert "<h2>" not in three and "<strong>Tuesday</strong> at 3pm" in three
    assert "<summary>It cites 1 passage of your folder</summary>" in three
    assert "dentist.txt:1" in three and "<button>Approve this answer</button>" in three
    subject = two.split('name=subject value="')[1].split('"')[0]
    assert "Approved" in site.post("/approve", subject=subject)[1]
    assert "<strong>2 waiting.</strong>" in site.req("GET", "/waiting")[1]


def test_an_approved_answer_is_shown_in_words_with_its_name(site, tmp_path):
    b = site.willow.box
    served = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)[
        "served"
    ]
    row = {
        "path": "d.md",
        "data": "**Tuesday** <at> 3pm",
        "cites": [served[0]["id"]],
        "claim": "c",
    }
    (tmp_path / "s.jsonl").write_text(json.dumps(row) + "\n")
    k("propose", "--box", str(b), "--file", str(tmp_path / "s.jsonl"), *NOW)
    site.start()
    waiting = site.req("GET", "/waiting")[1]
    assert "<strong>1 waiting.</strong>" in waiting
    subject = waiting.split('name=subject value="')[1].split('"')[0]
    site.post("/approve", subject=subject)
    text = site.post("/ask", q="when is the dentist")[1]
    assert (
        "<div class=card><p class=said><strong>Tuesday</strong> &lt;at&gt; 3pm</p>"
        f"<p class=where>{subject}</p></div>"
    ) in text


def test_the_page_wears_the_canvas_colours():
    """The canvas is the main page; ui/test_ui.py holds these to its own."""
    for colour in ("#eceee7", "#f8f9f5", "#23251f", "#45652a", "#141712", "#a6c56f"):
        assert colour in br.STYLE


# ── any report, drawn one way ────────────────────────────────────────────────
STACK_HERE = (HERE.parent / "stack").is_dir()
TODO_HERE = (HERE.parent / "todo").is_dir()
DOC = {
    "addon": "pii-audit",
    "state": "populated",
    "said": "3 numbers in 2 of 9 files",
    "groups": [
        {"name": None, "rows": [{"where": "a.txt:1", "what": "loose <row>"}]},
        {"name": "a card & number", "rows": [{"where": "m/o.csv:17", "what": "···· 4242"},
                                              {"where": "m/o.csv:18", "what": "···· 1111"}]},
    ],
}  # fmt: skip


def test_a_report_is_a_card_its_line_then_its_rows_under_their_groups():
    assert br.report_card(DOC) == (
        "<div class=card><p class=kick>pii-audit <span class=pill>found</span></p>"
        "<h2>3 numbers in 2 of 9 files</h2>"
        '<div class=row><span class=where><a data-place href="/place?at=a.txt%3A1">a.txt:1</a></span>'
        "<p class=text>loose &lt;row&gt;</p></div>"
        "<p class=group>a card &amp; number</p>"
        '<div class=row><span class=where><a data-place href="/place?at=m%2Fo.csv%3A17">m/o.csv:17</a></span>'
        "<p class=text>···· 4242</p></div>"
        '<div class=row><span class=where><a data-place href="/place?at=m%2Fo.csv%3A18">m/o.csv:18</a></span>'
        "<p class=text>···· 1111</p></div>"
        "</div>"
    )


def test_a_report_says_its_state_in_words_and_when_it_waits_on_you():
    empty = {"addon": "todo", "state": "empty", "said": "nothing to do", "groups": []}
    got = br.report_card(empty)
    assert "<span class=pill>nothing found</span>" in got and "class=row" not in got
    assert "<span class=pill>couldn&#x27;t look</span>" in br.report_card(
        {**empty, "state": "unreachable"}
    )
    assert "<span class=pill>&lt;odd&gt;</span>" in br.report_card(
        {**empty, "state": "<odd>"}
    )
    waits = "<span class='pill wait'>waits on you</span>"
    assert waits in br.report_card(DOC, 42) and waits not in br.report_card(DOC, 0)
    assert waits not in br.report_card(empty, 42), "nothing found is nothing to wait on"
    assert waits not in br.report_card(DOC, 2)


def test_a_long_report_shows_its_first_rows_and_folds_the_rest():
    rows = [{"where": f"f{i}.txt:1", "what": f"line {i}"} for i in range(11)]
    doc = {"addon": "todo", "state": "populated", "said": "11 lines", "groups": [
        {"name": "old", "rows": rows[:7]}, {"name": "new", "rows": rows[7:]}]}  # fmt: skip
    got = br.report_card(doc)
    seen, folded = got.split("<details>")
    assert seen.count("class=row") == 8 == br.SHOWN and folded.count("class=row") == 3
    assert "<summary>All 11 rows</summary>" in folded
    # the group a fold cuts through is named on both sides of it
    assert (
        seen.count("<p class=group>new</p>") == 1
        and folded.count("<p class=group>new</p>") == 1
    )
    assert "<details>" not in br.report_card(
        {**doc, "groups": [{"name": "old", "rows": rows[:8]}]}
    )
    assert br.report_card(doc, shown=2).split("<details>")[0].count("class=row") == 2


def test_a_stacks_report_steps_are_drawn_and_the_rest_are_named(tmp_path):
    b = make_box(tmp_path)
    (tmp_path / "pile" / "list.txt").write_text("TODO: call the <dentist> back\n")
    stack = tmp_path / "mine.md"
    stack.write_text(
        "# mine\n## what's owed\n- todo -- --box {box}\n- nowhere -- --box {box}\n"
        "## the rest\n- browse -- --box {box}\n"
    )
    s = Open.__new__(Open)
    s.willow = br.Willow(b, None, stack=stack)
    s.server = br.serve(s.willow)
    s.port = s.server.server_address[1]
    s.host = f"127.0.0.1:{s.port}"
    threading.Thread(target=s.server.serve_forever, daemon=True).start()
    s.cookie = ""
    try:
        s.start()
        assert '<a href="/steps">What your stack found</a>' in s.req("GET", "/")[1]
        r, text = s.req("GET", "/steps")
        assert r.status == 200
        if not STACK_HERE:
            assert "The stack add-on isn't here." in text
            return
        assert "The nowhere add-on isn't here." in text
        assert "<h2>what&#x27;s owed</h2>" in text and "<h2>the rest</h2>" not in text
        assert (
            "Not drawn here, since they print something other than a report: browse."
            in text
        )
        if TODO_HERE:
            assert "<p class=kick>todo <span class=pill>found</span>" in text
            assert "call the &lt;dentist&gt; back" in text and "list.txt:1" in text
        stack.write_text("no steps here\n")
        assert "Couldn't read your stack" in s.req("GET", "/steps")[1]
        stack.unlink()
        assert (
            "Couldn't read your stack: can&#x27;t read the stack"
            in s.req("GET", "/steps")[1]
        )
    finally:
        s.close()


def test_without_a_stack_there_is_no_third_page_to_go_to(site):
    site.start()
    assert "/steps" not in site.req("GET", "/")[1]
    r, text = site.req("GET", "/steps")
    assert (
        r.status == 200
        and "No stack was named when this was started." in text
        or (not STACK_HERE and "The stack add-on isn't here." in text)
    )


def test_a_stack_that_isnt_there_is_refused_before_anything_listens(tmp_path, capsys):
    b = make_box(tmp_path)
    assert (
        br.main(["--box", str(b), "--stack", str(tmp_path / "absent.md"), "--no-open"])
        == 2
    )
    assert "can't read the stack" in capsys.readouterr().err
    assert br.main(["--box", str(b), "--stack"]) == 2
    assert "browse.py" in capsys.readouterr().err


# ── a run that was kept, shown and not run ───────────────────────────────────
def opened(box, **kw):
    s = Open.__new__(Open)
    s.willow = br.Willow(box, None, **kw)
    s.server = br.serve(s.willow)
    s.port = s.server.server_address[1]
    s.host = f"127.0.0.1:{s.port}"
    threading.Thread(target=s.server.serve_forever, daemon=True).start()
    s.cookie = ""
    s.start()
    return s


LOG = (
    "01 todo: started (aaaaaaaa)\n01 todo: exit 0, 3 lines\n"
    "02 heavy: started (bbbbbbbb)\n02 heavy: exit 2, 1 line, flagged\n"
    "03 slow: started (cccccccc)\n"
)
REPORT = {"addon": "todo", "state": "populated", "said": "2 lines marked to do",
          "groups": [{"name": None, "rows": [{"where": "a.txt:1", "what": "call <them>"}]}]}  # fmt: skip


@pytest.mark.skipif(
    not STACK_HERE, reason="a run is the stack add-on's, and it isn't here"
)
def test_a_runs_log_is_read_as_its_steps_and_whether_it_ended():
    st = br.sibling("stack", "stack")
    steps, done = br.run_steps(LOG, st)
    assert done is None and [s["n"] for s in steps] == ["01", "02", "03"]
    assert steps[0] == {"n": "01", "name": "todo", "ended": True, "code": 0, "flagged": False, "kept": False}  # fmt: skip
    assert steps[1]["code"] == 2 and steps[1]["flagged"] and steps[2] == {"n": "03", "name": "slow", "ended": False}  # fmt: skip
    steps, done = br.run_steps(
        LOG + "03 slow: exit 0, 2 lines\ndone: 1 of 3 steps flagged\n", st
    )
    assert done == "1 of 3 steps flagged" and steps[2]["ended"]
    more = (
        LOG
        + "done: x\nresumed: 2 of 3 steps had finished\n01 todo: kept from before\n09 nope: kept from before\n"
    )
    steps, done = br.run_steps(more, st)
    assert (
        done is None and steps[0]["kept"] and not steps[1]["kept"] and len(steps) == 3
    )
    assert br.run_steps("02 x: exit 0, 1 line\nnonsense\n", st) == ([], None), (
        "an end with no start"
    )


def test_a_run_is_shown_from_what_it_kept_and_nothing_is_run(tmp_path):
    b = make_box(tmp_path)
    run = tmp_path / "run"
    (run / "reports").mkdir(parents=True)
    rows_before = (b / "record.jsonl").read_text()
    s = opened(b, run=run)
    try:
        assert '<a href="/run">The run</a>' in s.req("GET", "/")[1]
        text = s.req("GET", "/run")[1]
        if not STACK_HERE:
            assert "The stack add-on isn't here." in text
            return
        assert "holds no run" in text and "http-equiv" not in text
        (run / "00-stack.txt").write_text(LOG)
        (run / "reports" / "01-todo.json").write_text(json.dumps(REPORT))
        (run / "01-todo.txt").write_text("todo: populated, 2 lines marked to do\n")
        (run / "02-heavy.txt").write_text("refused: <not> a box\n")
        (run / "03-slow.txt").write_text("".join(f"line {i}\n" for i in range(1, 12)))
        text = s.req("GET", "/run")[1]
        assert "<strong>Still running.</strong>" in text
        assert f'<meta http-equiv="refresh" content="{br.AGAIN}">' in text
        assert "looks again every 3 seconds" in text, "three, as the card says"
        one, two, three = text.split("<div class=card>")[1:]
        assert (
            "<p class=kick>todo <span class=pill>found</span> <span class=pill>step 01</span></p>"
            in one
        )
        assert "<h2>2 lines marked to do</h2>" in one and "call &lt;them&gt;" in one
        assert (
            "<span class=pill>exit 2</span> <span class='pill wait'>flagged</span>"
            in two
        )
        assert "<pre>refused: &lt;not&gt; a box</pre>" in two
        assert (
            "<span class='pill wait'>running</span>" in three
            and "exit" not in three.split("</p>")[0]
        )
        assert (
            "<summary>All 11 lines</summary>" in three
            and "line 8\n"
            not in three.split("<details>")[0].replace("line 8</pre>", "")
        )
        with (run / "00-stack.txt").open("a") as f:
            f.write("03 slow: exit 0, 11 lines\ndone: 1 of 3 steps flagged\n")
        text = s.req("GET", "/run")[1]
        assert (
            "<strong>Finished.</strong> 1 of 3 steps flagged." in text
            and "http-equiv" not in text
        )
        assert "running" not in text
        assert (b / "record.jsonl").read_text() == rows_before, (
            "showing a run writes nothing"
        )
        (run / "reports" / "01-todo.json").write_text("{not json")
        assert (
            "<pre>todo: populated, 2 lines marked to do</pre>"
            in s.req("GET", "/run")[1]
        )
    finally:
        s.close()


def test_a_step_that_printed_nothing_says_so_and_no_run_is_no_page(
    site, tmp_path, capsys
):
    assert "It printed nothing." in br.words_card("<p class=kick>x</p>", "")
    assert br.words_card("", "a\nb", shown=1) == (
        "<div class=card><pre>a</pre><details><summary>All 2 lines</summary><pre>b</pre></details></div>"
    )
    site.start()
    assert "/run" not in site.req("GET", "/")[1]
    assert (
        br.main(
            [
                "--box",
                str(site.willow.box),
                "--run",
                str(tmp_path / "absent"),
                "--no-open",
            ]
        )
        == 2
    )
    assert "isn't a folder that's there" in capsys.readouterr().err
    assert br.main(["--box", str(site.willow.box), "--run"]) == 2


# ── a question goes to the steps whose job it is, and a miss says why ───────
LOOK_HERE = (br.STDLIB / "run-answer" / "run_answer.py").is_file()
WHY_NOT_HERE = (br.STDLIB / "why-not" / "why_not.py").is_file()


def a_kept_run(tmp_path: Path, **steps: str) -> Path:
    run = tmp_path / "run"
    run.mkdir()
    (run / "00-stack.txt").write_text("done: 0 of 1 steps flagged\n")
    for n, (name, text) in enumerate(steps.items(), 1):
        (run / f"{n:02d}-{name}.txt").write_text(text)
    return run


@pytest.mark.skipif(not LOOK_HERE, reason="the run-answer add-on isn't here")
def test_a_question_a_step_answers_shows_that_steps_lines_above_your_files(tmp_path):
    run = a_kept_run(
        tmp_path, debts="Dana owes you $40 <soon>\n", invoices="overdue  Theatre\n"
    )
    s = opened(make_box(tmp_path), run=run)
    try:
        r, text = s.post("/ask", q="who owes the dentist")
        assert r.status == 200
        assert "<h2>What your stack already found</h2>" in text
        assert "money owed" in text and "2 lines from debts and invoices" in text
        assert "01-debts.txt:1" in text and "Dana owes you $40 &lt;soon&gt;" in text
        assert "<soon>" not in text
        assert "waits on you" not in text
        # the step's lines come before the kernel's own passages, which stay
        assert text.index("already found") < text.index("Your files say")
        assert "dentist.txt:1" in text
        # look writes nothing: the last row is the page's own bite
        rows = (s.willow.box / "record.jsonl").read_text().splitlines()
        assert json.loads(rows[-1])["kind"] == "bite"
    finally:
        s.close()


@pytest.mark.skipif(not LOOK_HERE, reason="the run-answer add-on isn't here")
def test_a_step_the_run_lacks_is_said_and_a_thing_written_down_gets_no_card(tmp_path):
    run = a_kept_run(tmp_path, debts="Dana owes you $40\n")
    s = opened(make_box(tmp_path), run=run)
    try:
        _, text = s.post("/ask", q="who owes the dentist")
        assert "its job, and not a step of this run" in text
        assert "waits on you" in text
        # the ask is the page's own, so look's note that it left it is dropped
        assert "add --box BOX" not in text
        _, text = s.post("/ask", q="bring the dentist card")
        newest = text.rsplit("<details class=turn", 1)[1]
        assert "already found" not in newest and "Your files say" in newest
    finally:
        s.close()


def test_without_a_run_asking_is_the_kernels_alone(site):
    site.start()
    _, text = site.post("/ask", q="who owes the dentist")
    assert "already found" not in text and "Your files say" in text


@pytest.mark.skipif(not WHY_NOT_HERE, reason="the why-not add-on isn't here")
def test_a_question_that_finds_nothing_is_given_why_nots_reasons(site):
    site.start()
    _, text = site.post("/ask", q="passport renewal office")
    assert "<h2>Nothing in your folder holds that</h2>" in text
    assert "<p class=kick>why-not" in text
    assert "no passage holds it" in text
    assert "<details><summary>Why no passage" not in text


@pytest.mark.skipif(
    not (LOOK_HERE and WHY_NOT_HERE), reason="the look or why-not add-on isn't here"
)
def test_a_sum_no_passage_says_is_not_called_a_miss(tmp_path):
    run = a_kept_run(
        tmp_path, debts="Dana owes you $40\n", invoices="overdue  Theatre\n"
    )
    s = opened(make_box(tmp_path), run=run)
    try:
        _, text = s.post("/ask", q="who still owes me money")
        assert "<h2>No one passage in your folder says that</h2>" in text
        assert "Nothing in your folder holds that" not in text
        assert "<details><summary>Why no passage holds it</summary>" in text
        assert text.index("already found</h2>") < text.index("<h2>No one passage")
    finally:
        s.close()


def test_report_of_gives_no_report_for_an_add_on_that_isnt_here_or_isnt_one():
    assert br.report_of("no-such-add-on", "nope") == (0, None)
    # the kernel prints no report: asked as one, it is none
    if (br.STDLIB / "starter-words" / "starter_words.py").is_file():
        code, doc = br.report_of("starter-words", "starter_words")
        assert doc is None


# ── three panels: where you are, the open section, what is at a place ───────
def test_the_left_panel_names_the_project_and_marks_the_open_section(site):
    site.start()
    _, text = site.req("GET", "/")
    nav = text[text.index("<nav>") : text.index("</nav>")]
    assert f"<p class=proj>{site.willow.box.parent.name}</p>" in nav
    assert "<a href=\"/\" class='on'>Ask</a>" in nav
    assert '<a href="/waiting">Waiting for you</a>' in nav
    assert "/steps" not in nav and "/run" not in nav
    _, text = site.req("GET", "/waiting")
    assert "<a href=\"/waiting\" class='on'>Waiting for you</a>" in text
    assert '<a href="/">Ask</a>' in text
    # the middle is the section; the right panel is there, empty and shut
    assert "<div class='shell'><nav>" in text
    assert text.count("<main>") == 1 and "<aside id=detail></aside>" in text


def test_a_box_not_named_box_is_called_by_its_own_name(tmp_path):
    b = make_box(tmp_path)
    assert br.Willow(b).name() == tmp_path.name
    other = b.rename(tmp_path / "garden")
    assert br.Willow(other).name() == "garden"


def test_the_left_panel_counts_what_waits(site, tmp_path):
    b = site.willow.box
    served = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)["served"]  # fmt: skip
    row = {"path": "dentist.md", "data": "Tuesday at 3pm", "cites": [served[0]["id"]],
           "claim": "the dentist note"}  # fmt: skip
    (tmp_path / "s.jsonl").write_text(json.dumps(row) + "\n")
    assert k("propose", "--box", str(b), "--file", str(tmp_path / "s.jsonl"), *NOW).returncode == 42  # fmt: skip
    site.start()
    _, text = site.req("GET", "/")
    assert "Waiting for you <span class='pill wait'>1</span></a>" in text


@pytest.mark.skipif(
    not STACK_HERE, reason="a run is the stack add-on's, and it isn't here"
)
def test_the_left_panel_lists_the_runs_steps_each_a_link_to_its_card(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (run / "00-stack.txt").write_text(LOG)
    (run / "01-todo.txt").write_text("call them\n")
    s = opened(make_box(tmp_path), run=run)
    try:
        _, text = s.req("GET", "/run")
        nav = text[text.index("<nav>") : text.index("</nav>")]
        assert "<a href=\"/run\" class='on'>The run</a>" in nav
        assert "<a href=\"/run#s01\" class='sub'>01 todo</a>" in nav
        assert "02 heavy <span class='pill wait'>flagged</span></a>" in nav
        assert "03 slow <span class='pill wait'>running</span></a>" in nav
        main = text[text.index("<main>") :]
        assert '<div id="s01">' in main and '<div id="s03">' in main
    finally:
        s.close()


def test_a_place_is_a_link_and_its_passage_fills_the_right_panel(site):
    site.start()
    _, text = site.post("/ask", q="when is the dentist")
    assert '<a data-place href="/place?at=dentist.txt%3A1">dentist.txt:1</a>' in text
    r, part = site.req("GET", "/place?at=dentist.txt%3A1&part=1")
    assert r.status == 200
    assert not part.startswith("<!doctype"), "the panel alone, not a page"
    assert '<a class=close data-close href="/">Close</a>' in part
    assert "<h2>dentist.txt:1</h2>" in part and "In your folder" in part
    assert "&lt;b&gt;Bring&lt;/b&gt;" in part and "<b>Bring" not in part
    # with no script the same link is a page of its own
    r, whole = site.req("GET", "/place?at=dentist.txt%3A1")
    assert whole.startswith("<!doctype") and "&lt;b&gt;Bring&lt;/b&gt;" in whole
    # a date before the place is passed over, as the front page writes one
    _, part = site.req("GET", "/place?at=2026-11-03%20%C2%B7%20dentist.txt%3A1&part=1")
    assert "In your folder" in part


def test_only_your_folders_passages_and_the_runs_kept_files_are_opened(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("the key to everything\n")
    run = tmp_path / "run"
    run.mkdir()
    (run / "00-stack.txt").write_text("done: 0 of 1 steps flagged\n")
    (run / "01-debts.txt").write_text("one\ntwo <b>\nthree\n")
    s = opened(make_box(tmp_path), run=run)
    try:
        for at in (f"{secret}:1", "../secret.txt:1", "../../etc/passwd:1", "/etc/passwd:1",
                   "kernel.json:1", "01-debts.txt:9", "nope", "", ":3", "dentist.txt:x"):  # fmt: skip
            r, part = s.req("GET", "/place?" + urlencode({"at": at, "part": "1"}))
            assert r.status == 200 and "the key to everything" not in part, at
            assert "root:" not in part and "In your folder" not in part, at
            assert "What the run kept" not in part, at
        _, part = s.req("GET", "/place?at=01-debts.txt%3A2&part=1")
        assert "What the run kept" in part
        assert "<div class='ln at'>two &lt;b&gt;</div>" in part
        assert (
            "<div class='ln'>one</div>" in part
            and "<div class='ln'>three</div>" in part
        )
    finally:
        s.close()


def test_a_steps_words_are_read_from_the_runs_words_folder_or_the_runs_own(tmp_path):
    tmp_path.joinpath("03-debts.txt").write_text("a run kept before the folder\n")
    assert br.run_words(tmp_path, "03-debts.txt") == tmp_path.joinpath("03-debts.txt")
    there = tmp_path.joinpath("words")
    there.mkdir()
    assert br.run_words(tmp_path, "03-debts.txt") == tmp_path.joinpath("03-debts.txt")
    there.joinpath("03-debts.txt").write_text("as a run keeps them now\n")
    assert br.run_words(tmp_path, "03-debts.txt") == there.joinpath("03-debts.txt")


def test_what_reads_as_a_place_is_a_link_and_what_doesnt_is_words():
    assert br.where_html("a b/c.txt:12") == (
        '<a data-place href="/place?at=a%20b%2Fc.txt%3A12">a b/c.txt:12</a>'
    )
    assert br.where_html("still") == "still"
    assert br.where_html("<b>:x") == "&lt;b&gt;:x"
    assert br.where_html('"><script>:1').count("<") == 2  # the link's own tags only


def test_the_script_is_the_file_beside_browse_and_needs_this_starts_cookie(site):
    r, _ = site.req("GET", "/page.js", cookie=False)
    assert r.status == 403
    site.start()
    r, text = site.req("GET", "/page.js")
    assert r.status == 200
    assert r.getheader("Content-Type") == "text/javascript; charset=utf-8"
    assert r.getheader("X-Content-Type-Options") == "nosniff"
    assert text == (HERE / "page.js").read_text()
    # it asks only this page for anything, and runs nothing it is handed
    assert "http://" not in text and "https://" not in text
    assert "eval(" not in text and "Function(" not in text
    _, page = site.req("GET", "/")
    assert (
        page.count("<script") == 1 and '<script src="/page.js" defer></script>' in page
    )


# ── an index, when one is given and current ─────────────────────────────────
INDEX_HERE = all(
    (br.STDLIB / d / f).is_file()
    for d, f in (("batch-ask", "scan.py"), ("index-cache", "index_cache.py"))
)


@pytest.mark.skipif(not INDEX_HERE, reason="scan or index-cache isn't here")
def test_with_a_current_index_the_answer_is_the_kernels_and_on_the_record(tmp_path):
    b = make_box(tmp_path)
    at = tmp_path / "index"
    got = subprocess.run(
        [sys.executable, str(br.STDLIB / "index-cache" / "index_cache.py"),
         "--from", str(tmp_path / "pile"), "--to", str(at)],
        capture_output=True, text=True,
    )  # fmt: skip
    assert got.returncode == 0, got.stderr
    asked = []
    real = br.call
    s = opened(b, index=at)
    try:
        br.call = lambda *a: asked.append(a) or real(*a)
        _, text = s.post("/ask", q="when is the dentist")
        assert "Your files say" in text and "dentist.txt:1" in text
        assert not asked, "the folder was not read again: the index answered"
        row = json.loads((b / "record.jsonl").read_text().splitlines()[-1])
        # the row keeps the file by mark (#424), named while the box reads it
        marks = br.kernel.places(b)
        assert row["kind"] == "bite"
        assert br.kernel.where_of(row["served"][0], marks) == "dentist.txt:1"
        # a file changed since: the index is stale, and the kernel reads the folder
        (tmp_path / "pile" / "new.txt").write_text("The dentist moved to Friday.\n")
        _, text = s.post("/ask", q="when is the dentist")
        assert asked and asked[0][0] == "bite"
        assert "new.txt:1" in text
    finally:
        br.call = real
        s.close()


def test_an_index_that_isnt_there_is_refused_before_anything_listens(tmp_path, capsys):
    b = make_box(tmp_path)
    assert (
        br.main(["--box", str(b), "--index", str(tmp_path / "nope"), "--no-open"]) == 2
    )
    assert "isn't an index that's there" in capsys.readouterr().err
    assert br.main(["--box", str(b), "--index"]) == 2


FAIR_HERE = all((br.STDLIB / n).is_dir() for n in ("fair-merge", "batch-ask"))


def scan_index(tmp_path: Path, name: str, **files: str) -> Path:
    src = tmp_path / f"{name}-src"
    src.mkdir()
    for f, text in files.items():
        (src / f"{f}.txt").write_text(text)
    at = tmp_path / name
    got = subprocess.run(
        [sys.executable, str(br.STDLIB / "batch-ask" / "scan.py"), "index", "--from", str(src), "--to", str(at)],
        capture_output=True, text=True,
    )  # fmt: skip
    assert got.returncode == 0, got.stderr
    return at


@pytest.mark.skipif(
    not (INDEX_HERE and FAIR_HERE), reason="fair-merge, scan or index-cache isn't here"
)
def test_with_an_index_the_words_no_passage_holds_are_said(tmp_path):
    b = make_box(tmp_path)
    at = tmp_path / "index"
    subprocess.run(
        [sys.executable, str(br.STDLIB / "index-cache" / "index_cache.py"),
         "--from", str(tmp_path / "pile"), "--to", str(at)],
        capture_output=True, check=True,
    )  # fmt: skip
    s = opened(b, index=at)
    try:
        # half the words is enough to be shown: the passage has no violin in it
        _, text = s.post("/ask", q="dentist violin")
        assert "dentist.txt:1" in text
        assert "No passage in your folder holds: violin." in text
        _, text = s.post("/ask", q="dentist tuesday")
        assert (
            text.count("No passage in your folder holds") == 2
        )  # the turn above, twice
    finally:
        s.close()


@pytest.mark.skipif(not FAIR_HERE, reason="fair-merge or scan isn't here")
def test_piles_beside_are_asked_too_and_kept_apart_from_your_folder(tmp_path):
    b = make_box(tmp_path)
    teeth = scan_index(tmp_path, "teeth", a="A dentist checks teeth twice a year.\n")
    birds = scan_index(tmp_path, "birds", a="The wren sings at dawn.\n")
    s = opened(b, beside=[teeth, birds])
    try:
        _, text = s.post("/ask", q="when is the dentist")
        assert "Your files say" in text and "dentist.txt:1" in text
        assert "Other piles, not your folder" in text
        assert text.index("Your files say") < text.index("Other piles, not your folder")
        assert "teeth/a.txt:1" in text and "(in teeth)" in text
        assert "birds: found nothing; no passage holds: dentist" in text
        assert "Beside it, 1 of 2 other piles holds something for it." in text
        # an other pile's passage is not a place in your folder: no link to it
        assert "teeth%2Fa.txt" not in text and "at=teeth" not in text
        rows = [json.loads(x) for x in (b / "record.jsonl").read_text().splitlines()]
        last = rows[-1]
        assert last["kind"] == "bite"
        # the row keeps the file by mark (#424), named while the box reads it
        marks = br.kernel.places(b)
        assert [br.kernel.where_of(r, marks) for r in last["served"]] == [
            "dentist.txt:1"
        ]
        # your folder holds nothing; the other pile still says what it holds
        _, text = s.post("/ask", q="teeth twice")
        assert "Nothing in your folder holds that" in text and "teeth/a.txt:1" in text
        _, text = s.post("/ask", q="zebra giraffe")
        assert "Beside it, none of the 2 other piles holds it." in text
    finally:
        s.close()


@pytest.mark.skipif(not FAIR_HERE, reason="fair-merge or scan isn't here")
def test_with_fair_merge_gone_the_page_answers_as_before(tmp_path):
    b = make_box(tmp_path)
    teeth = scan_index(tmp_path, "teeth", a="A dentist checks teeth twice a year.\n")
    real = br.sibling
    s = opened(b, beside=[teeth])
    try:
        br.sibling = lambda f, m: None if f == "fair-merge" else real(f, m)
        _, text = s.post("/ask", q="when is the dentist")
        assert "dentist.txt:1" in text and "Other piles" not in text
    finally:
        br.sibling = real
        s.close()


def test_a_pile_beside_that_isnt_an_index_is_refused(tmp_path, capsys):
    b = make_box(tmp_path)
    assert br.main(["--box", str(b), "--beside", str(tmp_path / "pile"), "--no-open"]) == 2  # fmt: skip
    assert "isn't an index" in capsys.readouterr().err
    assert br.main(["--box", str(b), "--beside"]) == 2


# ── the stream: your lines plain, code's marked, in the order they were said ─
def newest(text: str) -> str:
    return text.rsplit("<details class=turn", 1)[1]


def test_your_line_is_plain_and_what_the_page_says_is_marked_as_codes(site):
    site.start()
    _, text = site.post("/ask", q="when is the <b>dentist</b>")
    turn = newest(text)
    # your words, as typed, escaped, in no box
    assert re.search(r"<span class=you><span class=stamp>\d\d:\d\d</span>"
                     r"when is the &lt;b&gt;dentist&lt;/b&gt;</span>", turn)  # fmt: skip
    # code's one line, said from what the boxes hold, and marked as code's
    assert ("<span class=say><span class=by>willow · code</span>"
            "Your files hold 1 passage for that; the first is at dentist.txt:1.</span>") in turn  # fmt: skip
    assert (
        turn.index("class=you") < turn.index("class=say") < turn.index("Your files say")
    )
    # the ask box is under the stream, empty, for the next line
    assert text.rindex("<form class=ask") > text.rindex("<details class=turn")
    assert 'name=q value=""' in text


def test_the_newest_turn_is_open_and_the_ones_before_fold_to_their_line(site):
    site.start()
    _, text = site.req("GET", "/")
    assert text.count("<details class=turn name=turn open>") == 1, "the opening, open"
    assert "<title>Your folder" in text
    site.post("/ask", q="when is the dentist")
    _, text = site.post("/ask", q="passport renewal office")
    assert "<title>Ask" in text
    assert text.count("<details class=turn name=turn") == 3
    assert text.count("<details class=turn name=turn open>") == 1
    assert (
        "<details class=turn name=turn open>"
        in "<details class=turn" + newest(text)[:20]
    )
    # in the order they were said
    assert text.index("when is the dentist</span>") < text.index(
        "passport renewal office</span>"
    )
    # the page still holds them on a plain look
    _, again = site.req("GET", "/")
    assert again.count("<details class=turn name=turn") == 3


def test_one_thing_is_in_sight_and_the_rest_is_behind_more(tmp_path):
    b = make_box(tmp_path)
    (tmp_path / "pile" / "b.txt").write_text("The dentist moved the Tuesday visit.\n")
    s = opened(b)
    try:
        _, text = s.post("/ask", q="dentist tuesday")
        turn = newest(text)
        assert turn.count("<details class=more><summary>more?</summary>") == 1
        first, rest = turn.split("<details class=more>")
        assert (
            first.count("<div class=card>") == 1 and rest.count("<div class=card>") == 1
        )
        assert "Your files hold 2 passages for that" in turn
    finally:
        s.close()


def test_a_question_asked_before_says_when_it_was_first_asked(site):
    site.start()
    _, text = site.post("/ask", q="when is the dentist")
    assert "asked before" not in text
    first = json.loads((site.willow.box / "record.jsonl").read_text().splitlines()[-1])[
        "ts"
    ]
    _, text = site.post("/ask", q="When is the DENTIST?")  # the same words
    assert (f"<span class=stamp>asked before: first on {first[:10]} at {first[11:16]}</span>"
            in newest(text))  # fmt: skip
    assert "dentist.txt:1" in newest(text), "and the answer is shown again"
    _, text = site.post("/ask", q="bring the card")
    assert "asked before" not in newest(text)


def test_small_talk_is_answered_by_code_and_nothing_is_asked_or_recorded(site):
    site.start()
    rows = (site.willow.box / "record.jsonl").read_text()
    for said, back in (
        ("thanks", "Anytime."),
        ("Good morning!", "Morning."),
        ("ok", "Got it."),
    ):
        _, text = site.post("/ask", q=said)
        turn = newest(text)
        assert f"<span class=by>willow · code</span>{back}</span>" in turn, said
        assert "<div class=card>" not in turn and "more?" not in turn
    assert (site.willow.box / "record.jsonl").read_text() == rows
    _, text = site.post("/ask", q="the and of")
    # common words alone are the kernel's to answer, and its bite is its row
    assert "name the thing you mean" in newest(text)


def test_small_talk_doesnt_fold_the_answer_you_were_reading(site):
    site.start()
    site.post("/ask", q="when is the dentist")
    _, text = site.post("/ask", q="thanks")
    assert text.count("<details class=turn name=turn open>") == 1
    head = text.split("<details class=turn name=turn open>")[1].split("</summary>")[0]
    assert "when is the dentist</span>" in head
    assert "Anytime." in newest(text)


def test_the_stream_opens_with_what_waits_and_what_is_coming(site):
    site.start()
    _, text = site.req("GET", "/")
    if DIGEST:
        assert "<span class=by>willow · code</span>Nothing is waiting for you." in text
    else:
        assert NO_DIGEST in text


def test_a_sitting_keeps_no_more_than_its_last_fifty_turns(tmp_path):
    w = br.Willow(make_box(tmp_path))
    for n in range(br.KEPT + 5):
        w.ask("thanks")
    assert len(w.turns) == br.KEPT == 50


# ── other projects, in the left panel ───────────────────────────────────────
PROJECTS_HERE = STACK_HERE and (br.STDLIB / "projects" / "projects.py").is_file()


def two_projects(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    for name, line in (("garden", "The beans go in after the frost."),
                       ("house", "The roofer comes on Friday.")):  # fmt: skip
        d = home / name
        (d / "pile").mkdir(parents=True)
        (d / "pile" / "notes.txt").write_text(line + "\n")
        assert k("init", "--box", str(d / "box"), "--pile", str(d / "pile"),
                 "--key", str(tmp_path / f"{name}.key"), *NOW).returncode == 0  # fmt: skip
    run = home / "house" / "mine" / "run"
    run.mkdir(parents=True)
    (run / "00-stack.txt").write_text(LOG)
    return home


@pytest.mark.skipif(not PROJECTS_HERE, reason="the projects or stack add-on isn't here")
def test_the_left_panel_lists_the_projects_and_a_click_opens_another(tmp_path):
    home = two_projects(tmp_path)
    s = opened(home / "garden" / "box", home=home)
    try:
        _, text = s.req("GET", "/")
        nav = text[text.index("<nav>") : text.index("</nav>")]
        assert (
            "<p class=proj>Projects</p>" in nav
            and "<a class=on data-drop>garden</a>" in nav
        )
        assert 'name=project value="house"><button class=link>house</button>' in nav
        s.post("/ask", q="when do the beans go in")
        r, _ = s.post("/switch", project="house")
        assert r.status == 303 and r.getheader("Location") == "/"
        _, text = s.req("GET", "/")
        nav = text[text.index("<nav>") : text.index("</nav>")]
        assert (
            "<p class=proj>house</p>" in nav
            and "<a class=on data-drop>house</a>" in nav
        )
        assert 'value="garden"><button class=link>garden</button>' in nav
        # its newest run comes with it, and the other project's turns stay there
        assert '<a href="/run">The run</a>' in nav and "01 todo" in nav
        assert "beans" not in text
        _, text = s.post("/ask", q="when does the roofer come")
        assert "notes.txt:1" in text and "The roofer comes on Friday." in text
        assert json.loads((home / "house" / "box" / "record.jsonl").read_text().splitlines()[-1])["kind"] == "bite"  # fmt: skip
        s.post("/switch", project="garden")
        _, text = s.req("GET", "/")
        assert "when do the beans go in</span>" in text and "roofer" not in text
    finally:
        s.close()


@pytest.mark.skipif(not PROJECTS_HERE, reason="the projects or stack add-on isn't here")
def test_only_a_project_under_home_is_opened_and_only_by_this_pages_form(tmp_path):
    home = two_projects(tmp_path)
    s = opened(home / "garden" / "box", home=home)
    try:
        for name in ("nope", "../house", str(home / "house"), ""):
            r, text = s.post("/switch", project=name)
            assert r.status == 404 and "no project by that name" in text, name
        assert s.willow.box == home / "garden" / "box"
        r, _ = s.req("POST", "/switch", {"project": "house", "token": "wrong"})
        assert r.status == 403 and s.willow.box == home / "garden" / "box"
    finally:
        s.close()


@pytest.mark.skipif(not (PROJECTS_HERE and FAIR_HERE), reason="projects, stack, fair-merge or scan isn't here")  # fmt: skip
def test_a_project_put_beside_the_open_one_is_asked_too_and_taken_away_again(tmp_path):
    home = two_projects(tmp_path)
    s = opened(home / "garden" / "box", home=home)
    try:
        _, text = s.req("GET", "/")
        nav = text[text.index("<nav>") : text.index("</nav>")]
        # the row can be dragged, the open project takes the drop, and a
        # button does the same with scripts off
        assert 'draggable=true data-project="house"' in nav and "data-drop" in nav
        assert 'action="/beside" data-beside="house"' in nav and ">+</button>" in nav
        # no index, no asking: its folder is never read whole
        r, text = s.post("/beside", project="house")
        assert r.status == 409 and "house has no index yet" in text
        before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
        (home / "house" / "mine" / "notes.index").parent.mkdir(exist_ok=True)
        subprocess.run(
            [sys.executable, str(br.STDLIB / "batch-ask" / "scan.py"), "index",
             "--from", str(home / "house" / "pile"), "--to", str(home / "house" / "mine" / "notes.index")],
            capture_output=True, check=True,
        )  # fmt: skip
        r, _ = s.post("/beside", project="house")
        assert r.status == 303 and r.getheader("Location") == "/"
        _, text = s.req("GET", "/")
        nav = text[text.index("<nav>") : text.index("</nav>")]
        assert "house <span class=pill>beside</span>" in nav and ">×</button>" in nav
        assert "<p class=proj>garden</p>" in nav  # garden is still the one open
        _, text = s.post("/ask", q="when does the roofer come")
        assert "Nothing in your folder holds that" in text
        assert "Other piles, not your folder" in text
        assert "house: notes.index/notes.txt:1" in text and "The roofer comes" in text
        # nothing of house's changed, and garden's record holds only its own ask
        assert all(p.read_bytes() == b for p, b in before.items() if "house" in p.parts)
        last = json.loads((home / "garden" / "box" / "record.jsonl").read_text().splitlines()[-1])  # fmt: skip
        assert last["kind"] == "bite" and last["served"] == []
        r, _ = s.post("/beside", project="house", off="1")
        assert r.status == 303
        _, text = s.post("/ask", q="roofer friday")
        assert text.count("Other piles, not your folder") == 1  # the turn before, only
    finally:
        s.close()


@pytest.mark.skipif(not (PROJECTS_HERE and FAIR_HERE), reason="projects, stack, fair-merge or scan isn't here")  # fmt: skip
def test_only_another_project_under_home_goes_beside_and_switching_clears_it(tmp_path):
    home = two_projects(tmp_path)
    for name in ("garden", "house"):
        subprocess.run(
            [sys.executable, str(br.STDLIB / "batch-ask" / "scan.py"), "index",
             "--from", str(home / name / "pile"), "--to", str(home / name / "ix")],
            capture_output=True, check=True,
        )  # fmt: skip
    s = opened(home / "garden" / "box", home=home)
    try:
        for name in ("garden", "nope", "../house", ""):
            r, _ = s.post("/beside", project=name)
            assert r.status == 409, name
        r, _ = s.req("POST", "/beside", {"project": "house", "token": "wrong"})
        assert r.status == 403
        assert s.post("/beside", project="house")[0].status == 303
        assert s.willow.joined == {"house": [home / "house" / "ix"]}
        s.post("/switch", project="house")
        assert s.willow.joined == {}
    finally:
        s.close()


def test_with_no_home_no_projects_are_listed(site):
    site.start()
    _, text = site.req("GET", "/")
    assert "Projects</p>" not in text and "/switch" not in text
    r, _ = site.post("/switch", project="box")
    assert r.status == 404


def test_a_home_that_isnt_there_is_refused_before_anything_listens(tmp_path, capsys):
    b = make_box(tmp_path)
    assert (
        br.main(["--box", str(b), "--home", str(tmp_path / "nope"), "--no-open"]) == 2
    )
    assert "isn't a folder that's there" in capsys.readouterr().err


# ── a model's sentence about an answer, held to what code said ──────────────
SAY_HERE = all((br.STDLIB / d / f).is_file()
               for d, f in (("model-sentence", "model_sentence.py"), ("sentence-check", "sentence_check.py")))  # fmt: skip
FACT = "Your files hold 1 passage for it; the first is at dentist.txt:1"


@pytest.mark.skipif(not SAY_HERE, reason="the say or say-check add-on isn't here")
def test_a_models_sentence_that_keeps_to_the_boxes_stands_under_codes_line(tmp_path):
    s = opened(make_box(tmp_path), say="tiny:1b")
    asked = []
    s.willow.sayer = lambda prompt: (
        asked.append(prompt) or "The dentist is on Tuesday at 3pm [b1]."
    )
    try:
        _, text = s.post("/ask", q="when is the dentist")
        turn = newest(text)
        # the page comes with code's line and a place for the model's, not yet asked
        assert "<span class=by>willow · code</span>Your files hold 1 passage" in turn
        assert '<span data-say="/say?turn=1"></span>' in turn and not asked
        r, part = s.req("GET", "/say?turn=1")
        assert r.status == 200 and not part.startswith("<!doctype")
        assert part == (
            "<span class=say><span class=by>willow · tiny:1b</span>"
            "The dentist is on Tuesday at 3pm."
            "<span class=why>held to the boxes by 4 checks</span></span>"
        )
        # what the model was given is what code said, and your line
        (prompt,) = asked
        assert "The human asked: when is the dentist" in prompt
        assert prompt.splitlines()[-1].startswith(
            "[b1] your files hold 1 passage for it; the first is at dentist.txt:1: The dentist is on"
        )
        # asked once: the sentence is kept with the turn, and the page has it now
        s.req("GET", "/say?turn=1")
        _, text = s.req("GET", "/")
        assert len(asked) == 1 and "data-say" not in text
        assert "willow · tiny:1b</span>The dentist is on Tuesday at 3pm." in text
        # it is not on your record: the last row is still the ask
        assert json.loads((s.willow.box / "record.jsonl").read_text().splitlines()[-1])["kind"] == "bite"  # fmt: skip
    finally:
        s.close()


@pytest.mark.skipif(not SAY_HERE, reason="the say or say-check add-on isn't here")
def test_a_models_sentence_that_adds_to_the_boxes_is_struck_and_codes_stands(tmp_path):
    s = opened(make_box(tmp_path), say="tiny:1b")
    s.willow.sayer = lambda prompt: "The <b>dentist</b> is on Friday at 9 [b1]."
    try:
        s.post("/ask", q="when is the dentist")
        _, part = s.req("GET", "/say?turn=1")
        assert part.startswith(
            "<span class='say struck'><span class=by>willow · tiny:1b</span>"
        )
        assert "<s>The &lt;b&gt;dentist&lt;/b&gt; is on Friday at 9.</s>" in part
        assert "struck, so code's line stands." in part
        assert "nothing the boxes lack: 9, friday are no box&#x27;s" in part
        assert "<b>" not in part
        _, text = s.req("GET", "/")
        assert "<span class=by>willow · code</span>Your files hold 1 passage" in text
    finally:
        s.close()


@pytest.mark.skipif(not SAY_HERE, reason="the say or say-check add-on isn't here")
def test_a_model_that_cant_be_asked_is_said_and_codes_line_is_the_reply(tmp_path):
    s = opened(make_box(tmp_path), say="tiny:1b")

    def down(prompt):
        raise RuntimeError("anything at all")

    s.willow.sayer = down
    try:
        s.post("/ask", q="when is the dentist")
        r, part = s.req("GET", "/say?turn=1")
        assert r.status == 200, "a voice that fails never takes the page with it"
        assert (
            "<span class=why>not asked: the model-sentence add-on couldn&#x27;t: RuntimeError</span>"
            in part
        )
        _, text = s.req("GET", "/")
        assert "<span class=by>willow · code</span>Your files hold 1 passage" in text
    finally:
        s.close()


def test_with_no_model_named_none_is_asked_and_small_talk_is_never_said(tmp_path):
    s = opened(make_box(tmp_path))
    try:
        _, text = s.post("/ask", q="when is the dentist")
        assert "data-say" not in text
        assert s.req("GET", "/say?turn=1")[1] == ""
    finally:
        s.close()
    (tmp_path / "two").mkdir()
    t = opened(make_box(tmp_path / "two"), say="tiny:1b")
    t.willow.sayer = lambda prompt: pytest.fail("small talk is code's alone")
    try:
        _, text = t.post("/ask", q="thanks")
        assert "data-say" not in text and t.req("GET", "/say?turn=1")[1] == ""
        assert t.req("GET", "/say?turn=99")[1] == "" and t.req("GET", "/say")[1] == ""
    finally:
        t.close()


@pytest.mark.skipif(not SAY_HERE, reason="the say or say-check add-on isn't here")
def test_a_say_is_about_the_turn_it_names_and_no_other(tmp_path):
    s = opened(make_box(tmp_path), say="tiny:1b")
    asked = []
    s.willow.sayer = lambda prompt: asked.append(prompt) or "The dentist [b1]."
    try:
        s.post("/ask", q="when is the dentist")
        s.post("/ask", q="what should I bring to the dentist")
        s.req("GET", "/say?turn=1")
        (prompt,) = asked
        assert "The human asked: when is the dentist" in prompt
        assert "bring" not in prompt
    finally:
        s.close()


def test_a_say_with_no_model_named_is_refused(tmp_path, capsys):
    b = make_box(tmp_path)
    assert br.main(["--box", str(b), "--say"]) == 2


BOXES_HERE = PROJECTS_HERE and (br.STDLIB / "boxes-here" / "boxes_here.py").is_file()


def nav_of(s) -> str:
    _, text = s.req("GET", "/")
    return text[text.index("<nav>") : text.index("</nav>")]


@pytest.mark.skipif(not BOXES_HERE, reason="the boxes-here or projects add-on isn't here")  # fmt: skip
def test_a_box_already_in_a_folder_is_found_ticked_kept_and_opened_where_it_is(
    tmp_path,
):
    home = two_projects(tmp_path)
    away = two_projects(tmp_path / "away")  # boxes somewhere else on the machine
    kept = tmp_path / "kept.json"
    s = opened(home / "garden" / "box", home=home, boxes=kept)
    try:
        nav = nav_of(s)
        assert "<p class=proj>Elsewhere</p>" in nav
        assert '<a href="/find">Find boxes in a folder</a>' in nav
        assert str(away) not in nav and not kept.exists()
        _, text = s.req("GET", "/find")
        assert '<form class=find method=post action="/find">' in text
        assert "name=box" not in text
        _, text = s.post("/find", folder=str(away))
        house, garden = away / "house" / "box", away / "garden" / "box"
        assert f"<h2>Already in {away}</h2>" in text
        assert f'<input type=checkbox name=box value="{house}"> <b>house</b>' in text
        assert f'<input type=checkbox name=box value="{garden}"> <b>garden</b>' in text
        assert "1 row: 0 asked, 0 approved, 0 waiting" in text
        assert not kept.exists(), "looking keeps nothing"
        r, _ = s.req("POST", "/keep", [("box", str(house)), ("box", str(garden)),
                                       ("token", s.willow.token)])  # fmt: skip
        assert r.status == 303 and r.getheader("Location") == "/"
        assert json.loads(kept.read_text()) == [
            {"box": str(garden)},
            {"box": str(house)},
        ]
        nav = nav_of(s)
        assert (
            f'name=box value="{house}"><button class=link title="{house}">house' in nav
        )
        _, text = s.post("/find", folder=str(away))
        assert "<span class=pill>kept</span> <b>house</b>" in text
        assert "type=checkbox" not in text, "a box already kept isn't offered again"
        before = sorted(p.name for p in (away / "house").iterdir())
        r, _ = s.post("/switch", box=str(house))
        assert r.status == 303 and s.willow.box == house
        nav = nav_of(s)
        assert "<p class=proj>house</p>" in nav
        assert f'<a class=on title="{house}">house' in nav
        _, text = s.post("/ask", q="when does the roofer come")
        assert "The roofer comes on Friday." in text
        rows = (house / "record.jsonl").read_text().splitlines()
        assert json.loads(rows[-1])["kind"] == "bite", "it is asked where it is"
        assert sorted(p.name for p in (away / "house").iterdir()) == before, (
            "nothing is copied in or moved out"
        )
        r, _ = s.post("/keep", box=str(garden), off="1")
        assert r.status == 303
        assert [b["box"] for b in json.loads(kept.read_text())] == [str(house)]
        assert (garden / "kernel.json").is_file(), "dropped from the list, not deleted"
    finally:
        s.close()


@pytest.mark.skipif(not BOXES_HERE, reason="the boxes-here or projects add-on isn't here")  # fmt: skip
def test_only_a_box_on_the_list_is_opened_and_what_waits_or_is_gone_is_said(tmp_path):
    home = two_projects(tmp_path)
    away = two_projects(tmp_path / "away")
    house, garden = away / "house" / "box", away / "garden" / "box"
    kept = tmp_path / "kept.json"
    kept.write_text(json.dumps([{"box": str(house)},
                                {"box": str(garden)}]))  # fmt: skip
    s = opened(home / "garden" / "box", home=home, boxes=kept)
    try:
        for at in (str(home / "house" / "box"), str(away), "../house"):
            r, text = s.post("/switch", box=at)
            assert r.status == 404 and "no box kept by that place" in text, at
        assert s.willow.box == home / "garden" / "box"
        r, _ = s.req("POST", "/switch", {"box": str(house), "token": "wrong"})
        assert r.status == 403
        r, _ = s.req("POST", "/keep", {"box": str(house), "off": "1", "token": "wrong"})
        assert r.status == 403 and len(json.loads(kept.read_text())) == 2
        (garden / "kernel.json").unlink()
        nav = nav_of(s)
        assert "garden <span class='pill wait'>gone</span>" in nav
        r, _ = s.post("/switch", box=str(garden))
        assert r.status == 404, "a box that is gone isn't opened"
        r, text = s.post("/keep", box=str(tmp_path))
        assert r.status == 409 and "is not a box" in text
        r, text = s.req("POST", "/keep", {"token": s.willow.token})
        assert r.status == 409 and "No box was ticked." in text
        _, text = s.post("/find", folder=str(tmp_path / "nope"))
        assert "nope isn't a folder on this machine" in text
        (tmp_path / "bare" / "a" / "b" / "c" / "d").mkdir(parents=True)
        _, text = s.post("/find", folder=str(tmp_path / "bare"))
        assert "No box is in" in text and "kernel.py init" in text
        assert "<h2>Not looked in</h2>" in text and "it is 3 folders down" in text
    finally:
        s.close()


def test_with_no_list_no_box_elsewhere_is_listed_found_or_kept(site, tmp_path):
    site.start()
    _, text = site.req("GET", "/")
    assert "Elsewhere" not in text and "/find" not in text
    _, text = site.req("GET", "/find")
    assert "started without a list" in text
    r, text = site.post("/keep", box=str(tmp_path))
    assert r.status == 409 and "without a list" in text
    r, _ = site.post("/switch", box=str(tmp_path))
    assert r.status == 404
    b = site.willow.box
    assert br.main(["--box", str(b), "--no-open", "--boxes"]) == 2
    nope = tmp_path / "nope" / "k.json"
    assert br.main(["--box", str(b), "--boxes", str(nope), "--no-open"]) == 2


def test_a_suggestion_passed_twice_in_an_older_record_is_owed_once(tmp_path):
    """The kernel now refuses a re-proposal (CONST-V-11); a record from
    before that may hold one subject passed twice, and it is owed once."""
    b = make_box(tmp_path)
    got = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)
    row = {"path": "dentist.md", "data": "Tuesday at 3pm.",
           "cites": [got["served"][0]["id"]], "claim": "the dentist note"}  # fmt: skip
    (tmp_path / "r.jsonl").write_text(json.dumps(row) + "\n")
    out = k("propose", "--box", str(b), "--file", str(tmp_path / "r.jsonl"), *NOW)
    subj = out.stdout.split()[1]
    held = next(
        r for r in br.kernel.read(b / "record.jsonl")[0] if r.get("subject") == subj
    )
    br.kernel.append(b, NOW[1], "proposal", subject=subj, verdict="pass",
                     bite_row=held["bite_row"])  # fmt: skip
    assert br.Willow(b, None).owed() == ([subj], [])


def test_a_passage_whose_file_went_after_the_bite_is_said_plainly(site, tmp_path):
    """The record keeps a passage's file by mark (#424): once the file has
    gone from the folder, the page still opens, asks and shows a suggestion
    citing it, and says plainly the passage is no longer in your folder."""
    b = site.willow.box
    served = json.loads(k("bite", "--box", str(b), *NOW, "when is the dentist").stdout)[
        "served"
    ]
    row = {"path": "dentist.md", "data": "Tuesday at 3pm",
           "cites": [served[0]["id"]], "claim": "the dentist note"}  # fmt: skip
    (tmp_path / "s.jsonl").write_text(json.dumps(row) + "\n")
    assert k("propose", "--box", str(b), "--file", str(tmp_path / "s.jsonl"), *NOW).returncode == 42  # fmt: skip
    (tmp_path / "pile" / "dentist.txt").unlink()
    last = [json.loads(x) for x in (b / "record.jsonl").read_text().splitlines()]
    bite = next(r for r in reversed(last) if r["kind"] == "bite")
    assert br.kernel.where_of(bite["served"][0], br.kernel.places(b)) is None
    site.start()
    r, front = site.req("GET", "/")
    assert r.status == 200 and "dentist.txt" not in front
    r, text = site.req("GET", "/waiting")
    assert r.status == 200 and "This passage is no longer in your folder." in text
    assert "dentist.txt" not in text
    r, text = site.post("/ask", q="when is the dentist")
    assert r.status == 200 and "Nothing in your folder holds that" in newest(text)
    assert "asked before" in newest(text)
