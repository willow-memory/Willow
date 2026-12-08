"""consent-register's tests: a grant waits on the seal, the newest sealed
stands, an ended or taken-back grant lets nothing out, and an export
refuses every passage without one. The keys here are the tests' own."""

from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "consent_register.py"), *args],
        capture_output=True,
        text=True,
    )


def kernel(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KERNEL), *args], capture_output=True, text=True
    )


def setup(tmp: Path) -> Path:
    n = tmp / "n"
    (n / "ada").mkdir(parents=True)
    (n / "ben").mkdir()
    (n / "ada" / "first.md").write_text(
        "Amerivespa 2004 in Washington.\n\nWe rode in the rain.\n"
    )
    (n / "ben" / "first.md").write_text("Gotham, under the bridge.\n")
    box = tmp / "box"
    got = kernel(
        "init",
        "--box",
        str(box),
        "--from",
        f"narrators={n}",
        "--key",
        str(tmp / "t.key"),
    )
    assert got.returncode == 0, got.stderr
    return box


def grant(
    box: Path, may: str, now: str, *more: str, files: str = "narrators/ada"
) -> str:
    got = run(
        "grant", "--box", str(box), "--narrator", "Ada Okafor", "--files", files,
        "--may", may, "--held-by", "NASA archive", "--now", now, *more,
    )  # fmt: skip
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def seal(box: Path, subj: str) -> None:
    got = kernel("seal", "--box", str(box), subj)
    assert got.returncode == 0, got.stderr


def bare(path: Path) -> str:
    """A written record without its last line, its random salt."""
    text = path.read_text()
    body, salt = text[:-1].rsplit("\n", 1)
    assert re.fullmatch(r"Salt: [0-9a-f]{32}", salt), text
    return body + "\n"


def export(box: Path, files: str, as_: str, now: str) -> subprocess.CompletedProcess:
    return run("export", "--box", str(box), "--files", files, "--as", as_, "--now", now)


def listed(box: Path, now: str) -> tuple[dict, int]:
    got = run("list", "--box", str(box), "--now", now, "--json")
    return json.loads(got.stdout), got.returncode


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = run()
    assert got.returncode == 2 and "consent_register.py" in got.stderr


def test_a_grant_waits_on_the_seal_and_lets_nothing_out_until_then(tmp_path):
    box = setup(tmp_path)
    subj = grant(box, "named", "2026-12-02", "--until", "2031-12-31")
    doc, code = listed(box, "2026-12-02")
    assert code == 42
    assert doc["said"] == "0 standing, 1 waiting on your seal, 0 ended, 0 replaced"
    assert doc["groups"][0]["rows"] == [{
        "where": subj[:21] + "…",
        "what": "Ada Okafor: narrators/ada shown with their name, held by NASA archive, given 2026-12-02, until 2031-12-31",
    }]  # fmt: skip
    got = export(box, "narrators/ada", "publish", "2026-12-02")
    assert got.returncode == 42 and got.stdout == ""
    assert "refused  narrators/ada/first.md: no standing grant" in got.stderr
    assert not (box / "written").exists()  # it never seals


def test_sealed_it_is_written_and_lets_out_only_its_files(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "named", "2026-12-02", "--until", "2031-12-31"))
    assert bare(box / "written" / "consent" / "ada-okafor" / "2026-12-02-named.md") == (
        "Narrator: Ada Okafor\nFiles: narrators/ada\nMay: named\n"
        "Held by: NASA archive\nGiven: 2026-12-02\nUntil: 2031-12-31\n"
    )
    got = export(box, "narrators", "named", "2026-12-03")
    assert got.returncode == 42
    assert got.stdout == (
        "## narrators/ada/first.md:1\n\nAmerivespa 2004 in Washington.\n\n— Ada Okafor\n\n"
        "## narrators/ada/first.md:3\n\nWe rode in the rain.\n\n— Ada Okafor\n\n"
    )
    assert got.stderr == (
        "refused  narrators/ben/first.md: no standing grant\n"
        "exported 2 of 3 passages; refused 1\n"
    )
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 0 and "— Ada" not in got.stdout
    assert got.stderr == "exported 2 of 2 passages; refused 0\n"
    doc, code = listed(box, "2026-12-03")
    assert code == 0 and doc["said"].startswith("1 standing, 0 waiting")


def test_keep_and_publish_let_out_only_as_much_as_they_say(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "keep", "2026-12-02"))
    got = export(box, "narrators/ada", "publish", "2026-12-02")
    assert got.returncode == 42 and got.stdout == ""
    assert "Ada Okafor's grant says kept, not shown" in got.stderr
    seal(box, grant(box, "publish", "2026-12-03"))
    assert export(box, "narrators/ada", "publish", "2026-12-03").returncode == 0
    got = export(box, "narrators/ada", "named", "2026-12-03")
    assert got.returncode == 42 and "grant says shown without their name" in got.stderr


def test_taken_back_the_newest_stands_and_the_old_is_replaced(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, grant(box, "none", "2026-12-05"))
    got = export(box, "narrators/ada", "publish", "2026-12-06")
    assert got.returncode == 42 and got.stdout == ""
    assert "grant says taken back" in got.stderr
    doc, _ = listed(box, "2026-12-06")
    groups = {g["name"]: [r["where"] for r in g["rows"]] for g in doc["groups"]}
    assert groups == {
        "standing": ["consent/ada-okafor/2026-12-05-none.md"],
        "replaced": ["consent/ada-okafor/2026-12-02-named.md"],
    }


def test_an_ended_grant_lets_nothing_out_and_no_older_one_stands_in(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, grant(box, "publish", "2026-12-03", "--until", "2026-12-31"))
    assert export(box, "narrators/ada", "publish", "2026-12-31").returncode == 0
    got = export(box, "narrators/ada", "publish", "2027-01-01")
    assert got.returncode == 42 and "no standing grant" in got.stderr
    doc, _ = listed(box, "2027-01-01")
    names = [g["name"] for g in doc["groups"]]
    assert names == ["ended", "replaced"]


def test_a_folder_grant_covers_its_files_not_a_name_that_starts_the_same(tmp_path):
    box = setup(tmp_path)
    n = tmp_path / "n"
    (n / "ada-two").mkdir()
    (n / "ada-two" / "x.md").write_text("Someone else entirely.\n")
    seal(box, grant(box, "publish", "2026-12-02"))
    got = export(box, "narrators", "publish", "2026-12-02")
    assert "refused  narrators/ada-two/x.md: no standing grant" in got.stderr
    assert "Someone else" not in got.stdout


def died(box: Path, now: str, *more: str, person: str = "Ada Okafor"):
    return run(
        "died", "--box", str(box), "--person", person, "--on", "2027-03-01",
        "--said-by", "her daughter", "--now", now, *more,
    )  # fmt: skip


def test_a_grant_for_after_their_death_waits_on_a_sealed_death(tmp_path):
    box = setup(tmp_path)
    subj = grant(box, "named", "2026-12-02", "--after", "death")
    seal(box, subj)
    written = box / "written" / "consent" / "ada-okafor" / "2026-12-02-named.md"
    assert bare(written).endswith("Until: no end\nAfter: their death\n")
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 42 and got.stdout == ""
    assert "Ada Okafor's grant waits on their death" in got.stderr
    doc, _ = listed(box, "2026-12-03")
    assert doc["groups"][0]["rows"][0]["what"].endswith("no end, after their death")

    got = died(box, "2027-03-02", person="ada  OKAFOR")  # a name as people write it
    assert (
        got.returncode == 42
        and "ada  OKAFOR died 2027-03-01, as her daughter said" in got.stdout
    )
    death = re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]
    assert export(box, "narrators/ada", "publish", "2027-03-02").returncode == 42, (
        "not sealed yet"
    )
    doc, code = listed(box, "2027-03-02")
    assert code == 42 and doc["said"].endswith(
        "1 waiting on your seal, 0 ended, 0 replaced, 0 died"
    )

    seal(box, death)
    got = export(box, "narrators/ada", "named", "2027-03-02")
    assert got.returncode == 0 and "— Ada Okafor" in got.stdout
    doc, code = listed(box, "2027-03-02")
    assert code == 0 and doc["said"].endswith(", 1 died")
    assert doc["groups"][-1] == {"name": "died", "rows": [{
        "where": "consent/ada-okafor/died.md",
        "what": "ada  OKAFOR died 2027-03-01, as her daughter said",
    }]}  # fmt: skip
    got = died(box, "2027-03-03", person="Ada Okafor")
    assert got.returncode == 2 and "on the record already" in got.stderr


def test_a_grant_cites_its_own_files_passages_and_no_one_elses(tmp_path):
    box = setup(tmp_path)
    said = "Ada Okafor's consent, for the narrators: Ada.\n"
    (tmp_path / "n" / "ada" / "consent.md").write_text(said)
    (tmp_path / "n" / "ben" / "consent.md").write_text(said)
    subj = grant(box, "named", "2026-12-02")
    cites = json.loads((box / "proposals" / f"{subj[9:]}.json").read_text())["cites"]
    got = kernel("bite", "--box", str(box), "consent Ada Okafor narrators/ada")
    served = {c["id"]: c["where"] for c in json.loads(got.stdout)["served"]}
    assert {served[c] for c in cites} == {"narrators/ada/consent.md:1"}


def test_a_death_answers_its_own_question_not_the_last_one_asked(tmp_path):
    box = setup(tmp_path)
    q = "rode in the rain"
    before = json.loads(kernel("bite", "--box", str(box), q).stdout)["state"]
    got = died(box, "2027-03-02")
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    again = json.loads(kernel("bite", "--box", str(box), q).stdout)
    assert again["state"] == before != "sealed" and "Died" not in json.dumps(again)


def test_a_grant_without_after_is_written_as_it_always_was(tmp_path):
    box = setup(tmp_path)
    seal(box, grant(box, "keep", "2026-12-02"))
    text = bare(box / "written" / "consent" / "ada-okafor" / "2026-12-02-keep.md")
    assert "After" not in text and text.endswith("Until: no end\n")


def test_a_grant_sealed_before_records_were_salted_still_stands(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    old = {
        "path": "consent/ada-okafor/2026-12-01-publish.md",
        "data": "Narrator: Ada Okafor\nFiles: narrators/ada\nMay: publish\n"
        "Held by: NASA archive\nGiven: 2026-12-01\nUntil: no end\n",
        "cites": [],
        "claim": "Ada Okafor's grant: narrators/ada shown without their name",
    }
    with contextlib.redirect_stdout(io.StringIO()):
        cr.kernel.bite(box, "consent Ada Okafor narrators/ada", "2026-12-01")
        cr.kernel.propose(box, [json.dumps(old)], "2026-12-01")
    seal(box, cr.kernel.subject_of(old))
    got = cr.lets_out(box, ["narrators/ada/first.md"], ts="2026-12-02")
    assert got == ({"narrators/ada/first.md": None}, None)
    got = run("forget", "--box", str(box), "--person", "Ada Okafor")
    assert "1 made before salts, whose hash could still be matched" in got.stdout


def test_a_death_is_refused_when_it_isnt_one(tmp_path):
    box = setup(tmp_path)
    got = died(box, "2027-02-01")
    assert got.returncode == 2 and "--on 2027-03-01 hasn't come yet" in got.stderr
    got = run("died", "--box", str(box), "--person", "Ada", "--on", "March",
              "--said-by", "x", "--now", "2027-04-01")  # fmt: skip
    assert got.returncode == 2 and "--on is a date" in got.stderr
    got = run("died", "--box", str(box), "--person", " ", "--on", "2027-03-01",
              "--said-by", "x", "--now", "2027-04-01")  # fmt: skip
    assert got.returncode == 2 and "names who died" in got.stderr
    got = run("grant", "--box", str(box), "--narrator", "Ada", "--files", "narrators/ada",
              "--may", "named", "--held-by", "x", "--after", "marriage")  # fmt: skip
    assert got.returncode == 2 and "--after is death" in got.stderr


def test_lets_out_answers_a_program_as_export_answers_a_person(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    seal(box, grant(box, "publish", "2026-12-02"))
    seal(
        box,
        grant(box, "named", "2026-12-02", "--after", "death", files="narrators/ben"),
    )
    paths = ["narrators/ada/first.md", "narrators/ben/first.md", "narrators/cy/a.md"]
    got, why = cr.lets_out(box, paths, ts="2026-12-03")
    assert why is None and got == {
        "narrators/ada/first.md": None,
        "narrators/ben/first.md": "Ada Okafor's grant waits on their death",
        "narrators/cy/a.md": "no standing grant",
    }
    got, _ = cr.lets_out(box, paths[:1], "named", ts="2026-12-03")
    assert got == {
        "narrators/ada/first.md": "Ada Okafor's grant says shown without their name"
    }
    assert cr.lets_out(tmp_path, paths)[1].startswith("not a box")
    assert cr.lets_out(box, paths, "keep")[1] == "need is publish or named"
    assert cr.lets_out(box, paths, ts="soon")[1].startswith("the time is a date")
    with (box / "record.jsonl").open("a") as f:
        f.write("not a row\n")
    assert cr.lets_out(box, paths, ts="2026-12-03")[1].startswith(
        "the record doesn't verify"
    )


def story(tmp: Path, text: str = "Rosa said we'd ride at dawn. Ada told Rosa no.\n"):
    """Ada's story, which names Rosa (and Ada herself, its teller)."""
    (tmp / "n" / "ada" / "rosa.md").write_text(text)


def say_rosa(box: Path, may: str, now: str, *more: str, files: str = "narrators/ada"):
    got = run(
        "grant", "--box", str(box), "--narrator", "Rosa", "--files", files,
        "--may", may, "--held-by", "NASA archive", "--as", "subject", "--now", now,
        *more,
    )  # fmt: skip
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def not_about(box: Path, now: str, files: str = "narrators/ada/rosa.md",
              person: str = "Rosa") -> subprocess.CompletedProcess:  # fmt: skip
    return run(
        "not-about", "--box", str(box), "--person", person, "--files", files,
        "--said-by", "the keeper", "--now", now,
    )  # fmt: skip


def test_a_story_naming_someone_waits_on_their_own_say(tmp_path):
    box = setup(tmp_path)
    story(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 42 and "Amerivespa" in got.stdout
    assert "Rosa said" not in got.stdout  # her story waits; Ada's own name doesn't
    assert (
        "refused  narrators/ada/rosa.md: it names Rosa, who hasn't had their say"
        in got.stderr
    )
    subj = say_rosa(box, "publish", "2026-12-03")
    seal(box, subj)
    got = export(box, "narrators/ada", "publish", "2026-12-04")
    assert got.returncode == 42 and (
        "it names Rosa, and Rosa's grant says shown without their name" in got.stderr
    ), "the story shows her name, so only a named grant lets it out"
    seal(box, say_rosa(box, "named", "2026-12-04"))
    got = export(box, "narrators/ada", "named", "2026-12-05")
    assert got.returncode == 0 and "Rosa said" in got.stdout
    written = (
        box / "written" / "consent" / "rosa" / "2026-12-04-named-in-narrators-ada.md"
    )
    assert bare(written).endswith("Until: no end\nAs: subject\n")
    doc, _ = listed(box, "2026-12-05")
    assert doc["said"] == "2 standing, 0 waiting on your seal, 0 ended, 1 replaced"
    assert [r["what"].split(":")[0] for r in doc["groups"][0]["rows"]] == [
        "Ada Okafor",
        "Rosa, named in them",
    ], "her grant stands beside Ada's, never in its place"


def test_a_sealed_death_lets_it_out_unless_their_own_grant_says_no(tmp_path):
    box = setup(tmp_path)
    story(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    got = died(box, "2027-03-02", person="Rosa")
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    assert export(box, "narrators/ada", "publish", "2027-03-02").returncode == 0
    seal(box, say_rosa(box, "none", "2027-03-03"))
    got = export(box, "narrators/ada", "publish", "2027-03-03")
    assert got.returncode == 42 and "Rosa's grant says taken back" in got.stderr
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    later, _ = cr.lets_out(box, ["narrators/ada/rosa.md"], ts="2027-03-03")
    assert later == {
        "narrators/ada/rosa.md": "it names Rosa, and Rosa's grant says taken back"
    }


def test_the_keepers_word_that_it_isnt_about_them_lets_out_only_that(tmp_path):
    box = setup(tmp_path)
    story(tmp_path)
    (tmp_path / "n" / "ada" / "more.md").write_text("Rosa said hello. I met Rosa.\n")
    seal(box, grant(box, "named", "2026-12-02"))
    got = not_about(box, "2026-12-03")
    assert got.returncode == 42 and (
        "narrators/ada/rosa.md isn't about Rosa, as the keeper said" in got.stdout
    )
    subj = re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]
    doc, code = listed(box, "2026-12-03")
    assert code == 42 and doc["said"].endswith(", 0 not about them")
    assert export(box, "narrators/ada", "publish", "2026-12-03").returncode == 42
    seal(box, subj)
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "rosa.md" not in got.stderr and "Rosa said we'd" in got.stdout
    assert "refused  narrators/ada/more.md: it names Rosa" in got.stderr
    assert bare(
        box / "written" / "consent" / "rosa" / "not-in-narrators-ada-rosa-md.md"
    ) == ("Person: Rosa\nNot in: narrators/ada/rosa.md\nSaid by: the keeper\n")
    doc, _ = listed(box, "2026-12-03")
    assert doc["groups"][-1]["name"] == "not about them"
    got = not_about(box, "2026-12-04", person="rosa")
    assert got.returncode == 2 and "on the record already" in got.stderr
    got = not_about(box, "2026-12-04", person=" ")
    assert got.returncode == 2 and "who it isn't about" in got.stderr


def test_lets_out_finds_the_names_in_the_files_it_is_given(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    seal(box, grant(box, "publish", "2026-12-02"))
    pile = [{"path": "narrators/ada/new.md", "line": 1,
             "text": "Dario said the engine was gone. We called Dario twice.\n"}]  # fmt: skip
    got, _ = cr.lets_out(box, ["narrators/ada/new.md"], ts="2026-12-03", pile=pile)
    assert got == {"narrators/ada/new.md": "it names Dario, who hasn't had their say"}
    # read wide: one visited, or one of a kind, is held for their say too
    for text, who in (("We visited Grandma at Easter.\n", "Grandma"),
                      ("a friend Maria came by.\n", "Maria")):  # fmt: skip
        pile = [{"path": "narrators/ada/new.md", "line": 1, "text": text}]
        got, _ = cr.lets_out(box, ["narrators/ada/new.md"], ts="2026-12-03", pile=pile)
        assert got == {
            "narrators/ada/new.md": f"it names {who}, who hasn't had their say"
        }
    got, _ = cr.lets_out(box, ["narrators/ada/new.md"], ts="2026-12-03", pile=[])
    assert got == {"narrators/ada/new.md": None}
    assert cr.tells({"ada"}, "Ada Okafor") and cr.tells({"ada okafor"}, "ADA  okafor")
    assert cr.tells({"gran", "ada"}, "Ada Okafor"), "by any name they go by"
    assert not cr.tells({"okaf"}, "Ada Okafor")


def test_a_subject_grant_is_refused_as_anything_else(tmp_path):
    box = setup(tmp_path)
    got = run("grant", "--box", str(box), "--narrator", "Rosa", "--files", "narrators/ada",
              "--may", "named", "--held-by", "x", "--as", "teller")  # fmt: skip
    assert got.returncode == 2 and "--as is subject" in got.stderr


def known(box: Path, now: str, person: str, *more: str) -> str:
    got = run("known", "--box", str(box), "--person", person,
              "--said-by", "the keeper", "--now", now, *more)  # fmt: skip
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def test_a_listed_person_holds_a_story_by_any_name_they_go_by(tmp_path):
    box = setup(tmp_path)
    story(tmp_path, "We took the long road to the coast with Bud.\n")
    (tmp_path / "n" / "ada" / "garden.md").write_text("The rose put out a bud.\n")
    seal(box, grant(box, "named", "2026-12-02"))
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 0, "nobody the people add-on finds, nobody listed"
    subj = known(box, "2026-12-03", "Joseph Hale", "--also", "Bud; Grandpa Joe")
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 0, "a listing waiting on the seal holds nothing"
    seal(box, subj)
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert got.returncode == 42 and "long road" not in got.stdout
    assert (
        "refused  narrators/ada/rosa.md: it names Joseph Hale, who hasn't had their say"
        in got.stderr
    )
    assert "garden" not in got.stderr, "a capitalized name only as written"
    # his say under another of his names counts
    got = died(box, "2027-03-02", person="Grandpa Joe")
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    assert export(box, "narrators/ada", "publish", "2027-03-02").returncode == 0
    doc, _ = listed(box, "2027-03-02")
    assert doc["said"].endswith(", 1 known")
    assert {"name": "known", "rows": [{
        "where": "consent/joseph-hale/known-in-box.md",
        "what": "Joseph Hale, also Bud; Grandpa Joe, in the whole box, as the keeper said",
    }]} in doc["groups"]  # fmt: skip


def test_a_name_found_that_is_a_listed_persons_is_that_person(tmp_path):
    box = setup(tmp_path)
    story(tmp_path)  # "Rosa said …", which the people add-on finds
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, known(box, "2026-12-02", "Rosa Vega", "--also", "Rosa"))
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "it names Rosa Vega, who hasn't had their say" in got.stderr
    assert "names Rosa," not in got.stderr, "one person, not two"
    seal(box, say_rosa(box, "named", "2026-12-03"))  # given as Rosa
    assert export(box, "narrators/ada", "publish", "2026-12-03").returncode == 0


def test_a_listing_in_one_folder_and_a_lowercase_name_in_any_case(tmp_path):
    box = setup(tmp_path)
    story(tmp_path, "My brother fixed the clutch.\n")
    (tmp_path / "n" / "ben" / "clutch.md").write_text("My brother fixed the clutch.\n")
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, grant(box, "named", "2026-12-02", files="narrators/ben"))
    seal(box, known(box, "2026-12-02", "Tom Okafor", "--also", "my brother",
                    "--in", "narrators/ada"))  # fmt: skip
    got = export(box, "narrators", "publish", "2026-12-03")
    assert "refused  narrators/ada/rosa.md: it names Tom Okafor" in got.stderr
    assert "ben/clutch.md" not in got.stderr, "Ben's brother is someone else"
    got = not_about(box, "2026-12-03", person="Tom Okafor")
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    assert export(box, "narrators", "publish", "2026-12-03").returncode == 0


def test_a_name_two_share_is_the_narrower_listings_in_export_and_about(tmp_path):
    """The toy store's two Marisols: one on the register everywhere, one in
    the minutes a bookkeeper sent. export and about read the same one."""
    box = setup(tmp_path)
    (tmp_path / "n" / "ada" / "register.md").write_text("Marisol rang up the sale.\n")
    (tmp_path / "n" / "ada" / "minutes.md").write_text(
        "Marisol said the bonds matured. Femia kept one on the ofrenda shelf.\n"
    )
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, known(box, "2026-12-02", "Marisol Vega", "--also", "Marisol"))
    seal(box, known(box, "2026-12-02", "Marisol Archuleta", "--also", "Marisol",
                    "--in", "narrators/ada/minutes.md"))  # fmt: skip
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "minutes.md: it names Femia" in got.stderr, got.stderr  # "kept", 2nd
    assert "register.md: it names Marisol Vega" in got.stderr
    assert "minutes.md: it names Marisol Vega" not in got.stderr
    vega, _ = about_them(box, "Marisol Vega", "2026-12-03")
    assert list(vega["their stories"]) == ["narrators/ada/register.md"]
    archuleta, _ = about_them(box, "Marisol Archuleta", "2026-12-03")
    assert list(archuleta["their stories"]) == ["narrators/ada/minutes.md"]
    femia, _ = about_them(box, "Femia", "2026-12-03")  # kept, not said
    assert list(femia["their stories"]) == ["narrators/ada/minutes.md"]


def test_a_listed_person_born_110_years_back_has_had_their_say(tmp_path):
    box = setup(tmp_path)
    story(tmp_path, "Great-gran Nell and Bud walked to the fair.\n")
    seal(box, grant(box, "named", "2026-12-02"))
    nell = known(box, "2026-12-02", "Nell Hale", "--also", "Great-gran Nell",
                 "--born", "1880")  # fmt: skip
    seal(box, known(box, "2026-12-02", "Joseph Hale", "--also", "Bud",
                    "--born", "1930"))  # fmt: skip
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "it names Joseph Hale, who hasn't had their say" in got.stderr
    assert "Nell" not in got.stderr.replace("Great-gran Nell", "")
    seal(box, nell)
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "Nell" not in got.stderr, "born 1880: died, by the sealed listing"
    assert "it names Joseph Hale, who hasn't had their say" in got.stderr
    # 1930 is 110 years back in 2040, not before; lets_out reads the same
    paths = ["narrators/ada/rosa.md"]
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    for now, held in (("2039-12-31", True), ("2040-01-01", False)):
        got, why = cr.lets_out(box, paths, ts=now)
        assert why is None and (got[paths[0]] is not None) == held, (now, got)
    doc, _ = listed(box, "2026-12-03")
    rows = [r["what"] for g in doc["groups"] if g["name"] == "known" for r in g["rows"]]
    assert (
        "Nell Hale, also Great-gran Nell, born 1880, in the whole box, as the keeper said"
        in rows
    )


def test_a_listed_person_the_tree_says_died_has_had_their_say(tmp_path):
    box = setup(tmp_path)
    story(tmp_path, "Grandpa Joe and Aunt May drove out to the farm.\n")
    seal(box, grant(box, "named", "2026-12-02"))
    family = tmp_path / "family.txt"
    family.write_text(
        "Joseph Hale; Grandpa Joe; born 1925; died 1998\nMay Hale; Aunt May\n"
    )
    got = run("known", "--box", str(box), "--from", str(family),
              "--said-by", "the tree", "--now", "2026-12-03")  # fmt: skip
    assert "Joseph Hale, also Grandpa Joe, born 1925, died 1998" in got.stdout
    for subj in re.findall(r"proposal:[0-9a-f]{64}", got.stdout):
        seal(box, subj)
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "Joseph" not in got.stderr, "died 1998 by the tree, sealed"
    assert "it names May Hale, who hasn't had their say" in got.stderr
    got = run("known", "--box", str(box), "--person", "May Hale", "--also", "Aunt May",
              "--died", "2027", "--said-by", "k", "--now", "2026-12-03")  # fmt: skip
    assert got.returncode == 2 and "died 2027 hasn't come yet" in got.stderr
    got = run("known", "--box", str(box), "--person", "May Hale", "--died", "May 1990",
              "--said-by", "k")  # fmt: skip
    assert got.returncode == 2 and "died is one year" in got.stderr


def test_a_born_year_is_four_digits_and_goes_with_one_person(tmp_path):
    box = setup(tmp_path)
    for year in ("about 1880", "80", "18800"):
        got = run("known", "--box", str(box), "--person", "Nell", "--born", year,
                  "--said-by", "k")  # fmt: skip
        assert got.returncode == 2 and "born is one year" in got.stderr, year
    family = tmp_path / "family.txt"
    family.write_text("Nell Hale; Great-gran Nell; born 1880\nMay Hale; born 19x0\n")
    got = run("known", "--box", str(box), "--from", str(family), "--said-by", "k")
    assert got.returncode == 2 and "line 2: born is one year" in got.stderr
    family.write_text("Nell Hale; Great-gran Nell; born 1880\n")
    got = run("known", "--box", str(box), "--from", str(family), "--said-by", "k")
    assert (
        got.returncode == 42
        and "Nell Hale, also Great-gran Nell, born 1880" in got.stdout
    )
    got = run("known", "--box", str(box), "--from", str(family), "--born", "1880",
              "--said-by", "k")  # fmt: skip
    assert got.returncode == 2 and "--born goes with --person" in got.stderr


def test_a_file_of_people_is_proposed_in_one_and_listed_once(tmp_path):
    box = setup(tmp_path)
    story(tmp_path, "Grandpa Joe and Aunt May drove out to the farm.\n")
    seal(box, grant(box, "named", "2026-12-02"))
    family = tmp_path / "family.txt"
    family.write_text(
        "# from the tree\nJoseph Hale; Joseph; Bud; Grandpa Joe\n\nMay Hale; Aunt May\n"
    )
    got = run("known", "--box", str(box), "--from", str(family),
              "--said-by", "the tree", "--now", "2026-12-03")  # fmt: skip
    assert got.returncode == 42, got.stderr
    subjects = re.findall(r"proposal:[0-9a-f]{64}", got.stdout)
    assert (
        len(subjects) == 2
        and "Joseph Hale, also Joseph; Bud; Grandpa Joe" in got.stdout
    )
    for subj in subjects:
        seal(box, subj)
    got = export(box, "narrators/ada", "publish", "2026-12-03")
    assert "it names Joseph Hale, who hasn't had their say" in got.stderr
    again = run("known", "--box", str(box), "--from", str(family),
                "--said-by", "the tree", "--now", "2026-12-04")  # fmt: skip
    assert again.returncode == 0 and again.stdout.count("as listed already") == 2
    family.write_text("May Hale; Aunt May; Maisie\n")
    got = run("known", "--box", str(box), "--from", str(family),
              "--said-by", "the tree", "--now", "2026-12-04")  # fmt: skip
    assert got.returncode == 42 and "Maisie" in got.stdout, "a listing changed"
    for text, why in (
        ("Joseph Hale\njoseph hale; Bud\n", "names someone twice"),
        ("; Bud\n", "line 1: it names who"),
        ("# nobody\n", "names no one"),
    ):
        family.write_text(text)
        got = run("known", "--box", str(box), "--from", str(family), "--said-by", "k")
        assert got.returncode == 2 and why in got.stderr, (text, got.stderr)
    got = run("known", "--box", str(box), "--from", str(tmp_path / "none.txt"),
              "--said-by", "k")  # fmt: skip
    assert got.returncode == 2 and "--from can't be read" in got.stderr
    got = run("known", "--box", str(box), "--from", str(family), "--person", "X",
              "--said-by", "k")  # fmt: skip
    assert got.returncode == 2 and "one person (--person) or a file" in got.stderr
    family.write_text("May Hale\n")
    got = run("known", "--box", str(box), "--from", str(family), "--also", "Bud",
              "--said-by", "k")  # fmt: skip
    assert got.returncode == 2 and "--also goes with --person" in got.stderr


def test_a_grant_may_keep_its_files_from_the_cloud_or_every_model(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    story(tmp_path)  # names Rosa
    seal(box, grant(box, "named", "2026-12-02", "--not-to", "cloud"))
    written = box / "written" / "consent" / "ada-okafor" / "2026-12-02-named.md"
    assert bare(written).endswith("Until: no end\nNot to: cloud\n")
    doc, _ = listed(box, "2026-12-02")
    assert doc["groups"][0]["rows"][0]["what"].endswith(
        "no end, never to a model off this machine"
    )
    paths = ["narrators/ada/first.md"]
    assert cr.lets_out(box, paths, ts="2026-12-03")[0] == {paths[0]: None}
    assert cr.lets_out(box, paths, ts="2026-12-03", to="assistants")[0] == {
        paths[0]: None
    }, "kept from the cloud, not from a model on this machine"
    assert cr.lets_out(box, paths, ts="2026-12-03", to="cloud")[0] == {
        paths[0]: "Ada Okafor's grant keeps it from a model off this machine"
    }
    assert (
        export(box, "narrators/ada/first.md", "named", "2026-12-03").returncode == 0
    ), "people may still read it"
    # someone the story names keeps it from every model
    seal(box, say_rosa(box, "named", "2026-12-03", "--not-to", "assistants"))
    rosa = ["narrators/ada/rosa.md"]
    assert cr.lets_out(box, rosa, ts="2026-12-03")[0] == {rosa[0]: None}
    for to in ("assistants", "cloud"):
        assert cr.lets_out(box, rosa, ts="2026-12-03", to=to)[0] == {
            rosa[0]: "Ada Okafor's grant keeps it from a model off this machine"
            if to == "cloud"
            else "Rosa's grant keeps it from every model and assistant"
        }
    assert cr.lets_out(box, rosa, to="the moon")[1] == "to is cloud or assistants"
    got = run("grant", "--box", str(box), "--narrator", "Ada", "--files", "narrators/ada",
              "--may", "named", "--held-by", "x", "--not-to", "radio")  # fmt: skip
    assert got.returncode == 2 and "--not-to is cloud or assistants" in got.stderr


def test_a_grant_given_for_a_narrator_says_who_gave_it(tmp_path):
    box = setup(tmp_path)
    story(tmp_path)
    got = run("grant", "--box", str(box), "--narrator", "Ada Okafor", "--files",
              "narrators/ada", "--may", "publish", "--held-by", "NASA archive",
              "--given-by", "Ruth Hale, her daughter, power of attorney",
              "--now", "2026-12-02")  # fmt: skip
    assert got.returncode == 42, got.stderr
    assert "given for them by Ruth Hale, her daughter, power of attorney" in got.stdout
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    written = box / "written" / "consent" / "ada-okafor" / "2026-12-02-publish.md"
    assert bare(written).endswith(
        "Given by: Ruth Hale, her daughter, power of attorney\n"
    )
    doc, _ = listed(box, "2026-12-02")
    assert doc["groups"][0]["rows"][0]["what"].endswith(
        "no end, given for them by Ruth Hale, her daughter, power of attorney"
    )
    assert (
        export(box, "narrators/ada/first.md", "publish", "2026-12-03").returncode == 0
    )
    for given_by, says in (
        ("", "--given-by names who gave it"),
        ("Ada Okafor", "--given-by is someone else: a narrator's own grant needs none"),
    ):
        got = run("grant", "--box", str(box), "--narrator", "Ada Okafor", "--files",
                  "narrators/ada", "--may", "publish", "--held-by", "x",
                  "--given-by", given_by)  # fmt: skip
        assert got.returncode == 2 and says in got.stderr, got.stderr


def test_a_minors_grant_is_given_for_them_and_ends_when_they_come_of_age(tmp_path):
    box = setup(tmp_path)
    subj = grant(box, "publish", "2026-12-02", "--given-by", "Ruth Okafor, her mother",
                 "--of-age", "2027-03-14")  # fmt: skip
    seal(box, subj)
    written = box / "written" / "consent" / "ada-okafor" / "2026-12-02-publish.md"
    assert bare(written).endswith(
        "Given by: Ruth Okafor, her mother\nOf age: 2027-03-14\n"
    )
    doc, _ = listed(box, "2026-12-02")
    assert doc["groups"][0]["name"] == "standing"
    assert doc["groups"][0]["rows"][0]["what"].endswith(
        "given for them by Ruth Okafor, her mother until they come of age on 2027-03-14"
    )
    first = "narrators/ada/first.md"
    assert export(box, first, "publish", "2027-03-13").returncode == 0
    got = export(box, first, "publish", "2027-03-14")
    assert got.returncode == 42 and "no standing grant" in got.stderr
    doc, _ = listed(box, "2027-03-14")
    assert [g["name"] for g in doc["groups"]] == ["ended"]
    # come of age, the say is theirs: their own grant, with no one for them
    seal(box, grant(box, "publish", "2027-03-14"))
    assert export(box, first, "publish", "2027-03-15").returncode == 0


def test_a_listed_minors_own_grant_is_refused(tmp_path):
    box = setup(tmp_path)
    seal(box, known(box, "2026-12-02", "Ada Okafor", "--born", "2010",
                    "--in", "narrators/ada"))  # fmt: skip
    got = run("grant", "--box", str(box), "--narrator", "Ada Okafor", "--files",
              "narrators/ada/first.md", "--may", "publish", "--held-by", "x",
              "--now", "2026-12-02")  # fmt: skip
    assert got.returncode == 2
    assert (
        "Ada Okafor was born in 2010, as the keeper's listing says: a minor."
        in got.stderr
    )
    got = run("grant", "--box", str(box), "--narrator", "Ada Okafor", "--files",
              "narrators/ada", "--may", "publish", "--held-by", "x",
              "--given-by", "Ruth Okafor", "--now", "2026-12-02")  # fmt: skip
    assert got.returncode == 2 and "--of-age" in got.stderr
    grant(box, "publish", "2026-12-02", "--given-by", "Ruth Okafor",
          "--of-age", "2028-05-01")  # fmt: skip
    # 2010 + 18 = 2028: maybe of age by then, so their own grant isn't refused
    grant(box, "keep", "2028-01-01")
    # a listing elsewhere in the box, or of someone else, says nothing of them
    seal(box, known(box, "2026-12-02", "Ben Hale", "--born", "2012"))
    grant(box, "publish", "2026-12-02", files="narrators/ben")


def test_of_age_is_a_day_to_come_on_a_grant_given_for_them(tmp_path):
    box = setup(tmp_path)
    for more, says in (
        (("--of-age", "2030-01-01"), "name who gave it (--given-by)"),
        (("--given-by", "Ruth", "--of-age", "soon"), "--of-age is a date, YYYY-MM-DD"),
        (("--given-by", "Ruth", "--of-age", "2026-12-02"), "they are of age"),
    ):
        got = run("grant", "--box", str(box), "--narrator", "Ada Okafor", "--files",
                  "narrators/ada", "--may", "publish", "--held-by", "x",
                  "--now", "2026-12-02", *more)  # fmt: skip
        assert got.returncode == 2 and says in got.stderr, (more, got.stderr)
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    base = "Narrator: A\nFiles: f\nMay: keep\nHeld by: x\nGiven: 2026-01-01\nUntil: no end\n"
    assert (
        cr.parse(base + "Given by: R\nOf age: 2030-01-01\n")["Of age"] == "2030-01-01"
    )
    assert cr.parse(base + "Of age: 2030-01-01\n") is None
    assert cr.parse(base + "Given by: R\nOf age: someday\n") is None


def about_them(box: Path, person: str, now: str) -> tuple[dict, int]:
    got = run("about", "--box", str(box), "--person", person, "--now", now, "--json")
    assert got.returncode == 0, got.stderr
    doc = json.loads(got.stdout)
    return {
        g["name"]: {r["where"]: r["what"] for r in g["rows"]} for g in doc["groups"]
    }, doc


def test_about_reads_out_what_the_record_holds_for_one_person(tmp_path):
    box = setup(tmp_path)
    story(tmp_path)  # Ada's, names Rosa
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, known(box, "2026-12-02", "Rosa", "--also", "Rosie"))
    rosa, doc = about_them(box, "Rosie", "2026-12-03")
    assert set(rosa) == {"known", "their stories"}, "first.md doesn't name her"
    assert rosa["their stories"] == {
        "narrators/ada/rosa.md": "it names them; held: it names Rosa, "
        "who hasn't had their say"
    }
    assert doc["said"] == "Rosie: 0 grants, 1 stories, 0 let out, 1 held"
    seal(box, say_rosa(box, "named", "2026-12-03", "--given-by",
                       "Ruth Hale, her daughter", "--not-to", "cloud"))  # fmt: skip
    rosa, _ = about_them(box, "Rosa", "2026-12-04")
    [(_, line)] = rosa["their grants"].items()
    assert line.endswith("given for them by Ruth Hale, her daughter (standing)")
    assert rosa["their stories"] == {
        "narrators/ada/rosa.md": "it names them; let out with its teller's name; "
        "Rosa's grant keeps it from a model off this machine"
    }
    ada, _ = about_them(box, "ada okafor", "2026-12-04")
    assert ada["their stories"] == {
        "narrators/ada/first.md": "they told it; let out with its teller's name",
        "narrators/ada/rosa.md": "they told it; let out with its teller's name; "
        "Rosa's grant keeps it from a model off this machine",
    }
    assert "known" not in ada and len(ada["their grants"]) == 1
    ruth, _ = about_them(box, "Ruth Hale", "2026-12-04")
    assert set(ruth) == {"given by them for someone else"}
    seal(box, grant(box, "publish", "2026-12-05", files="narrators/ada/first.md"))
    ada, _ = about_them(box, "Ada Okafor", "2026-12-06")
    assert sorted(w.rsplit("(", 1)[1] for w in ada["their grants"].values()) == [
        "standing)",
        "standing)",
    ], "a grant over a file stands beside the folder's; the folder's isn't replaced"
    assert ada["their stories"]["narrators/ada/first.md"] == (
        "they told it; let out without its teller's name"
    )
    seal(box, grant(box, "none", "2026-12-06", files="narrators/ada/first.md"))
    ada, _ = about_them(box, "Ada Okafor", "2026-12-07")
    assert sorted(w.rsplit("(", 1)[1] for w in ada["their grants"].values()) == [
        "replaced)", "standing)", "standing)"
    ]  # fmt: skip
    assert ada["their stories"]["narrators/ada/first.md"] == (
        "they told it; held: Ada Okafor's grant says taken back"
    )
    got = run("about", "--box", str(box), "--person", "Ben", "--now", "2026-12-06")
    assert got.returncode == 0 and "nothing on record about Ben" in got.stdout
    got = run("about", "--box", str(box), "--person", " ")
    assert got.returncode == 2 and "--person names who it's about" in got.stderr


def test_the_chain_keeps_no_name_and_forget_finds_every_file_that_does(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    story(tmp_path)  # Ada's, names Rosa
    seal(box, grant(box, "named", "2026-12-02", "--given-by", "Rosie, a friend"))
    seal(box, known(box, "2026-12-02", "Rosa", "--also", "Rosie"))
    seal(box, say_rosa(box, "named", "2026-12-02"))
    got = not_about(box, "2026-12-02", files="narrators/ada/first.md")
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    got = died(box, "2027-03-02")
    seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    chain = (box / "record.jsonl").read_text()
    # a story's file name is the box's own, kept where a bite served it
    assert not re.search(r"(?i)okafor|rosie|rosa(?!\.md)", chain)
    for asked in ("consent Ada Okafor narrators/ada", "died Ada Okafor", "known Rosa",
                  "consent Rosa narrators/ada",
                  "not about Rosa narrators/ada/first.md"):  # fmt: skip
        assert cr.kernel.bite_key(asked) not in chain, asked
    rosa = ["narrators/ada/rosa.md"]
    assert cr.lets_out(box, rosa, ts="2027-03-03")[0] == {rosa[0]: None}

    got = run("forget", "--box", str(box), "--person", "Rosie", "--json")
    assert got.returncode == 0, got.stderr
    doc = json.loads(got.stdout)
    groups = {g["name"]: [r["where"] for r in g["rows"]] for g in doc["groups"]}
    assert (
        doc["said"] == "Rosie: 6 files of theirs to delete, 2 of others' that name them"
    )
    assert (
        sorted(f.split("/")[0] for f in groups["theirs"])
        == ["proposals"] * 3 + ["written"] * 3
    )
    assert all("/rosa/" in f for f in groups["theirs"] if f.startswith("written"))
    assert (
        "written/consent/ada-okafor/2026-12-02-named.md"
        in groups["others' that name them"]
    )
    for f in groups["theirs"]:
        (box / f).unlink()
    assert cr.lets_out(box, rosa, ts="2027-03-03")[0] == {
        rosa[0]: "it names Rosa, who hasn't had their say"
    }, "with her say gone, her story is held again"
    left = [p for p in box.rglob("*") if p.is_file()
            and str(p.relative_to(box)) not in groups["others' that name them"]]  # fmt: skip
    assert not [p for p in left if re.search(r"(?i)rosie|rosa(?!\.md)", p.read_text())]
    got = run("forget", "--box", str(box), "--person", "Rosie")
    assert got.returncode == 0 and "0 files of theirs to delete, 2 of" in got.stdout
    got = run("forget", "--box", str(box), "--person", "Rosa")
    assert "doesn't name Rosa" in got.stdout, (
        "her listing, which tied the names, is gone"
    )
    got = run("forget", "--box", str(box), "--person", "Ben")
    assert got.returncode == 0 and "the register doesn't name Ben" in got.stdout
    got = run("forget", "--box", str(box), "--person", "")
    assert got.returncode == 2 and "--person names who it's to forget" in got.stderr


def mark(box: Path, now: str, kinds: str, files: str = "narrators/ada/rosa.md") -> str:
    got = run("sensitive", "--box", str(box), "--files", files, "--kinds", kinds,
              "--said-by", "the keeper", "--now", now)  # fmt: skip
    assert got.returncode == 42, got.stderr
    return re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0]


def test_a_sensitive_file_waits_on_a_yes_to_its_kind_from_each_whose_it_is(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    story(tmp_path)  # Ada's, names Rosa
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, say_rosa(box, "named", "2026-12-02"))
    rosa, first = ["narrators/ada/rosa.md"], ["narrators/ada/first.md"]
    assert cr.lets_out(box, rosa, ts="2026-12-03")[0] == {rosa[0]: None}
    subj = mark(box, "2026-12-03", "health,religion")
    assert cr.lets_out(box, rosa, ts="2026-12-03")[0] == {rosa[0]: None}, "until sealed"
    seal(box, subj)
    assert cr.lets_out(box, rosa, ts="2026-12-04")[0] == {
        rosa[
            0
        ]: "it touches health, religion, which Ada Okafor's grant doesn't say yes to"
    }
    assert cr.lets_out(box, first, ts="2026-12-04")[0] == {first[0]: None}, (
        "its own file"
    )
    seal(box, grant(box, "named", "2026-12-04", "--sensitive", "health"))
    assert cr.lets_out(box, rosa, ts="2026-12-05")[0] == {
        rosa[0]: "it touches religion, which Ada Okafor's grant doesn't say yes to"
    }
    seal(box, grant(box, "named", "2026-12-05", "--sensitive", "religion,health"))
    written = box / "written" / "consent" / "ada-okafor" / "2026-12-05-named.md"
    assert bare(written).endswith("Sensitive: health, religion\n")
    assert cr.lets_out(box, rosa, ts="2026-12-06")[0] == {
        rosa[0]: "it names Rosa and touches health, religion, which their grant "
        "doesn't say yes to"
    }, "Rosa's life is in it too: her own yes, to each kind"
    seal(box, say_rosa(box, "named", "2026-12-06", "--sensitive", "health,religion"))
    assert cr.lets_out(box, rosa, ts="2026-12-07")[0] == {rosa[0]: None}
    assert export(box, "narrators/ada/rosa.md", "named", "2026-12-07").returncode == 0
    doc, _ = listed(box, "2026-12-07")
    assert doc["said"].endswith(", 1 sensitive")
    # the keeper's later word that it touches none takes the mark off
    seal(box, mark(box, "2026-12-07", "none"))
    seal(box, grant(box, "named", "2026-12-08"))  # Ada's yes to the kinds gone
    assert cr.lets_out(box, rosa, ts="2026-12-08")[0] == {rosa[0]: None}
    for kinds, says in (("weather", "--kinds is one or more of"), ("", "--kinds is")):
        got = run("sensitive", "--box", str(box), "--files", "narrators/ada",
                  "--kinds", kinds, "--said-by", "k")  # fmt: skip
        assert got.returncode == 2 and says in got.stderr, got.stderr
    got = run("grant", "--box", str(box), "--narrator", "Ada", "--files",
              "narrators/ada", "--may", "named", "--held-by", "x",
              "--sensitive", "gossip")  # fmt: skip
    assert got.returncode == 2 and "--sensitive is one or more of" in got.stderr


def test_the_dead_are_past_what_the_sensitive_kinds_guard(tmp_path):
    sys.path.insert(0, str(HERE))
    import consent_register as cr

    box = setup(tmp_path)
    story(tmp_path)
    seal(box, grant(box, "named", "2026-12-02"))
    seal(box, say_rosa(box, "named", "2026-12-02"))
    seal(box, mark(box, "2026-12-02", "health"))
    rosa = ["narrators/ada/rosa.md"]
    assert cr.lets_out(box, rosa, ts="2026-12-03")[0][rosa[0]].startswith("it touches")
    for person in ("Ada Okafor", "Rosa"):
        got = died(box, "2027-03-02", person=person)
        seal(box, re.search(r"proposal:[0-9a-f]{64}", got.stdout)[0])
    assert cr.lets_out(box, rosa, ts="2027-03-03")[0] == {rosa[0]: None}


def test_a_listing_is_refused_as_anything_else(tmp_path):
    box = setup(tmp_path)
    for more, why in (
        (["--also", "Bud; bud"], "each other name once"),
        (["--also", "joseph hale"], "not the person's own"),
        (["--in", "../x"], "--in is a file or folder"),
    ):
        got = run("known", "--box", str(box), "--person", "Joseph Hale",
                  "--said-by", "k", *more)  # fmt: skip
        assert got.returncode == 2 and why in got.stderr, (more, got.stderr)
    got = run("known", "--box", str(box), "--person", " ", "--said-by", "k")
    assert got.returncode == 2 and "who the stories may be about" in got.stderr
    got = run("known", "--box", str(box), "--person", "Bud", "--said-by", " ")
    assert got.returncode == 2 and "and who said so" in got.stderr


def test_an_empty_register(tmp_path):
    box = setup(tmp_path)
    doc, code = listed(box, "2026-12-02")
    assert (code, doc["state"], doc["said"]) == (0, "empty", "no grant proposed yet")


def test_refusals(tmp_path):
    box = setup(tmp_path)
    base = [
        "--box",
        str(box),
        "--narrator",
        "Ada",
        "--files",
        "narrators/ada",
        "--held-by",
        "NASA",
    ]
    for args, why in [
        (["grant", *base, "--may", "maybe"], "--may is"),
        (["grant", *base, "--may", "keep", "--until", "soon"], "--until is a date"),
        (
            [
                "grant",
                *base,
                "--may",
                "keep",
                "--until",
                "2020-01-01",
                "--now",
                "2026-12-02",
            ],
            "already passed",
        ),
        (
            [
                "grant",
                "--box",
                str(box),
                "--narrator",
                " ",
                "--files",
                "a",
                "--held-by",
                "N",
                "--may",
                "keep",
            ],
            "names its narrator",
        ),
        (
            [
                "grant",
                "--box",
                str(box),
                "--narrator",
                "A",
                "--files",
                "../x",
                "--held-by",
                "N",
                "--may",
                "keep",
            ],
            "plain and relative",
        ),
        (
            [
                "grant",
                "--box",
                str(box),
                "--narrator",
                "A\nB",
                "--files",
                "a",
                "--held-by",
                "N",
                "--may",
                "keep",
            ],
            "one line",
        ),
        (["grant", *base], "usage"),
        (["list", "--box", str(tmp_path)], "not a box"),
        (["list", "--box", str(box), "--now", "soon"], "--now"),
        (
            ["export", "--box", str(box), "--files", "narrators", "--as", "keep"],
            "publish or named",
        ),
        (
            ["export", "--box", str(box), "--files", "nowhere", "--as", "publish"],
            "no passage under nowhere",
        ),
        (
            [
                "export",
                "--box",
                str(box),
                "--files",
                "narrators",
                "--as",
                "publish",
                "--json",
            ],
            "usage",
        ),
        (["list"], "usage"),
    ]:
        got = run(*args)
        assert got.returncode == 2 and why in got.stderr, args
    grant(box, "keep", "2026-12-02")
    again = [
        "--narrator",
        "Ada Okafor",
        "--files",
        "narrators/ada",
        "--held-by",
        "NASA archive",
    ]
    got = run(
        "grant", "--box", str(box), *again, "--may", "keep", "--now", "2026-12-02"
    )
    assert got.returncode == 2 and "already waiting" in got.stderr


def test_a_record_that_doesnt_verify_is_refused(tmp_path):
    box = setup(tmp_path)
    grant(box, "keep", "2026-12-02")
    rec = box / "record.jsonl"
    rec.write_text(rec.read_text().replace("proposal", "proposa1", 1))
    got = run("list", "--box", str(box))
    assert got.returncode == 2 and "doesn't verify" in got.stderr
