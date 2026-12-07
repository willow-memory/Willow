"""videos's tests: clips made box by box, the way a phone or camera writes
them, so each case is a header and nothing else."""

from __future__ import annotations

import struct
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import videos  # noqa: E402

DAY = 2082844800  # seconds from 1904-01-01 to 1970-01-01


def box(kind: bytes, *body: bytes) -> bytes:
    payload = b"".join(body)
    return struct.pack(">I4s", 8 + len(payload), kind) + payload


def mvhd(made: int, scale: int = 600, length: int = 600 * 134, v: int = 0) -> bytes:
    if v == 1:
        return box(b"mvhd", b"\x01\0\0\0",
                   struct.pack(">QQIQ", made, made, scale, length), b"\0" * 80)  # fmt: skip
    return box(b"mvhd", b"\0\0\0\0", struct.pack(">IIII", made, made, scale, length),
               b"\0" * 80)  # fmt: skip


def qt_text(kind: bytes, said: str) -> bytes:
    raw = said.encode()
    return box(kind, struct.pack(">HH", len(raw), 0x15C7), raw)


def data(said: str) -> bytes:
    return box(b"data", b"\0\0\0\x01", b"\0\0\0\0", said.encode())


def apple_meta(items: dict[str, str]) -> bytes:
    """QuickTime's meta, as an iPhone writes it: no full-box header."""
    names = list(items)
    keys = box(b"keys", b"\0\0\0\0", struct.pack(">I", len(names)),
               *(box(b"mdta", n.encode()) for n in names))  # fmt: skip
    ilst = box(b"ilst", *(box(struct.pack(">I", i), data(items[n]))
                          for i, n in enumerate(names, 1)))  # fmt: skip
    return box(b"meta", box(b"hdlr", b"\0" * 8, b"mdta", b"\0" * 13), keys, ilst)


def clip(*inside: bytes, frames: int = 4096, moov_first: bool = False) -> bytes:
    ftyp = box(b"ftyp", b"qt  \0\0\0\0qt  ")
    mdat = box(b"mdat", b"\x55" * frames)
    moov = box(b"moov", *inside)
    return ftyp + (moov + mdat if moov_first else mdat + moov)


IPHONE = clip(
    mvhd(DAY + 1721050330),
    apple_meta({
        "com.apple.quicktime.location.ISO6709": "+48.8584+002.2945+035.000/",
        "com.apple.quicktime.make": "Apple",
        "com.apple.quicktime.model": "iPhone 12",
        "com.apple.quicktime.creationdate": "2024-07-14T09:32:10-0500",
    }),
)  # fmt: skip
ANDROID = clip(
    mvhd(DAY + 1721050330, scale=1000, length=95_400),
    box(b"udta", qt_text(b"\xa9xyz", "-33.8688+151.2093/")),
    moov_first=True,
)


def run(src: Path, dst: Path) -> tuple[int, str]:
    got = subprocess.run(
        [sys.executable, str(HERE / "videos.py"), "mirror", "--from", str(src),
         "--to", str(dst)], capture_output=True, text=True)  # fmt: skip
    return got.returncode, got.stdout + got.stderr


def test_a_phones_clip_gives_its_date_clock_place_camera_and_length(tmp_path):
    (tmp_path / "in" / "rallies").mkdir(parents=True)
    (tmp_path / "in" / "rallies" / "clip.mov").write_bytes(IPHONE)
    code, said = run(tmp_path / "in", tmp_path / "out")
    assert code == 0 and "wrote 1 files" in said
    assert (tmp_path / "out" / "rallies" / "clip.mov.txt").read_text() == (
        "2024-07-14 09:32:10 rallies/clip.mov\n"
        "local time, UTC-05:00\n"
        "at 48.858400 N, 2.294500 E\n"
        "camera Apple iPhone 12\n"
        "runs 2 min 14 s\n"
    )


def test_without_a_phones_own_date_the_headers_is_said_to_be_utc(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.mp4").write_bytes(ANDROID)
    assert run(tmp_path / "in", tmp_path / "out")[0] == 0
    assert (tmp_path / "out" / "a.mp4.txt").read_text() == (
        "2024-07-15 13:32:10 a.mp4\n"
        "time in UTC, as the header gives it\n"
        "at 33.868800 S, 151.209300 E\n"
        "runs 1 min 35 s\n"
    )


def test_a_64_bit_header_and_a_large_box_are_read():
    big = box(b"mvhd", b"\x01\0\0\0", struct.pack(">QQIQ", DAY + 86400 * 400, 0, 25,
              25 * 3725), b"\0" * 80)  # fmt: skip
    large = struct.pack(">I4sQ", 1, b"moov", 16 + len(big)) + big
    got = videos.details(large[16:])
    assert got["mvhd"] == "1971-02-05 00:00:00" and videos.runs(
        float(got["length"])
    ) == ("runs 1 h 2 min 5 s")


@pytest.mark.parametrize(
    "seconds, said",
    [(0.4, ""), (59.6, "runs 1 min"), (3600, "runs 1 h"), (3660, "runs 1 h 1 min"),
     (3719, "runs 1 h 1 min 59 s"), (7262, "runs 2 h 1 min 2 s")],
)  # fmt: skip
def test_how_long_it_runs_across_the_hour(seconds, said):
    assert videos.runs(seconds) == said


@pytest.mark.parametrize(
    "raw, said",
    [
        ("+40.7128-074.0060/", "at 40.712800 N, 74.006000 W"),
        ("+4042.768-07400.36/", "at 40.712800 N, 74.006000 W"),
        ("+404246.08-0740021.6/", "at 40.712800 N, 74.006000 W"),
        ("-00.5+000.5", "at 0.500000 S, 0.500000 E"),
        ("+91.0000+000.0000/", ""),
        ("+12.0-181.0/", ""),
        ("+123-0740021.6/", ""),
        ("north", ""),
    ],
)
def test_iso_6709_in_degrees_minutes_or_seconds(raw, said):
    assert videos.where(raw) == said


def test_a_clock_never_set_is_no_date_and_a_clip_with_nothing_is_counted(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "blank.mp4").write_bytes(clip(mvhd(0)))
    (tmp_path / "in" / "1904.mp4").write_bytes(clip(mvhd(5)))
    (tmp_path / "in" / "1970.mp4").write_bytes(clip(mvhd(DAY)))
    code, said = run(tmp_path / "in", tmp_path / "out")
    assert code == 42 and "3 with no date or place; skipped 0" in said
    assert not (tmp_path / "out").exists()


def test_3gpps_location_box_longitude_first_in_fixed_point():
    """A camcorder's or ffmpeg's loci: a name, a role, then longitude,
    latitude and altitude, each signed 16.16."""
    fixed = struct.pack(">iii", round(-95.9345 * 65536), round(41.2565 * 65536), 0)
    loci = box(
        b"loci", b"\0\0\0\0", b"\x15\xc7", b"Rally\0", b"\0", fixed, b"earth\0\0"
    )
    got = videos.details(box(b"moov", mvhd(DAY + 5000), box(b"udta", loci))[8:])
    assert videos.where(got["loci"]) == "at 41.256500 N, 95.934494 W"
    assert videos.loci(b"\0\0\0\0\x15\xc7Rally") == ""
    assert videos.loci(b"\0\0\0\0\x15\xc7\0\0" + fixed[:11]) == ""


def test_a_place_with_no_date_is_still_written(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "p.3gp").write_bytes(
        clip(mvhd(0, length=0), box(b"udta", qt_text(b"\xa9xyz", "+01.5+002.5/")))
    )
    assert run(tmp_path / "in", tmp_path / "out")[0] == 0
    assert (tmp_path / "out" / "p.3gp.txt").read_text() == (
        "p.3gp\nat 1.500000 N, 2.500000 E\n"
    )


def test_an_mp4_meta_with_its_full_box_header_and_named_items():
    ilst = box(b"ilst", box(b"\xa9day", data("2019-05-04T10:00:00Z")),
               box(b"\xa9mak", data("GoPro")), box(b"\xa9mod", data("GoPro HERO7")))  # fmt: skip
    meta = box(b"meta", b"\0\0\0\0", box(b"hdlr", b"\0" * 8, b"mdir", b"\0" * 13), ilst)
    got = videos.details(box(b"moov", mvhd(DAY + 99), box(b"udta", meta))[8:])
    assert videos.dated(got) == ("2019-05-04 10:00:00", "time in UTC")
    assert videos.camera(got) == "GoPro HERO7"


def test_a_creation_date_with_no_offset_is_the_cameras_clock():
    assert videos.dated(
        {
            "com.apple.quicktime.creationdate": "2020-01-02 03:04:05",
            "mvhd": "2020-01-02 09:04:05",
        }
    ) == (  # fmt: skip
        "2020-01-02 03:04:05",
        "local time, the camera's clock",
    )
    assert videos.dated({"\xa9day": "0000-00-00T00:00:00", "mvhd": "x"}) == (
        "x", "time in UTC, as the header gives it")  # fmt: skip
    assert videos.dated({"\xa9day": "2021-03-04T05:06:07+02:00"}) == (
        "2021-03-04 05:06:07", "local time, UTC+02:00")  # fmt: skip


def test_a_damaged_header_is_skipped_and_counted_never_a_crash(tmp_path):
    (tmp_path / "in").mkdir()
    good = tmp_path / "in" / "good.mov"
    good.write_bytes(IPHONE)
    (tmp_path / "in" / "cut.mov").write_bytes(IPHONE[:-40])
    (tmp_path / "in" / "nomoov.mp4").write_bytes(box(b"ftyp", b"isom") + box(b"mdat"))
    (tmp_path / "in" / "tiny.mp4").write_bytes(b"\0\0\0\x09moov")
    (tmp_path / "in" / "huge.mp4").write_bytes(b"\0\0\0\x07ftyp")
    bad_mvhd = clip(box(b"mvhd", b"\x07\0\0\0", b"\0" * 40))
    (tmp_path / "in" / "v7.mp4").write_bytes(bad_mvhd)
    code, said = run(tmp_path / "in", tmp_path / "out")
    assert code == 0 and "wrote 1 files" in said and "skipped 5" in said
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["good.mov.txt"]


def test_a_box_running_past_its_parent_is_broken():
    with pytest.raises(videos.Broken):
        list(videos.boxes(struct.pack(">I4s", 99, b"udta") + b"\0" * 8))
    with pytest.raises(videos.Broken):
        list(videos.boxes(struct.pack(">I4s", 1, b"udta") + b"\0" * 4))
    with pytest.raises(videos.Broken):
        list(videos.boxes(struct.pack(">I4s", 4, b"udta")))


def test_a_header_too_big_to_be_one_is_refused_unread(tmp_path, monkeypatch):
    monkeypatch.setattr(videos, "MOOV_MOST", 64)
    p = tmp_path / "big.mov"
    p.write_bytes(IPHONE)
    with pytest.raises(videos.Broken, match="too big"):
        videos.moov(p)


def test_only_clips_hidden_and_linked_out_ones_left_and_the_same_bytes_twice(tmp_path):
    src = tmp_path / "in"
    (src / ".hid").mkdir(parents=True)
    (src / ".hid" / "a.mov").write_bytes(IPHONE)
    (src / ".b.mov").write_bytes(IPHONE)
    (src / "c.MOV").write_bytes(IPHONE)
    (src / "notes.txt").write_text("rally")
    (src / "link.mov").symlink_to(src / "c.MOV")
    (tmp_path / "away.mov").write_bytes(IPHONE)
    (src / "out.mov").symlink_to(tmp_path / "away.mov")
    before = {p: p.read_bytes() for p in src.rglob("*") if p.is_file()}
    code, said = run(src, tmp_path / "o1")
    assert code == 0 and run(src, tmp_path / "o2")[0] == 0
    assert "skipped out.mov: a link to a file outside the folder" in said
    one = sorted(p.relative_to(tmp_path / "o1").as_posix()
                 for p in (tmp_path / "o1").rglob("*"))  # fmt: skip
    assert one == ["c.MOV.txt", "link.mov.txt"]
    assert (tmp_path / "o1" / "c.MOV.txt").read_bytes() == (
        tmp_path / "o2" / "c.MOV.txt").read_bytes()  # fmt: skip
    assert {p: p.read_bytes() for p in src.rglob("*") if p.is_file()} == before


def test_a_mirror_inside_the_folder_or_a_folder_that_isnt_is_refused(tmp_path):
    (tmp_path / "in").mkdir()
    assert run(tmp_path / "in", tmp_path / "in" / "m")[0] == 2
    assert run(tmp_path, tmp_path / "in")[0] == 2
    assert run(tmp_path / "none", tmp_path / "m")[0] == 2


def test_a_bad_command_line_is_refused_and_names_the_script():
    got = subprocess.run(
        [sys.executable, str(HERE / "videos.py")], capture_output=True, text=True
    )
    assert got.returncode == 2 and "videos.py" in got.stderr
    assert videos.main(["mirror", "--from", "a", "--into", "b"]) == 2
