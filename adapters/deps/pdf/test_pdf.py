"""pdf: page text out of PDFs into a mirror the kernel searches; the shared
reader contract; and a refusal, never a quiet skip, without pypdf."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
KERNEL = HERE.parents[2] / "kernel.py"
NOW = ["--now", "2026-10-23T00:00:00Z"]


def make_pdf(pages: list[str]) -> bytes:
    """A minimal PDF, written by hand: one Helvetica line per page."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None,
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]  # fmt: skip
    kids = []
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(
            f"<< /Length {len(stream)} >>\nstream\n{stream.decode()}\nendstream"
        )
        content = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                    f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content} 0 R >>")  # fmt: skip
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def locked_pdf(tmp_path: Path) -> bytes:
    """A PDF that needs a password to open, made by pypdf's own writer."""
    import inspect

    from pypdf import PdfReader, PdfWriter

    plain = tmp_path / "plain.pdf"
    plain.write_bytes(make_pdf("Secret page"))
    writer = PdfWriter()
    for one in PdfReader(str(plain)).pages:  # calls the floor release has too
        writer.add_page(one)
    # RC4 needs no other package; newer pypdf names it, the floor has only it
    named = "algorithm" in inspect.signature(writer.encrypt).parameters
    writer.encrypt("hunter2", **({"algorithm": "RC4-128"} if named else {}))
    out = tmp_path / "locked.pdf"
    with open(out, "wb") as f:
        writer.write(f)
    return out.read_bytes()


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True)


def folder(tmp_path: Path) -> Path:
    src = tmp_path / "papers"
    (src / "letters").mkdir(parents=True)
    (src / "letters" / "county.pdf").write_bytes(
        make_pdf(["Notice of determination", "You may file a response within 180 days"])
    )
    (src / "broken.pdf").write_bytes(b"%PDF-1.4\nthis is not a real pdf\n")
    (src / ".hidden").mkdir()
    (src / ".hidden" / "x.pdf").write_bytes(make_pdf(["hidden"]))
    (src / "notes.txt").write_text("not a pdf\n")
    return src


def test_each_page_becomes_a_headed_paragraph(tmp_path):
    src, dst = folder(tmp_path), tmp_path / "mirror"
    got = run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    assert got.returncode == 0, got.stderr
    assert got.stdout.startswith("wrote 1 files to") and got.stdout.strip().endswith(
        "skipped 1"
    )
    assert got.stderr == (
        "skipped broken.pdf: damaged or cut short, so it can't be read\n"
    )
    text = (dst / "letters" / "county.pdf.txt").read_text()
    assert text == (
        "== page 1\nNotice of determination\n\n"
        "== page 2\nYou may file a response within 180 days\n"
    )
    assert not (dst / ".hidden").exists() and not (dst / "notes.txt.txt").exists()


def test_each_skipped_pdf_is_named_with_its_reason_and_nothing_else_is_said(tmp_path):
    src, dst = tmp_path / "papers", tmp_path / "mirror"
    (src / "old").mkdir(parents=True)
    good = make_pdf(["Notice of determination"])
    (src / "good.pdf").write_bytes(good)
    (src / "old" / "cut.pdf").write_bytes(good[: len(good) // 2])  # truncated
    (src / "page.pdf").write_bytes(b"<html><body>Not found</body></html>")
    (src / "locked.pdf").write_bytes(locked_pdf(tmp_path))
    (src / "empty.pdf").write_bytes(b"")
    got = run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    assert got.returncode == 0, got.stderr
    assert got.stderr.splitlines() == [
        "skipped empty.pdf: empty file",
        "skipped locked.pdf: password-protected; it can't be read without the password",
        "skipped old/cut.pdf: damaged or cut short, so it can't be read",
        "skipped page.pdf: not a PDF (it does not start with %PDF)",
    ]
    assert got.stdout.startswith("wrote 1 files to") and got.stdout.strip().endswith(
        "skipped 4"
    )
    assert (dst / "good.pdf.txt").is_file() and not (dst / "page.pdf.txt").exists()


def test_the_kernel_finds_what_was_only_inside_a_pdf(tmp_path):
    src, dst = folder(tmp_path), tmp_path / "mirror"
    run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    b = tmp_path / "box"
    run(
        str(KERNEL),
        "init",
        "--box",
        str(b),
        "--pile",
        str(dst),
        "--key",
        str(tmp_path / "k"),
        *NOW,
    )
    got = json.loads(run(str(KERNEL), "bite", "--box", str(b), *NOW,
                         "how long to file a response").stdout)  # fmt: skip
    assert got["state"] == "populated"
    assert got["served"][0]["where"] == "letters/county.pdf.txt:4"
    assert "page 2" in got["served"][0]["text"]


def test_the_same_pdf_gives_the_same_bytes_and_originals_are_untouched(tmp_path):
    src = folder(tmp_path)
    before = {p: p.read_bytes() for p in src.rglob("*") if p.is_file()}
    for name in ("one", "two"):
        run(
            str(HERE / "pdf.py"),
            "mirror",
            "--from",
            str(src),
            "--to",
            str(tmp_path / name),
        )
    a = (tmp_path / "one" / "letters" / "county.pdf.txt").read_bytes()
    assert a == (tmp_path / "two" / "letters" / "county.pdf.txt").read_bytes()
    assert {p: p.read_bytes() for p in src.rglob("*") if p.is_file()} == before


def test_refusals_and_nothing_readable(tmp_path):
    src = folder(tmp_path)
    inside = run(
        str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(src / "m")
    )
    assert inside.returncode == 2 and inside.stderr.startswith("refused:")
    around = run(
        str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(tmp_path)
    )
    assert around.returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "a.txt").write_text("x\n")
    none = run(
        str(HERE / "pdf.py"),
        "mirror",
        "--from",
        str(empty),
        "--to",
        str(tmp_path / "m2"),
    )
    assert none.returncode == 42


def test_without_pypdf_it_refuses_and_names_the_install(tmp_path):
    """Run with pypdf hidden: a refusal naming the install, never exit 0 or 42."""
    blocker = tmp_path / "block"
    blocker.mkdir()
    (blocker / "pypdf.py").write_text("raise ImportError('hidden for the test')\n")
    src = folder(tmp_path)
    script = (
        "import runpy, sys\n"
        f"sys.path.insert(0, {str(blocker)!r})\n"
        f"sys.argv = [{str(HERE / 'pdf.py')!r}] + sys.argv[1:]\n"
        f"runpy.run_path({str(HERE / 'pdf.py')!r}, run_name='__main__')\n"
    )
    got = run("-c", script, "mirror", "--from", str(src), "--to", str(tmp_path / "m"))
    assert got.returncode == 2 and "requirements.txt" in got.stderr


def load():
    spec = importlib.util.spec_from_file_location("pdf_addon", HERE / "pdf.py")
    pdf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pdf)
    return pdf


def test_a_ligature_is_written_as_its_letters_not_its_glyph_name():
    # bug #112: a name the font gave for a ligature, where pypdf couldn't map it
    text = load().as_text(["/f_inancing to /f_irms, o/uniFB00-balance, /f_f_lows"])
    assert "financing to firms, off-balance, fflows" in text, text


def test_a_glyph_name_is_only_read_as_a_ligature_where_it_stands_for_one():
    pdf = load()
    kept = "see a.com/f_irst and /usr/f_ile, /f_i, and /s_t alone"
    assert pdf.unligature(kept) == kept


def test_a_ligature_character_is_written_as_its_letters():
    text = load().as_text(["pinch o\ufb00 from each other, de\ufb01ne"])
    assert "pinch off from each other, define" in text, text


def test_every_ligature_character_and_nothing_else_is_changed():
    pdf = load()
    got = pdf.unligature("\ufb00 \ufb01 \ufb02 \ufb03 \ufb04 \ufb05 \ufb06")
    assert got == "ff fi fl ffi ffl st st"
    same = "caf\u00e9 \u00b2 \u2122 \ufb1d \ufb50 \uff21 \u2460 x\u00a0y"
    assert pdf.unligature(same) == same


def make_ligature_pdf(codes: dict[int, int]) -> bytes:
    """Chrome's way: one Type1 font whose ToUnicode maps single bytes to the
    ligature characters, the page showing `abc` + those bytes."""
    cmap = "\n".join(f"<{c:02X}> <{u:04X}>" for c, u in codes.items())
    cmap = (
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n"
        "1 begincodespacerange <00> <FF> endcodespacerange\n"
        f"{len(codes)} beginbfchar\n{cmap}\nendbfchar\nendcmap end end"
    )
    shown = "".join(f"\\{c:03o}" for c in codes)
    content = f"BT /F1 12 Tf 72 720 Td (o{shown}cial) Tj ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 6 0 R >>",
        stream(content),
        stream(cmap),
    ]
    return assemble(objs)


def stream(body: str) -> str:
    return f"<< /Length {len(body)} >>\nstream\n{body}\nendstream"


def assemble(objs: list[str]) -> bytes:
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def mirrored(tmp_path: Path, name: str, data: bytes) -> str:
    src, dst = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    (src / name).write_bytes(data)
    got = run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    assert got.returncode == 0, got.stderr
    return (dst / (name + ".txt")).read_text()


def test_a_pdf_with_a_ligature_in_its_text_layer_is_found_by_its_letters(tmp_path):
    text = mirrored(tmp_path, "a.pdf", make_ligature_pdf({1: 0xFB03}))
    assert text == "== page 1\nofficial\n"


def widget(extra: str) -> str:
    return f"<< /Type /Annot /Subtype /Widget /Rect [100 100 200 120] {extra} >>"


def make_form_pdf(
    widgets: list[str], on_page_two: list[str] = (), fields=None
) -> bytes:
    """A form: page 1 says `Adoption form`; its widgets are objects 7 on (a
    string with `KIDS` is a group's parent and gets no place on a page)."""
    base = 7
    refs = [f"{base + i} 0 R" for i in range(len(widgets))]
    annots = [r for r, w in zip(refs, widgets) if "/Subtype" in w]
    page2 = [f"{base + len(widgets) + i} 0 R" for i in range(len(on_page_two))]
    top = [r for r, w in zip(refs, widgets) if "/Parent" not in w]
    objs = [
        f"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [{' '.join(top + page2)}] >> >>",
        "<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 6 0 R "
        f"/Annots [{' '.join(annots)}] >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources << /Font << /F1 4 0 R >> >> "
        f"/Annots [{' '.join(page2)}] >>",
        stream("BT /F1 12 Tf 72 740 Td (Adoption form) Tj ET"),
        *widgets,
        *on_page_two,
    ]
    return assemble(objs)


FIELDS = [
    widget("/FT /Tx /T (pet) /TU (Pet name) /V (Biscuit)"),
    widget("/FT /Tx /T (when) /V (14 April 2027)"),
    widget("/FT /Tx /T (notes) /Ff 4096 /V (Likes walks\\rHates baths)"),
    widget("/FT /Btn /T (vaccinated) /V /Yes /AS /Yes"),
    widget("/FT /Btn /T (neutered) /V /Off /AS /Off"),
    widget("/FT /Tx /T (breed)"),
    widget("/FT /Tx /T (pin) /Ff 8192 /V (4321)"),
    widget("/FT /Btn /Ff 65536 /T (print) /V (Print this)"),
    "<< /FT /Btn /Ff 32768 /T (size) /V /Medium /Kids [16 0 R 17 0 R] >>",
    widget("/Parent 15 0 R /AS /Medium /AP << /N << /Medium null /Off null >> >>"),
    widget("/Parent 15 0 R /AS /Off /AP << /N << /Large null /Off null >> >>"),
    widget("/FT /Ch /T (colour) /Opt [[(r) (Red)] [(g) (Green)]] /V (g)"),
]


def test_a_filled_in_form_brings_its_values_with_their_labels_and_page(tmp_path):
    data = make_form_pdf(FIELDS, [widget("/FT /Tx /T (vet) /V (Dr Okafor)")])
    text = mirrored(tmp_path, "form.pdf", data)
    assert text == (
        "== page 1\nAdoption form\n"
        "Pet name: Biscuit\n"
        "when: 14 April 2027\n"
        "notes: Likes walks\nHates baths\n"
        "vaccinated: checked\n"
        "size: Medium\n"
        "colour: Green\n\n"
        "== page 2\nvet: Dr Okafor\n"
    )


def test_the_kernel_finds_a_form_value_with_its_label(tmp_path):
    data = make_form_pdf(FIELDS)
    src, dst = tmp_path / "in", tmp_path / "mirror"
    src.mkdir()
    (src / "form.pdf").write_bytes(data)
    run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    b = tmp_path / "box"
    run(str(KERNEL), "init", "--box", str(b), "--pile", str(dst),
        "--key", str(tmp_path / "k"), *NOW)  # fmt: skip
    got = json.loads(run(str(KERNEL), "bite", "--box", str(b), *NOW,
                         "what is the pet name Biscuit").stdout)  # fmt: skip
    assert got["state"] == "populated"
    assert "Pet name: Biscuit" in got["served"][0]["text"]
    assert "page 1" in got["served"][0]["text"]


def test_a_pdf_without_a_form_is_read_as_before(tmp_path):
    text = mirrored(tmp_path, "plain.pdf", make_pdf(["Just text"]))
    assert text == "== page 1\nJust text\n"


def _kernel():
    spec = importlib.util.spec_from_file_location("kernel_for_pdf", KERNEL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_book_is_written_in_parts_the_kernel_reads_whole(tmp_path):
    """A 317-page book came out as one 1.3 MB file, and the kernel, which
    drops a file over MAX_FILE without a word, found nothing on its last page."""
    kernel = _kernel()
    words = iter(f"w{i}x" for i in range(10**6))
    pages = [" ".join(next(words) for _ in range(900)) for _ in range(300)]
    src, dst = tmp_path / "papers", tmp_path / "mirror"
    src.mkdir()
    (src / "book.pdf").write_bytes(make_pdf(pages))
    got = run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    assert got.returncode == 0, got.stderr
    made = sorted((p for p in dst.iterdir() if p.is_file()), key=lambda p: (len(p.name), p.name))  # fmt: skip
    assert len(made) >= 2 and made[0].name == "book.pdf.txt"
    assert all(p.stat().st_size <= kernel.MAX_FILE for p in made)
    text = "".join(p.read_text() for p in made)
    assert max(map(len, text.splitlines())) <= kernel.MAX_CHUNK
    assert "== page 300" in text and "w269999x" in text
    assert [w for w in text.split() if w.startswith("w")] == [f"w{i}x" for i in range(270000)]  # fmt: skip
    served = " ".join(c["text"] for c in kernel.chunks(dst))
    assert "w269999x" in served, "the last page is read by the kernel"


def test_it_keeps_the_readers_contract_and_the_kernels_limits(tmp_path):
    """The contract every reader shares, in adapters/stdlib/ci/test_contract.py:
    it runs `check_reader`, which also runs the reader again with the kernel's
    limits shrunk, so a line or a file it would leave long shows."""
    path = HERE.parents[1] / "stdlib" / "ci" / "test_contract.py"
    spec = importlib.util.spec_from_file_location("contract_for_pdf", path)
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    sample = {"a.pdf": make_pdf(["Notice of determination " * 4, "You may file a response within 180 days"])}  # fmt: skip
    contract.check_reader(HERE / "pdf.py", sample, tmp_path)


def test_a_skipped_name_with_control_characters_is_shown_escaped(tmp_path):
    """A name that holds an escape sequence (the window title, the clipboard)
    never reaches the terminal as one: it is shown as text."""
    src, dst = tmp_path / "papers", tmp_path / "mirror"
    src.mkdir()
    (src / "z\x1b]0;PDF\x07.pdf").write_bytes(b"<html>Not found</html>")
    got = run(str(HERE / "pdf.py"), "mirror", "--from", str(src), "--to", str(dst))
    assert got.stderr.startswith("skipped z\\x1b]0;PDF\\x07.pdf: not a PDF")
    assert not any(c in got.stdout + got.stderr for c in "\x1b\x07")
