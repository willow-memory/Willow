"""notes: vaults in, mirror out. Every vault is built here as text, nothing is a
fixture file, and the mirror is always run the way a person runs it."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = HERE / "notes.py"
KERNEL = HERE.parents[2] / "kernel.py"
#: what a note with no links ends with: absence said, not left out
NONE = "\n\nlinked from: none\n\nlinks to: none\n"
NOW = ["--now", "2026-10-23T00:00:00Z"]


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def mirror(src: Path, dst: Path) -> subprocess.CompletedProcess:
    return run(str(NOTES), "mirror", "--from", str(src), "--to", str(dst))


def build(root: Path, files: dict[str, str | bytes]) -> Path:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(
            content if isinstance(content, bytes) else content.encode("utf-8")
        )
    return root


def out(dst: Path, rel: str) -> str:
    return (dst / (rel + ".txt")).read_bytes().decode("utf-8")


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_each_wikilink_form_becomes_its_shown_words(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Hub.md": "See [[Alpha]], [[Beta|the second one]], [[Gamma#Setup]] "
            "and [[Delta#Setup|the delta steps]].\n"
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    # the links are also listed, so the whole file is checked, not one line
    assert out(dst, "Hub.md") == (
        "See Alpha, the second one, Gamma and the delta steps.\n"
        "\n"
        "linked from: none\n"
        "\n"
        "links to: Alpha, Beta, Delta, Gamma\n"
    )


def test_tags_from_body_front_matter_and_logseq_properties(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "a.md": "---\ntags: [writing, Ideas]\n---\n"
            "Plans for #garden, see https://example.org/#frag\n"
            "# Heading stays a heading\n",
            "b.md": '---\ntags:\n  - "project"\n  - #drafts\n---\nBody.\n',
            "c.md": "---\ntags: food, travel\n---\nBody.\n",
            "d.md": "- tags:: [[reading]], travel\n- A block with #music\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "a.md").splitlines()[0] == "tags: garden, Ideas, writing"
    assert "# Heading stays a heading" in out(dst, "a.md")
    assert "https://example.org/#frag" in out(dst, "a.md")
    assert out(dst, "b.md") == "tags: drafts, project\n\nBody." + NONE
    assert out(dst, "c.md") == "tags: food, travel\n\nBody." + NONE
    # the tags:: line is collected, not kept; the #music in the body still counts
    assert (
        out(dst, "d.md") == "tags: music, reading, travel\n\nA block with #music" + NONE
    )


def test_front_matter_removed_but_iso_date_kept(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "daily.md": "---\ntitle: Walk notes\naliases: [walk]\n"
            "created: 2024-03-03T09:15\n---\nWent for a walk.\n",
            "bad.md": '---\ndate: "2024-02-30"\n---\nNo real date.\n',
            "open.md": "---\ntitle: never closed\nNo close line here.\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "daily.md") == "date: 2024-03-03\n\nWent for a walk." + NONE
    assert out(dst, "bad.md") == "No real date." + NONE
    # not front matter (the header never closes as YAML), so every line is kept
    assert out(dst, "open.md") == "---\ntitle: never closed\nNo close line here." + NONE


def test_logseq_bullets_and_id_lines_dropped(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Alpha.md": "x\n",
            "page.md": "- First block\n\t- Nested with [[Alpha]]\n"
            "\t\tid:: 6503f1a2-0000-0000-0000-000000000000\n- Last block\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "page.md") == (
        "First block\nNested with Alpha\nLast block\n\nlinked from: none\n\nlinks to: Alpha\n"
    )


def test_backlinks_and_links_to_match_names_without_case(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Alpha.md": "Alpha is the start. See [[beta]] and [[Gamma]].\n",
            "beta.md": "Beta. Back to [[ALPHA|the first note]].\n",
            "Gamma.md": "Gamma links [[Beta]] only.\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "Alpha.md") == (
        "Alpha is the start. See beta and Gamma.\n"
        "\nlinked from: beta\n"
        "\nlinks to: beta, Gamma\n"
    )
    assert out(dst, "beta.md") == (
        "Beta. Back to the first note.\n"
        "\nlinked from: Alpha, Gamma\n"
        "\nlinks to: Alpha\n"
    )
    assert out(dst, "Gamma.md") == (
        "Gamma links Beta only.\n\nlinked from: Alpha\n\nlinks to: beta\n"
    )


def test_obsidian_and_trash_folders_and_hidden_files_skipped(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            ".obsidian/app.md": "hidden config\n",
            ".trash/old.md": "deleted note\n",
            ".hidden.md": "hidden file\n",
            "visible.md": "a visible note\n",
        },
    )
    dst = tmp_path / "mirror"
    got = mirror(vault, dst)
    assert got.returncode == 0
    assert got.stdout.strip().endswith("skipped 0")
    assert sorted(p.name for p in dst.rglob("*") if p.is_file()) == ["visible.md.txt"]


def test_non_utf8_and_nul_files_skipped_and_counted(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "ok.md": "readable\n",
            "latin.md": b"caf\xe9 not utf-8\n",
            "nul.md": b"text\x00more\n",
        },
    )
    dst = tmp_path / "mirror"
    got = mirror(vault, dst)
    assert got.returncode == 0
    assert got.stdout.strip().endswith("; skipped 2")
    assert [p.name for p in dst.rglob("*") if p.is_file()] == ["ok.md.txt"]


def test_nothing_readable_exits_42(tmp_path):
    vault = build(tmp_path / "vault", {"latin.md": b"caf\xe9\n", "note.txt": "no\n"})
    got = mirror(vault, tmp_path / "mirror")
    assert got.returncode == 42
    assert (
        got.stdout.strip()
        == f"wrote 0 files to {(tmp_path / 'mirror').resolve()}; skipped 1"
    )


def test_mirror_inside_folder_is_refused(tmp_path):
    vault = build(tmp_path / "vault", {"a.md": "x\n"})
    got = mirror(vault, vault / "out")
    assert got.returncode == 2
    assert got.stderr.startswith("refused:")
    assert not (vault / "out").exists()


def test_folder_inside_mirror_is_refused(tmp_path):
    vault = build(tmp_path / "mirror" / "vault", {"a.md": "x\n"})
    got = mirror(vault, tmp_path / "mirror")
    assert got.returncode == 2
    assert got.stderr.startswith("refused:")


def test_folder_that_is_not_a_folder_is_refused(tmp_path):
    got = mirror(tmp_path / "missing", tmp_path / "mirror")
    assert got.returncode == 2
    assert got.stderr.startswith("refused:")


def test_originals_are_unchanged(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Alpha.md": "---\ntags: [x]\n---\nSee [[beta]] #tag\n",
            "beta.md": "- bullet [[Alpha]]\n\tid:: 1\n",
            "latin.md": b"caf\xe9\n",
        },
    )
    before = snapshot(vault)
    assert mirror(vault, tmp_path / "mirror").returncode == 0
    assert snapshot(vault) == before


def test_two_runs_give_identical_bytes(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Alpha.md": "---\ndate: 2024-03-03\n---\n[[beta|Second]] and #tag\n",
            "beta.md": "- Back to [[Alpha]]\n",
            "daily/2024-03-03.md": "Walk. #outdoors\n",
        },
    )
    one, two = tmp_path / "one", tmp_path / "two"
    assert mirror(vault, one).returncode == 0
    assert mirror(vault, two).returncode == 0
    assert snapshot(one) == snapshot(two)
    assert "daily/2024-03-03.md.txt" in {
        p.relative_to(one).as_posix() for p in one.rglob("*.txt")
    }


def test_code_fences_are_kept_as_written(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "code.md": "```\n- [[Alpha]] #notatag\n```\n",
            "Alpha.md": "x\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "code.md") == "```\n- [[Alpha]] #notatag\n```" + NONE


def test_bite_finds_a_word_that_only_a_link_shows(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "plans/Q3 Review.md": "The money went to [[Budget Sheet|zebrafish allowance]].\n",
            "Budget Sheet.md": "Totals by month.\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    box = tmp_path / "box"
    key = tmp_path / "key"
    assert (
        run(
            str(KERNEL),
            "init",
            "--box",
            str(box),
            "--pile",
            str(dst),
            "--key",
            str(key),
            *NOW,
        ).returncode
        == 0
    )
    got = run(str(KERNEL), "bite", "--box", str(box), *NOW, "zebrafish")
    assert got.returncode == 0, got.stderr
    doc = json.loads(got.stdout)
    assert doc["state"] == "populated"
    served = [s for s in doc["served"] if "Q3 Review" in s["where"]]
    assert served and "zebrafish allowance" in served[0]["text"]
    assert "[[" not in served[0]["text"]


def test_a_link_with_no_name_and_no_heading_stays_as_written(tmp_path):
    vault = build(tmp_path / "vault", {"Hub.md": "See [[.md]] and [[#Setup]].\n"})
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "Hub.md").startswith("See [[.md]] and Setup.\n")


def mirrored(dst: Path) -> list[str]:
    return sorted(
        p.relative_to(dst).as_posix().removesuffix(".txt") for p in dst.rglob("*.txt")
    )


def test_logseq_app_folder_and_its_backups_are_not_notes(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "logseq/config.edn": "{}\n",
            "logseq/bak/pages/Garden/2024-03-01T10_00_00.000Z.md": "- Tomatoes are red\n",
            "logseq/custom.md": "css notes\n",
            "pages/Garden.md": "- Tomatoes are green\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert mirrored(dst) == ["pages/Garden.md"]


def test_a_folder_called_logseq_in_an_obsidian_vault_is_kept(tmp_path):
    vault = build(tmp_path / "vault", {"logseq/How I use it.md": "Notes on tools.\n"})
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert mirrored(dst) == ["logseq/How I use it.md"]


def test_obsidian_templates_named_by_the_vaults_own_settings(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            ".obsidian/templates.json": '{"folder": "Templates/"}',
            ".obsidian/plugins/templater-obsidian/data.json": '{"templates_folder": "Meta/Tpl"}',
            ".obsidian/daily-notes.json": '{"template": "Meta/Daily tpl"}',
            "Templates/Daily.md": "- [ ] {{date}} call the vet\n",
            "Templates/sub/Weekly.md": "{{date}} review\n",
            "Meta/Tpl/Note.md": "<% tp.date.now() %>\n",
            "Meta/Daily tpl.md": "daily pattern\n",
            "Meta/Real.md": "kept\n",
            "Templates.md": "a note named like the folder\n",
            "Journal/2024-03-03.md": "Real day.\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert mirrored(dst) == ["Journal/2024-03-03.md", "Meta/Real.md", "Templates.md"]


def test_a_folder_called_templates_is_a_template_only_if_the_vault_says_so(tmp_path):
    vault = build(tmp_path / "vault", {"Templates/Mine.md": "I wrote this.\n"})
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert mirrored(dst) == ["Templates/Mine.md"]


def test_unreadable_or_odd_template_settings_exclude_nothing(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            ".obsidian/templates.json": "not json",
            ".obsidian/daily-notes.json": '{"template": ""}',
            ".obsidian/plugins/templater-obsidian/data.json": '{"templates_folder": "/"}',
            "a.md": "kept\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert mirrored(dst) == ["a.md"]


def test_logseq_template_blocks_and_their_children_are_left_out(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "logseq/config.edn": "{}\n",
            "pages/Routine.md": "- Real first block\n"
            "- Daily\n  template:: daily\n\t- [ ] {{date}} call the vet\n"
            "\t\t- deeper step\n"
            "- Real last block with #kept\n",
            "pages/Other.md": "- template:: other\n\t- pattern line\n- Stays\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "pages/Routine.md") == (
        "tags: kept\n\nReal first block\nReal last block with #kept" + NONE
    )
    assert out(dst, "pages/Other.md") == "Stays" + NONE


def test_template_property_outside_a_logseq_graph_is_just_text(tmp_path):
    vault = build(tmp_path / "vault", {"n.md": "- Item\n  template:: x\n- Other\n"})
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert "template:: x" in out(dst, "n.md")


def test_excalidraw_drawings_are_not_notes(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Sketch.excalidraw.md": "---\nexcalidraw-plugin: parsed\n---\n"
            "# Excalidraw Data\n```compressed-json\nN4Ig\n```\n",
            "real.md": "words\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert mirrored(dst) == ["real.md"]


def test_a_path_link_credits_only_the_note_at_that_path(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "Projects/Garden/Index.md": "Garden home.\n",
            "Projects/House/Index.md": "House home.\n",
            "Hub.md": "Go to [[Projects/Garden/Index]].\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "Projects/Garden/Index.md").endswith(
        "linked from: Hub\n\nlinks to: none\n"
    )
    assert out(dst, "Projects/House/Index.md").endswith(
        "linked from: none\n\nlinks to: none\n"
    )
    # a shorter path, and a name with .md, still find their note
    vault2 = build(
        tmp_path / "v2",
        {
            "Projects/Garden/Index.md": "Garden home.\n",
            "Projects/House/Index.md": "House home.\n",
            "Hub.md": "Go to [[House/Index.md|house]].\n",
            "Bare.md": "See [[Index]].\n",
        },
    )
    dst2 = tmp_path / "m2"
    assert mirror(vault2, dst2).returncode == 0
    assert out(dst2, "Projects/House/Index.md").endswith(
        "linked from: Bare, Hub\n\nlinks to: none\n"
    )
    # a bare name two notes share is not said to be either: both are credited
    assert out(dst2, "Projects/Garden/Index.md").endswith(
        "linked from: Bare\n\nlinks to: none\n"
    )


def test_a_link_to_itself_by_path_is_not_counted(tmp_path):
    vault = build(
        tmp_path / "vault",
        {"A/Index.md": "me: [[A/Index]]\n", "B/Index.md": "other\n"},
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "B/Index.md").endswith("linked from: none\n\nlinks to: none\n")
    assert out(dst, "A/Index.md").endswith("linked from: none\n\nlinks to: none\n")


def test_decomposed_file_names_match_composed_links(tmp_path):
    nfd = "Café plan.md"
    vault = build(
        tmp_path / "vault",
        {nfd: "Menu.\n", "Hub.md": "See [[Café plan]].\n"},
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, nfd).endswith("linked from: Hub\n\nlinks to: none\n")
    # the other way: composed file name, decomposed link
    vault2 = build(
        tmp_path / "v2",
        {"Café plan.md": "Menu.\n", "Hub.md": "See [[Café plan]].\n"},
    )
    dst2 = tmp_path / "m2"
    assert mirror(vault2, dst2).returncode == 0
    assert out(dst2, "Café plan.md").endswith("linked from: Hub\n\nlinks to: none\n")


def test_logseq_namespace_pages_match_whole_names(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "logseq/config.edn": "{}\n",
            "pages/Projects___Garden.md": "- Plot\n",
            "pages/Garden.md": "- Other garden\n",
            "pages/Hub.md": "- [[Projects/Garden]]\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "pages/Projects___Garden.md").endswith(
        "linked from: Hub\n\nlinks to: none\n"
    )
    assert out(dst, "pages/Garden.md").endswith("linked from: none\n\nlinks to: none\n")


def test_logseq_plain_lines_and_fenced_code_survive_the_template_pass(tmp_path):
    vault = build(
        tmp_path / "vault",
        {
            "logseq/config.edn": "{}\n",
            "pages/Mixed.md": "first plain\nsecond plain\nthird plain\n"
            "```\n- x\n  template:: shown in code\n```\n"
            "- Block\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    assert out(dst, "pages/Mixed.md") == (
        "first plain\nsecond plain\nthird plain\n"
        "```\n- x\n  template:: shown in code\n```\nBlock" + NONE
    )


def test_a_bullet_that_opens_fenced_code_keeps_its_code_through_the_template_pass(
    tmp_path,
):
    vault = build(
        tmp_path / "vault",
        {
            "logseq/config.edn": "{}\n",
            "pages/Code.md": "- ```\n  x = 1\n  ```\n- Block\n",
        },
    )
    dst = tmp_path / "mirror"
    assert mirror(vault, dst).returncode == 0
    got = out(dst, "pages/Code.md")
    assert "x = 1" in got and got.endswith("Block" + NONE)
