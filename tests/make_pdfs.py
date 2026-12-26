"""Generate edge-case datasheet PDFs.  Usage: python tests/make_pdfs.py [folder]"""
import sys
from pathlib import Path

from PIL import Image as PILImage, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

HEAD = ["Spec type", "Attribute", "Value"]
STYLES = getSampleStyleSheet()
GRID = [("GRID", (0, 0), (-1, -1), 0.5, colors.black)]


def table(rows, style=GRID, widths=(100, 180, 180)):
    return Table(rows, colWidths=widths[:len(rows[0])], style=TableStyle(style))


def doc(path, *flow, title="TEST-100", **kwargs):
    SimpleDocTemplate(str(path), pagesize=A4, **kwargs).build(
        [Paragraph(title, STYLES["Title"]), *flow])


def simple(path, rows, **kwargs):
    doc(path, table([HEAD, *rows]), **kwargs)


def repeated_header(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), PageBreak(),
        table([HEAD, ["Power", "Input", "12 V"]]))


def merged_cells(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"], ["", "USB Ports", "4"]],
                 GRID + [("SPAN", (0, 1), (0, 2))]))


def row_split_across_pages(p):
    doc(p, table([HEAD, ["Mech", "Vibration", "1 Grms, random,"]]), PageBreak(),
        table([HEAD, ["", "", "5 to 500 Hz"]]))


def borderless(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]], style=[]))


def horizontal_lines_only(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]],
                 [("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.black),
                  ("LINEABOVE", (0, 0), (-1, 0), 0.5, colors.black)]))


def _scan(c):
    image = PILImage.new("RGB", (600, 800), "white")
    ImageDraw.Draw(image).text((50, 50), "Power | Input | 12 V", fill="black")
    c.drawImage(ImageReader(image), 0, 0, *A4)


def scanned(p):
    c = canvas.Canvas(str(p), pagesize=A4)
    _scan(c)
    c.save()


def text_page_then_scan(p):
    c = canvas.Canvas(str(p), pagesize=A4)
    c.drawString(72, 780, "TEST-100")
    t = table([HEAD, ["I/O", "HDMI", "Yes"]])
    t.wrapOn(c, *A4)
    t.drawOn(c, 72, 700)
    c.showPage()
    _scan(c)
    c.save()


def rotated_page(p):
    c = canvas.Canvas(str(p), pagesize=A4)
    c.setPageRotation(90)
    c.drawString(72, 780, "TEST-100")
    t = table([HEAD, ["I/O", "HDMI", "Yes"]])
    t.wrapOn(c, *A4)
    t.drawOn(c, 72, 700)
    c.save()


def footnote_marker(p):
    simple(p, [["Power", "Max Power", Paragraph("100<super>1</super> W", STYLES["Normal"])]])


def unrelated_table(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), Paragraph("Revision history", STYLES["Heading2"]),
        table([["Rev", "Date", "Author"], ["1.0", "03/04/2026", "QA"]]))


def four_columns(p):
    doc(p, table([HEAD + ["Note"], ["I/O", "HDMI", "Yes", "2.0"]], widths=(90, 140, 120, 90)))


def blank_value(p):
    simple(p, [["I/O", "HDMI", ""]])


def conflicting_duplicate(p):
    simple(p, [["Thermal", "Max Temp", "80 C"], ["Environmental", "Max Temp", "70 C"]])


def identical_duplicate(p):
    simple(p, [["I/O", "HDMI", "Yes"], ["I/O", "HDMI", "Yes"]])


def formulas_and_zeros(p):
    simple(p, [["ID", "Formula", "=1+1"], ["ID", "Part No", "00123"],
               ["ID", "Price", "1.234,56"], ["ID", "Negative", "(500)"]])


def case_variant_attribute(p):
    simple(p, [["Mech", "Weight", "164 g"], ["Mech", "weight", "170 g"]])


def banner_above_title(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), title="ACME Corp - Confidential<br/>TEST-100")


def encrypted(p):
    simple(p, [["I/O", "HDMI", "Yes"]], encrypt="secret")


def corrupt(p):
    p.write_bytes(b"%PDF-1.4\nthis is not really a pdf")


def empty_file(p):
    p.write_bytes(b"")


def continuation_without_header(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), PageBreak(),
        table([["Power", "Input", "12 V"]]))


def title_with_datasheet(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), title="TEST-100 Datasheet")


def other_table_on_page_two(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), PageBreak(),
        Paragraph("Ordering information", STYLES["Heading2"]),
        table([["Part number", "Memory", "Storage"], ["X1", "8 GB", "128 GB"]]))


def parts_list_on_page_two(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), PageBreak(),
        table([["Part Number", "Quantity", "Description"], ["X1", "2", "Cable"]]))


def continuation_different_columns(p):
    doc(p, table([HEAD, ["I/O", "HDMI", "Yes"]]), PageBreak(),
        table([["X1", "2", "Cable"]], widths=(60, 60, 300)))


CASES = [parts_list_on_page_two, continuation_different_columns, other_table_on_page_two, continuation_without_header, title_with_datasheet, repeated_header, merged_cells, row_split_across_pages, borderless,
         horizontal_lines_only, scanned, text_page_then_scan, rotated_page,
         footnote_marker, unrelated_table, four_columns, blank_value,
         conflicting_duplicate, identical_duplicate, formulas_and_zeros,
         case_variant_attribute, banner_above_title, encrypted, corrupt, empty_file]

if __name__ == "__main__":
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "edge_pdfs")
    folder.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        case(folder / f"{case.__name__}.pdf")
    print(f"Wrote {len(CASES)} files to {folder}")
