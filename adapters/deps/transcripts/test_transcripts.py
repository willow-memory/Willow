"""transcripts's tests, with a stand-in for faster-whisper: what each
recording's lines are, a track a speaker merged by time, a mono recording
never split into two speakers, the names a folder knows given as the prompt,
and the model only ever a folder on this machine. The recordings are made up."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import transcripts as tr  # noqa: E402


@pytest.fixture(autouse=True)
def as_if_run(monkeypatch):
    """Each in-process call carries its own command line in sys.argv, as a
    run of the script would: the guard holds writes to the --to it names."""
    real = tr.main

    def main(argv, **kw):
        monkeypatch.setattr(sys, "argv", ["transcripts.py", *argv])
        return real(argv, **kw)

    monkeypatch.setattr(tr, "main", main)


class Whisper:
    """Stands in for faster-whisper: a recording here is JSON, its tracks
    lists of [start, words]; transcribe gives them back as segments."""

    def __init__(self):
        self.asked: list[dict] = []

    def transcribe(self, audio, **kw):
        """A segment's words a second apart, as word_timestamps gives them;
        a segment written [start, words, "no words"] has none."""
        self.asked.append(kw)
        return (
            SimpleNamespace(start=t, text=w, words=None if rest else [
                SimpleNamespace(start=t + i, word=" " + x) for i, x in enumerate(w.split())])
            for t, w, *rest in audio
        ), None  # fmt: skip


def decode(path: str, split_stereo: bool = False):
    doc = json.loads(Path(path).read_text())
    if split_stereo:
        return doc.get("left", doc.get("mono")), doc.get("right", doc.get("mono"))
    return doc.get("mono", doc.get("left", []) + doc.get("right", []))


def model_dir(tmp: Path) -> Path:
    m = tmp / "model"
    m.mkdir()
    (m / "model.bin").write_bytes(b"\0")
    return m


def recordings(tmp: Path, files: dict[str, dict]) -> Path:
    d = tmp / "in"
    for name, doc in files.items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(json.dumps(doc))
    return d


TWO = {
    "left": [[4.2, " Where were you born? "], [15.0, "And the flood?"]],
    "right": [[9.9, "In Cedar Grove."], [3721.4, "Up to the porch."], [16.0, "  "]],
}


def go(tmp, *extra, files=None, whisper=None):
    whisper = whisper or Whisper()
    d = recordings(tmp, files or {"hazel.wav": TWO})
    argv = ["mirror", "--from", str(d), "--to", str(tmp / "m"), "--model",
            str(model_dir(tmp)), *map(str, extra)]  # fmt: skip
    return tr.main(argv, load=lambda folder: (whisper, decode)), whisper


def test_a_track_a_speaker_merged_by_time_and_each_line_placed(tmp_path, capsys):
    code, _ = go(tmp_path, "--channels", "Interviewer=left; Hazel Acorn=right")
    assert code == 0 and "wrote 1 files" in capsys.readouterr().out
    assert (tmp_path / "m" / "hazel.wav.txt").read_text().splitlines() == [
        "00:00:04  Interviewer: Where were you born?",
        "00:00:09  Hazel Acorn: In Cedar Grove.",
        "00:00:15  Interviewer: And the flood?",
        "01:02:01  Hazel Acorn: Up to the porch.",
    ]
    places = json.loads((tmp_path / "m" / ".places" / "hazel.wav.txt.json").read_text())
    assert places == {"source": "hazel.wav", "places": {
        "1": "time 00:00:04", "2": "time 00:00:09", "3": "time 00:00:15", "4": "time 01:02:01"}}  # fmt: skip


def test_without_channels_one_line_a_stretch_and_no_speaker(tmp_path):
    code, _ = go(
        tmp_path, files={"a/talk.mp3": {"mono": [[1, "Hello."], [2.5, "Again."]]}}
    )
    assert code == 0
    assert (tmp_path / "m" / "a" / "talk.mp3.txt").read_text() == (
        "00:00:01  Hello.\n00:00:02  Again.\n"
    )


def test_a_mono_recording_is_never_split_into_two_speakers(tmp_path, capsys):
    files = {"mono.wav": {"mono": [[1, "Hello."]]}, "hazel.wav": TWO}
    code, _ = go(
        tmp_path, "--channels", "Interviewer=left; Narrator=right", files=files
    )
    out = capsys.readouterr().out
    assert code == 0 and "skipped mono.wav: one track, not one a speaker" in out
    assert not (tmp_path / "m" / "mono.wav.txt").exists()
    assert "skipped 1" in out


def test_the_names_the_folder_knows_are_the_prompt(tmp_path):
    words = tmp_path / "known.txt"
    words.write_text(
        "# from fuzzy-people\nHazel Acorn; Hazel; Aunt Hazel\n\nTobias Fenn\nHazel\n"
    )
    code, whisper = go(tmp_path, "--words", words, "--language", "en")
    assert code == 0
    assert whisper.asked == [{"language": "en", "vad_filter": False, "word_timestamps": True,
                              "initial_prompt": "Hazel Acorn, Hazel, Aunt Hazel, Tobias Fenn"}]  # fmt: skip


def test_speech_is_found_first_only_on_a_track_of_one_mic(tmp_path):
    """On one track of many voices, finding speech first took a quiet
    narrator for silence (a public interview: none of his answers heard), so
    it is only done on a track of one speaker's own mic, where the other
    voice is faint and isn't theirs."""
    code, whisper = go(tmp_path / "x", files={"a.wav": {"mono": [[0, "Hi."]]}})
    assert [kw["vad_filter"] for kw in whisper.asked] == [False]
    code, whisper = go(tmp_path / "y", "--channels", "A=left; B=right")
    assert [kw["vad_filter"] for kw in whisper.asked] == [True, True]


def test_a_line_a_sentence_at_its_own_time_and_none_past_the_kernel_s_line(tmp_path):
    """A stretch Whisper heard as one, a question and its answer, is a line
    a sentence, each at its first word's time; a sentence longer than the
    kernel reads of a line is cut between words; a segment with no words
    given is its text at its start."""
    long = " ".join(["word"] * 150) + "."
    files = {"a.wav": {"mono": [[10, "Where were you born? In Cedar Grove."],
                                [20, long], [400, "no times here. Two.", "no words"]]}}  # fmt: skip
    code, _ = go(tmp_path, files=files)
    assert code == 0
    lines = (tmp_path / "m" / "a.wav.txt").read_text().splitlines()
    assert lines[:2] == ["00:00:10  Where were you born?", "00:00:14  In Cedar Grove."]
    assert len(lines) == 6 and all(len(ln) <= 500 for ln in lines)
    assert lines[2].startswith("00:00:20  word") and lines[3].startswith(
        "00:01:58  word"
    )
    assert lines[3].endswith("word.") and len(lines[2]) == 499
    assert lines[4:] == ["00:06:40  no times here.", "00:06:40  Two."]


def test_a_title_or_an_initial_ends_no_line(tmp_path):
    """A public interview's "named for Mr. E .W. Brandon." was three lines."""
    code, _ = go(
        tmp_path,
        files={"a.wav": {"mono": [[1, "Named for Mr. E .W. Brandon. So we lived."]]}},
    )
    assert (tmp_path / "m" / "a.wav.txt").read_text().splitlines() == [
        "00:00:01  Named for Mr. E .W. Brandon.", "00:00:07  So we lived."]  # fmt: skip


def test_what_isnt_read_is_skipped_and_said(tmp_path, capsys):
    files = {"quiet.wav": {"mono": [[0, "   "]]}, "notes.txt": {"mono": [[0, "No."]]},
             ".hidden.wav": TWO}  # fmt: skip
    d = recordings(tmp_path, files)
    (d / "broken.flac").write_text("not audio")
    argv = ["mirror", "--from", str(d), "--to", str(tmp_path / "m"), "--model",
            str(model_dir(tmp_path))]  # fmt: skip
    code = tr.main(argv, load=lambda folder: (Whisper(), decode))
    out = capsys.readouterr().out
    assert code == 42 and "wrote 0 files" in out and "skipped 2" in out
    assert "skipped quiet.wav: no speech in it" in out
    assert "skipped broken.flac: can't be read: JSONDecodeError" in out


def test_refusals(tmp_path, capsys):
    d = recordings(tmp_path, {"a.wav": TWO})
    m = model_dir(tmp_path)

    def code(*argv, load=lambda f: (Whisper(), decode)):
        return tr.main([*map(str, argv)], load=load)

    for argv in (["mirror"], ["mirror", "--from", d, "--to", "x"], ["play", "--from", d],
                 ["mirror", "--from", d, "--to", "x", "--model", m, "--speed", "2"]):  # fmt: skip
        assert code(*argv) == 2 and "usage" in capsys.readouterr().err, argv
    assert code("mirror", "--from", tmp_path / "no", "--to", "x", "--model", m) == 2
    assert code("mirror", "--from", d, "--to", d / "m", "--model", m) == 2
    assert "inside one another" in capsys.readouterr().err
    for spec in ("Ann=left", "Ann=left; Bo=left", "Ann=left; Ann=right", "Ann=up; Bo=down",
                 "left; right"):  # fmt: skip
        assert (
            code("mirror", "--from", d, "--to", "x", "--model", m, "--channels", spec)
            == 2
        )
        assert "one speaker a side" in capsys.readouterr().err, spec
    assert (
        code(
            "mirror", "--from", d, "--to", "x", "--model", m, "--words", tmp_path / "w"
        )
        == 2
    )
    assert "words file could not be read" in capsys.readouterr().err
    assert code("mirror", "--from", d, "--to", "x", "--model", tmp_path) == 2
    assert "no model at" in capsys.readouterr().err

    def missing(folder):
        raise ImportError("no faster_whisper", name="faster_whisper")

    def broken(folder):
        raise RuntimeError("Unable to open file 'model.bin'")

    assert code("mirror", "--from", d, "--to", "x", "--model", m, load=missing) == 2
    assert "needs faster_whisper: pip install -r" in capsys.readouterr().err
    assert code("mirror", "--from", d, "--to", "x", "--model", m, load=broken) == 2
    assert "the model wouldn't load: Unable to open" in capsys.readouterr().err


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = subprocess.run(
        [sys.executable, str(HERE / "transcripts.py")], capture_output=True, text=True
    )
    assert got.returncode == 2 and "transcripts.py" in got.stderr


def test_the_pieces():
    assert tr.clock(0) == "00:00:00" and tr.clock(3721.9) == "01:02:01"
    assert tr.sides_of(" A = left ; B=RIGHT ") == {"left": "A", "right": "B"}
    assert tr.sides_of("Mrs. Fenn=right; Dr. Ann = left") == {"right": "Mrs. Fenn",
                                                              "left": "Dr. Ann"}  # fmt: skip
    assert tr.hints("A; B\n# c\nA\n") == "A, B"
    assert tr.differ([1, 2], [1, 3]) and not tr.differ([1, 2], [1, 2])
    assert tr.differ([1, 2], [1, 2, 3])
    # one tape saved lossy: its sides differ by the coding's noise, not a voice
    tape = [0.5, -0.25, 0.75, -0.5]
    assert not tr.differ(tape, [x + 0.001 for x in tape])
    assert tr.differ(tape, [x * 0.3 for x in tape]), "a voice faint on the other mic"
    assert not tr.differ([0, 0], [0, 0]) and tr.differ([0, 0], [0, 0.1])


def test_the_reader_contract(tmp_path, capsys):
    """What every reader keeps (adapters/stdlib/ci/test_contract.py's
    check_reader), held here, where a stand-in for the model is: the mirror
    contract's map, the same bytes again, originals untouched, hidden files
    never read, an empty folder 42, a refusal writes nothing."""
    spec = importlib.util.spec_from_file_location(
        "mirrors", HERE.parents[1] / "stdlib" / "ci" / "mirrors.py"
    )
    mirrors = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mirrors)
    files = {"hazel.wav": TWO, "a/b.mp3": {"mono": [[2, "Hi."]]},
             ".h.wav": TWO, ".hidden/c.wav": TWO}  # fmt: skip
    d = recordings(tmp_path, files)
    before = {p: p.read_bytes() for p in d.rglob("*") if p.is_file()}
    m = model_dir(tmp_path)

    def run(src, dst):
        return tr.main(["mirror", "--from", str(src), "--to", str(dst), "--model", str(m),
                        "--channels", "I=left; N=right"],
                       load=lambda f: (Whisper(), decode))  # fmt: skip

    assert run(d, tmp_path / "m") == 0
    assert capsys.readouterr().out.strip().splitlines()[-1].endswith("skipped 1")
    shown = sorted(p.relative_to(tmp_path / "m").as_posix()
                   for p in (tmp_path / "m").rglob("*.txt"))  # fmt: skip
    assert shown == ["hazel.wav.txt"]  # b.mp3 is mono: one track, skipped
    assert mirrors.check(d, tmp_path / "m") == []
    assert run(d, tmp_path / "again") == 0
    same = [(p.relative_to(r).as_posix(), p.read_bytes())
            for r in (tmp_path / "m", tmp_path / "again") for p in sorted(r.rglob("*")) if p.is_file()]  # fmt: skip
    assert same[: len(same) // 2] == same[len(same) // 2 :]
    (tmp_path / "empty").mkdir()
    assert run(tmp_path / "empty", tmp_path / "m2") == 42
    assert run(d, d / "inside") == 2 and run(d, tmp_path) == 2
    assert {p: p.read_bytes() for p in d.rglob("*") if p.is_file()} == before
