"""outside-addresses: each way a page reaches out told apart, what isn't an
address left alone, and the report's counts. Pages are made up here."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "outside_addresses.py"
spec = importlib.util.spec_from_file_location("outside_addresses", SCRIPT)
oa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oa)


def found(text: str) -> list[tuple]:
    return list(oa.addresses(text))


def run(*argv):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *argv],
        capture_output=True,
        text=True,
        check=False,
    )


def folder(tmp_path: Path, files: dict[str, str]) -> Path:
    pile = tmp_path / "pile"
    for rel, text in files.items():
        (pile / rel).parent.mkdir(parents=True, exist_ok=True)
        (pile / rel).write_text(text, encoding="utf-8")
    pile.mkdir(exist_ok=True)
    return pile


# ── how an address is reached ────────────────────────────────────────────────
@pytest.mark.parametrize(
    "text",
    [
        '<script src="https://cdn.example/a.js"></script>',
        "<img src='https://cdn.example/a.png'>",
        '<link rel="stylesheet" href="https://cdn.example/a.css">',
        '<link rel="preconnect" href="https://cdn.example">',
        '<base href="https://cdn.example/">',
        '<img srcset="https://cdn.example/a.png 2x">',
        '<form action="https://cdn.example/send">',
        '<video poster="https://cdn.example/p.jpg">',
        '<object data="https://cdn.example/o.swf">',
        '<meta http-equiv="refresh" content="https://cdn.example/next">',
        '<use xlink:href="https://cdn.example/s.svg#a"/>',
        "body { background: url(https://cdn.example/bg.png) }",
        'body { background: url("https://cdn.example/bg.png") }',
        '@import "https://cdn.example/a.css";',
        "@import url('https://cdn.example/a.css');",
        'fetch("https://cdn.example/api")',
        "fetch(`https://cdn.example/api`)",
        'x.open("GET", "https://cdn.example/api")',
        'new WebSocket("wss://cdn.example/live")',
        'new EventSource("https://cdn.example/events")',
        'navigator.sendBeacon("https://cdn.example/b")',
        'import x from "https://cdn.example/m.js";',
        'import "https://cdn.example/m.js";',
        'const m = await import("https://cdn.example/m.js")',
        'importScripts("https://cdn.example/w.js")',
        'new Worker("https://cdn.example/w.js")',
        'new Request("https://cdn.example/api")',
        '<script src="//cdn.example/a.js"></script>',
        "body { background: url(//cdn.example/bg.png) }",
        '<script\n  defer\n  src="https://cdn.example/a.js"></script>',
    ],
)
def test_what_a_page_fetches_is_a_load(text):
    assert [(k, h) for _, k, h, _ in found(text)] == [("loads", "cdn.example")]


@pytest.mark.parametrize(
    "text",
    [
        '<a href="https://cdn.example/about">about</a>',
        "<a class='x' href='https://cdn.example/about'>about</a>",
        '<area shape="rect" href="https://cdn.example/about">',
        '<a\n   class="x"\n   href="https://cdn.example/about">about</a>',
        'el.innerHTML = `<a href="https://cdn.example/about">`',
    ],
)
def test_what_a_person_clicks_is_a_link(text):
    assert [(k, h) for _, k, h, _ in found(text)] == [("links", "cdn.example")]


@pytest.mark.parametrize(
    "text",
    [
        'const HOME = "https://cdn.example/";',
        "<p>See https://cdn.example/rules for the rules.</p>",
        '{"card": "https://cdn.example/card"}',
        '<div title="https://cdn.example/x">',
        'log("https://cdn.example/x")',
        "// see https://cdn.example/x",
    ],
)
def test_an_address_only_written_is_a_name(text):
    assert [(k, h) for _, k, h, _ in found(text)] == [("names", "cdn.example")]


@pytest.mark.parametrize(
    "text",
    [
        '<svg xmlns="http://www.w3.org/2000/svg">',
        '<svg xmlns:xlink="http://www.w3.org/1999/xlink">',
        'document.createElementNS("http://www.w3.org/2000/svg", "g")',
        'el.setAttributeNS("http://www.w3.org/1999/xlink", "href", "#a")',
    ],
)
def test_an_xml_namespace_is_never_fetched(text):
    assert [(k, h) for _, k, h, _ in found(text)] == [("namespace", "www.w3.org")]


@pytest.mark.parametrize(
    "text",
    [
        '<script src="tables/a.js"></script>',
        '<a href="index.html">back</a>',
        '<a href="/about">about</a>',
        '<a href="#top">top</a>',
        '<a href="mailto:someone@example.com">write</a>',
        '<a href="tel:+15550100">ring</a>',
        '<img src="data:image/png;base64,AAAA//BBBB">',
        "const u = URL.createObjectURL(b); // blob:https never written",
        "// a comment, not an address",
        "const half = total // 2",
        'x = "//"',
        "a //b c",
        "const re = /https?:\\/\\//;",
        "myhttps://not.one",
    ],
)
def test_what_isnt_an_outside_address_is_left_alone(text):
    assert found(text) == []


def test_two_slashes_alone_are_a_host_only_after_a_quote_or_a_bracket_and_with_a_dot():
    assert [h for _, _, h, _ in found('src="//cdn.example/a.js"')] == ["cdn.example"]
    assert found('src="//localhost/a.js"') == [] and found("x = 1 //cdn.example") != []
    assert [h for _, _, h, _ in found('fetch("http://localhost:8420/api")')] == [
        "localhost"
    ]


def test_the_line_the_host_and_the_address_are_told():
    text = "<html>\n<head>\n<link href='HTTPS://Fonts.Example/css2?family=Lora&x=1'>\n</head>\n<a href=\"https://b.example/x.\">x</a>"
    assert found(text.replace("HTTPS", "https")) == [
        (3, "loads", "fonts.example", "https://Fonts.Example/css2?family=Lora&x=1"),
        (5, "links", "b.example", "https://b.example/x"),
    ]


def test_every_address_on_a_line_is_found():
    got = found(
        '<a href="https://a.example/">a</a> <img src="https://b.example/i.png"> https://c.example'
    )
    assert [(k, h) for _, k, h, _ in got] == [
        ("links", "a.example"),
        ("loads", "b.example"),
        ("names", "c.example"),
    ]


@pytest.mark.parametrize("host,ok", [("example.com", True), ("a.example.com", True), ("b.a.example.com", True), ("notexample.com", False), ("example.com.evil", False), ("com", False)])  # fmt: skip
def test_a_host_allowed_allows_the_hosts_under_it(host, ok):
    assert oa.allowed(host, ["example.com"]) is ok and oa.allowed(host, []) is False


def test_a_line_is_counted_from_the_first_character():
    assert [n for n, *_ in found('\n"https://cdn.example/"')] == [2]
    assert [n for n, *_ in found('"https://a.example/"\n\n"https://b.example/"')] == [
        1,
        3,
    ]


def test_what_stands_before_an_address_is_read_400_characters_back():
    def reach(n):
        return [
            k
            for _, k, _, _ in found(
                "<img src=" + " " * n + '"https://cdn.example/a.png">'
            )
        ]

    assert reach(395) == ["loads"] and reach(396) == ["names"]


def test_the_tag_an_href_is_in_is_looked_for_2000_characters_back():
    def reach(n):
        return [
            k
            for _, k, _, _ in found(
                "<link" + " " * n + 'href="https://cdn.example/a.css">'
            )
        ]

    assert reach(1989) == ["loads"] and reach(1990) == ["links"]


# ── the report ───────────────────────────────────────────────────────────────
PAGES = {
    "index.html": '<link rel="stylesheet" href="https://fonts.example/css2?family=Lora">\n<a href="https://cdn.example/about">about</a>\n<svg xmlns="http://www.w3.org/2000/svg"></svg>\n',
    "tables/play.js": 'const HOME = "https://cdn.example/";\n\nfetch("https://cdn.example/dice.json");\n',
    "plain.html": "<p>nothing here</p>\n",
    "notes.md": "https://not.a.page.example/ is in a file that isn't a page\n",
    ".hidden/x.html": '<script src="https://hidden.example/a.js"></script>\n',
}


def test_the_report_groups_every_address_by_how_it_is_reached(tmp_path):
    got = run("--from", str(folder(tmp_path, PAGES)))
    assert got.returncode == 42
    assert got.stdout == (
        "outside-addresses: populated, 4 outside addresses in 2 of 3 files, to 2 hosts: cdn.example, fonts.example; 1 XML namespace, never fetched\n"
        "## loads\n"
        "  index.html:1      fonts.example  https://fonts.example/css2?family=Lora\n"
        "  tables/play.js:3  cdn.example    https://cdn.example/dice.json\n"
        "## links\n"
        "  index.html:2      cdn.example    https://cdn.example/about\n"
        "## names\n"
        "  tables/play.js:1  cdn.example    https://cdn.example/\n"
    )


def test_json_is_the_same_report(tmp_path):
    pile = folder(tmp_path, PAGES)
    doc = json.loads(run("--from", str(pile), "--json").stdout)
    assert doc["addon"] == "outside-addresses" and doc["state"] == "populated"
    assert [g["name"] for g in doc["groups"]] == ["loads", "links", "names"]
    assert doc["groups"][0]["rows"][0] == {
        "where": "index.html:1",
        "what": "fonts.example  https://fonts.example/css2?family=Lora",
    }
    assert oa.report_text(doc) + "\n" == run("--from", str(pile)).stdout
    assert run("--from", str(pile), "--json").returncode == 42


def test_a_host_allowed_is_counted_and_not_listed(tmp_path):
    pile = folder(tmp_path, PAGES)
    got = run("--from", str(pile), "--allow", "Fonts.Example")
    assert got.returncode == 42 and "fonts.example" not in got.stdout.split("\n", 1)[1]
    assert got.stdout.startswith("outside-addresses: populated, 3 outside addresses in 2 of 3 files, to 1 host: cdn.example; 1 to hosts you allow, not listed; 1 XML namespace, never fetched\n")  # fmt: skip
    got = run("--from", str(pile), "--allow", "fonts.example", "--allow", "cdn.example")
    assert got.returncode == 0
    assert got.stdout == "outside-addresses: empty, 0 outside addresses in 0 of 3 files; 4 to hosts you allow, not listed; 1 XML namespace, never fetched\n"  # fmt: skip


def test_only_a_load_waits_on_you(tmp_path):
    pile = folder(
        tmp_path,
        {
            "a.html": '<a href="https://cdn.example/about">about</a>\n<p>https://cdn.example/x</p>\n'
        },
    )
    got = run("--from", str(pile))
    assert got.returncode == 0 and got.stdout.startswith(
        "outside-addresses: populated, 2 outside addresses in 1 of 1 file, to 1 host: cdn.example\n"
    )
    assert (
        "## links\n" in got.stdout
        and "## names\n" in got.stdout
        and "## loads" not in got.stdout
    )


def test_a_folder_with_nothing_outside_is_empty(tmp_path):
    got = run(
        "--from",
        str(folder(tmp_path, {"a.html": "<p>hello</p>\n", "b.js": "let a = 1;\n"})),
    )
    assert (
        got.returncode == 0
        and got.stdout
        == "outside-addresses: empty, 0 outside addresses in 0 of 2 files\n"
    )


def test_an_empty_folder_is_empty(tmp_path):
    got = run("--from", str(folder(tmp_path, {})))
    assert (
        got.returncode == 0
        and got.stdout
        == "outside-addresses: empty, 0 outside addresses in 0 of 0 files\n"
    )


def test_a_long_address_is_cut_short_in_its_row(tmp_path):
    long = "https://cdn.example/" + "a" * 200
    got = run("--from", str(folder(tmp_path, {"a.html": f'<img src="{long}">\n'})))
    row = got.stdout.splitlines()[2]
    assert row.endswith("…") and row.split("  ")[-1] == long[:99] + "…"
    exact = "https://cdn.example/" + "a" * 80
    got = run(
        "--from", str(folder(tmp_path / "b", {"a.html": f'<img src="{exact}">\n'}))
    )
    assert len(exact) == 100 and got.stdout.splitlines()[2].endswith(exact)


def test_only_pages_are_read_and_a_binary_or_oversize_one_is_passed_over(tmp_path):
    pile = folder(
        tmp_path,
        {
            "a.HTML": '<img src="https://cdn.example/a.png">\n',
            "b.txt": '<img src="https://no.example/a.png">\n',
        },
    )
    (pile / "c.js").write_bytes(b'fetch("https://bin.example/x")\0')
    (pile / "d.js").write_bytes(
        b'fetch("https://big.example/x")\n' + b"/" * (oa.kernel.MAX_FILE + 1)
    )
    (pile / "e.css").write_bytes(b"\xff\xfe url(https://bad.example/x)")
    for ext in (".htm", ".mjs", ".css", ".svg"):
        (pile / f"f{ext}").write_text('"https://ok.example/"\n')
    got = run("--from", str(pile))
    assert "in 5 of 5 files, to 2 hosts: cdn.example, ok.example\n" in got.stdout


def test_the_where_column_is_as_wide_as_its_longest_up_to_60(tmp_path):
    deep = "a" * 30 + "/" + "b" * 30 + "/long.html"
    pile = folder(
        tmp_path,
        {
            "a.html": '<img src="https://cdn.example/a.png">\n',
            deep: '<img src="https://cdn.example/b.png">\n',
        },
    )
    rows = run("--from", str(pile)).stdout.splitlines()[2:]
    assert (
        rows[0]
        == "  " + "a.html:1".ljust(60) + "  cdn.example  https://cdn.example/a.png"
    )
    assert rows[1] == f"  {deep}:1  cdn.example  https://cdn.example/b.png"


# ── a box ────────────────────────────────────────────────────────────────────
KERNEL = HERE.parents[2] / "kernel.py"
NOW = ["--now", "2026-12-01T09:00:00Z"]


def init(tmp_path: Path, *argv: str) -> Path:
    box = tmp_path / "box"
    got = subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(box), *argv, "--key", str(tmp_path / "key"), *NOW], capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0, got.stderr
    return box


def test_a_boxs_folder_is_read_as_a_folder_is(tmp_path):
    pile = folder(tmp_path, PAGES)
    box = init(tmp_path, "--pile", str(pile))
    got = run("--box", str(box))
    assert got.returncode == 42 and got.stdout == run("--from", str(pile)).stdout


def test_a_box_reading_several_places_is_read_in_each_named_as_the_box_names_them(
    tmp_path,
):
    site = folder(
        tmp_path / "s",
        {
            "index.html": '<img src="https://cdn.example/a.png">\n',
            "deep/play.js": 'fetch("https://api.example/x")\n',
        },
    )
    docs = folder(
        tmp_path / "d",
        {"about.html": '<a href="https://cdn.example/about">about</a>\n'},
    )
    box = init(tmp_path, "--from", f"site={site}", "--from", f"docs={docs}")
    got = run("--box", str(box))
    assert got.returncode == 42
    assert got.stdout == (
        "outside-addresses: populated, 3 outside addresses in 3 of 3 files, to 2 hosts: api.example, cdn.example\n"
        "## loads\n"
        "  site/deep/play.js:1  api.example  https://api.example/x\n"
        "  site/index.html:1    cdn.example  https://cdn.example/a.png\n"
        "## links\n"
        "  docs/about.html:1    cdn.example  https://cdn.example/about\n"
    )


def test_a_box_with_a_folder_and_another_place_reads_both(tmp_path):
    pile = folder(tmp_path, {"a.html": '<img src="https://one.example/a.png">\n'})
    site = folder(tmp_path / "s", {"b.html": '<img src="https://two.example/b.png">\n'})
    got = run(
        "--box", str(init(tmp_path, "--pile", str(pile), "--from", f"site={site}"))
    )
    assert [ln.split()[0] for ln in got.stdout.splitlines()[2:]] == [
        "a.html:1",
        "site/b.html:1",
    ]


def test_a_place_that_is_a_list_reads_the_pages_it_names_and_no_others(tmp_path):
    site = folder(
        tmp_path / "s",
        {
            "index.html": '<img src="https://cdn.example/a.png">\n',
            "deep/play.js": 'fetch("https://api.example/x")\n',
            "left-out.html": '<img src="https://out.example/a.png">\n',
            "notes.md": "https://not.a.page.example/\n",
            "gone.html": '<img src="https://gone.example/a.png">\n',
        },
    )
    lst = tmp_path / "pages.txt"
    lst.write_text(
        "".join(
            f"{site / rel}\n"
            for rel in ("index.html", "deep/play.js", "notes.md", "gone.html")
        )
    )
    box = init(tmp_path, "--from", f"site=@{lst}")
    (site / "gone.html").unlink()  # listed when the box was laid, gone since
    got = run("--box", str(box))
    assert (
        got.returncode == 42
        and "in 2 of 2 files, to 2 hosts: api.example, cdn.example\n" in got.stdout
    )
    assert [ln.split()[0] for ln in got.stdout.splitlines()[2:]] == [
        "site/deep/play.js:1",
        "site/index.html:1",
    ]


def test_a_box_with_no_pages_is_empty_and_allow_works_on_a_box(tmp_path):
    pile = folder(tmp_path, {"notes.md": "https://not.a.page.example/\n"})
    box = init(tmp_path, "--pile", str(pile))
    assert (
        run("--box", str(box)).stdout
        == "outside-addresses: empty, 0 outside addresses in 0 of 0 files\n"
    )
    (pile / "a.html").write_text('<img src="https://cdn.example/a.png">\n')
    got = run("--box", str(box), "--allow", "cdn.example", "--json")
    assert (
        got.returncode == 0
        and json.loads(got.stdout)["said"]
        == "0 outside addresses in 0 of 1 file; 1 to hosts you allow, not listed"
    )


def test_a_folder_that_isnt_a_box_is_refused_as_a_box(tmp_path):
    got = run("--box", str(tmp_path))
    assert (
        got.returncode == 2 and got.stderr == "refused: not a kernel box; init first\n"
    )


def test_a_box_or_a_folder_and_not_both(tmp_path):
    pile = folder(tmp_path, {"a.html": "x\n"})
    for argv in (
        ("--box", str(tmp_path), "--from", str(pile)),
        ("--box",),
        ("--box", str(tmp_path), "--box", str(tmp_path)),
    ):
        got = run(*argv)
        assert (
            got.returncode == 2
            and got.stderr.count("outside_addresses.py --") == 2
            and got.stdout == ""
        )


# ── the command line ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("argv", [(), ("--from",), ("x",), ("--from", "{pile}", "x"), ("--from", "{pile}", "--allow"), ("--from", "{pile}", "--from", "{pile}"), ("--allow", "a.example")])  # fmt: skip
def test_a_command_line_that_isnt_one_is_refused(tmp_path, argv):
    pile = folder(tmp_path, {"a.html": "x\n"})
    got = run(*(a.format(pile=pile) for a in argv))
    assert (
        got.returncode == 2
        and "outside_addresses.py --from FOLDER" in got.stderr
        and got.stdout == ""
    )


def test_a_folder_that_isnt_there_is_refused(tmp_path):
    got = run("--from", str(tmp_path / "nowhere"))
    assert (
        got.returncode == 2
        and got.stderr == f"refused: {tmp_path / 'nowhere'} isn't a folder\n"
    )
