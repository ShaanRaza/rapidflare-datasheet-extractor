"""Run with:  pytest -q
Optional real-sample test:  SAMPLE_PDF=/path/to/Aetina.pdf pytest -q

xfail tests are real gaps in the script. They are strict, so once a gap is
fixed pytest reports it and you remove the marker.
"""
import os
import subprocess
import sys
from pathlib import Path

import openpyxl
import pytest
from reportlab.platypus import Paragraph

import extract_datasheets as ed
from . import make_pdfs as pdfs

SCRIPT = Path(__file__).resolve().parents[1] / "extract_datasheets.py"


def gap(reason):
    return pytest.mark.xfail(reason=reason, strict=True)


@pytest.fixture
def read(tmp_path):
    def _read(case):
        path = tmp_path / f"{case.__name__}.pdf"
        case(path)
        return ed.read_datasheet(path)
    return _read


def rows(sheet):
    return [(s.spec_type, s.attribute, s.value) for s in sheet.specs]


def run(folder, out):
    return subprocess.run([sys.executable, str(SCRIPT), str(folder), "--output-dir", str(out)],
                          capture_output=True, text=True)


# ---- behaviour that works -------------------------------------------------

def test_repeated_header_skipped(read):
    sheet = read(pdfs.repeated_header)
    assert rows(sheet) == [("I/O", "HDMI", "Yes"), ("Power", "Input", "12 V")]
    assert [s.page for s in sheet.specs] == [1, 2]
    assert sheet.product == "TEST-100" and not sheet.issues


def test_values_kept_as_text(read):
    assert [r[2] for r in rows(read(pdfs.formulas_and_zeros))] == ["=1+1", "00123", "1.234,56", "(500)"]


@pytest.mark.parametrize("case, message", [
    (pdfs.borderless, "no table found"),
    (pdfs.horizontal_lines_only, "no table found"),
    (pdfs.scanned, "no text layer"),
    (pdfs.text_page_then_scan, "Page 2: no text layer"),
    (pdfs.rotated_page, "expected 3 columns"),
    (pdfs.four_columns, "found 4"),
    (pdfs.blank_value, "blank value"),
    (pdfs.merged_cells, "filled down"),
    (pdfs.row_split_across_pages, "value joined"),
    (pdfs.encrypted, "Could not read PDF"),
    (pdfs.corrupt, "Could not read PDF"),
    (pdfs.empty_file, "Could not read PDF"),
])
def test_problem_is_flagged(read, case, message):
    assert any(message in issue for issue in read(case).issues)


def test_conflicting_duplicate_keeps_both(read):
    sheet = read(pdfs.conflicting_duplicate)
    assert sheet.comparison["Max Temp"] == "80 C [Thermal, p. 1]\n70 C [Environmental, p. 1]"
    assert "conflicting" in sheet.issues[0]


def test_identical_duplicate_shown_once(read):
    sheet = read(pdfs.identical_duplicate)
    assert sheet.comparison["HDMI"] == "Yes"
    assert len(sheet.specs) == 2 and "identical" in sheet.issues[0]


def test_batch_survives_bad_files(tmp_path):
    folder, out = tmp_path / "in", tmp_path / "out"
    folder.mkdir()
    for case in (pdfs.corrupt, pdfs.encrypted, pdfs.repeated_header, pdfs.formulas_and_zeros):
        case(folder / f"{case.__name__}.pdf")
    result = run(folder, out)
    assert result.returncode == 0, result.stderr
    book = openpyxl.load_workbook(out / "datasheets.xlsx")
    assert book.sheetnames == ["Summary", "All specs", "Comparison"]
    status = {r[0]: r[2] for r in list(book["Summary"].values)[1:]}
    assert status == {"corrupt.pdf": "CHECK", "encrypted.pdf": "CHECK",
                      "formulas_and_zeros.pdf": "OK",
                      "repeated_header.pdf": "OK"}
    formula = next(c for row in book["All specs"] for c in row if c.value == "=1+1")
    assert formula.data_type == "s"
    assert (out / "datasheets.txt").read_text(encoding="utf-8").count("=====") == 8


def test_empty_folder_is_an_error(tmp_path):
    assert run(tmp_path, tmp_path / "out").returncode == 2


def test_comparison_exports_only_selected_columns_in_buyer_order(tmp_path):
    sheet = ed.Datasheet("a.pdf", "A", [
        ed.Spec(1, "Mechanical", "Weight", "164 g"),
        ed.Spec(1, "I/O", "POE", "Yes"),
        ed.Spec(2, "Performance", "Max AI Performance, Super mode (TOPS)", "117 TOPS", top=276),
        ed.Spec(2, "Performance", "Max AI Performance (TOPS)", "70 TOPS"),
        ed.Spec(2, "Power", "Power Envelope, Super mode", "7–25 W"),
    ], pages=[(1, "2x RJ45 (PoE opt)")])
    ed.compare_specs(sheet)
    path = tmp_path / "catalog.xlsx"
    ed.write_workbook(path, [sheet], pdf_folder=tmp_path)
    ed.use_forward_slashes(path)

    book = openpyxl.load_workbook(path)
    try:
        groups, headers, row = book["Comparison"].values
        assert tuple(group for group in groups if group) == (
            "Cabinet priorities · 24 V · 4 PoE cameras · 55 °C\nMust-have    Shortlist    Lookup",
            "1. Product identity", "2. Compute", "3. Camera connectivity",
            "4. Installation and thermal", "5. Power", "6. Software and sourcing", "7. Physical fit",
        )
        assert headers == (
            "File name", "Product name", "Manufacturer", "Device Type", "Compute Platforms",
            "Compute Module Families", "Compute Modules", "Memory", "Max AI Performance (TOPS)",
            "AI Performance Basis", "Max AI Performance, Super mode (TOPS)", "Max FP4 AI Performance (TFLOPS)",
            "Max FP32 TFLOPS", "Max FP32 TFLOPS, Super mode", "Ethernet Ports", "PoE", "PoE Port Count",
            "PoE Standard", "PoE Total Power Budget (W)", "MIPI Camera Inputs", "GMSL Camera Inputs", "Cooling",
            "Min Operating Temp (device)", "Max Operating Temp (device)", "Operating Temp Condition", "IP Rating",
            "Module Max TTP Temperature", "Module Max Junction Temperature", "Power Input",
            "Max Power Consumption", "Power Envelope", "Power Envelope, Super mode", "SDK Support",
            "Lifecycle Status", "Form Factor", "Dimensions", "Mounting Type",
        )
        assert {label: value for label, value in zip(headers, row) if value is not None} == {
            "File name": "a.pdf", "Product name": "A", "Max AI Performance (TOPS)": "70 TOPS",
            "Max AI Performance, Super mode (TOPS)": "117 TOPS", "PoE": "Yes (optional, p. 1)",
            "Power Envelope, Super mode": "7–25 W",
        }
        assert [(row[4], row[5]) for row in list(book["All specs"].values)[1:]] == [
            (spec.attribute, spec.value) for spec in sheet.specs
        ]
        comparison = book["Comparison"]
        assert comparison.freeze_panes == "C3"
        assert comparison.auto_filter.ref == "A2:AK3"
        assert [comparison[cell].fill.fgColor.rgb for cell in ("D2", "H2", "G2")] == [
            "FFFFE09A", "FFDCECFB", "FFE8ECF1",
        ]
        assert comparison["D3"].hyperlink is None
        link = comparison["K3"].hyperlink
        assert link.target == "a.pdf#page=2&zoom=125,0,272"
        assert link.tooltip == "All specs: F4 (p. 2)"
        assert comparison["I3"].hyperlink.target == "a.pdf#page=2"
        assert book["All specs"]["A4"].hyperlink.target == "a.pdf"
        assert book["All specs"]["F4"].hyperlink is None
    finally:
        book.close()


@pytest.mark.skipif(not os.getenv("SAMPLE_PDF"), reason="SAMPLE_PDF not set")
def test_real_sample():
    sheet = ed.read_datasheet(Path(os.environ["SAMPLE_PDF"]))
    assert sheet.product == "AIB-MN33-S1" and not sheet.issues
    assert [sum(s.page == p for s in sheet.specs) for p in (1, 2)] == [31, 15]
    assert sheet.comparison["Max AI Performance (TOPS)"] == "70 TOPS"
    assert sheet.comparison["Max AI Performance, Super mode (TOPS)"] == "117 TOPS"


# ---- known gaps -----------------------------------------------------------

def test_product_name_with_banner(read):
    assert read(pdfs.banner_above_title).product == "TEST-100"


def test_footnote_not_merged_into_value(read):
    sheet = read(pdfs.footnote_marker)
    assert sheet.specs[0].value == "100 W" or sheet.issues


def test_unrelated_table_ignored(read):
    assert rows(read(pdfs.unrelated_table)) == [("I/O", "HDMI", "Yes")]


def test_attribute_case_variants_flagged(read):
    assert read(pdfs.case_variant_attribute).issues


def test_long_value_noted_and_kept_in_text_file(tmp_path):
    long = "x" * 40_000
    sheet = ed.Datasheet("a.pdf", "A", [ed.Spec(1, "t", "a", long)])
    ed.compare_specs(sheet)
    ed.write_workbook(tmp_path / "long.xlsx", [sheet])
    ed.write_full_text(tmp_path / "long.txt", [sheet])
    book = openpyxl.load_workbook(tmp_path / "long.xlsx")
    assert book["All specs"]["F2"].value == ed.LONG_VALUE_NOTICE
    assert long in (tmp_path / "long.txt").read_text(encoding="utf-8")


def test_merged_cell_filled_down(read):
    assert rows(read(pdfs.merged_cells))[1][0] == "I/O"


def test_split_row_stitched(read):
    assert len(read(pdfs.row_split_across_pages).specs) == 1


def test_continuation_without_header(read):
    assert len(read(pdfs.continuation_without_header).specs) == 2


def test_title_containing_datasheet(read):
    assert "TEST-100" in read(pdfs.title_with_datasheet).product


def test_other_table_after_heading_excluded(read):
    assert len(read(pdfs.other_table_on_page_two).specs) == 1


def test_split_row_value_joined(read):
    assert rows(read(pdfs.row_split_across_pages)) == [("Mech", "Vibration", "1 Grms, random, 5 to 500 Hz")]


def test_continuation_still_kept_with_running_header(tmp_path):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    path = tmp_path / "running_header.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    for page, data in ((1, [pdfs.HEAD, ["I/O", "HDMI", "Yes"]]), (2, [["Power", "Input", "12 V"]])):
        c.setFont("Helvetica", 9)
        c.drawString(72, 815, "TEST-100")
        c.drawString(500, 20, f"Page {page}")
        if page == 1:
            c.setFont("Helvetica-Bold", 20)
            c.drawString(72, 770, "TEST-100")
        t = pdfs.table(data)
        t.wrapOn(c, *A4)
        t.drawOn(c, 72, 700 if page == 1 else 780)
        c.showPage()
    c.save()
    assert rows(ed.read_datasheet(path)) == [("I/O", "HDMI", "Yes"), ("Power", "Input", "12 V")]


def test_description_with_model_number_not_used_as_title(tmp_path):
    from reportlab.platypus import Spacer
    path = tmp_path / "unknown.pdf"
    pdfs.SimpleDocTemplate(str(path)).build([
        Paragraph("Edge Computer", pdfs.STYLES["Title"]),
        Paragraph("Supports USB3 cameras", pdfs.STYLES["Normal"]), Spacer(1, 20),
        pdfs.table([pdfs.HEAD, ["I/O", "HDMI", "Yes"]])])
    sheet = ed.read_datasheet(path)
    assert sheet.product == "Edge Computer" and sheet.issues


def test_parts_list_on_page_two_excluded(read):
    sheet = read(pdfs.parts_list_on_page_two)
    assert rows(sheet) == [("I/O", "HDMI", "Yes")]
    assert any("table excluded" in issue for issue in sheet.issues)


def test_continuation_with_different_columns_excluded(read):
    assert len(read(pdfs.continuation_different_columns).specs) == 1


def test_file_names_link_to_pdfs(tmp_path):
    folder, out = tmp_path / "datasheets", tmp_path / "output"
    folder.mkdir()
    pdfs.repeated_header(folder / "my sheet.pdf")
    assert run(folder, out).returncode == 0
    book = openpyxl.load_workbook(out / "datasheets.xlsx")
    for sheet in book:
        cell = sheet["A3" if sheet.title == "Comparison" else "A2"]
        assert cell.value == "my sheet.pdf"
        assert (out / cell.hyperlink.target.replace("%20", " ")).resolve() == (folder / "my sheet.pdf").resolve()
