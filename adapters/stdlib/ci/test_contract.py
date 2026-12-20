"""What every add-on promises alike, held for all of them in one place.

The command line: run with nothing, an add-on refuses (exit 2) and says how
to run it, by its own file name. Run right, it works; with one argument more,
against a real box, it refuses the same way, so the refusal is the command
line's and nothing else's.

The readers: each that writes a mirror (`mirror --from FOLDER --to MIRROR`)
keeps the one contract the readers share, whatever it reads. What it writes
fits what the kernel reads (no file over MAX_FILE, no line over MAX_CHUNK):
`check_fits` runs it again on its own sample with both limits shrunk, and BIG
makes a file of its kind that is really too big. It says
`wrote N files to MIRROR; skipped M`; the same folder gives the same bytes;
originals are never changed; hidden files and folders are never read; a
folder with nothing to read is 42; a mirror inside the folder, or the folder
inside the mirror, or a folder that isn't one, is refused and writes
nothing. `check_reader` is the contract, so a reader in adapters/deps (pdf)
runs it from its own tests, where its install is.

WILLOW_ONLY=NAME narrows both to one add-on: mutants.py runs an add-on's own
tests and its share of these, and nothing else.
"""

from __future__ import annotations

import importlib.util
import json
import os
import plistlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
STDLIB = ROOT / "adapters" / "stdlib"
KERNEL = ROOT / "kernel.py"
ONLY = os.environ.get("WILLOW_ONLY", "")
NOW = ["--now", "2026-10-23T00:00:00Z"]


def _docx(text: str) -> bytes:
    from io import BytesIO

    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body><w:p><w:r>'
                   f"<w:t>{text}</w:t></w:r></w:p></w:body></w:document>")  # fmt: skip
    return buf.getvalue()


def _zip(files: dict[str, str]) -> bytes:
    from io import BytesIO

    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def _png() -> bytes:
    import struct
    import zlib

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body))
            + kind
            + body
            + struct.pack(">I", zlib.crc32(kind + body))
        )

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"tEXt", b"Author\0Ana") + chunk(b"IDAT", zlib.compress(b"\0\xff\0\0")) + chunk(b"IEND", b""))  # fmt: skip


def _sqlite(script: str) -> bytes:
    import sqlite3
    import tempfile

    path = Path(tempfile.mkdtemp()) / "t.db"
    con = sqlite3.connect(path)
    con.executescript(script)
    con.commit()
    con.close()
    return path.read_bytes()


def _tar(files: dict[str, str]) -> bytes:
    import io
    import tarfile

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


#: files an add-on needs in the pile besides the default, by add-on
PILE_EXTRA: dict[str, dict[str, bytes]] = {
    # Cursor's tracking database, for the report to read
    "ai-code-tracking": {
        "ai-code-tracking.db": _sqlite(
            "CREATE TABLE scored_commits (commitHash TEXT, branchName TEXT, scoredAt INTEGER, "
            "linesAdded INTEGER, linesDeleted INTEGER, tabLinesAdded INTEGER, tabLinesDeleted INTEGER, "
            "composerLinesAdded INTEGER, composerLinesDeleted INTEGER, humanLinesAdded INTEGER, "
            "humanLinesDeleted INTEGER, commitMessage TEXT, commitDate TEXT, v1AiPercentage TEXT, "
            "v2AiPercentage TEXT);\n"
            "INSERT INTO scored_commits VALUES ('c0ffee1','main',1779072120000,10,2,3,0,5,1,2,1,"
            "'fix the tomato bed','2026-05-17T23:02:29-06:00','80.0','75.5');\n"
        )
    },
    # an entry with no permitted copy: almanac-keep answers before any fetch
    "almanac-keep": {
        "catalog.json": b'{"entries": [{"id": "tides", "status": "dark", '
        b'"recovery": [{"url": "https://x.example/", "permission": "excluded"}]}]}'
    },
    # sort's report placing the default pile's garden.md: land copies it
    "land": {
        "sort.json": b'{"addon": "sort", "state": "populated", "said": "", '
        b'"groups": [{"name": "garden", "rows": [{"where": "garden.md", "what": "1 hit"}]}]}'
    },
    # no pull request open: restack-open answers before any fetch or push
    "restack-open": {"open-prs.json": b"[]"},
    "scrub": {"photo.png": _png()},
    # a category of the person's own, which the default pile's garden.md holds
    "sort": {"categories.txt": b"garden: tomatoes, sun\n"},
    "sort-ask": {"categories.txt": b"garden: tomatoes, sun\n"},
    # WordNet's eight database files, empty: a dictionary with no word in it
    "synonyms": {
        f"{part}.{kind}": b""
        for kind in ("noun", "verb", "adj", "adv")
        for part in ("index", "data")
    },
    # a GGUF header with no keys and no tensors: a card that says so
    "weights-card": {"m.gguf": b"GGUF\x03" + b"\0" * 16},
    # a card pinning another file of the same size: it differs, 42
    "weights-pin": {
        "m.bin": b"weights",
        "m.md": b"<!-- willow-model\nsha256: " + b"0" * 64 + b"\nbytes: 7\n-->\n",
    },
}

#: one small readable file per reader, by the name it is written under
READERS: dict[str, tuple[str, dict[str, bytes]]] = {
    "agent-transcript": ("agent_transcript.py", {"sess.jsonl": (
        b'{"type":"user","sessionId":"s1","origin":{"kind":"human"},'
        b'"message":{"role":"user","content":"When is the dentist?"}}\n'
        b'{"type":"assistant","sessionId":"s1","message":{"role":"assistant",'
        b'"content":[{"type":"text","text":"Tuesday at 3."}]}}\n')}),
    "ai-code-tracking": ("ai_code_tracking.py", {"ai-code-tracking.db": _sqlite(
        "CREATE TABLE scored_commits (commitHash TEXT, branchName TEXT, scoredAt INTEGER, "
        "linesAdded INTEGER, linesDeleted INTEGER, tabLinesAdded INTEGER, tabLinesDeleted INTEGER, "
        "composerLinesAdded INTEGER, composerLinesDeleted INTEGER, humanLinesAdded INTEGER, "
        "humanLinesDeleted INTEGER, commitMessage TEXT, commitDate TEXT, v1AiPercentage TEXT, "
        "v2AiPercentage TEXT);\n"
        "INSERT INTO scored_commits VALUES ('c0ffee1','main',1779072120000,10,2,3,0,5,1,2,1,"
        "'fix the tomato bed','2026-05-17T23:02:29-06:00','80.0','75.5');\n"
    )}),
    "almanac": ("almanac.py", {"catalog.json": (
        '{"name": "Made-Up Almanac", "entries": [{"id": "tide-gauge-records", '
        '"title": "Tide Gauge Records", "source": {"canonical_url": '
        '"https://stats.example.org/tides"}, "status": "live"}]}\n').encode()}),
    "apple-mail": ("apple_mail.py", {"12.emlx": (
        b"80        \nFrom: Ada Example <ada@example.org>\nSubject: Roof estimate\n\nThe estimate is in.\n"
        b'<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0"><dict><key>date-received</key>'
        b"<integer>1791964000</integer><key>flags</key><integer>8590195713</integer></dict></plist>\n")}),
    "asciidoc": ("asciidoc.py", {"tides.adoc": (
        b"= Tides of the Estuary\nAda Example\n:revdate: 2024-03-03\n\n== Method\n\n"
        b"We measure the tide at *six* harbours.footnote:[Calibrated in March.]\n\n"
        b"|===\n| Harbour | Gauges\n| Leeds | 6\n|===\n"
    )}),
    "bank": ("bank.py", {"statement.csv": (
        b'Date,Description,Amount,Balance\n2024-03-05,ACME PAYROLL,2000.00,3000.00\n2024-03-02,TESCO STORES 3241,-45.20,1000.00\n'
    )}),
    "bibtex": ("bibtex.py", {"refs.bib": (
        b'% a comment\n@string{jms = "Journal of Made-Up Studies"}\n@article{smith2020,\n  author = {Example, Ada and Sample, Cy},\n'
        b'  title = {Tides of the {E}stuary},\n  journal = jms,\n  year = 2020, volume = {12}, number = {3}, pages = {45--67},\n'
        b'  doi = "10.1000/xyz123", keywords = {tides, estuaries},\n  abstract = {We measure the tide at six harbours.}\n}\n'
    )}),
    "bookmarks": ("bookmarks.py", {"bookmarks.html": (
        b'<!DOCTYPE NETSCAPE-Bookmark-file-1>\n<TITLE>Bookmarks</TITLE>\n<H1>Bookmarks</H1>\n<DL><p>\n'
        b'    <DT><A HREF="https://example.org/tomatoes" ADD_DATE="1709378130" TAGS="garden">Tomato growing guide</A>\n'
        b'    <DD>Staking and pruning.\n</DL><p>\n')}),
    "books": ("books.py", {"My Clippings.txt": (
        "Made-Up Harbour (Ada Example)\n- Your Highlight on page 12 | Location 180 | "
        "Added on Sunday, 3 March 2024 10:15:22\n\nThe tide keeps its own calendar.\n"
        "==========\n").encode()}),
    "build-logs": ("build_logs.py", {"run.log": (
        b"2026-10-29T03:28:14.1000000Z ##[group]Run actions/checkout@v7\n2026-10-29T03:28:14.2000000Z with:\n2026-10-29T03:28:14.3000000Z ##[endgroup]\n"
        b"2026-10-29T03:28:15.0000000Z ##[group]Run pytest\n2026-10-29T03:28:15.5000000Z \x1b[31mFAILED\x1b[0m tests/test_garden.py::test_sun - assert 5 == 6\n"
        b"2026-10-29T03:28:16.0000000Z ===== 1 failed, 40 passed in 2.31s =====\n2026-10-29T03:28:17.0000000Z ##[error]Process completed with exit code 1.\n"
        b"2026-10-29T03:28:18.0000000Z Post job cleanup.\n"
    )}),
    "calendar": ("cal.py", {"home.ics": (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nDTSTART:20261028T140000Z\r\n"
        "SUMMARY:Dentist\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n").encode()}),
    "call-graph": ("call_graph.py", {"garden.py": (
        b"def water(bed):\n    return bed * 2\n\n\ndef morning():\n    return water(3)\n")}),
    "chats": ("chats.py", {"chat.txt": (
        "[13/12/2024, 08:10:00] Dev Raman: I can do 600 tonight\n"
        "[13/12/2024, 08:11:00] Ada: Done\n").encode()}),
    "chordpro": ("chordpro.py", {"estuary.cho": (
        b"{title: Down by the Estuary}\n{artist: Ada Example}\n{key: G}\n{capo: 2}\n# a comment\n\n{start_of_verse}\n"
        b"[G]Down by the [C]estuary the [D]tide comes [Em]in\n{end_of_verse}\n{soc}\nOh, the [G]water, the [D]water\n{eoc}\n"
    )}),
    "clauses": ("clauses.py", {"terms.html": (
        "<h1>Terms</h1><p>We keep your data. We delete it on request.</p>\n").encode()}),
    "code-comments": ("code_comments.py", {"cache.py": (
        b'"""Module docstring.\n\nSecond line."""\n# A cache of parsed answers.\nTTL = 60  # seconds an entry lives\ns = "# not a comment"\n\n\ndef f():\n    """Do the thing."""\n    return 1\n'
    )}),
    "codebase-memory": ("codebase_memory.py", {"graph.db": _sqlite(
        "CREATE TABLE symbols (fqn TEXT, name TEXT, kind TEXT, file_path TEXT, "
        "start_line INTEGER);\n"
        "CREATE TABLE edges (source_fqn TEXT, target_fqn TEXT, edge_type TEXT);\n"
        "INSERT INTO symbols VALUES ('mod.run','run','function','mod.py',10);\n"
    )}),
    "corpus-lens": ("corpus_lens.py", {"report.md": (
        b"# corpuslens report\n\n"
        b"- **steering_density** - 70.0% of your prompt turns arrive mid-task.\n"
        b"- **composition_mix** - You authored code in 0.0% of your prompts.\n")}),
    "csv-rows": ("csv_rows.py", {"census.csv": (
        b"Surname,Forename,Townland,Age,Occupation\n"
        b"Considine,Patrick,Caherfeenick,17,Farm Labourer\n"
    )}),
    "cursor-chats": ("cursor_chats.py", {"store.db": _sqlite(
        "CREATE TABLE meta (key TEXT, value TEXT);\n"
        "CREATE TABLE blobs (id TEXT, data BLOB);\n"
        "INSERT INTO meta VALUES ('0', '"
        + b'{"agentId":"c1","latestRootBlobId":"'.hex() + ("cc" * 32).encode().hex()
        + b'","name":"Dentist","createdAt":1788174000000}'.hex() + "');\n"
        "INSERT INTO blobs VALUES ('" + "aa" * 32 + "', X'"
        + b'{"role":"user","content":"When is the dentist?"}'.hex() + "');\n"
        "INSERT INTO blobs VALUES ('" + "bb" * 32 + "', X'"
        + b'{"role":"assistant","content":"Tuesday at 3."}'.hex() + "');\n"
        "INSERT INTO blobs VALUES ('" + "cc" * 32 + "', X'"
        + ("0a20" + "aa" * 32 + "0a20" + "bb" * 32) + "');\n"
    )}),
    "day-one": ("day_one.py", {"Journal.json": (
        b'{"metadata":{"version":"1.0"},"entries":['
        b'{"creationDate":"2024-03-03T09:00:00Z","text":"Second entry\\\\.","tags":["garden","spring"],"starred":true,"location":{"placeName":"Kitchen","localityName":"Leeds","country":"United Kingdom"},"weather":{"conditionsDescription":"Cloudy","temperatureCelsius":7.6}},'
        b'{"creationDate":"2024-03-02T08:15:00Z","text":"Planted out the tomatoes. It was 5\\\\-6 degrees\\\\!"},'
        b'{"creationDate":"2024-03-01T00:00:00Z","text":"  "}]}'
    )}),
    "discord": ("discord.py", {"discord.zip": (
        _zip({
        "Messages/index.json": '{"123": "Direct Message with ben", "456": "garden"}',
        "Messages/c123/channel.json": '{"id":"123","type":1}',
        "Messages/c123/messages.json": '[{"ID":"1","Timestamp":"2024-03-02 08:16:00","Contents":"See you  Saturday.","Attachments":""},{"ID":"2","Timestamp":"2024-03-02 08:20:00","Contents":"","Attachments":"https://cdn/x.png"},{"ID":"3","Timestamp":"2024-03-02 08:21:00","Contents":"","Attachments":""}]',
        "Messages/c456/channel.json": '{"id":"456","type":0,"name":"garden","guild":{"id":"9","name":"Garden Club"}}',
        "Messages/c456/messages.csv": 'ID,Timestamp,Contents,Attachments\n7,2024-03-02 08:15:30,"Six hours of sun.",\n',
        })
    )}),
    "dotfiles": ("dotfiles.py", {"bashrc": b"export EDITOR=nvim\nalias ll='ls -la'\n"}),
    "equations": ("equations.py", {"main.tex": (
        b"\\documentclass{article}\n\\begin{document}\nThe tide obeys\n\\begin{equation}\ny = mx + b \\label{eq:tide}\n\\end{equation}\n"
        b"at every harbour.\n\\end{document}\n"
    )}),
    "evernote": ("evernote.py", {"Garden.enex": (
        b'<?xml version="1.0" encoding="UTF-8"?><en-export export-date="20240306T000000Z"><note><title>Allotment plan</title>'
        b'<content><![CDATA[<?xml version="1.0" encoding="UTF-8"?><en-note><div>Plot 14 gets the beans.</div><div><en-todo checked="true"/>Order seed</div><div><en-todo/>Fix the gate</div></en-note>]]></content>'
        b'<created>20240303T101500Z</created><updated>20240305T080000Z</updated><tag>garden</tag><tag>plots</tag>'
        b'<note-attributes><author>Ada Example</author><source-url>https://example.org/plots</source-url></note-attributes>'
        b'<resource><resource-attributes><file-name>plan.pdf</file-name></resource-attributes></resource></note></en-export>'
    )}),
    "family-tree": ("family_tree.py", {"family.ged": (
        b"0 HEAD\n1 CHAR UTF-8\n0 @I1@ INDI\n1 NAME John /Smith/\n1 BIRT\n2 DATE 2 Mar 1850\n2 PLAC Leeds\n1 DEAT\n2 DATE 1920\n2 PLAC York\n"
        b"1 FAMC @F1@\n1 FAMS @F2@\n1 NOTE A weaver\n2 CONC  and a singer.\n2 CONT Second line.\n"
        b"0 @I2@ INDI\n1 NAME Mary /Brown/\n1 FAMS @F2@\n0 @I4@ INDI\n1 NAME Arthur /Smith/\n0 @I5@ INDI\n1 NAME Ann /Jones/\n"
        b"0 @F1@ FAM\n1 HUSB @I4@\n1 WIFE @I5@\n1 CHIL @I1@\n0 @F2@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n1 MARR\n2 DATE 1875\n2 PLAC Hull\n0 TRLR\n"
    )}),
    "gh-json": ("gh_json.py", {"issues.json": (
        b'[{"number":14,"title":"Move tomatoes to bed 2","state":"MERGED","createdAt":"2024-03-04T09:00:00Z","author":{"login":"ben"},"headRefName":"bed-2","mergedAt":"2024-03-05T10:00:00Z"},'
        b'{"number":12,"title":"Tomatoes want more sun","state":"OPEN","createdAt":"2024-03-02T08:15:00Z","author":{"login":"ana"},"body":"The bed by the  fence\\nis shaded.",'
        b'"labels":[{"name":"bug"},{"name":"garden"}],"comments":[{"author":{"login":"ben"},"createdAt":"2024-03-03T10:00:00Z","body":"Move them."},{"body":" "}]},'
        b'{"databaseId":1234,"name":"ci","workflowName":"CI","conclusion":"failure","headBranch":"main","createdAt":"2024-03-04T09:30:00Z","displayTitle":"Move tomatoes"}]'
    )}),
    "goodreads": ("goodreads.py", {"goodreads_library_export.csv": (
        b'Book Id,Title,Author,My Rating,Date Read,Date Added,Bookshelves,Exclusive Shelf,My Review,Private Notes\n'
        b'1,The Hobbit,J.R.R. Tolkien,4,2024/03/02,2023/01/05,"fantasy, favourites",read,A comfort   read.,secret\n'
        b'2,Dune,Frank Herbert,0,,2024/03/09,,currently-reading,,\n'
        b'3,Piranesi,Susanna Clarke,0,,2023/12/01,,to-read,,\n'
    )}),
    "google-keep": ("google_keep.py", {"Shopping.json": (
        b'{"color":"DEFAULT","isTrashed":false,"isPinned":true,"title":"Shopping","userEditedTimestampUsec":1710000000000000,"createdTimestampUsec":1709380000000000,'
        b'"labels":[{"name":"home"},{"name":"food"}],"listContent":[{"text":"milk","isChecked":false},{"text":"eggs","isChecked":true},{"text":" ","isChecked":false}]}'
    )}),
    "health": ("health.py", {"export.xml": (
        b'<?xml version="1.0"?><HealthData locale="en_GB"><Record type="HKQuantityTypeIdentifierStepCount" unit="count" startDate="2024-03-02 07:00:00 +0000" value="5000"/>'
        b'<Record type="HKQuantityTypeIdentifierStepCount" unit="count" startDate="2024-03-02 12:00:00 +0000" value="3123"/>'
        b'<Record type="HKQuantityTypeIdentifierDistanceWalkingRunning" unit="mi" startDate="2024-03-02 07:00:00 +0000" value="3.6"/>'
        b'<Record type="HKQuantityTypeIdentifierHeartRate" unit="count/min" startDate="2024-03-02 07:00:00 +0000" value="70"/>'
        b'<Record type="HKQuantityTypeIdentifierHeartRate" unit="count/min" startDate="2024-03-02 08:00:00 +0000" value="72"/>'
        b'<Record type="HKQuantityTypeIdentifierBodyMass" unit="lb" startDate="2024-03-02 06:00:00 +0000" value="160"/>'
        b'<Record type="HKQuantityTypeIdentifierBodyMass" unit="kg" startDate="2024-03-02 09:00:00 +0000" value="72.4"/>'
        b'<Record type="HKQuantityTypeIdentifierStepCount" unit="count" startDate="2024-03-03 07:00:00 +0000" value="10442"/>'
        b'<Record type="HKCategoryTypeIdentifierSleepAnalysis" startDate="2024-03-03 01:00:00 +0000" value="HKCategoryValueSleepAnalysisAsleep"/>'
        b'<Workout workoutActivityType="HKWorkoutActivityTypeRunning" startDate="2024-03-03 07:00:00 +0000"/></HealthData>'
    )}),
    "home-sensors": ("home_sensors.py", {"history.json": (
        b'[[{"entity_id":"sensor.kitchen_temp","state":"21.0","last_changed":"2024-03-02T08:00:00+00:00","attributes":{"unit_of_measurement":"C","friendly_name":"Kitchen temperature"}},'
        b'{"entity_id":"sensor.kitchen_temp","state":"21.8","last_changed":"2024-03-02T20:00:00+00:00","attributes":{}},'
        b'{"entity_id":"sensor.kitchen_temp","state":"unavailable","last_changed":"2024-03-02T21:00:00+00:00"},'
        b'{"entity_id":"sensor.kitchen_temp","state":"20.9","last_changed":"2024-03-03T08:00:00+00:00"}],'
        b'[{"entity_id":"sensor.hall_humidity","state":"48.5","last_changed":"2024-03-02T09:00:00+00:00","attributes":{"unit_of_measurement":"%","friendly_name":"Hall, humidity"}}],'
        b'[{"entity_id":"light.hall","state":"on","last_changed":"2024-03-02T09:00:00+00:00"}]]'
    )}),
    "hurdat2": ("hurdat2.py", {"hurdat2.txt": (
        b"AL152017,              MARIA,      1,\n"
        b"20170920, 1015, L, HU, 18.0N,  65.9W, 135,  920,    0,    0,    0,    0,    0,    0,    0,    0,    0,    0,    0,    0, -999\n"
    )}),
    "irc": ("irc.py", {"irc.libera.#garden.weechatlog": (
        b"2024-03-02 08:15:30\tana\tSix hours of sun, I read.\n2024-03-02 08:15:50\t--> \tben (~b@host) has joined #garden\n"
        b"2024-03-02 08:16:01\t *\tben waves\n2024-03-03 19:40:00\tben\tThe slugs are winning.\n"
    )}),
    "jeles": ("jeles.py", {"seed.json": (
        b'{"pairs": [{"source_text": "how much sun do tomatoes want", '
        b'"target_text": "Six hours."}]}\n')}),
    "jira": ("jira.py", {"export.xml": (
        b'<rss version="0.92"><channel><item><title>[GARDEN-12] Tomatoes want more sun</title><key id="1">GARDEN-12</key><summary>Tomatoes want more sun</summary>'
        b'<type>Bug</type><status>Open</status><reporter username="a">ana</reporter><assignee username="b">ben</assignee><created>Sat, 2 Mar 2024 08:15:00 +0000</created>'
        b'<description>&lt;p&gt;The bed by the  fence is shaded.&lt;/p&gt;</description><labels><label>garden</label><label>urgent</label></labels>'
        b'<comments><comment id="1" author="ben" created="Sun, 3 Mar 2024 10:00:00 +0000">Move them to bed 2.</comment></comments></item>'
        b'<item><title>[GARDEN-3] Order seed</title><key id="2">GARDEN-3</key><type>Task</type><status>Done</status><reporter>cy</reporter><assignee>Unassigned</assignee><created>Fri, 1 Mar 2024 09:00:00 +0000</created></item></channel></rss>'
    )}),
    "joplin": ("joplin.py", {"notes.jex": (
        _tar({
        "aaa.md": "Garden\n\nid: aaa\nparent_id: \ncreated_time: 2024-01-01T00:00:00.000Z\ntype_: 2",
        "bbb.md": "Veg\n\nid: bbb\nparent_id: aaa\ntype_: 2",
        "n1.md": "Tomato notes\n\nPlant out after the last frost.\nSecond line.\n\nid: n1\nparent_id: bbb\ncreated_time: 2024-03-02T08:00:00.000Z\nupdated_time: 2024-03-05T09:30:00.000Z\ndeleted_time: 0\ntype_: 1",
        "n2.md": "Bin day\n\nid: n2\nparent_id: \ncreated_time: 2024-04-01T00:00:00.000Z\ntype_: 1",
        "gone.md": "Old\n\nrubbish\n\nid: g\nparent_id: bbb\ndeleted_time: 1710000000000\ntype_: 1",
        "tag.md": "mytag\n\nid: t\ntype_: 5",
        "resources/pic.png": "not markdown",
        })
    )}),
    "jrnl": ("jrnl.py", {"journal.txt": (
        "[2024-03-03 10:15] Fixed the gate.\nThe hinge wanted oil, not force.\n\n"
        "[2024-03-04 09:00] Rain all day.\n").encode()}),
    "json-paths": ("json_paths.py", {"orders.json": (
        b'{"shop": "Hollow Lane", "orders": [{"id": 7, "items": [{"name": "leeks", "qty": 2}]},'
        b' {"id": 8, "items": [{"name": "oats", "qty": 1}]}]}\n'
    ), "log.jsonl": b'{"day": "2026-03-02", "said": "the boiler is fixed"}\nnot json\n'}),
    "jupyter": ("jupyter.py", {"tides.ipynb": (
        b'{"nbformat": 4, "nbformat_minor": 5, "metadata": {"kernelspec": {"name": "python3", "display_name": "Tide analysis"}, "language_info": {"name": "python"}},'
        b' "cells": [{"cell_type": "markdown", "source": ["# Tides at the estuary\\n", "Six harbours."]},'
        b' {"cell_type": "code", "source": "df = load(\\"harbours.csv\\")\\nprint(len(df))", "outputs": [{"output_type": "stream", "name": "stdout", "text": ["6 rows\\n"]},'
        b' {"output_type": "display_data", "data": {"image/png": "iVBORw0KGgo=", "text/plain": ["<Figure size 640x480>"]}}]}]}'
    )}),
    "karakeep": ("karakeep.py", {"karakeep.json": (
        b'{"bookmarks":[{"createdAt":1710000000,"title":"Tomato growing guide","tags":["garden",{"name":"veg"}],"note":"Read the  staking section.","summary":"How to grow tomatoes.",'
        b'"content":{"type":"link","url":"https://example.org/tomatoes","description":"A guide\\nto tomatoes."}},'
        b'{"createdAt":"2024-02-01T10:00:00Z","title":"","content":{"type":"text","text":"Remember   the basil."}}]}'
    )}),
    "latex": ("latex.py", {"main.tex": (
        b"\\documentclass{article}\n\\usepackage{amsmath}\n\\title{Tides of the Estuary}\n\\author{Ada Example}\n\\begin{document}\n\\maketitle\n"
        b"\\section{Method}\\label{sec:m}\nWe measure the tide at six harbours \\cite{smith2020}. % a comment\n"
        b"The result is $x = 1$ and\n\\begin{equation}\ny = mx + b\n\\end{equation}\nholds \\emph{everywhere}.\n\\end{document}\n"
    )}),
    "letterboxd": ("letterboxd.py", {"diary.csv": (
        b'Date,Name,Year,Letterboxd URI,Rating,Rewatch,Review,Tags,Watched Date\n'
        b'2024-03-05,Heat,1995,https://boxd.it/1,4.5,Yes,,"crime, night",2024-03-02\n'
        b'2024-03-10,Paddington 2,2017,https://boxd.it/2,4,,Funnier than it has   any right to be.,,2024-03-09\n'
    )}),
    "linkedin": ("linkedin.py", {"messages.csv": (
        b'CONVERSATION ID,CONVERSATION TITLE,FROM,SENDER PROFILE URL,TO,RECIPIENT PROFILE URLS,DATE,SUBJECT,CONTENT,FOLDER\n'
        b'c1,,Ana Lopez,https://x/a,Ben Ruiz,https://x/b,2024-03-02 08:15:30 UTC,Garden talk,Are you   coming on Saturday?,INBOX\n'
        b'c1,,Ben Ruiz,https://x/b,Ana Lopez,https://x/a,2024-03-02 08:20:00 UTC,,Yes!,SENT\n'
        b'c2,,Cy,https://x/c,Ben Ruiz,https://x/b,2024-03-01 09:00:00 UTC,,,INBOX\n'
    )}),
    "listening": ("listening.py", {"StreamingHistory0.json": (
        b'[{"endTime":"2024-03-02 09:02","artistName":"Nina Simone","trackName":"Sinnerman","msPlayed":620000},'
        b'{"endTime":"2024-03-02 08:15","artistName":"X","trackName":"Skipped","msPlayed":29999},'
        b'{"ts":"2024-03-02T07:30:00Z","master_metadata_track_name":"Feeling Good","master_metadata_album_artist_name":"Nina Simone","ms_played":175500},'
        b'{"ts":"2024-03-03T10:00:00Z","episode_name":"Staking tomatoes","episode_show_name":"Garden Radio","ms_played":1450000},'
        b'{"ts":"2024-03-03T11:00:00Z","ms_played":60000}]'
    )}),
    "location-history": ("location_history.py", {"2024_MARCH.json": (
        b'{"timelineObjects":[{"activitySegment":{"activityType":"WALKING","distance":1500,"duration":{"startTimestamp":"2024-03-02T09:10:00Z","endTimestamp":"2024-03-02T09:40:00Z"}}},'
        b'{"placeVisit":{"location":{"name":"Kitchen Cafe","address":"1 High St, Leeds"},"duration":{"startTimestamp":"2024-03-02T08:15:00.000Z","endTimestamp":"2024-03-02T09:10:00.000Z"}}},'
        b'{"placeVisit":{"location":{},"duration":{"startTimestamp":"2024-03-02T23:00:00Z","endTimestamp":"2024-03-03T07:00:00Z"}}},{"placeVisit":{"duration":{}}}]}'
    )}),
    "lockfiles": ("lockfiles.py", {"package-lock.json": (
        b'{"lockfileVersion":3,"packages":{"":{"name":"app","version":"1.0.0"},"node_modules/lodash":{"version":"4.17.21","resolved":"x","integrity":"y"},'
        b'"node_modules/left-pad":{"version":"1.3.0"},"node_modules/a/node_modules/left-pad":{"version":"0.0.3"},"node_modules/@scope/pkg":{"version":"2.0.0"},"node_modules/bad":{}}}'
    )}),
    "logs": ("logs.py", {"syslog.log": (
        b"Mar  2 08:15:30 host sshd[1234]: Accepted publickey for ana from 10.0.0.2\nMar  2 08:16:01 host cron: (root) CMD (run-parts /etc/cron.hourly)\n"
        b"    at stack frame\n2024-03-02T08:17:00.123456+00:00 host app[7]: started\n"
    )}),
    "mail": ("mail.py", {"roof.eml": (
        "From: Ada Example <ada@example.org>\nDate: Thu, 14 Oct 2026 09:15:00 +0100\n"
        "Subject: Roof estimate\n\nThe estimate is in.\n").encode()}),
    "man-pages": ("man_pages.py", {"ls.1": (
        b'.\\" a comment\n.TH LS 1 "March 2024" "coreutils" "User Commands"\n.SH NAME\nls \\- list directory contents\n.SH SYNOPSIS\n.B ls\n[\\fIOPTION\\fR]... [\\fIFILE\\fR]...\n'
        b'.SH DESCRIPTION\nList information about the \\fBFILE\\fRs.\n.TP\n.BR \\-a ", " \\-\\-all\ndo not ignore entries starting with \\&.\n.PP\nSecond \\(em paragraph.\n'
    )}),
    "markdown": ("markdown.py", {"progress.md": (
        b"---\ndate: 2024-03-03\ntags: [study]\n---\n# AAT Level 4\n\n| unit | mark |\n|---|---|\n| APMA | 71% |\n\n"
        b"## Next\n- [ ] book **BSTX**, see [the portal](https://aat.example/book) and [[Exam plan]]\n"
        # a paragraph saved as one line, and a table row, past the kernel's
        # 500 characters: their pieces are each placed on the source line
        + b" ".join(b"revision%d" % i for i in range(80)) + b"\n\n"
        + b"| " + b" | ".join(b"cell%d " % n + b"word " * 30 for n in range(6)) + b" |\n"
    )}),
    "mastodon": ("mastodon.py", {"outbox.json": (
        b'{"type":"OrderedCollection","orderedItems":['
        b'{"type":"Create","published":"2024-03-03T19:40:00Z","object":{"type":"Note","summary":"gardening","content":"<p>The slugs are <b>winning</b>.</p>","inReplyTo":"https://x/1",'
        b'"attachment":[{"type":"Document","mediaType":"image/jpeg","name":"slug on a leaf"},{"type":"Document","mediaType":"video/mp4","name":"clip"},{"mediaType":"image/png"}]}},'
        b'{"type":"Announce","published":"2024-03-02T10:00:00Z","object":"https://x/2"},'
        b'{"type":"Create","published":"2024-03-02T08:15:00Z","object":{"type":"Note","content":"<p>Planted out the tomatoes   today.</p>"}}]}'
    )}),
    "matrix": ("matrix.py", {"room.json": (
        b'{"room_name":"Garden Club","topic":"Plants","messages":['
        b'{"type":"m.room.message","sender":"@ben:example.org","origin_server_ts":1709367360000,"content":{"msgtype":"m.emote","body":"waves"}},'
        b'{"type":"m.room.message","sender":"@ana:example.org","origin_server_ts":1709367300000,"content":{"msgtype":"m.text","body":"Six  hours of sun."}},'
        b'{"type":"m.room.member","sender":"@ben:example.org","origin_server_ts":1709367000000,"content":{"membership":"join"}},'
        b'{"type":"m.room.message","sender":"@ana:example.org","origin_server_ts":1709367400000,"content":{"msgtype":"m.image","body":"tomato.png"}},'
        b'{"type":"m.room.message","sender":"@ana:example.org","origin_server_ts":1709367500000,"content":{"msgtype":"m.text","body":""}}]}'
    )}),
    "mediawiki": ("mediawiki.py", {"dump.xml": (
        b'<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.10/" version="0.10"><siteinfo><sitename>Garden</sitename></siteinfo>'
        b'<page><title>Tomatoes</title><ns>0</ns><id>1</id><revision><timestamp>2024-01-01T10:00:00Z</timestamp><text xml:space="preserve">old text</text></revision>'
        b'<revision><timestamp>2024-03-03T10:00:00Z</timestamp><text xml:space="preserve">\'\'\'Tomatoes\'\'\' want [[sun|six hours of sun]].{{cite|x}}&lt;ref&gt;n&lt;/ref&gt;\n== Growing ==\n* plant in [[Bed 2]]\n[[Category:Veg]]</text></revision></page>'
        b'<page><title>Maters</title><ns>0</ns><id>2</id><revision><timestamp>2024-02-02T00:00:00Z</timestamp><text>#REDIRECT [[Tomatoes]]</text></revision></page></mediawiki>'
    )}),
    "meta-archive": ("meta_archive.py", {"message_1.json": (
        b'{"participants":[{"name":"Ana"},{"name":"Ben"}],"title":"Garden chat","messages":['
        b'{"sender_name":"Ben","timestamp_ms":1709370000000,"content":"Caf\xc3\x83\xc2\xa9 later?"},'
        b'{"sender_name":"Ana","timestamp_ms":1709367300000,"content":"Six  hours of sun."},{"sender_name":"Ana","timestamp_ms":1709367400000,"photos":[{}]}]}'
    )}),
    "month-first": ("month_first.py", {"letter.md": (
        "Hearing moved to 11/03/2026.\n").encode()}),
    "musicxml": ("musicxml.py", {"song.musicxml": (
        b'<?xml version="1.0"?><score-partwise version="3.1"><work><work-title>Evening Song</work-title></work>'
        b'<identification><creator type="composer">Ana Example</creator><creator type="lyricist">Ben Sample</creator></identification>'
        b'<part-list><score-part id="P1"><part-name>Soprano</part-name></score-part></part-list>'
        b'<part id="P1"><measure number="1"><attributes><key><fifths>1</fifths><mode>major</mode></key><time><beats>3</beats><beat-type>4</beat-type></time></attributes>'
        b'<direction><direction-type><words>Andante</words></direction-type><sound tempo="72"/></direction>'
        b'<direction><direction-type><dynamics><p/></dynamics></direction-type></direction>'
        b'<note><pitch><step>G</step><octave>4</octave></pitch><lyric number="1"><syllabic>begin</syllabic><text>Ev</text></lyric></note>'
        b'<note><pitch><step>A</step><octave>4</octave></pitch><lyric number="1"><syllabic>end</syllabic><text>ening</text></lyric></note>'
        b'<note><pitch><step>B</step><octave>4</octave></pitch><lyric number="1"><syllabic>single</syllabic><text>comes</text></lyric><lyric number="2"><syllabic>single</syllabic><text>Morn</text></lyric></note></measure></part></score-partwise>'
    )}),
    "nestor": ("nestor.py", {"nestor.db": _sqlite(
        "CREATE TABLE tm_pairs (source_text TEXT, verifier TEXT, status TEXT, "
        "created_at TEXT);\n"
        "INSERT INTO tm_pairs VALUES ('tomatoes want sun','ada','sealed',"
        "'2026-10-01');\n"
    )}),
    "notation": ("notation.py", {"main.tex": (
        b"\\documentclass{article}\n\\begin{document}\nThe tide height $h$ obeys\n"
        b"\\begin{equation}\nh = mt + b \\label{eq:tide}\n\\end{equation}\nat every harbour.\n\\end{document}\n"
    )}),
    "notes": ("notes.py", {"garden.md": b"Tomatoes want [[sun]].\n"}),
    "notion": ("notion.py", {"notion.zip": (
        _zip({
        "Garden 0123456789abcdef0123456789abcdef.md": "# Garden\n\nIntro.\n",
        "Garden/Veg 11111111111111111111111111111111/Tomato notes 22222222222222222222222222222222.md": "# Tomato notes\n\nCreated: March 2, 2024 8:15 AM\nPlant out after the last frost.\n",
        "Garden/Seed orders 33333333333333333333333333333333.csv": "Name,Qty,Supplier\nBasil,3,Seeds Ltd\n,,\n",
        "Garden/photo.png": "not text",
        })
    )}),
    "oakenscroll": ("oakenscroll.py", {"office.db": _sqlite(
        "CREATE TABLE predictions (id TEXT PRIMARY KEY, claim TEXT NOT NULL, "
        "confidence REAL NOT NULL, stated_at INTEGER NOT NULL, due INTEGER, "
        "tags TEXT NOT NULL DEFAULT '[]');\n"
        "CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "prediction_id TEXT NOT NULL, kind TEXT NOT NULL, confidence REAL, "
        "outcome INTEGER, note TEXT, evidence TEXT, at INTEGER NOT NULL);\n"
        "INSERT INTO predictions VALUES ('a1b2c3d4','tomatoes want sun',0.7,"
        "1790000000,NULL,'[]');\n")}),
    "office": ("office.py", {"letter.docx": _docx("The roof is fixed.")}),
    "opml": ("opml.py", {"subs.opml": (
        b'<?xml version="1.0"?>\n<opml version="1.0"><head><title>Feeds</title></head><body>'
        b'<outline text="Gardening"><outline type="rss" text="Hedgerow Diaries" '
        b'xmlUrl="https://hedgerow.example.org/feed.xml"/></outline></body></opml>\n'
    )}),
    "orders": ("orders.py", {"Retail.OrderHistory.1.csv": (
        b'Website,Order ID,Order Date,Currency,Unit Price,Total Owed,Product Name,Order Status\n'
        b'Amazon.co.uk,026-1234567-8901234,2024-03-02T08:15:00Z,GBP,4.5,"4.50",Basil seeds,   3 packets,Closed\n'
        b'Amazon.co.uk,026-7654321-0987654,2024-03-09T10:00:00Z,GBP,6.99,6.99,Garden twine,Closed\n'
    )}),
    "org": ("org.py", {"todo.org": (
        b"#+TITLE: Agenda\n* Home\n** TODO [#A] Ring the vet  :pets:\nSCHEDULED: <2024-03-05 Tue 09:00 +1w>\n:PROPERTIES:\n:CREATED: [2024-03-01 Fri]\n:END:\n"
        b"| Plant | Sown |\n|-------+------|\n| Leek | 2024-03-01 |\n"
    )}),
    "pgn": ("pgn.py", {"club.pgn": (
        b'[Event "Club Championship"]\n[Site "Leeds"]\n[Date "2024.03.03"]\n[White "Ada Example"]\n[Black "Cy Sample"]\n[Result "1-0"]\n[ECO "B20"]\n[Opening "Sicilian Defense"]\n\n'
        b'1. e4 {My usual start.} c5 2. Nf3 d6 (2... Nc6 {Also fine}) 3. d4 cxd4 4. Nxd4 Nf6 14. Qd7 {I missed the fork here.} 1-0\n'
    )}),
    "places": ("places.py", {"leeds.kml": (
        b'<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Leeds</name><Folder><name>Plots</name>'
        b'<Placemark><name>Allotment</name><description><![CDATA[<p>Plot 14, the <b>gate</b> sticks.</p>]]></description>'
        b'<Point><coordinates>-1.5491,53.8008,0</coordinates></Point></Placemark></Folder></Document></kml>'
    )}),
    "pocket": ("pocket.py", {"pocket.zip": _zip({
        "part_000000.csv": "title,url,time_added,tags,status\n"
        '"Rye, spelt and the slow ferment",https://example.org/rye,1717236000,baking|bread,unread\n'
        "https://example.org/bare,https://example.org/bare,1717322400,,archive\n",
        "annotations/part_000000.json": "[]",
        "ril_export.html": '<h1>Unread</h1><ul><li><a href="https://example.org/s" time_added="1677925200" '
        'tags="baking">Sourdough &amp; you</a></li></ul><h1>Read Archive</h1><ul></ul>',
    })}),
    "readwise": ("readwise.py", {"readwise-data.csv": (
        b'Highlight,Book Title,Book Author,Amazon Book ID,Note,Color,Tags,Location Type,Location,Highlighted at\n'
        b'"In a hole in the ground there lived a hobbit.",The Hobbit,J.R.R. Tolkien,B1,the best   opening,yellow,fantasy,location,120,2024-03-02 08:15:00\n'
        b'Tie the stem loosely.,Staking tomatoes,Ana Lopez,,,,,,,2024-03-04T10:00:00Z\n'
    )}),
    "reddit": ("reddit.py", {"posts.csv": (
        b'id,permalink,date,ip,subreddit,gildings,title,url,body\n'
        b'abc,https://www.reddit.com/r/gardening/comments/abc/,2024-03-02 08:15:30 UTC,1.2.3.4,gardening,0,Tomatoes want more sun,,The bed by the   fence is shaded.\n'
        b'def,https://www.reddit.com/r/gardening/comments/def/,2024-03-01 09:00:00 UTC,1.2.3.4,gardening,0,Link only,https://example.org,\n'
    )}),
    "ris": ("ris.py", {"zotero.ris": (
        b"TY  - JOUR\r\nTI  - Tides of the Estuary\r\nAU  - Example, Ada\r\nAU  - Sample, Cy\r\nT2  - Journal of Made-Up Studies\r\n"
        b"PY  - 2020\r\nVL  - 12\r\nIS  - 3\r\nSP  - 45\r\nEP  - 67\r\nDO  - 10.1000/xyz123\r\nKW  - tides\r\nER  - \r\n\r\n"
    )}),
    "rst": ("rst.py", {"tides.rst": (
        b"Tides\n=====\n\n.. note:: Bring a coat.\n\nWe measure the tide at "
        b"`six harbours <https://tides.example/>`_.\n\n.. code-block:: python\n\n   rise = 4.2\n"
    )}),
    "rtf": ("rtf.py", {"letter.rtf": (
        b"{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}}{\\colortbl;\\red0\\green0\\blue0;}"
        b"\\pard\\b The roof\\b0  is fixed.\\par\nBills go out on Thursday.\\par}"
    )}),
    "sarif": ("sarif.py", {"codeql.sarif": (
        b'{"version":"2.1.0","runs":[{"tool":{"driver":{"name":"CodeQL","rules":[{"id":"py/sql-injection","shortDescription":{"text":"SQL injection"}}]}},"results":['
        b'{"ruleId":"py/xss","level":"warning","message":{"text":"Reflected   XSS."},"locations":[{"physicalLocation":{"artifactLocation":{"uri":"src/web.py"},"region":{"startLine":7}}}]},'
        b'{"ruleId":"py/sql-injection","level":"error","message":{"text":"This query depends on a user-provided value."},"locations":[{"physicalLocation":{"artifactLocation":{"uri":"src/db.py"},"region":{"startLine":42}}}]},'
        b'{"ruleId":"py/other","message":{"markdown":"Plain **md**"}}]}]}'
    )}),
    "sbom": ("sbom.py", {"sbom.json": (
        b'{"bomFormat":"CycloneDX","specVersion":"1.5","metadata":{"component":{"name":"garden-app","version":"1.0"}},"components":['
        b'{"name":"urllib3","version":"2.0.7","purl":"pkg:pypi/urllib3@2.0.7","licenses":[{"expression":"MIT OR Apache-2.0"}]},'
        b'{"name":"requests","version":"2.31.0","purl":"pkg:pypi/requests@2.31.0","licenses":[{"license":{"id":"Apache-2.0"}}]},'
        b'{"name":"legacy-lib"},{"group":"org.x","name":"Tool","version":"3","licenses":[{"license":{"name":"Custom"}},5]}]}'
    )}),
    "screenplay": ("screenplay.py", {"garden.fountain": (
        b"Title: Garden Party\nAuthor: Ana Example\n\n"
        b"INT. KITCHEN - DAY #1#\n\nAna waters the tomatoes.\n\nANA\nSix hours of sun.\n\nBEN (V.O.)\n(dryly)\nOr so she says.\n\n"
        b"CUT TO:\n\n.EXT. GARDEN - NIGHT\n\n[[a note]]The moon /* hidden */ rises.\n"
    )}),
    "shell-history": ("shell_history.py", {"zsh_history": (
        b": 1709460900:0;git push\n: 1709461000:0;rsync -a photos/ /mnt/backup/\n"
    )}),
    "shortcuts": ("shortcuts.py", {"Allotment rules.url": (
        b"[{000214A0-0000-0000-C000-000000000046}]\r\nProp3=19,11\r\n[InternetShortcut]\r\n"
        b"IDList=\r\nURL=https://example.org/allotment/rules\r\nIconIndex=13\r\nHotKey=0\r\n"
    )}),
    "slack": ("slack.py", {"slack.zip": (
        _zip({
        "users.json": '[{"id":"U1","name":"ana","real_name":"Ana Lopez","profile":{"display_name":"ana"}},{"id":"U2","name":"ben","real_name":"Ben Ruiz","profile":{"display_name":""}}]',
        "channels.json": '[{"id":"C1","name":"garden"}]',
        "garden/2024-03-02.json": '[{"type":"message","user":"U1","text":"Six hours of sun, <@U2>? &amp; <#C1|garden>","ts":"1709367300.000100"},'
        '{"type":"message","user":"U2","text":"See <https://example.org/guide|the guide> <!here>","ts":"1709367360.000200"},'
        '{"type":"message","subtype":"channel_join","user":"U2","text":"<@U2> has joined","ts":"1709367000.000000"},'
        '{"type":"message","user":"U3","text":"","ts":"1709367400.0"}]',
        "garden/2024-03-03.json": '[{"type":"message","subtype":"me_message","user":"U1","text":"waves","ts":"1709460000.0"}]',
        })
    )}),
    "sms": ("sms.py", {"sms.xml": (
        "<?xml version='1.0' encoding='UTF-8'?>\n<smses count=\"1\">\n"
        "<sms address=\"+15550100\" date=\"1733213400000\" type=\"1\" "
        "body=\"I can do 600 tonight\" contact_name=\"Dev Raman\" />\n</smses>\n").encode()}),
    "strava": ("strava.py", {
        "activities.csv": (
            b"Activity ID,Activity Date,Activity Name,Activity Type,Elapsed Time,Distance,Elapsed Time,Distance\n"
            b'1,"Mar 3, 2024, 7:15:22 AM",Harbour Loop,Run,1694,5.23,1694.0,5230.5\n'),
        "run.gpx": (
            b'<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Harbour Loop</name>'
            b'<type>running</type><trkseg><trkpt lat="0" lon="0"><time>2024-03-03T07:15:22Z</time></trkpt>'
            b'<trkpt lat="0.05" lon="0"><time>2024-03-03T07:43:36Z</time></trkpt></trkseg></trk></gpx>'),
    }),
    "subtitles": ("subtitles.py", {"ep1.srt": (
        "1\n00:00:01,000 --> 00:00:04,000\nThe tide keeps its own calendar.\n"
    ).encode()}),
    "takeout": ("takeout.py", {"MyActivity.json": (
        b'[{"header":"Search","title":"Searched for leek soup","titleUrl":"https://www.google.com/search?q=leek+soup",'
        b'"time":"2024-03-03T10:15:22.517Z","products":["Search"],"activityControls":["Web & App Activity"]}]'
    ), "watch-history.html": (
        '<div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp"><div class="mdl-grid">'
        '<div class="header-cell mdl-cell mdl-cell--12-col"><p class="mdl-typography--title">YouTube<br></p></div>'
        '<div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">Watched&nbsp;<a href="https://www.youtube.com/watch?v=a">Leek soup</a>'
        '<br><a href="https://www.youtube.com/channel/UC1">Soup Kitchen</a><br>Mar 2, 2024, 7:40:05\u202fPM GMT<br></div></div></div>\n'
    ).encode()}),
    "text": ("text.py", {"boiler.txt": b"\xff\xfe" + (
        "Boiler service\r\n\r\nServiced by Keane Heating on 12 March 2019.\r\n").encode("utf-16-le")}),
    "trello": ("trello.py", {"garden.json": (
        b'{"name":"Garden","lists":[{"id":"l1","name":"To do"},{"id":"l2","name":"Done"},{"id":"l3","name":"Old","closed":true}],'
        b'"cards":[{"id":"c1","idList":"l1","name":"Stake the tomatoes","desc":"Use the  long canes.","due":"2024-03-09T12:00:00.000Z","labels":[{"name":"urgent"},{"name":""},{"name":"veg"}],"idChecklists":["k1"]},'
        b'{"id":"c2","idList":"l2","name":"Order seed"},{"id":"c3","idList":"l1","name":"Archived","closed":true},{"id":"c4","idList":"l3","name":"In a closed list"}],'
        b'"checklists":[{"id":"k1","name":"Tools","checkItems":[{"name":"canes","state":"complete"},{"name":"twine","state":"incomplete"}]}],'
        b'"actions":[{"type":"commentCard","date":"2024-03-02T08:00:00.000Z","data":{"text":"Borrow Ben\'s.","card":{"id":"c1"}},"memberCreator":{"fullName":"Ana"}},'
        b'{"type":"updateCard","data":{"card":{"id":"c1"}}}]}'
    )}),
    "turns": ("turns.py", {"talk.txt": (
        "[00:00:04] Interviewer: Where were you born?\n"
        "[00:00:09] Narrator: In Cedar Grove.\n"
        "[00:00:15] Interviewer: And the flood?\n"
    ).encode()}),
    "videos": ("videos.py", {"rally.mp4": bytes.fromhex(  # a header: mvhd, ©xyz
        "000000146674797069736f6d0000000069736f6d0000009a6d6f6f760000006c6d76686400000000d921749000000000"
        "000002580000afc800000000000000000000000000000000000000000000000000000000000000000000000000000000"
        "000000000000000000000000000000000000000000000000000000000000000000000000000000000000002675647461"
        "0000001ea978797a001215c72b34312e323536352d3039352e393334352f"
    )}),
    "wallabag": ("wallabag.py", {"wallabag.json": (
        b'[{"title":"Tomato growing guide","url":"https://example.org/tomatoes","created_at":"2024-03-02T10:00:00+0000","tags":["garden",{"label":"veg"},5],'
        b'"content":"<p>Plant   after <b>frost</b>.</p><script>x()</script><p>Stake early.</p>","annotations":[{"quote":"Stake early.","text":"do this in April"}]},'
        b'{"title":"","url":"https://example.org/older","created_at":"2024-01-01T00:00:00+0000","content":"<p>Old &amp; dusty.</p>"}, 7]'
    )}),
    "warc": ("warc.py", {"crawl.warc": (
        b"WARC/1.0\r\nWARC-Type: response\r\nWARC-Date: 2024-03-02T08:15:30Z\r\n"
        b"WARC-Target-URI: https://example.org/roof\r\nContent-Type: application/http; msgtype=response\r\n"
        b"Content-Length: 88\r\n\r\nHTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n"
        b"<title>Roof</title><p>The roof is fixed.</p>\r\n\r\n"
    )}),
    "web-pages": ("web_pages.py", {"saved.html": (
        "<!-- saved from url=(0020)https://example.org/ -->\n"
        "<p>The roof is fixed.</p>\n").encode()}),
    "webarchive": ("webarchive.py", {"roof.webarchive": plistlib.dumps({"WebMainResource": {
        "WebResourceData": b"<title>Roof</title><p>The roof is fixed.</p>", "WebResourceMIMEType": "text/html",
        "WebResourceTextEncodingName": "UTF-8", "WebResourceURL": "https://example.org/"}}, fmt=plistlib.FMT_BINARY)}),
    "x-archive": ("x_archive.py", {"tweets.js": (
        b'window.YTD.tweets.part0 = [ {"tweet": {"created_at": "Wed Mar 02 08:15:00 +0000 2022", "full_text": "Planted out the tomatoes. https://t.co/abc &amp; more",'
        b' "entities": {"urls": [{"url": "https://t.co/abc", "expanded_url": "https://example.org/guide"}]}}},'
        b' {"tweet": {"created_at": "Thu Mar 03 19:40:00 -0500 2022", "full_text": "@ana the slugs are winning.", "in_reply_to_status_id_str": "123"}} ]'
    )}),
    # Zotero's own table and column names (resource/schema/userdata.sql)
    "zotero": ("zotero.py", {"zotero.sqlite": _sqlite(
        "CREATE TABLE itemTypes (itemTypeID INTEGER PRIMARY KEY, typeName TEXT, "
        "templateItemTypeID INT, display INT DEFAULT 1);\n"
        "CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT, fieldFormatID INT);\n"
        "CREATE TABLE creatorTypes (creatorTypeID INTEGER PRIMARY KEY, creatorType TEXT);\n"
        "CREATE TABLE items (itemID INTEGER PRIMARY KEY, itemTypeID INT NOT NULL, "
        "dateAdded TIMESTAMP, libraryID INT NOT NULL, key TEXT NOT NULL);\n"
        "CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value UNIQUE);\n"
        "CREATE TABLE itemData (itemID INT, fieldID INT, valueID, PRIMARY KEY (itemID, fieldID));\n"
        "CREATE TABLE itemNotes (itemID INTEGER PRIMARY KEY, parentItemID INT, note TEXT, title TEXT);\n"
        "CREATE TABLE creators (creatorID INTEGER PRIMARY KEY, firstName TEXT, lastName TEXT, fieldMode INT);\n"
        "CREATE TABLE itemCreators (itemID INT NOT NULL, creatorID INT NOT NULL, "
        "creatorTypeID INT NOT NULL DEFAULT 1, orderIndex INT NOT NULL DEFAULT 0);\n"
        "CREATE TABLE deletedItems (itemID INTEGER PRIMARY KEY, dateDeleted DEFAULT CURRENT_TIMESTAMP NOT NULL);\n"
        "INSERT INTO itemTypes VALUES (7, 'book', NULL, 1);\n"
        "INSERT INTO fields VALUES (1, 'title', NULL), (6, 'date', NULL);\n"
        "INSERT INTO creatorTypes VALUES (1, 'author');\n"
        "INSERT INTO items VALUES (1, 7, '2024-03-02 08:15:00', 1, 'ABCD2345');\n"
        "INSERT INTO itemDataValues VALUES (1, 'Tomatoes Want Sun'), (2, '2020-00-00 2020');\n"
        "INSERT INTO itemData VALUES (1, 1, 1), (1, 6, 2);\n"
        "INSERT INTO creators VALUES (1, 'Ada', 'Example', 0);\n"
        "INSERT INTO itemCreators VALUES (1, 1, 1, 0);\n"
    )}),
}  # fmt: skip

#: the language packs' codes: a pack is words- and its language's ISO 639 code
LANGUAGES = sorted(p.name[6:] for p in STDLIB.glob("words-*") if re.fullmatch(r"words-[a-z]{2,3}", p.name))  # fmt: skip

#: a command that works, for each add-on a person runs; {box}, {pile} and
#: {tmp} are filled in. The repo's own tools (ci, readme, similar, mutants,
#: github) are tested in their own folders.
COMMANDS: dict[str, tuple[str, list[str]]] = {
    "a11y-check": ("a11y_check.py", ["--box", "{box}"]),
    "abbreviations": ("abbreviations.py", ["--box", "{box}", "tomatoes"]),
    "accents": ("accents.py", ["--box", "{box}", "tomatoes"]),
    "advisories": ("advisories.py", ["--box", "{box}"]),
    # no other pull request given: it stops before anything is read, nothing to check
    "against": ("against.py", ["check", "--base", "HEAD", "HEAD"]),
    "agents-md-check": ("agents_md_check.py", ["--box", "{box}"]),
    "ai-code-tracking": ("ai_code_tracking.py", ["mirror", "--from", "{pile}", "--to", "{tmp}"]),
    "aider": ("aider.py", ["--box", "{box}"]),
    "all-passages": ("all_passages.py", ["--box", "{box}", "tomatoes"]),
    "almanac-keep": ("keep.py", ["--catalog", "{pile}/catalog.json", "--id", "tides", "--to", "{tmp}/kept"]),
    "amounts": ("amounts.py", ["--box", "{box}"]),
    "annotations": ("annotations.py", ["--box", "{box}", "--to", "{tmp}/annotations.json"]),
    "approved-only": ("approved_only.py", ["scope", "--box", "{box}"]),
    "asked-again": ("asked_again.py", ["--box", "{box}"]),
    "assistant-scores": ("assistant_scores.py", ["--box", "{box}"]),
    "attendance": ("attendance.py", ["--box", "{box}"]),
    "baby-log": ("baby_log.py", ["--box", "{box}"]),
    "backup": ("backup.py", ["--box", "{box}", "--to", "{tmp}/backups", *NOW]),
    "badge": ("badge.py", ["--box", "{box}", "--to", "{tmp}/badge.svg"]),
    "batch-ask": ("scan.py", ["index", "--from", "{pile}", "--to", "{tmp}/index"]),
    "batch-glance": ("batch_glance.py", ["--of", "adapters/stdlib/batch-glance/example-scanned.jsonl", "--questions", "adapters/stdlib/batch-glance/example-questions.txt"]),
    "bench": ("bench.py", ["run", "--sizes", "20,40"]),
    "bite-serve": ("bite_serve.py", ["serve", "--box", "{box}", "--index", "{tmp}/ix", "--to", "{tmp}/s", "--for", "0"]),
    "bot-venv": ("bot_venv.py", ["--venv", "{pile}"]),
    "box-health": ("box_health.py", ["--box", "{box}", *NOW]),
    "boxes-here": ("boxes_here.py", ["--in", "{box}/.."]),
    "braille": ("braille.py", ["--box", "{box}", "--to", "{tmp}/answers.brf"]),
    "browse": ("browse.py", ["launcher", "--box", "{box}"]),
    "budget": ("budget.py", ["--box", "{box}"]),
    "calendar-out": ("calendar_out.py", ["--box", "{box}", "--to", "{tmp}/coming.ics", *NOW]),
    "capture": ("capture.py", ["--to", "{tmp}", "--type", "idea", "--tags", "garden,veg", *NOW, "Plant out the tomatoes."]),
    "car": ("car.py", ["--box", "{box}"]),
    "carry-sheet": ("carry_sheet.py", ["--box", "{box}", "sheet"]),
    "ci-cache": ("ci_cache.py", ["--from", "{pile}"]),
    "ci-memo": ("ci_memo.py", ["keys", "mutants:accents"]),
    "ci-why": ("ci_why.py", ["--record", "{box}/record.jsonl"]),
    "claim-check": ("claim_check.py", ["--box", "{box}", "tomatoes want sun"]),
    "claude-code": ("hook.py", ["setup", "--box", "{box}"]),
    "cloudevents": ("cloudevents.py", ["--box", "{box}", "--to", "{tmp}/events.jsonl"]),
    "codeowners": ("codeowners.py", ["--box", "{box}", "garden.md"]),
    "codex-cli": ("codex_cli.py", ["--box", "{box}"]),
    "coming-up": ("coming_up.py", ["--box", "{box}", *NOW]),
    # two places with no passage: nothing is asked of any model, and it says so, 42
    "connect": ("connect.py", ["--box", "{box}", "--first", "no-such-file.txt:1", "--second", "no-such-file.txt:2", "--host", "127.0.0.1:9"]),
    "consent-register": ("consent_register.py", ["list", "--box", "{box}", *NOW]),
    "contradictions": ("contradictions.py", ["--box", "{box}"]),
    "copilot": ("copilot.py", ["--box", "{box}"]),
    "copy-in": ("copy_in.py", ["--from", "{pile}", "--to", "{tmp}/copied-in"]),
    "cursor": ("cursor.py", ["--box", "{box}"]),
    "daily-word": ("daily_word.py", ["--box", "{box}", "today", *NOW]),
    "debts": ("debts.py", ["--box", "{box}"]),
    "decisions": ("decisions.py", ["ask", "--box", "{box}", "tomatoes"]),
    "deep-links": ("deep_links.py", ["--box", "{box}"]),
    "dice-tower": ("dice_tower.py", ["--box", "{box}", "check"]),
    "digest": ("digest.py", ["--box", "{box}", *NOW]),
    "diverge": ("diverge.py", ["{pile}", "{pile}"]),
    "duplicates": ("duplicates.py", ["--box", "{box}"]),
    "emacs": ("emacs.py", ["--box", "{box}"]),
    "exhaustion": ("exhaustion.py", ["2", "--speed", "30"]),
    "export-answers": ("export_answers.py", ["--box", "{box}"]),
    "fair-merge": ("fair_merge.py", ["--box", "{box}", "tomatoes"]),
    "first-mention": ("first_mention.py", ["--box", "{box}", "tomatoes"]),
    "first-run": ("first_run.py", ["--pile", "{pile}", "--to", "{tmp}/willow"]),
    "fix-book": ("fix_book.py", ["try", "--box", "{box}", "--failure", "{pile}/garden.md",
                                 "--code", "{pile}/garden.md"]),  # fmt: skip
    "fixity": ("fixity.py", ["--box", "{box}", *NOW]),
    "flashcards": ("flashcards.py", ["--box", "{box}", "due", *NOW]),
    "foia": ("foia.py", ["--box", "{box}"]),
    "folder-card": ("folder_card.py", ["--box", "{box}", "--to", "{tmp}/card.md"]),
    "food-log": ("food_log.py", ["--box", "{box}"]),
    "forecast-ask": ("predict.py", ["ask", "--box", "{box}", *NOW, "tomatoes"]),
    "forecasts": ("forecasts.py", ["wager", "--box", "{box}", "--p", "0.7", *NOW,
                  "tomatoes"]),  # fmt: skip
    "format-rot": ("format_rot.py", ["--from", "{pile}"]),
    "fuzzy-dates": ("fuzzy_dates.py", ["--box", "{box}"]),
    "fuzzy-people": ("fuzzy_people.py", ["find", "--box", "{box}", "--to", "{tmp}/known.txt"]),
    "game-canon": ("game_canon.py", ["--box", "{box}", "holds"]),
    "game-master": ("game_master.py", ["--box", "{box}", "check"]),
    "gaps": ("gaps.py", ["--box", "{box}", *NOW]),
    "garden": ("garden.py", ["--box", "{box}"]),
    "gather": ("gather.py", ["--from", "{pile}", "--to", "{tmp}/gathered"]),
    "gemini-cli": ("gemini_cli.py", ["--box", "{box}"]),
    "git-history": ("git_history.py", ["mirror", "--from", "{pile}", "--to", "{tmp}/gh"]),
    "gradebook": ("gradebook.py", ["--box", "{box}"]),
    "habits": ("habits.py", ["--box", "{box}"]),
    "handover": ("handover.py", ["--project", "{box}/.."]),
    "home-upkeep": ("home_upkeep.py", ["--box", "{box}"]),
    "hook-ask-first": ("hook_ask_first.py", ["run", "--boxes", "{tmp}/out"]),
    "hook-checks": ("hook_checks.py", ["check", "{pile}/garden.md"]),
    "hook-compact": ("hook_compact.py", ["--box", "{box}"]),
    "hook-elsewhere": ("hook_elsewhere.py", ["list"]),
    "hook-errors": ("hook_errors.py", ["check", "--box", "{box}"]),
    "hook-fail-closed": ("hook_fail_closed.py", ["--hook", "true"]),
    "hook-feedback": ("hook_feedback.py", ["check", "--box", "{box}"]),
    "hook-fuzz": ("hook_fuzz.py", ["--hook", "true"]),
    "hook-guard": ("hook_guard.py", ["rules"]),
    "hook-handoff": ("hook_handoff.py", ["check", "--box", "{box}"]),
    "hook-impact": ("hook_impact.py", ["check", "--box", "{box}", "{pile}/garden.md"]),
    "hook-leaks": ("hook_leaks.py", ["check", "--from", "{pile}/garden.md"]),
    "hook-pin": ("hook_pin.py", ["--box", "{box}", "approve", "--file", "{pile}/garden.md",
                                 "--hook", "sh {pile}/garden.md", *NOW]),  # fmt: skip
    "hook-read-first": (
        "hook_read_first.py",
        ["check", "--box", "{box}", "{pile}/garden.md"],
    ),
    "hook-replay": ("hook_replay.py", ["--box", "{box}", "--to", "{tmp}", "run", "--hook", "true", *NOW]),
    "hook-shell": ("hook_shell.py", ["split", "ls -la"]),
    "hook-start": ("hook_start.py", ["--box", "{box}", *NOW]),
    "hook-stop": ("hook_stop.py", ["check", "--box", "{box}", "--repo", "{tmp}"]),
    "hosted-by": ("hosted_by.py", ["list", "--box", "{box}"]),
    "hosts": ("hosts.py", ["list"]),
    "hours": ("hours.py", ["--box", "{box}"]),
    "in-toto": ("in_toto.py", ["--box", "{box}", "--to", "{tmp}/in-toto.jsonl"]),
    "index-cache": ("index_cache.py", ["--from", "{pile}", "--to", "{tmp}/ix"]),
    "indexed-bite": ("indexed_bite.py", ["--box", "{box}", "tomatoes"]),
    "install-scripts": ("install_scripts.py", ["--box", "{box}"]),
    "instruction-files": ("instruction_files.py", ["--box", "{box}"]),
    "interview-prep": ("interview_prep.py", ["draft", "--box", "{box}", "--narrator", "Ada", "--to", "{tmp}/questions.txt"]),
    "invoices": ("invoices.py", ["--box", "{box}", "--id", "INV-\\d+"]),
    "jetbrains": ("jetbrains.py", ["--box", "{box}"]),
    "job-hunt": ("job_hunt.py", ["--box", "{box}"]),
    "kept-clash": ("kept_clash.py", ["{pile}/garden.md"]),
    "key-sentences": ("key_sentences.py", ["--box", "{box}"]),
    "land": ("land.py", ["--of", "{pile}/sort.json", "--from", "{pile}", "--to", "{tmp}/landed", "--dry-run"]),
    "launcher": ("launcher.py", ["--box", "{box}"]),
    "lending": ("lending.py", ["--box", "{box}"]),
    "lesson-time": ("lesson_time.py", ["--box", "{box}"]),
    "licenses": ("licenses.py", ["--box", "{box}"]),
    "lines-veils": ("lines_veils.py", ["--page", "tomatoes", "show"]),
    "livestock": ("livestock.py", ["--box", "{box}"]),
    "llms-txt": ("llms_txt.py", ["write", "--from", "{pile}", "--to", "{tmp}/llms.txt"]),
    "local-model": ("local_model.py", ["ask", "--box", "{box}", "--url", "http://127.0.0.1:9/v1",
                    "--model", "m", "tomatoes"]),
    "log-kit": ("log_kit.py", ["--box", "{box}", "--words", "tomatoes"]),
    "make-it-so": ("make_it_so.py", ["plan", "--box", "{box}", "--to", "{tmp}/plan.json", "--cmd", "echo hi", "tomatoes"]),
    "many-boxes": ("many_boxes.py", ["--box", "{box}", "digest"]),
    "market-calls": ("market_calls.py", ["score", "--box", "{box}"]),
    "mcp-lite": ("server.py", ["--box", "{box}"]),
    "mcp-sampling": ("mcp_sampling.py", ["--box", "{box}"]),
    "memoir": ("memoir.py", ["ask", "--to", "{tmp}", "--box", "{box}", *NOW]),
    "merkle": ("merkle.py", ["root", "--box", "{box}"]),
    "mileage": ("mileage.py", ["--box", "{box}"]),
    "milestones": ("milestones.py", ["--box", "{box}", "--born", "2020-01-01"]),
    "minutes": ("minutes.py", ["--box", "{box}"]),
    "misquote": ("misquote.py", ["--box", "{box}", "Tomatoes want rain"]),
    "model-card": ("model_card.py", ["list", "--box", "{box}"]),
    # the question is the passage itself, an echo: nothing is frozen, the port never reached
    "model-drift": ("model_drift.py", ["freeze", "--box", "{box}", "--url", "http://127.0.0.1:9/v1",
                    "--model", "m", "--questions", "{pile}/garden.md"]),
    # no answer sealed for the question: nothing is asked, the port never reached
    "model-exam": ("model_exam.py", ["--box", "{box}", "--url", "http://127.0.0.1:9/v1",
                   "--model", "m", "--questions", "{pile}/garden.md"]),
    "model-fit": ("model_fit.py", ["check", "--root", "{tmp}"]),
    # nothing sealed for the question: nothing to mark, no server looked for
    "model-quantized": ("model_quantized.py", ["--box", "{box}", "--questions", "{pile}/garden.md"]),
    # a closed port on this machine: no model is asked, the say is unreachable, 42
    "model-sentence": ("model_sentence.py", ["--boxes", "adapters/stdlib/sentence-check/example-boxes.json", "--host", "127.0.0.1:9"]),
    "model-shelf": ("model_shelf.py", ["list", "--home", "{tmp}"]),
    "model-window": ("model_window.py", ["window", "--url", "http://127.0.0.1:9/", "--model", "tomatoes"]),
    "mood": ("mood.py", ["--box", "{box}"]),
    "narrator-review": ("narrator_review.py", ["list", "--box", "{box}"]),
    "new-kinds": ("new_kinds.py", ["--from", "{pile}"]),
    "nicknames": ("nicknames.py", ["--box", "{box}", "--to", "{tmp}/nicknames.txt"]),
    # a time long gone: it stops before the first question, no server looked for
    "night-batch": ("night_batch.py", ["run", "--box", "{box}", "--questions", "{pile}/garden.md",
                    "--until", "2000-01-01T00:00:00Z"]),
    "nightstand": ("nightstand.py", ["--box", "{box}", "down", "tomatoes", *NOW]),
    "on-this-day": ("on_this_day.py", ["--box", "{box}", *NOW]),
    "openai-compatible": ("openai_compatible.py", ["ask", "--box", "{box}", "--url",
                          "http://127.0.0.1:9/v1", "--model", "m", "tomatoes"]),
    "opencode": ("opencode.py", ["--box", "{box}"]),
    "oracle-text": ("oracle_text.py", ["--seed", "demo"]),
    "outdated": ("outdated.py", ["--box", "{box}"]),
    "outside-addresses": ("outside_addresses.py", ["--box", "{box}"]),
    "package-contents": ("package_contents.py", ["--box", "{box}"]),
    "pair-drift": ("pair_drift.py", ["--box", "{box}"]),
    "parallel-read": ("parallel_read.py", ["--reader", "notes", "--from", "{pile}", "--to", "{tmp}/pm"]),
    "people": ("people.py", ["--box", "{box}"]),
    "persona-card": ("persona_card.py", ["--box", "{box}", "--from", "{pile}/garden.md", *NOW]),
    "pets": ("pets.py", ["--box", "{box}"]),
    "pieces": ("pieces.py", ["--box", "{box}"]),
    "pii-audit": ("pii_audit.py", ["--box", "{box}"]),
    "pile-build": ("pile_build.py", ["--from", "{pile}", "--to", "{tmp}/pile.sqlite"]),
    "pile-gold": ("pile_gold.py", ["--box", "{box}", "--questions", "{pile}/garden.md", *NOW]),
    "pile-rank": ("pile_rank.py", ["--from", "{pile}", "tomatoes"]),
    "pile-rungs": ("pile_rungs.py", ["--from", "{pile}", "tomatoes"]),
    "pile-serve": ("pile_serve.py", ["serve", "--from", "{pile}", "--to", "{tmp}/s", "--for", "0"]),
    "pile-store": ("pile_store.py", ["--from", "{pile}", "--to", "{tmp}/pile.sqlite"]),
    "pile-sweep": ("pile_sweep.py", ["--box", "{box}", "--questions", "{pile}/garden.md"]),
    "pipe": ("pipe.py", ["--box", "{box}", *NOW]),
    "place-names": ("place_names.py", ["--box", "{box}"]),
    "play-backgammon": ("play_backgammon.py", ["--box", "{box}", "new"]),
    "play-bureau": ("play_bureau.py", ["--box", "{box}", "new"]),
    "play-catgrid": ("play_catgrid.py", ["--box", "{box}", "play", *NOW]),
    "play-checkers": ("play_checkers.py", ["--box", "{box}", "new"]),
    "play-crazy-eights": ("play_crazy_eights.py", ["--box", "{box}", "new"]),
    "play-dice": ("play_dice.py", ["--box", "{box}", "roll", "2d6", *NOW]),
    "play-dice5e": ("play_dice5e.py", ["--box", "{box}", "roll", "4d6kh3", *NOW]),
    "play-dominoes": ("play_dominoes.py", ["--box", "{box}", "new"]),
    "play-hearts": ("play_hearts.py", ["--box", "{box}", "new"]),
    "play-horoscope": ("play_horoscope.py", ["Ana", "--date", "2026-10-24"]),
    "play-liars-dice": ("play_liars_dice.py", ["--box", "{box}", "new"]),
    "play-life": ("play_life.py", ["--box", "{box}", "play", "--generations", "8", *NOW]),
    "play-odds": ("play_odds.py", ["2d6"]),
    "play-quiz": ("play_quiz.py", ["--box", "{box}", "ask", *NOW]),
    "play-tarot": ("play_tarot.py", ["--box", "{box}", "draw", *NOW]),
    "play-ten-thousand": ("play_ten_thousand.py", ["--box", "{box}", "new"]),
    "play-trail": ("play_trail.py", ["--box", "{box}", "play", *NOW]),
    "play-wumpus": ("play_wumpus.py", ["--box", "{box}", "play", *NOW]),
    "policy-watch": ("policy_watch.py", ["--url", "http://127.0.0.1:9/terms", "--to", "{tmp}/w"]),
    # the steps it would run, read and listed: nothing of the repo's touched
    "pr-ready": ("pr_ready.py", ["steps"]),
    "print": ("print.py", ["--box", "{box}", "--to", "{tmp}/page.html", *NOW, "tomatoes"]),
    "privacy": ("privacy.py", ["bite", "--box", "{box}", *NOW, "tomatoes"]),
    "profile": ("question_profile.py", ["--box", "{box}", "tomatoes"]),
    "projects": ("projects.py", ["--home", "{box}/.."]),
    "prov": ("prov.py", ["--box", "{box}", "--to", "{tmp}/prov.json"]),
    "quote-check": ("quote_check.py", ["--box", "{box}", "Tomatoes want sun"]),
    "quotes": ("quotes.py", ["--box", "{box}", "--in", "{pile}/garden.md"]),
    "random-passage": ("random_passage.py", ["--box", "{box}", *NOW]),
    "reading-level": ("reading_level.py", ["--box", "{box}"]),
    "reading-log": ("reading_log.py", ["--box", "{box}"]),
    "readings": ("readings.py", ["bite", "--box", "{box}", *NOW, "tomatoes"]),
    "record-history": ("record_history.py", ["--box", "{box}"]),
    "red-on-main": ("red_on_main.py", ["--pr", "{box}", "--main", "{box}"]),
    "ref-check": ("ref_check.py", ["--box", "{box}"]),
    "removed": ("removed.py", ["--box", "{box}", "--root", "{pile}", *NOW, "garden.md"]),
    "renewals": ("renewals.py", ["--box", "{box}", *NOW]),
    "repo-digest": ("repo_digest.py", ["page"]),
    "repo-kinds": ("repo_kinds.py", ["count"]),
    # a list naming no owner/repo builds nothing, before any clone: no network
    "repo-pile": ("repo_pile.py", ["build", "--to", "{tmp}/base", "--repos",
                                   "{pile}/garden.md", "--key", "{tmp}/base.key"]),
    "restack": ("restack.py", ["--onto", "HEAD", "HEAD"]),
    "restack-open": ("restack_open.py", ["--prs", "{pile}/open-prs.json"]),
    "restore-drill": ("restore_drill.py", ["--from", "{pile}/garden.md"]),
    "retire": ("retire.py", ["--box", "{box}"]),
    "risky-code": ("risky_code.py", ["--box", "{box}"]),
    "ro-crate": ("ro_crate.py", ["--box", "{box}", "--to", "{tmp}/crate"]),
    "route": ("route.py", ["tomatoes"]),
    "rss-out": ("rss_out.py", ["--box", "{box}", "--to", "{tmp}/feed.xml"]),
    "rules": ("rules.py", ["list", "--box", "{box}"]),
    "run-answer": ("run_answer.py", ["tomatoes", "--box", "{box}"]),
    # the question is the passage itself, an echo: nothing is asked, the port never reached
    "same-way": ("same_way.py", ["--box", "{box}", "--url", "http://127.0.0.1:9/v1",
                 "--model", "m", "--questions", "{pile}/garden.md"]),
    "scrub": ("scrub.py", ["--from", "{pile}/photo.png", "--to", "{tmp}/clean.png"]),
    "seals-waiting": ("seals_waiting.py", ["--box", "{box}"]),
    "secrets-audit": ("secrets_audit.py", ["--box", "{box}"]),
    "sent-log": ("sent_log.py", ["--box", "{box}"]),
    "sentence-check": ("sentence_check.py", ["--sentence", "PR 712 is waiting [b4], ratify the work order [b5].", "--boxes", "adapters/stdlib/sentence-check/example-boxes.json"]),
    "sentences": ("sentences.py", ["bite", "--box", "{box}", *NOW, "tomatoes"]),
    "session-cost": ("session_cost.py", ["--from", "{pile}"]),
    "session-seal": ("session_seal.py", ["--box", "{box}", *NOW]),
    "share": ("share.py", ["log", "--box", "{box}"]),
    "shell": ("shell.py", ["script", "bash"]),
    "skim": ("skim.py", ["check"]),
    "slow-tests": ("slow_tests.py", ["--runs", "{pile}"]),
    "snapshot": ("snapshot.py", ["check", "--in", "{pile}"]),
    "sort": ("sort.py", ["--box", "{box}", "--categories", "{pile}/categories.txt"]),
    # nothing listens on port 9: a file to ask about finds no model, and says so
    "sort-ask": ("sort_ask.py", ["--box", "{box}", "--categories", "{pile}/categories.txt",
                 "--model", "m", "--url", "http://127.0.0.1:9/v1"]),
    "stack": ("stack.py", ["--box", "{box}", "--stack", "adapters/stdlib/stack/example.md"]),
    "stack-bridges": ("stack_bridges.py", ["--stack", "adapters/stdlib/stack-bridges/example.md"]),
    "stack-row": ("stack_row.py", ["--box", "{box}", "--run", "adapters/stdlib/stack-row/example-run", *NOW]),
    "stack-share": ("stack_share.py", ["--box", "{box}"]),
    "stale-answers": ("stale_answers.py", ["--box", "{box}"]),
    "starter-words": ("starter.py", ["copy", "--to", "{tmp}/words.txt"]),
    "story-ideas": ("story_ideas.py", ["--box", "{box}", "--worlds", "{pile}", "--pile", "{pile}", "--seed", "tomatoes"]),
    "subscriptions": ("subscriptions.py", ["--box", "{box}"]),
    "suspects": ("suspects.py", ["--repo", "{pile}", "garden.md"]),
    "syllabus": ("syllabus.py", ["--box", "{box}"]),
    "symptoms": ("symptoms.py", ["--box", "{box}", "tomatoes"]),
    "synonyms": ("synonyms.py", ["--box", "{box}", "--data", "{pile}", "tomatoes"]),
    "table": ("table.py", ["--box", "{box}", "stands"]),
    "test-impact": ("impact.py", ["plan", "README.md"]),
    "test-shards": ("shards.py", ["--shards", "2", "--tests", "{pile}/garden.md"]),
    "thesis": ("thesis.py", ["--box", "{box}", "{pile}/garden.md"]),
    # nothing listens on port 9: a word to weigh finds no model, and says so
    "things-ask": ("things_ask.py", ["--box", "{box}", "--model", "m",
                   "--url", "http://127.0.0.1:9/v1"]),
    "three-two-one": ("three_two_one.py", ["--box", "{box}"]),
    "timeline": ("timeline.py", ["--box", "{box}", "--to", "{tmp}/timeline.txt", "tomatoes"]),
    "tip-pin": ("tip_pin.py", ["pin", "--box", "{box}", "--to", "{tmp}/pin.json"]),
    "todo": ("todo.py", ["--box", "{box}"]),
    "transcript-redact": ("transcript_redact.py", ["--from", "{pile}/garden.md", "--to", "{tmp}/shareable.md"]),
    # a closed port on this machine: the bite serves, the ask is unreachable, 42
    # nothing sealed for the question: no server is looked for
    "translate": ("translate.py", ["--box", "{box}", "--into", "Spanish", "tomatoes"]),
    "typos": ("typos.py", ["--box", "{box}", "tomatoes"]),
    "typosquat": ("typosquat.py", ["--box", "{box}"]),
    "unpinned": ("unpinned.py", ["--box", "{box}"]),
    "verse": ("verse.py", ["--box", "{box}"]),
    "vim": ("vim.py", ["--box", "{box}"]),
    "vscode": ("vscode.py", ["--box", "{box}"]),
    "warranties": ("warranties.py", ["--box", "{box}"]),
    "wayback": ("wayback.py", ["find", "--url", "https://example.org/", "--to", "{tmp}/w",
                               "--after", "20261016", "--before", "20261001"]),
    "ways-live": ("ways_live.py", ["list"]),
    "weakest-link": ("weakest_link.py", ["--box", "{box}"]),
    "weights-card": ("weights_card.py", ["--from", "{pile}/m.gguf", "--to", "{tmp}/card.md"]),
    "weights-pin": ("weights_pin.py", ["--card", "{pile}/m.md", "--from", "{pile}/m.bin"]),
    "what-changed": ("what_changed.py", ["--box", "{box}", *NOW]),
    "which-event": ("which_event.py", ["--box", "{box}"]),
    "who-said": ("who_said.py", ["--box", "{box}"]),
    "why-not": ("why_not.py", ["--box", "{box}", "tomatoes"]),
    "windsurf": ("windsurf.py", ["--box", "{box}"]),
    "word-layers": ("word_layers.py", ["make", "--from", "adapters/stdlib/word-layers/example-master.txt", "--to", "{tmp}/words.txt"]),
    "world-ids": ("world_ids.py", ["--box", "{box}"]),
    "zed": ("zed.py", ["--box", "{box}"]),
    # every language pack, from its folder: a new one is run here without a line of its own
    **{f"words-{c}": (f"words_{c}.py", ["bite", "--box", "{box}", *NOW, "tomatoes"])
       for c in LANGUAGES},
    **{name: (script, ["mirror", "--from", "{pile}", "--to", "{tmp}/mirror"])
       for name, (script, _) in READERS.items()},
}  # fmt: skip


def only(names) -> list[str]:
    return [n for n in sorted(names) if not ONLY or n == ONLY]


def run(script: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *argv], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True)  # fmt: skip


def snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}  # fmt: skip


def test_every_add_on_a_person_runs_is_listed_here():
    """A new add-on with a command line can't slip past these checks."""
    run_by_people = {
        p.parent.name for p in STDLIB.glob("*/*.py")
        if "__main__" in p.read_text(encoding="utf-8") and not p.name.startswith("test_")
    } - {"ci", "readme", "similar", "mutants", "github"}  # fmt: skip
    assert run_by_people == set(COMMANDS)


def test_a_language_pack_is_named_by_its_code():
    """words- and a two- or three-letter code, with words_<code>.py beside its
    card, so the table above runs it and ADDONS.md lists it as a language."""
    for folder in STDLIB.glob("words-*"):
        code = folder.name[6:]
        assert re.fullmatch(r"[a-z]{2,3}", code), (
            f"{folder.name}: words- and an ISO 639 code"
        )
        assert (folder / f"words_{code}.py").is_file(), (
            f"{folder.name} has no words_{code}.py"
        )


@pytest.mark.parametrize("name", only(COMMANDS))
def test_a_bad_command_line_is_refused_and_says_how_to_run_it(name, tmp_path):
    script_name, argv = COMMANDS[name]
    script = STDLIB / name / script_name
    got = run(script)
    assert got.returncode == 2 and script_name in got.stderr, got.stderr
    pile = tmp_path / "pile"
    pile.mkdir()
    files = READERS.get(name, ("", {"garden.md": b"Tomatoes want sun.\n"}))[1]
    for rel, data in {**files, **PILE_EXTRA.get(name, {})}.items():
        (pile / rel).write_bytes(data)
    box = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(box), "--pile",
                    str(pile), "--key", str(tmp_path / "key"), *NOW], check=True,
                   capture_output=True)  # fmt: skip
    fill = {"box": str(box), "pile": str(pile), "tmp": str(tmp_path)}
    good = [a.format(**fill) for a in argv]
    assert run(script, *good).returncode in (0, 42), "the command that works"
    if name == "starter-words":
        (tmp_path / "words.txt").unlink()
    got = run(script, *good, "--stray", "more")  # two: again takes one more as words
    assert got.returncode == 2 and script_name in got.stderr, (
        got.returncode,
        got.stderr,
    )


#: the add-ons a person runs on a box: each may be given a box of sources
#: (VI.9), which kernel.folder refuses with a ValueError
ON_A_BOX = sorted(
    n for n, (script, argv) in COMMANDS.items()
    if "{box}" in argv and (STDLIB / n / script).is_file()
)  # fmt: skip


def on_sources(name: str, tmp_path: Path) -> subprocess.CompletedProcess:
    """An add-on's own command, run on a box that reads two places where
    they are kept (init --from), with no pile folder of its own."""
    script_name, argv = COMMANDS[name]
    files = READERS.get(name, ("", {"garden.md": b"Tomatoes want sun.\n"}))[1]
    places = {"a": tmp_path / "a", "b": tmp_path / "b"}
    for at in places.values():
        at.mkdir()
    for rel, data in {**files, **PILE_EXTRA.get(name, {})}.items():
        (places["a"] / rel).parent.mkdir(parents=True, exist_ok=True)
        (places["a"] / rel).write_bytes(data)
    (places["b"] / "notes.md").write_text("The tomatoes in bed 2 want more sun.\n")
    box = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(box),
                    *(x for n, at in places.items() for x in ("--from", f"{n}={at}")),
                    "--key", str(tmp_path / "key"), *NOW], check=True,
                   capture_output=True)  # fmt: skip
    fill = {"box": str(box), "pile": str(places["a"]), "tmp": str(tmp_path)}
    return run(STDLIB / name / script_name, *(a.format(**fill) for a in argv))


@pytest.mark.parametrize("name", only(ON_A_BOX))
def test_an_add_on_run_on_a_box_refuses_a_box_of_sources_or_reads_it(name, tmp_path):
    """VI.9: a box may read its files where they are kept. An add-on run on
    a box refuses such a box in the kernel's own words (2), or reads every
    place; it never lets the kernel's ValueError out (bug #383)."""
    got = on_sources(name, tmp_path)
    assert "Traceback" not in got.stderr and got.returncode in (0, 2, 42), got.stderr[
        -400:
    ]


_spec = importlib.util.spec_from_file_location(
    "mirrors_for_contract", STDLIB / "ci" / "mirrors.py"
)
MIRRORS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MIRRORS)


#: runs a reader with the kernel's two limits shrunk, in the one process: the
#: reader imports the kernel by name, so it reads the small numbers and
#: nothing else about it differs. argv: this, the script, the reader's own
SMALL = """
import runpy, sys
sys.path.insert(0, {root!r})
import kernel
kernel.MAX_CHUNK, kernel.MAX_FILE = {chunk}, {file}
sys.path.insert(0, {here!r})
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


#: readers that head each part of a long file with the file's own header
#: ("part 2 of 5", whose session it is): a file limit smaller than that header
#: can't be kept by any of them, so their shrunk run shrinks the chunk only,
#: and BIG makes the file that is really too long for them
HEADED = {"agent-transcript", "ai-code-tracking", "codebase-memory", "cursor-chats"}
#: readers that choose what to say by the chunk (json-paths heads each
#: passage with its path, equations and notation cut the lines around an
#: equation to fit one): with a chunk smaller than what they head it with, they
#: say less, so what they say is held to the limits and not to every word
REPACKS = {"equations", "json-paths", "notation"}
#: readers that open every passage with a citation line (a path and a line
#: number, "main.tex line 4, label eq:tide") need a chunk that holds it
FLOORS = {"equations": 40, "notation": 40}


def mirror_text(mirror: Path, rel: str) -> str:
    """What the kernel reads of one source's mirror: its file, then its parts
    in order (`<rel>.part2.txt`; a few readers name them `<rel>.2.txt`, or
    count from `<rel>.part0.txt`)."""
    here = (mirror / rel).parent
    name = re.compile(re.escape(Path(rel).name) + r"(?:\.part(\d+)|\.(\d+))?\.txt")
    found = []
    for p in here.iterdir() if here.is_dir() else []:
        if m := name.fullmatch(p.name):
            found.append((int(m[1] or m[2] or -1), p))
    return "".join(p.read_text(encoding="utf-8") for _, p in sorted(found))


def kept(whole: str, small: str) -> bool:
    """Whether every letter and digit of `whole` is in `small`, in order: what a reader had to say is still there when its lines and files
    were made to fit, and nothing was cut off. `small` may say more (a
    reader that heads each of a long record's pieces says its head again)."""
    rest = iter(re.sub(r"\W", "", small))
    return all(c in rest for c in re.sub(r"\W", "", whole))


def kernel_limits() -> tuple[int, int]:
    """The kernel's own (MAX_FILE, MAX_CHUNK)."""
    return MIRRORS.kernel.MAX_FILE, MIRRORS.kernel.MAX_CHUNK


def limits_for(mirror: Path, name: str = "") -> tuple[int, int]:
    """Limits small enough for a reader's sample to break: half its longest
    line (no fewer than 16 characters, so a path and a line number still
    fit in one), and a third of its biggest file."""
    files = MIRRORS.mirror_files(mirror)
    longest = max((len(ln) for p in files for ln in p.read_text(encoding="utf-8").splitlines()), default=0)  # fmt: skip
    chunk = max(FLOORS.get(name, 16), longest // 2)
    return chunk, max(2 * chunk + 2, max(p.stat().st_size for p in files) // 3)


def check_fits(
    script: Path, sample: dict[str, bytes], folder: Path, mirror: Path, tmp: Path
) -> None:
    """The rule every reader is held to: what it writes, the kernel reads
    whole (no file past MAX_FILE bytes, no line past MAX_CHUNK characters),
    whatever its input. A sample is small, so the kernel's limits are shrunk
    to the sample's own size (`limits_for`) and the reader run again: it
    must break its long lines and cut its long files at the new limits, and
    say as much as it did at the real ones. That reaches readers whose input
    is a database, an archive or a spreadsheet, where a long line or a big
    file is hard to make and a short one is easy."""
    assert MIRRORS.fits(mirror) == [], "at the kernel's limits"
    chunk, file = limits_for(mirror, script.parent.name)
    if script.parent.name in HEADED:
        file = kernel_limits()[0]
    small = tmp / "small"
    code = SMALL.format(root=str(ROOT), here=str(script.parent), chunk=chunk, file=file)
    got = subprocess.run([sys.executable, "-c", code, str(script), "mirror", "--from", str(folder), "--to", str(small)],
                         stdin=subprocess.DEVNULL, capture_output=True, text=True)  # fmt: skip
    assert got.returncode == 0, got.stderr
    broke = MIRRORS.fits(small, file, chunk)
    if MIRRORS.keeps(script.parent / "README.md"):
        broke = MIRRORS.check(folder, small, file, chunk)
    assert broke == [], (
        f"{script.parent.name}, with MAX_CHUNK {chunk} and MAX_FILE {file}"
    )
    for rel in sample if script.parent.name not in REPACKS else []:
        assert kept(mirror_text(mirror, rel), mirror_text(small, rel)), (
            f"{script.parent.name} lost some of {rel} when the kernel's limits were {chunk} and {file}"
        )


def check_links(script: Path, sample: dict[str, bytes], tmp: Path) -> None:
    """A link in the folder a reader reads is read only when the file it comes
    to lies in that folder: a clone or an unpacked archive can hold a link to
    a key or a history, and the mirror, which is copied and kept, must not.
    One that goes out, by a full path or a relative one, is named on stderr
    and has no mirror file; one that stays in is read, as a file is; a link to
    a folder is never entered; and a folder given by a link is read the same."""
    folder, away, mirror = tmp / "linked", tmp / "away", tmp / "linked-mirror"
    for rel, data in sample.items():
        for where in (folder / rel, away / rel):
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_bytes(data)
        for kind, target in (
            ("in", folder / rel),
            ("out", away / rel),
            ("relout", away / rel),
        ):
            link = folder / kind / rel
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(target if kind == "out" else os.path.relpath(target, link.parent))  # fmt: skip
    (folder / "dirlink").symlink_to(away, target_is_directory=True)
    got = run(script, "mirror", "--from", str(folder), "--to", str(mirror))
    assert got.returncode == 0, got.stderr
    shown = [p for p in snapshot(mirror) if not p.startswith(MIRRORS.PLACES + "/")]
    want = [f"{rel}.txt" for rel in sample] + [f"in/{rel}.txt" for rel in sample]
    assert sorted(shown) == sorted(want), "a link out is read, or a link in is not"
    if MIRRORS.keeps(script.parent / "README.md"):
        assert MIRRORS.check(folder, mirror) == []
    for rel in sample:
        for kind in ("out", "relout"):
            assert f"{kind}/{rel}" in got.stderr, f"a link out of the folder is named: {kind}/{rel}"  # fmt: skip
    via, again = tmp / "via", tmp / "via-mirror"
    via.symlink_to(folder, target_is_directory=True)
    run(script, "mirror", "--from", str(via), "--to", str(again))
    assert snapshot(again) == snapshot(mirror), "a folder given by a link is read the same"  # fmt: skip


def check_reader(script: Path, sample: dict[str, bytes], tmp: Path) -> None:
    """The contract every reader keeps, run on one folder of its own files."""
    folder, mirror = tmp / "folder", tmp / "mirror"
    for rel, data in sample.items():
        for where in (rel, f".hidden/{rel}", f".{Path(rel).name}"):
            p = folder / where
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    before = snapshot(folder)

    got = run(script, "mirror", "--from", str(folder), "--to", str(mirror))
    assert got.returncode == 0, got.stderr
    line = got.stdout.strip().splitlines()[-1]
    assert re.fullmatch(rf"wrote {len(sample)} files? to .+; skipped 0", line), line
    shown = [p for p in snapshot(mirror) if not p.startswith(MIRRORS.PLACES + "/")]
    assert sorted(shown) == sorted(f"{rel}.txt" for rel in sample)
    if MIRRORS.keeps(script.parent / "README.md"):  # the mirror contract
        assert MIRRORS.check(folder, mirror) == []
    else:
        assert not (mirror / MIRRORS.PLACES).exists(), (
            "a map, so its card says output: mirror"
        )
    again = tmp / "again"
    run(script, "mirror", "--from", str(folder), "--to", str(again))
    assert snapshot(again) == snapshot(mirror), "the same folder, the same bytes"
    check_fits(script, sample, folder, mirror, tmp)
    assert snapshot(folder) == before, "originals are never changed"
    check_links(script, sample, tmp)

    empty = tmp / "empty"
    empty.mkdir()
    got = run(script, "mirror", "--from", str(empty), "--to", str(tmp / "m2"))
    assert got.returncode == 42 and "wrote 0 files" in got.stdout

    for src, dst in ((folder, folder / "inside"), (folder, tmp)):
        got = run(script, "mirror", "--from", str(src), "--to", str(dst))
        assert got.returncode == 2 and got.stderr.startswith("refused"), got.stderr
    assert snapshot(folder) == before, "a refusal writes nothing"
    got = run(script, "mirror", "--from", str(tmp / "missing"), "--to", str(tmp / "m3"))
    assert got.returncode == 2 and got.stderr.startswith("refused"), got.stderr


@pytest.mark.parametrize("name", only(READERS))
def test_every_reader_keeps_the_readers_contract(name, tmp_path):
    script, sample = READERS[name]
    check_reader(STDLIB / name / script, sample, tmp_path)


#: what a terminal acts on: C0 (but for the newline), DEL and C1
CONTROLS = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")


@pytest.mark.parametrize("name", only(READERS))
def test_a_reader_never_prints_a_control_character_from_a_name(name, tmp_path):
    """A name taken from the person's files may hold an escape sequence (OSC 52
    writes the clipboard, OSC 0 sets the window title) and a reader's own lines
    name files: none of it reaches stdout or stderr but as text (`\\x1b`)."""
    script, sample = READERS[name]
    folder = tmp_path / "folder"
    for rel, data in sample.items():
        ext = "".join(Path(rel).suffixes)
        for where, body in (
            (f"d\x1b]0;DIR\x07/{rel}", data),  # a folder named so
            (f"y\x1b]52;c;ZWNobyBwd25lZA==\x07{ext}", b"\xff\xfe\x00\x80 not readable\x1b["),
            (f"z\x9b31m{ext}", data[: len(data) // 2]),  # a file cut short
        ):  # fmt: skip
            (folder / where).parent.mkdir(parents=True, exist_ok=True)
            (folder / where).write_bytes(body)
    got = run(STDLIB / name / script, "mirror", "--from", str(folder), "--to", str(tmp_path / "mirror"))  # fmt: skip
    assert "Traceback" not in got.stderr, got.stderr[-400:]
    for stream in (got.stdout, got.stderr):
        assert not CONTROLS.search(stream), repr(CONTROLS.search(stream).group())


def prose(n: int = 620, size: int = 1870) -> list[str]:
    """`n` lines of about `size` characters, each of numbered words (`w7x`), so
    a word lost anywhere shows: a clipped article is one such line, and a
    book is hundreds."""
    out, i = [], 0
    for _ in range(n):
        words = []
        while sum(len(w) + 1 for w in words) < size:
            words.append(f"w{i}x")
            i += 1
        out.append(" ".join(words))
    return out


def _chat() -> bytes:
    return "".join(
        f"[13/12/2024, 08:{i % 60:02d}:00] Dev Raman: {line}\n"
        for i, line in enumerate(prose())
    ).encode()


def _transcript() -> bytes:
    rows = []
    for i, line in enumerate(prose(300)):
        who = "user" if i % 2 == 0 else "assistant"
        body = (
            {"role": who, "content": line}
            if who == "user"
            else {"role": who, "content": [{"type": "text", "text": line}]}
        )
        rows.append(json.dumps({"type": who, "sessionId": "s1", "message": body}))
    return ("\n".join(rows) + "\n").encode()


#: a file of its kind big enough to show what the reader does with a long line
#: and a long file, at the kernel's own limits: about 1.2 MB of numbered
#: words in lines of 1,870 characters. The kinds whose input makes that hard
#: (a database, an archive, a spreadsheet) are held by the shrunk limits in
#: `check_fits` alone, which need no big input.
BIG: dict[str, tuple[str, bytes]] = {
    "agent-transcript": ("big.jsonl", _transcript()),
    "asciidoc": ("big.adoc", "\n\n".join(prose()).encode()),
    "chats": ("big.txt", _chat()),
    "latex": ("big.tex", "\n\n".join(prose()).encode()),
    "markdown": ("big.md", "\n\n".join(prose()).encode()),
    "notes": ("big.md", "\n\n".join(prose()).encode()),
    "org": ("big.org", "\n\n".join(prose()).encode()),
    "rst": ("big.rst", "\n\n".join(prose()).encode()),
    "text": ("big.txt", "\n".join(prose()).encode()),
    "web-pages": ("big.html", ("<html><body>" + "".join(f"<p>{p}</p>" for p in prose()) + "</body></html>").encode()),
}  # fmt: skip


@pytest.mark.parametrize("name", only(BIG))
def test_a_reader_writes_a_big_file_in_pieces_the_kernel_reads_whole(name, tmp_path):
    """A 300-page PDF, a clipped article of one long line, a book-length
    .txt: each is read whole or it is not, so no reader's mirror of one is
    past the kernel's limits, and every word of it is still in the mirror."""
    script, _ = READERS[name]
    file, data = BIG[name]
    folder, mirror = tmp_path / "folder", tmp_path / "mirror"
    folder.mkdir()
    (folder / file).write_bytes(data)
    got = run(
        STDLIB / name / script, "mirror", "--from", str(folder), "--to", str(mirror)
    )
    assert got.returncode == 0, got.stderr
    assert MIRRORS.fits(mirror) == [], name
    if MIRRORS.keeps(STDLIB / name / "README.md"):
        assert MIRRORS.check(folder, mirror) == [], name
    words = re.findall(r"w\d+x", data.decode())
    seen = re.findall(r"w\d+x", mirror_text(mirror, file))
    assert seen[: len(words)] == words, (
        f"{name}: a word of the big file is missing from its mirror"
    )


def _reader(name: str):
    """A reader's module, to try its own copy of the shared functions."""
    path = next(p for p in sorted((STDLIB / name).glob("*.py")) if not p.name.startswith("test_"))  # fmt: skip
    spec = importlib.util.spec_from_file_location(
        "reader_" + name.replace("-", "_"), path
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # a dataclass finds its module here
    spec.loader.exec_module(mod)
    return mod


def test_every_reader_keeps_the_same_wrap_fit_and_write_parts():
    """Each reader holds alone, so each keeps its own copy of the functions
    that make what it writes fit the kernel; they are one text, and copies.py
    says when one drifts. Here, that none has."""
    spec = importlib.util.spec_from_file_location(
        "copies_for_contract", STDLIB / "ci" / "copies.py"
    )
    copies = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copies)
    found = copies.functions(ROOT)
    holders = {rel for rel, *_ in found.get("write_parts", [])}
    assert len(holders) > 60, "the readers that write through write_parts"
    for fn in ("fit", "write_parts", "wrap"):
        bodies = {text for rel, _, text, _ in found[fn] if rel in holders}
        assert len(bodies) == 1, f"{fn} has {len(bodies)} versions among the readers"


def test_every_add_on_keeps_the_same_escaped():
    """What an add-on prints of a file's name goes through `escaped`, which
    each keeps its own copy of (stack's is the one reports are held to): one
    text, and none has drifted."""
    spec = importlib.util.spec_from_file_location(
        "copies_for_escaped", STDLIB / "ci" / "copies.py"
    )
    copies = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copies)
    found = copies.functions(ROOT)["escaped"]
    assert len(found) > 60, "the add-ons that print names through escaped"
    assert len({text for _, _, text, _ in found}) == 1, "escaped drifted"


def test_every_reader_keeps_the_same_goes_out():
    """The check that leaves out a link out of the folder is one text in each
    reader that walks a folder, as the fit is; copies.py says when one drifts."""
    spec = importlib.util.spec_from_file_location(
        "copies_for_links", STDLIB / "ci" / "copies.py"
    )
    copies = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copies)
    found = copies.functions(ROOT)["_goes_out"]
    holders = {rel.split("/")[-2] for rel, *_ in found}
    walkers = set(READERS) - {"notation"}  # notation walks by equations' own
    assert walkers <= holders, sorted(walkers - holders)
    assert len({text for _, _, text, _ in found}) == 1, "_goes_out has two versions"


def test_fit_breaks_a_long_line_at_spaces_and_a_long_file_into_parts():
    mod = _reader("notes")
    assert mod.fit("short\n\nlines\n") == [("short\n\nlines\n", {})], "as it was"
    assert mod.fit("no newline") == [("no newline", {})]
    long = " ".join(f"word{i}" for i in range(200))
    ((piece, _),) = mod.fit(long + "\n")
    assert all(len(ln) <= mod.kernel.MAX_CHUNK for ln in piece.split("\n"))
    assert piece.split() == long.split(), "broken at spaces, nothing cut off"
    text = "\n\n".join(f"passage {i} has some words in it" for i in range(40)) + "\n"
    got = [p for p, _ in mod.fit(text, limit=300)]
    assert len(got) > 3 and all(len(p.encode()) <= 300 for p in got)
    assert all(p.endswith("\n") and not p.startswith("\n") and not p.endswith("\n\n") for p in got)  # fmt: skip
    assert "\n\n".join(p[:-1] for p in got) + "\n" == text, "cut between passages"
    assert mod.fit("x" * 1300 + "\n") == [("\n".join(["x" * 500] * 2 + ["x" * 300]) + "\n", {})]  # fmt: skip


def test_fit_gives_each_part_its_own_places_and_a_wrapped_line_its_first_piece():
    mod = _reader("notes")
    long = " ".join(f"word{i}" for i in range(200))
    text = f"first\n\n{long}\n\nlast\n"
    places = {"1": "line 1", "3": "line 3", "5": "line 5"}
    ((piece, got),) = mod.fit(text, places)
    n = piece.count("\n") + 1
    assert got["1"] == "line 1" and got["3"] == "line 3" and got[str(n - 1)] == "line 5"
    assert len(got) == 3, "a wrapped line's later pieces are not placed again"
    parts = mod.fit(text, places, limit=60)
    assert len(parts) > 3
    for part, found in parts:
        lines = part.splitlines()
        assert "1" in found, "a part opens with a place"
        assert all(lines[int(k) - 1].strip() for k in found)
    assert parts[0][1]["1"] == "line 1" and parts[-1][0].endswith("last\n")
    assert parts[-1][1][str(parts[-1][0].count("\n"))] == "line 5"


#: a reader's write_parts, run as a reader runs: in a process of its own whose
#: --to names the mirror it writes, so the guard holds it to `writes: to`
WRITE_PARTS = """
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("reader", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
sys.modules["reader"] = mod
spec.loader.exec_module(mod)
a = json.loads(sys.stdin.read())
mod.write_parts(Path(sys.argv[3]), a["rel"], a["text"], a["places"])
"""


def _write_parts(name: str, dst: Path, rel: str, text: str, places=None) -> None:
    path = next(p for p in sorted((STDLIB / name).glob("*.py")) if not p.name.startswith("test_"))  # fmt: skip
    got = subprocess.run(
        [sys.executable, "-c", WRITE_PARTS, str(path), "--to", str(dst)],
        input=json.dumps({"rel": rel, "text": text, "places": places}),
        capture_output=True,
        text=True,
    )
    assert got.returncode == 0, got.stderr


def test_write_parts_writes_each_part_and_its_map_and_removes_the_stale(tmp_path):
    text = "\n\n".join(f"passage {i} has some words in it" for i in range(40)) + "\n"
    places = {str(1 + 2 * i): f"line {1 + 2 * i}" for i in range(40)}
    _write_parts("notes", tmp_path, "d/a.md", text)
    assert [p.name for p in (tmp_path / "d").iterdir()] == ["a.md.txt"]
    for n in (2, 3):
        (tmp_path / "d" / f"a.md.part{n}.txt").write_text("old")
        (tmp_path / ".places" / "d").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".places" / "d" / f"a.md.part{n}.txt.json").write_text("{}")
    _write_parts("notes", tmp_path, "d/a.md", text, places)
    assert sorted(p.name for p in (tmp_path / "d").iterdir()) == ["a.md.txt"]
    doc = json.loads((tmp_path / ".places" / "d" / "a.md.txt.json").read_text())
    assert doc["source"] == "d/a.md" and doc["places"]["1"] == "line 1"
    assert sorted(p.name for p in (tmp_path / ".places" / "d").iterdir()) == [
        "a.md.txt.json"
    ]


# ── what an add-on leans on is on its card ──────────────────────────────────
#: a name of another add-on used as a place: beside this one (HERE.parent,
#: STDLIB, parents[1], "stdlib"), or fetched as a sibling
REACH = re.compile(
    r"""(?:STDLIB|HERE\.parent|parents\[1\]|["']stdlib["'])\s*/\s*["']([a-z0-9]+(?:-[a-z0-9]+)*)["']"""
    r"""|sibling\(\s*["']([a-z0-9]+(?:-[a-z0-9]+)*)["']"""
)
ADDONS = {p.name: p for k in ("stdlib", "deps") for p in (ROOT / "adapters" / k).glob("*")
          if p.is_dir() and (p / "README.md").is_file()}  # fmt: skip


#: a function that turns its first argument into a sibling's path:
#: `def addon(name)` whose body says `STDLIB / name`
FINDER = re.compile(r"^def (\w+)\((\w+)", re.M)
BESIDE = r"(?:STDLIB|HERE\.parent|parents\[1\])\s*/\s*"


def reached(folder: Path) -> set[str]:
    """Every other add-on this one's own code names as a place, whether
    spelled out or passed to a function of its own that finds a sibling by
    name; its tests are held to the card by the alone gate, which runs them."""
    out = set()
    for f in folder.rglob("*.py"):
        if f.name.startswith("test_") or "__pycache__" in f.parts:
            continue
        text = f.read_text(encoding="utf-8")
        finders = []
        for m in FINDER.finditer(text):
            end = text.find("\ndef ", m.end())
            body = text[m.end() : end if end != -1 else len(text)]
            if re.search(BESIDE + re.escape(m.group(2)) + r"\b", body):
                finders.append(m.group(1))
        called = re.compile(rf"\b(?:{'|'.join(finders)})\(\s*[\"']([a-z0-9]+(?:-[a-z0-9]+)*)[\"']") if finders else None  # fmt: skip
        for line in text.splitlines():
            code = line.split("#")[0]
            names = [m.group(1) or m.group(2) for m in REACH.finditer(code)]
            names += called.findall(code) if called else []
            out |= {n for n in names if n in ADDONS and n != folder.name}
    return out


def declared(folder: Path) -> set[str]:
    head = (folder / "README.md").read_text(encoding="utf-8").split("\n-->\n")[0]
    got = set()
    for key in ("uses", "looks-for"):
        m = re.search(rf"^{key}: (.*)$", head, re.M)
        got |= {n.strip() for n in m.group(1).split(",")} if m else set()
    return got


@pytest.mark.parametrize("name", only(ADDONS))
def test_every_add_on_its_code_reaches_is_on_its_card(name):
    """An add-on that reaches another without saying so breaks, unseen, in
    any copy that left the other out: its card says `uses` or `looks-for`."""
    missing = reached(ADDONS[name]) - declared(ADDONS[name])
    assert not missing, (
        f"{name} reaches {', '.join(sorted(missing))} but its card doesn't say so: "
        "add `uses:` (it needs it) or `looks-for:` (it says when it isn't there)"
    )


def kinds(folder: Path) -> list[str]:
    """What a reader's card says it reads, but none."""
    head = (folder / "README.md").read_text(encoding="utf-8").split("\n-->\n")[0]
    m = re.search(r"^reads: (.*)$", head, re.M)
    got = [k.strip() for k in m.group(1).split(",")] if m else []
    return [k for k in got if k != "none"]


def unread(folder: Path) -> list[str]:
    """Each kind on the card that no string in the reader's own code names,
    with its dot or without (a reader may look for `sqlite`, or `.pdf`)."""
    said = " ".join(
        s.lower()
        for f in folder.rglob("*.py")
        if not f.name.startswith("test_") and "__pycache__" not in f.parts
        for s in re.findall(r"[\"']([^\"'\n]*)[\"']", f.read_text(encoding="utf-8"))
    )
    return [k for k in kinds(folder) if k.lower().lstrip(".") not in said]


@pytest.mark.parametrize("name", only(n for n in ADDONS if kinds(ADDONS[n])))
def test_every_kind_a_reader_says_it_reads_is_in_its_code(name):
    """The UI offers a reader for a kind of file by its card's `reads`, so a
    kind the code never looks for is an offer it can't keep."""
    missing = unread(ADDONS[name])
    assert not missing, f"{name}'s card says it reads {', '.join(missing)}, which its code never names"  # fmt: skip


def test_a_kind_the_code_never_names_is_seen(tmp_path):
    """The check can fail: a kind on the card and not in the code is caught."""
    folder = tmp_path / "probe"
    folder.mkdir()
    (folder / "README.md").write_text("<!-- willow-addon\nrole: reads\nreads: .pdf, zotero.sqlite\n-->\n")  # fmt: skip
    (folder / "probe.py").write_text('KINDS = (".pdf",)\n')
    assert unread(folder) == ["zotero.sqlite"]
    (folder / "probe.py").write_text('KINDS = (".pdf", "zotero.sqlite")\n')
    assert unread(folder) == []


def test_reaching_is_seen_however_it_is_spelled(tmp_path):
    """The check can fail: each way an add-on names a sibling is caught."""
    folder = tmp_path / "probe"
    folder.mkdir()
    (folder / "README.md").write_text("<!-- willow-addon\nsection: Play\n-->\n")
    for spelling in ('HERE.parent / "play-dice" / "play_dice.py"', 'STDLIB / "play-dice"',
                     'Path(__file__).resolve().parents[1] / "play-dice"',
                     'ROOT / "adapters" / "stdlib" / "play-dice"', 'sibling("play-dice", "play_dice")'):  # fmt: skip
        (folder / "probe.py").write_text(f"x = {spelling}\n")
        assert reached(folder) == {"play-dice"}, spelling
    (folder / "probe.py").write_text(
        "def addon(name):\n    return STDLIB / name / f'{name}.py'\n\n\nx = addon(\"play-dice\")\n"
    )
    assert reached(folder) == {"play-dice"}, "found through a function of its own"
    (folder / "probe.py").write_text(
        'notes = self.root / "notes"  # a folder, not an add-on\n'
    )
    assert reached(folder) == set()


def test_every_assistant_hosts_lists_has_its_add_on():
    """hosts is the table the assistant add-ons print from; in willow, each
    row is an add-on of its own, so no assistant is listed and missing."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "contract_hosts", STDLIB / "hosts" / "hosts.py"
    )
    hosts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hosts)
    assert hosts.HOSTS and [n for n in hosts.HOSTS if not (STDLIB / n).is_dir()] == []


# ── the report contract (ci/README.md) ───────────────────────────────────────
#: the stack add-on prints every report from its JSON: the one rendering
_spec = importlib.util.spec_from_file_location(
    "stack_for_reports", STDLIB / "stack" / "stack.py"
)
STACK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(STACK)
REPORTS = sorted(
    n
    for n, p in ADDONS.items()
    if p.parent.name == "stdlib" and STACK.prints_a_report(p / "README.md")  # the card beside the script
)  # fmt: skip
#: a pile with something for most reports to find: a dated to-do, a card
#: number, a shell built from input, a locked dependency
FINDINGS = {
    "notes.md": b"TODO 2026-10-01 ring the vet\n\npaid with 4242 4242 4242 4242\n",
    "app.py": b"import subprocess\nsubprocess.run(cmd, shell=True)\n",
    "requirements.txt": b"Pillow==13.0.0\n",
}
#: the command a report comes from, where it isn't the one COMMANDS runs: an
#: add-on with verbs reports from one of them (score, check)
REPORT_COMMANDS: dict[str, tuple[str, list[str]]] = {
    "ai-code-tracking": (
        "ai_code_tracking.py",
        ["report", "--from", "{pile}/ai-code-tracking.db"],
    ),
    "forecast-ask": ("predict.py", ["score", "--box", "{box}"]),
    "forecasts": ("forecasts.py", ["score", "--box", "{box}"]),
    "session-seal": ("session_seal.py", ["--box", "{box}", "check"]),
}
HEAD = re.compile(
    r"(?P<addon>[a-z0-9-]+): (?P<state>populated|empty|unreachable), \S.*"
)
ROW = re.compile(r"  \S.*?  \S.*|  \S.*")


def test_every_report_add_on_is_one_a_person_runs():
    assert REPORTS and set(REPORTS) <= set(COMMANDS), set(REPORTS) - set(COMMANDS)


#: add-ons renamed with their script kept as a study froze it, byte for byte
#: (adapters/renamed.json's kept_files): their report still says the old name
_RENAMED = json.loads((ROOT / "adapters" / "renamed.json").read_text(encoding="utf-8"))
KEPT_AS = {_RENAMED["names"][old]: old for old in _RENAMED.get("kept_files", [])}


@pytest.mark.parametrize("files", ["plain", "findings", "named"])
@pytest.mark.parametrize("name", only(REPORTS))
def test_every_report_keeps_the_report_contract(name, files, tmp_path):
    """Its text is what stack prints from its JSON; the first line, the
    groups and the rows have the shape; the state agrees with the rows and
    the exit code; the same box gives the same report twice."""
    script_name, argv = REPORT_COMMANDS.get(name, COMMANDS[name])
    script = STDLIB / name / script_name
    pile = tmp_path / "pile"
    pile.mkdir()
    sample = {"garden.md": b"Tomatoes want sun.\n"}
    if files == "findings":
        sample.update(FINDINGS)
    if files == "named":  # names that hold an escape sequence: shown, never sent
        for rel, data in list(sample.items()):
            sample[f"y\x1b]52;c;Wk==\x07{rel}"] = data
            sample[f"d\x1b]0;T\x07/{rel}"] = data
    for rel, data in {**sample, **PILE_EXTRA.get(name, {})}.items():
        (pile / rel).parent.mkdir(parents=True, exist_ok=True)
        (pile / rel).write_bytes(data)
    box = tmp_path / "box"
    subprocess.run([sys.executable, str(KERNEL), "init", "--box", str(box), "--pile",
                    str(pile), "--key", str(tmp_path / "key"), *NOW], check=True,
                   capture_output=True)  # fmt: skip
    good = [a.format(box=box, pile=pile, tmp=tmp_path) for a in argv]
    text, data = run(script, *good), run(script, *good, "--json")
    assert text.returncode == data.returncode, "--json changes nothing but the form"
    doc = json.loads(data.stdout)
    assert text.stdout.rstrip("\n") == STACK.report_text(doc), (
        "stack prints it the same"
    )
    assert set(doc) == {"addon", "state", "said", "groups"} and doc[
        "addon"
    ] == KEPT_AS.get(name, name)
    assert not CONTROLS.search(text.stdout + text.stderr), "names are shown escaped"
    head, *body = text.stdout.rstrip("\n").splitlines()
    assert HEAD.fullmatch(head) and "\n" not in doc["said"], head
    rows = [r for g in doc["groups"] for r in g["rows"]]
    names = [g["name"] for g in doc["groups"]]
    assert None not in names[1:], "rows of no group come first"
    assert all(g["rows"] for g in doc["groups"]), "an empty group isn't printed"
    assert all(set(r) == {"where", "what"} and r["where"].strip() and "\n" not in
               r["where"] + r["what"] for r in rows)  # fmt: skip
    assert all(ROW.fullmatch(ln) or ln.startswith("## ") for ln in body), body
    state, code = doc["state"], text.returncode
    assert (state == "populated") == bool(rows), "populated is having rows"
    assert {"empty": code == 0, "unreachable": code == 42,
            "populated": code in (0, 42)}[state], (state, code)  # fmt: skip
    assert run(script, *good).stdout == text.stdout, "the same box, the same report"


# ── the suggestions contract (adapters/stdlib/ci/README.md) ─────────────────
_spec = importlib.util.spec_from_file_location(
    "oc_for_suggestions", STDLIB / "openai-compatible" / "openai_compatible.py"
)
OC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(OC)
SUGGESTS = sorted(
    n
    for n, p in ADDONS.items()
    if p.parent.name == "stdlib" and re.search(r"^output:(?:.*,)?\s*suggestions\s*(?:,.*)?$",
                                               (p / "README.md").read_text(encoding="utf-8"), re.M)
)  # fmt: skip
#: how each is asked for one suggestion of a stand-in model at {url}; a
#: `seal` first is a person's sealed answer for it to work from (translate)
ASK_ONE: dict[str, tuple[str, list[str]]] = {
    "local-model": ("local_model.py", ["ask", "--box", "{box}", "--url", "{url}",
                                       "--model", "m", "how much sun do tomatoes want"]),
    "night-batch": ("night_batch.py", ["run", "--box", "{box}", "--questions",
                                       "{tmp}/questions.txt", "--url", "{url}", "--model", "m"]),
    "openai-compatible": ("openai_compatible.py", ["ask", "--box", "{box}", "--url", "{url}",
                                                   "--model", "m", "how much sun do tomatoes want"]),
    "sort-ask": ("sort_ask.py", ["--box", "{box}", "--categories", "{tmp}/categories.txt",
                                 "--model", "m", "--url", "{url}"]),
    "things-ask": ("things_ask.py", ["--box", "{box}", "--model", "m", "--url", "{url}"]),
    "translate": ("translate.py", ["--box", "{box}", "--into", "Spanish", "--url", "{url}",
                                   "--model", "m", "how much sun do tomatoes want"]),
}  # fmt: skip


#: rows that take no --now: night-batch is bounded by --until, and asks now
NO_NOW = {"night-batch"}


def stand_in_model():
    """A chat server on 127.0.0.1 that offers model m and answers every chat
    with a garden reply citing [1]."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def reply(self, doc: dict) -> None:
            body = json.dumps(doc).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            self.reply({"data": [{"id": "m"}]})

        def do_POST(self):  # noqa: N802
            self.rfile.read(int(self.headers["Content-Length"]))
            self.reply({"choices": [{"message": {"content": "garden [1]"}}]})

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/v1"


def test_every_add_on_that_proposes_a_models_reply_is_asked_here():
    assert SUGGESTS == sorted(ASK_ONE), "a card saying output: suggestions gets a row"


@pytest.mark.parametrize("name", only(SUGGESTS))
def test_every_suggestion_keeps_the_suggestions_contract(name, tmp_path):
    pile = tmp_path / "pile"
    pile.mkdir()
    (pile / "beds.txt").write_text("Tomatoes want six hours of sun.\n")
    if name == "things-ask":  # a name after 's, to weigh: "garden [1]" is a thing
        (pile / "diary.txt").write_text(
            "Mom said hi.\nHammers came for Mom's Weiler.\n"
        )
    (tmp_path / "categories.txt").write_text("garden: courgettes\n")
    (tmp_path / "questions.txt").write_text("how much sun do tomatoes want\n")
    box = tmp_path / "box"
    kernel = [sys.executable, str(KERNEL)]
    subprocess.run([*kernel, "init", "--box", str(box), "--pile", str(pile), "--key",
                    str(tmp_path / "key"), *NOW], check=True, capture_output=True)  # fmt: skip
    if name == "translate":  # a person's sealed answer to translate
        bite = run(
            KERNEL, "bite", "--box", str(box), *NOW, "how much sun do tomatoes want"
        )
        row = {"path": "answers/a.md", "data": "Six hours [1].\n", "claim": "mine",
               "cites": [json.loads(bite.stdout)["served"][0]["id"]]}  # fmt: skip
        (tmp_path / "s.jsonl").write_text(json.dumps(row) + "\n")
        got = run(
            KERNEL,
            "propose",
            "--box",
            str(box),
            *NOW,
            "--file",
            str(tmp_path / "s.jsonl"),
        )
        subprocess.run([*kernel, "seal", "--box", str(box), "--key", str(tmp_path / "key"),
                        *NOW, got.stdout.split()[1]], check=True, capture_output=True)  # fmt: skip
    before = {p.name for p in (box / "proposals").glob("*.json")}
    srv, url = stand_in_model()
    try:
        script, argv = ASK_ONE[name]
        good = [a.format(box=box, url=url, tmp=tmp_path) for a in argv]
        got = run(STDLIB / name / script, *good, *([] if name in NO_NOW else NOW))
    finally:
        srv.shutdown()
    made = [p for p in (box / "proposals").glob("*.json") if p.name not in before]
    assert len(made) == 1, (got.stdout, got.stderr)
    said = json.loads(made[0].read_text())["claim"]
    c = OC.read_claim(said)
    assert c and c["url"] == url and c["who"] == "m", said
    assert list(c["settings"])[:2] == ["temperature", "seed"], said
    assert said == OC.claim(c["who"], c["where"], list(c["settings"].items()), c["did"])


#: test-impact's rows record (`impact.py rows`): with WILLOW_ROWS_NOTED naming
#: its noting dict, every read of COMMANDS from here on, by these tests or by
#: any reader of them (the forge), says which rows it was. Last, so the tables
#: this file builds from COMMANDS as it loads are not counted as reads.
if os.environ.get("WILLOW_ROWS_NOTED"):
    _spec = importlib.util.spec_from_file_location(
        "willow_rows_noted", os.environ["WILLOW_ROWS_NOTED"]
    )
    _noted = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_noted)
    COMMANDS = _noted.Noted(COMMANDS)
