"""fuzzy-people's tests: names that may be one person, the births beside
them weighed with their doubt, a file consent-register's `known` takes, and
the keeper's sealed word that two names are two people. The keys here are
the tests' own; the family is made up."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
CONSENT = HERE.parent / "consent-register" / "consent_register.py"
sys.path.insert(0, str(HERE))
import fuzzy_people as fp  # noqa: E402


def run(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HERE / "fuzzy_people.py"), *map(str, args)],
        capture_output=True,
        text=True,
    )


def tool(script: Path, *args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *map(str, args)], capture_output=True, text=True
    )


FAMILY = {
    "tree.md": (
        "Hazel Acorn (@I1@): born 1902 in Cedar Grove; father Alder Acorn (@I2@)\n"
        "Alder Acorn (@I2@): born about 1870 in Ohio\n"
        "Otis Grant (@I3@): born 1882 in Lincoln\n"
    ),
    "letter.md": (
        "Aunt Hazel, born about 1900, wrote every Sunday.\n"
        "Hazel said the well ran dry.\n"
        "Alder said so too.\n"
        "H. Acorn signed the deed.\n"
        "Uncle Otis, b. about 1880, drove the wagon.\n"
        "Jonathon Reed came by. Jonathan Reed came again.\n"
        "Aunt Rose, born about 1900, kept bees.\n"
        "Rose Hill (1950-2011) ran the shop.\n"
    ),
}


def boxed(tmp: Path, files: dict[str, str] = FAMILY) -> Path:
    d = tmp / "papers"
    d.mkdir()
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    box = tmp / "box"
    got = tool(
        KERNEL, "init", "--box", box, "--from", f"papers={d}", "--key", tmp / "t.key"
    )
    assert got.returncode == 0, got.stderr
    return box


def seal(box: Path, out: str) -> None:
    for subj in re.findall(r"proposal:[0-9a-f]{64}", out):
        assert tool(KERNEL, "seal", "--box", box, subj).returncode == 0


def test_names_that_may_be_one_person_each_with_why(tmp_path):
    got = run("find", "--box", boxed(tmp_path))
    assert got.returncode == 0, got.stderr
    assert got.stdout.splitlines() == [
        "maybe one  Alder Acorn; Alder",
        "           Alder: only Alder Acorn has that first name (papers/letter.md:3)",
        "maybe one  Hazel Acorn; H. Acorn; Hazel; Aunt Hazel",
        "           Hazel: only Hazel Acorn has that first name (papers/letter.md:1)",
        "           Aunt Hazel: Hazel, with Aunt before (papers/letter.md:1)",
        "           H. Acorn: H. for Hazel (papers/letter.md:4)",
        "           born 1902 (papers/tree.md:1) fits born about 1900 (papers/letter.md:1)",
        "maybe one  Jonathon Reed; Jonathan Reed",
        "           Jonathon Reed: one letter apart, the surname the same (papers/letter.md:6)",
        "maybe one  Otis Grant; Uncle Otis",
        "           Uncle Otis: Otis, with Uncle before; only Otis Grant has that first name"
        " (papers/letter.md:5)",
        "           born 1882 (papers/tree.md:3) fits b. about 1880 (papers/letter.md:5)",
        "not one    Rose Hill (1950-2011, papers/letter.md:8) and Aunt Rose (born about 1900,"
        " papers/letter.md:7): their births can't meet",
        "4 may each be one person",
    ]


def test_one_name_with_two_births_that_can_t_meet_is_two_people(tmp_path):
    box = boxed(tmp_path, {"tree.md": "Hazel Acorn (@I1@): born 1902\n"
                                      "Hazel Acorn (@I9@): born 1951\n"})  # fmt: skip
    got = run("find", "--box", box)
    assert "two named  Hazel Acorn: born 1902 (papers/tree.md:1), born 1951 (papers/tree.md:2)" \
        in got.stdout  # fmt: skip


def test_a_first_name_two_full_names_have_is_asked_not_joined(tmp_path):
    box = boxed(tmp_path, {"a.md": "Hazel Acorn came home.\nHazel Fenn came too.\n"
                                   "Hazel said the well ran dry.\n"})  # fmt: skip
    got = run("find", "--box", box)
    assert "which      Hazel: Hazel Acorn or Hazel Fenn" in got.stdout
    assert "maybe one" not in got.stdout


def test_a_maiden_name_and_an_accent(tmp_path):
    box = boxed(tmp_path, {"a.md": "Hazel Acorn came home.\n"
                                   "Hazel Fenn (née Acorn) came to the wedding.\n"
                                   "Lacépède wrote of it. Lacepede was read aloud.\n"
                                   "Lacépède said so.\n"})  # fmt: skip
    got = run("find", "--box", box)
    assert "maybe one  Hazel Acorn; Hazel Fenn" in got.stdout
    assert "Hazel Fenn: née Acorn, as written (papers/a.md:2)" in got.stdout
    assert "spelled    Lacepede · Lacépède" in got.stdout


def test_the_file_is_known_s_and_a_sealed_listing_is_not_suggested_again(tmp_path):
    box = boxed(tmp_path)
    known = tmp_path / "known.txt"
    got = run("find", "--box", box, "--to", known)
    assert got.returncode == 0 and f"wrote {known}" in got.stdout
    text = known.read_text()
    assert "Hazel Acorn; H. Acorn; Hazel; Aunt Hazel\n" in text
    assert "born 1" not in "".join(
        ln for ln in text.splitlines(True) if not ln.startswith("#")
    )
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    assert lines == ["Alder Acorn; Alder", "Hazel Acorn; H. Acorn; Hazel; Aunt Hazel",
                     "Jonathon Reed; Jonathan Reed", "Otis Grant; Uncle Otis"]  # fmt: skip
    # the keeper cuts the Reeds, gives the rest to known, and seals it
    known.write_text(text.replace("Jonathon Reed; Jonathan Reed\n", ""))
    got = tool(
        CONSENT, "known", "--box", box, "--from", known, "--said-by", "the keeper"
    )
    assert got.returncode == 42, got.stderr
    assert run("find", "--box", box).stdout.count("maybe one") == 4, (
        "nothing before the seal"
    )
    seal(box, got.stdout)
    got = run("find", "--box", box)
    assert [ln for ln in got.stdout.splitlines() if ln.startswith("maybe one")] == [
        "maybe one  Jonathon Reed; Jonathan Reed"
    ]
    assert got.stdout.endswith("1 may each be one person; 5 already listed by a seal\n")


def test_apart_is_sealed_never_suggested_again_and_the_record_names_no_one(tmp_path):
    box = boxed(tmp_path)
    got = run("apart", "--box", box, "--names", "Jonathan Reed; Jonathon Reed",
              "--said-by", "the keeper", "--now", "2026-12-06T00:00:00Z")  # fmt: skip
    assert got.returncode == 42, got.stderr
    assert (
        "Jonathan Reed and Jonathon Reed are two people, as the keeper said"
        in got.stdout
    )
    assert "Jonathon Reed; Jonathan Reed" in run("find", "--box", box).stdout, (
        "until sealed"
    )
    again = run("apart", "--box", box, "--names", "Jonathon Reed; Jonathan Reed",
                "--said-by", "the keeper")  # fmt: skip
    assert again.returncode == 2 and "the kernel's door" in again.stderr
    seal(box, got.stdout)
    got = run("find", "--box", box)
    assert "Reed" not in got.stdout and got.stdout.endswith(
        "3 may each be one person\n"
    )
    got = run("apart", "--box", box, "--names", "Jonathon Reed; Jonathan Reed",
              "--said-by", "the keeper")  # fmt: skip
    assert got.returncode == 0 and "two people already" in got.stdout
    assert "reed" not in (box / "record.jsonl").read_text().lower()


def test_nothing_to_suggest_is_42(tmp_path):
    got = run("find", "--box", boxed(tmp_path, {"a.md": "The well ran dry.\n"}))
    assert got.returncode == 42 and "nothing to suggest" in got.stderr


def test_refusals(tmp_path):
    box = boxed(tmp_path)
    for args in ([], ["find"], ["find", "--box"], ["find", "--box", box, "--names", "x"],
                 ["apart", "--box", box, "--names", "A; B"], ["merge", "--box", box]):  # fmt: skip
        got = run(*args)
        assert got.returncode == 2 and "usage" in got.stderr, args
    assert "is not a box" in run("find", "--box", tmp_path).stderr
    for names in ("Hazel", "Hazel; hazel", "Hazel; ", "A; B; C"):
        got = run("apart", "--box", box, "--names", names, "--said-by", "me")
        assert got.returncode == 2 and "two different names" in got.stderr, names
    got = run("apart", "--box", box, "--names", "A; B", "--said-by", " ")
    assert got.returncode == 2 and "--said-by" in got.stderr
    got = run("find", "--box", box, "--to", tmp_path / "no" / "k.txt")
    assert got.returncode == 2 and "is not a folder" in got.stderr


def test_an_initial_with_no_full_name_joins_no_one(tmp_path):
    got = run("find", "--box", boxed(tmp_path, {"a.md": "H. Acorn, born 1902, signed.\n"
                                                        "Hazel said yes.\n"}))  # fmt: skip
    assert got.returncode == 42


def test_the_pieces():
    assert fp.fold(" Lacépède  ") == fp.fold("LACEPEDE") == "lacepede"
    assert fp.one_off("jonathan", "jonathon") and fp.one_off("kati", "katie")
    assert not fp.one_off("anna", "anna") and not fp.one_off("ann", "anne-marie")
    assert not fp.one_off("anna", "ella")
    assert fp.span("1902") == (1902, 1902)
    assert fp.span("1900~") == fp.span("1900?") == (1895, 1905)
    assert fp.span("190X") == (1900, 1909)
    assert fp.span("../1900") == (None, 1900) and fp.span("1950/..") == (1950, None)
    assert fp.span("1880/1885") == (1880, 1885) and fp.span("XX79") is None
    # a day, and a year before Christ as EDTF writes it: 450 BC is -0449
    assert fp.span("1759-04-25") == (1759, 1759)
    assert fp.span("-0449") == (-449, -449) and fp.span("../-1199") == (None, -1199)
    assert fp.meet((1895, 1905), (1905, 1905)) and not fp.meet(
        (1895, 1905), (1906, 1906)
    )
    assert fp.meet((None, 1900), (1890, None)) and not fp.meet(
        (None, 1900), (1901, None)
    )
    assert fp.birth_after(" (@I1@): born 1902 in Ohio") == ("1902", "born 1902")
    assert fp.birth_after(", b. circa 1880, drove") == ("1880~", "b. circa 1880")
    assert fp.birth_after(" (1902-1979) ran") == ("1902", "1902-1979")
    assert fp.birth_after(" was born in the early 1900s") == (
        "190X",
        "born in the early 1900s",
    )
    assert (
        fp.birth_after(" came home, and then much later a child was born 1902") is None
    )
    assert fp.birth_after(" said so") is None


def test_a_list_of_names_code_and_a_family_word_are_no_full_name(tmp_path):
    box = boxed(tmp_path, {
        "a.md": "Harriet said hello.\nMarisol said hi.\nWendell said so.\n"
                "Harriet Marisol Wendell came to tea.\nHarriet Marisol Wendell Ruth Ames.\n"
                "Dad said no.\nNell said I'm late.\nNell I'm here.\nHamish said so.\n"
                "Hamish Feb rent.\nLakeside said yes.\nLakeside Health Fund paid.\n"
                "Dad Weds at noon.\n",
        "make.py": "Harriet Lindahl = 1  # Harriet said\n",
    })  # fmt: skip
    got = run("find", "--box", box)
    assert got.returncode == 42, got.stdout
