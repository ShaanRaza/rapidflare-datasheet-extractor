"""Extract datasheet tables and page text from every PDF in a folder."""

import argparse
import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
import re
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile

import pdfplumber
import xlsxwriter


TABLE_HEADER = ("spec type", "attribute", "value")
COMPARISON_GROUPS = (
    ("Product identity", ("Manufacturer", "Device Type", "Compute Platforms", "Compute Module Families",
                          "Compute Modules")),
    ("Compute", ("Memory", "Max AI Performance (TOPS)", "AI Performance Basis",
                 "Max AI Performance, Super mode (TOPS)", "Max FP4 AI Performance (TFLOPS)",
                 "Max FP32 TFLOPS", "Max FP32 TFLOPS, Super mode")),
    ("Camera connectivity", ("Ethernet Ports", "PoE", "PoE Port Count", "PoE Standard",
                             "PoE Total Power Budget (W)", "MIPI Camera Inputs", "GMSL Camera Inputs")),
    ("Installation and thermal", ("Cooling", "Min Operating Temp (device)", "Max Operating Temp (device)",
                                   "Operating Temp Condition", "IP Rating", "Module Max TTP Temperature",
                                   "Module Max Junction Temperature")),
    ("Power", ("Power Input", "Max Power Consumption", "Power Envelope", "Power Envelope, Super mode")),
    ("Software and sourcing", ("SDK Support", "Lifecycle Status")),
    ("Physical fit", ("Form Factor", "Dimensions", "Mounting Type")),
)
COMPARISON_ATTRIBUTES = tuple(attribute for _, attributes in COMPARISON_GROUPS for attribute in attributes)
CABINET_MUST_HAVE = {
    "Device Type", "Compute Platforms", "Cooling", "Power Input", "Ethernet Ports", "PoE",
    "PoE Port Count", "PoE Standard", "PoE Total Power Budget (W)", "Min Operating Temp (device)",
    "Max Operating Temp (device)", "Operating Temp Condition",
}
CABINET_LOOKUP = {
    "Manufacturer", "Compute Modules", "Max FP32 TFLOPS", "Max FP32 TFLOPS, Super mode",
    "MIPI Camera Inputs", "GMSL Camera Inputs", "Module Max TTP Temperature", "Module Max Junction Temperature",
}
EXCEL_TEXT_LIMIT = 32_767
LONG_VALUE_NOTICE = "[Value exceeds Excel cell limit. See datasheets.txt for the full value.]"


@dataclass(frozen=True)
class Spec:
    page: int
    spec_type: str
    attribute: str
    value: str
    top: float | None = field(default=None, compare=False)


@dataclass
class Datasheet:
    filename: str
    product: str
    specs: list[Spec] = field(default_factory=list)
    pages: list[tuple[int, str]] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    comparison: dict[str, str] = field(default_factory=dict)
    spec_columns: tuple | None = None  # column x-positions of the last specification table


def product_title(page, table_top, sheet):
    lines = [line for line in page.extract_text_lines() if line["bottom"] <= table_top]
    candidates = []
    for line in lines:
        title = re.sub(r"\bdata\s*sheet\b", "", line["text"], flags=re.IGNORECASE).strip(" \t-–—:|")
        title = " ".join(title.split())
        if title and not re.search(
            r"\b(?:confidential|banner|revision history|specifications)\b|©", title, re.IGNORECASE,
        ):
            candidates.append({**line, "text": title})
    filename = re.sub(r"[\W_]+", "", sheet.product.casefold())
    matches = []
    for line in candidates:
        key = re.sub(r"[\W_]+", "", line["text"].casefold())
        if len(key) >= 4 and key in filename:
            matches.append((len(key), line["text"]))
    if matches:
        return max(matches)[1]
    if not candidates:
        sheet.issues.append("Page 1: product title unavailable, used filename")
        return sheet.product

    def font_size(line):
        return median(char["size"] for char in line["chars"])

    largest = max(font_size(line) for line in candidates)
    model_lines = [line for line in candidates if (
        len(line["text"].split()) <= 8
        and font_size(line) >= largest - 1
        and re.search(r"\b[A-Za-z]+[-_]?\d+[A-Za-z0-9-]*\b", line["text"])
    )]
    if len(model_lines) == 1:
        return model_lines[0]["text"]

    candidates.sort(key=font_size, reverse=True)
    if len(candidates) > 1 and font_size(candidates[0]) < font_size(candidates[1]) + 2:
        sheet.issues.append("Page 1: product title ambiguous, used filename")
        return sheet.product
    sheet.issues.append("Page 1: product title inferred from heading size; verify")
    return candidates[0]["text"]


def check_footnote(page, cell, value, location, sheet):
    prefix = re.match(r"^([0-9]+)\s+(?=[+-]?\d)", value)
    if not prefix or not cell:
        return value

    # A leading number is ambiguous in plain text. Only remove it if the PDF
    # also shows matching small, raised digits next to the main value.
    characters = page.crop(cell).chars
    if characters:
        font_size = median(char["size"] for char in characters)
        baseline = min(char["bottom"] for char in characters if char["size"] >= font_size * 0.9)
        markers = [char for char in characters if (
            char["text"].isascii() and char["text"].isdigit()
            and char["size"] < font_size * 0.9
            and 1.5 < baseline - char["bottom"] < font_size
        )]
        marker = "".join(char["text"] for char in sorted(markers, key=lambda char: char["x0"]))
        if marker == prefix[1]:
            sheet.issues.append(f"{location}: separated raised footnote marker {marker!r}; see page text")
            return value[prefix.end():]

    sheet.issues.append(f"{location}: possible footnote or grouped number; retained source text")
    return value


def has_text_above(page, top, sheet):
    """True if anything other than a running header or page number sits above `top`."""
    product = re.sub(r"\W+", "", sheet.product.casefold())
    for line in page.extract_text_lines():
        if line["bottom"] > top:
            continue
        text = re.sub(r"\W+", "", line["text"].casefold())
        if not text or text == product or re.fullmatch(r"(?:page)?\d+(?:of\d+)?", text):
            continue
        return True
    return False


HEADER_WORD = re.compile(
    r"(?:part|item|order(?:ing)?|model|sku|catalog(?:ue)?)(?: (?:number|no\.?|code|#))?|qty|quantity|"
    r"description|price|unit|rev\.?|revision(?: history| no\.?| number)?|version|date|change log|notes?|remarks?",
    re.IGNORECASE,
)


def column_positions(table):
    cells = [cell for cell in table.rows[0].cells if cell] if table.rows else []
    return tuple(round(cell[0]) for cell in cells) + (round(table.bbox[2]),)


def same_columns(a, b, tolerance=4):
    return a is not None and len(a) == len(b) and all(abs(x - y) <= tolerance for x, y in zip(a, b))


def looks_like_header(row):
    return sum(bool(HEADER_WORD.fullmatch(cell.strip(" :#"))) for cell in row) >= 2


def read_tables(page, number, sheet, previous_page_ended_with_specs):
    tables = sorted(page.find_tables(), key=lambda table: (table.bbox[1], table.bbox[0]))
    if not tables:
        sheet.issues.append(f"Page {number}: no table found")

    spec_table_top = page.height
    ends_with_specs = False
    for table_number, table in enumerate(tables, 1):
        ends_with_specs = False
        rows = [tuple(" ".join((cell or "").splitlines()).strip() for cell in row) for row in table.extract()]
        headers = [tuple(value.casefold() for value in row) for row in rows]
        if TABLE_HEADER in headers:
            start = headers.index(TABLE_HEADER) + 1
        elif (
            previous_page_ended_with_specs and table_number == 1
            and table.bbox[1] <= page.height * 0.25
            and not has_text_above(page, table.bbox[1], sheet)
            and headers and all(len(row) == len(TABLE_HEADER) for row in headers)
            and same_columns(sheet.spec_columns, column_positions(table))
            and not looks_like_header(rows[0])
        ):
            start = 0
            sheet.issues.append(f"Page {number}, table 1: kept headerless specification continuation; verify")
        else:
            columns = len(rows[0]) if rows else 0
            issue = "expected specification header" if columns == 3 else f"expected 3 columns, found {columns}"
            sheet.issues.append(f"Page {number}, table {table_number}: {issue}; table excluded")
            continue

        ends_with_specs = True
        sheet.spec_columns = column_positions(table)
        spec_table_top = min(spec_table_top, table.bbox[1])
        first_data_row = True
        for row_number, values in enumerate(rows[start:], start + 1):
            location = f"Page {number}, table {table_number}, row {row_number}"
            if len(values) != len(TABLE_HEADER):
                sheet.issues.append(f"{location}: expected 3 columns, found {len(values)}")
                continue

            if headers[row_number - 1] == TABLE_HEADER:
                continue
            spec_type, attribute, value = values
            is_first, first_data_row = first_data_row, False
            value = check_footnote(page, table.rows[row_number - 1].cells[2], value, location, sheet)

            # Row split across a page break: only the value continues on the next page.
            if (number > 1 and table_number == 1 and is_first and not spec_type and not attribute
                    and value and sheet.specs and sheet.specs[-1].page == number - 1):
                previous = sheet.specs.pop()
                sheet.specs.append(replace(previous, value=f"{previous.value} {value}".strip()))
                sheet.issues.append(f"{location}: value joined to {previous.attribute!r} "
                                    f"from page {previous.page}; verify")
                continue

            # Merged Spec type cell: only the first row of the group carries the text.
            if not spec_type and attribute and sheet.specs and sheet.specs[-1].spec_type:
                spec_type = sheet.specs[-1].spec_type
                sheet.issues.append(f"{location}: blank spec type, filled down as {spec_type!r}; verify")

            blank_columns = [column for column, cell in zip(TABLE_HEADER, (spec_type, attribute, value))
                             if not cell]
            if blank_columns:
                sheet.issues.append(f"{location}: blank {', '.join(blank_columns)}")
            if len(value) > EXCEL_TEXT_LIMIT:
                sheet.issues.append(f"{location}: {attribute!r} exceeds Excel cell limit; see datasheets.txt")
            sheet.specs.append(Spec(number, spec_type, attribute, value, table.rows[row_number - 1].bbox[1]))
    return spec_table_top, ends_with_specs


def compare_specs(sheet):
    by_attribute = defaultdict(list)
    for spec in sheet.specs:
        if spec.attribute:
            by_attribute[spec.attribute.casefold()].append(spec)

    for specs in by_attribute.values():
        attribute = specs[0].attribute
        by_value = defaultdict(list)
        for spec in specs:
            by_value[spec.value].append(f"{spec.spec_type or 'type unspecified'}, p. {spec.page}")

        if len(specs) > 1:
            kind = "conflicting values" if len(by_value) > 1 else "identical value repeated"
            if 1 < len(by_value) < len(specs):
                kind += " and identical repeats"
            locations = "; ".join(dict.fromkeys(
                location for refs in by_value.values() for location in refs
            ))
            sheet.issues.append(f"Duplicate attribute {attribute!r}: {kind} ({locations})")

        if len(by_value) == 1:
            sheet.comparison[attribute] = specs[0].value
        else:
            sheet.comparison[attribute] = "\n".join(
                f"{value or '(blank)'} [{'; '.join(dict.fromkeys(refs))}]"
                for value, refs in by_value.items()
            )
            if len(sheet.comparison[attribute]) > EXCEL_TEXT_LIMIT:
                sheet.issues.append(f"Comparison: {attribute!r} exceeds Excel cell limit; see datasheets.txt")


def read_datasheet(path):
    sheet = Datasheet(filename=path.name, product=path.stem)
    try:
        with pdfplumber.open(path) as pdf:
            previous_page_ended_with_specs = False
            for number, page in enumerate(pdf.pages, 1):
                try:
                    raw_text = page.extract_text(layout=True) or ""
                except Exception as error:
                    raw_text = ""
                    sheet.issues.append(f"Page {number}: text extraction failed ({error})")
                else:
                    if not raw_text.strip():
                        sheet.issues.append(f"Page {number}: no text layer found")
                sheet.pages.append((number, raw_text))

                table_top = page.height
                try:
                    table_top, previous_page_ended_with_specs = read_tables(
                        page, number, sheet, previous_page_ended_with_specs,
                    )
                except Exception as error:
                    previous_page_ended_with_specs = False
                    sheet.issues.append(f"Page {number}: table extraction failed ({error})")
                if number == 1:
                    try:
                        sheet.product = product_title(page, table_top, sheet)
                    except Exception as error:
                        sheet.issues.append(f"Page 1: product title unavailable, used filename ({error})")
    except Exception as error:
        sheet.issues.append(f"Could not read PDF ({error})")

    if not sheet.specs and not sheet.issues:
        sheet.issues.append("No specification rows found")
    compare_specs(sheet)
    return sheet


def excel_value(value):
    return LONG_VALUE_NOTICE if isinstance(value, str) and len(value) > EXCEL_TEXT_LIMIT else value


def pdf_link(pdf_folder, output_dir, filename):
    """Link from the workbook's folder to a PDF, relative where possible."""
    target = (pdf_folder / filename).resolve()
    try:
        return Path(os.path.relpath(target, output_dir.resolve())).as_posix()
    except ValueError:  # Windows: PDFs are on a different drive
        return target.as_posix()


def use_forward_slashes(path):
    """Normalize file links and keep PDF fragments in the external URI."""
    fixed = path.with_name(path.name + ".tmp")
    with ZipFile(path) as source, ZipFile(fixed, "w", ZIP_DEFLATED) as target:
        comparison = "xl/worksheets/sheet3.xml"
        fragments = {}

        def collect_fragment(match):
            fragments[match[2]] = match[3]
            return match[1]

        # XlsxWriter puts file fragments in the worksheet's location attribute.
        # PDF viewers need those parameters in the external URI instead.
        comparison_xml = re.sub(
            rb'(<hyperlink\b[^>]* r:id="(rId\d+)") location="(page=[^"<>]+)"',
            collect_fragment, source.read(comparison),
        )
        for item in source.infolist():
            data = comparison_xml if item.filename == comparison else source.read(item)
            if item.filename.startswith("xl/worksheets/_rels/"):
                data = re.sub(rb'Target="[^"]*"', lambda match: match[0].replace(b"\\", b"/"), data)
                if item.filename == "xl/worksheets/_rels/sheet3.xml.rels":
                    data = re.sub(
                        rb'(<Relationship Id="(rId\d+)"[^>]*? Target="[^"]*)"',
                        lambda match: match[1] + (b"#" + fragments[match[2]] if match[2] in fragments else b"") + b'"',
                        data,
                    )
            target.writestr(item, data)
    fixed.replace(path)


def write_workbook(path, sheets, pdf_folder=None, output_dir=None):
    options = {"strings_to_formulas": False, "strings_to_urls": False, "strings_to_numbers": False}
    with xlsxwriter.Workbook(path, options) as workbook:
        header_format = workbook.add_format({"bold": True, "bg_color": "#DCEAF6"})
        comparison_header = workbook.add_format({"bold": True, "bg_color": "#DCEAF6", "text_wrap": True,
                                                 "valign": "vcenter"})
        priority_colors = {
            "Must-have": ("#FFE09A", "#7A3D00"),
            "Shortlist": ("#DCECFB", "#174B91"),
            "Lookup": ("#E8ECF1", "#485569"),
        }
        priority_headers = {
            role: workbook.add_format({"bold": True, "bg_color": fill, "font_color": ink,
                                       "text_wrap": True, "valign": "vcenter"})
            for role, (fill, ink) in priority_colors.items()
        }
        legend_labels = {role: workbook.add_format({"bold": True, "font_color": ink})
                         for role, (_, ink) in priority_colors.items()}
        legend_format = workbook.add_format({"bg_color": "#F3F6F9", "text_wrap": True,
                                             "valign": "vcenter", "indent": 1})
        group_formats = [workbook.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": color,
                                             "valign": "vcenter", "indent": 1})
                         for color in ("#17324A", "#17645E")]
        wrap_format = workbook.add_format({"text_wrap": True, "valign": "top"})
        attribute_keys = tuple(attribute.casefold() for attribute in COMPARISON_ATTRIBUTES)
        all_rows = [
            (sheet.filename, sheet.product, spec.page, spec.spec_type, spec.attribute, excel_value(spec.value))
            for sheet in sheets for spec in sheet.specs
        ]
        comparison_rows = []
        comparison_sources = []
        first_source_row = 2
        for sheet in sheets:
            values = {attribute.casefold(): excel_value(value) for attribute, value in sheet.comparison.items()}
            if values.get("poe", "").casefold() == "yes":
                # shortcut: recognize the supplied wording; add patterns for other layouts after source review.
                for page, text in sheet.pages:
                    if re.search(r"\bPoE\s+opt(?:ional)?\b", text, re.IGNORECASE):
                        values["poe"] += f" (optional, p. {page})"
                        break
            comparison_rows.append((sheet.filename, sheet.product, *(values.get(key) for key in attribute_keys)))
            sources = defaultdict(list)
            for source_row, spec in enumerate(sheet.specs, first_source_row):
                sources[spec.attribute.casefold()].append((source_row, spec))
            comparison_sources.append(sources)
            first_source_row += len(sheet.specs)
        summary_rows = [
            (sheet.filename, len(sheet.specs), "CHECK" if sheet.issues else "OK", "\n".join(sheet.issues))
            for sheet in sheets
        ]
        tables = (
            ("Summary", ("File name", "Row count", "Status", "Issues"), summary_rows, (53, 13, 13, 85), 3),
            ("All specs", ("File name", "Product name", "Page", "Spec type", "Attribute", "Value"),
             all_rows, (53, 36, 9, 18, 40, 72), 5),
            ("Comparison", ("File name", "Product name", *COMPARISON_ATTRIBUTES), comparison_rows, (40, 30), 2),
        )
        for name, headers, rows, widths, wrap_from in tables:
            worksheet = workbook.add_worksheet(name)
            header_row = 0
            if name == "Comparison":
                header_row = 1
                worksheet.activate()
                worksheet.set_zoom(85)
                worksheet.set_row(0, 36)
                worksheet.set_row(1, 33)
                worksheet.merge_range(0, 0, 0, 1, "", legend_format)
                worksheet.write_rich_string(
                    0, 0, "Cabinet priorities · 24 V · 4 PoE cameras · 55 °C\n",
                    legend_labels["Must-have"], "Must-have", "    ",
                    legend_labels["Shortlist"], "Shortlist", "    ",
                    legend_labels["Lookup"], "Lookup", legend_format,
                )
                first_column = 2
                for priority, (label, attributes) in enumerate(COMPARISON_GROUPS, 1):
                    last_column = first_column + len(attributes) - 1
                    worksheet.merge_range(0, first_column, 0, last_column, f"{priority}. {label}",
                                          group_formats[priority % len(group_formats)])
                    first_column = last_column + 1
                worksheet.write_row(header_row, 0, headers[:2], comparison_header)
                for column, attribute in enumerate(headers[2:], 2):
                    role = "Shortlist"
                    if attribute in CABINET_MUST_HAVE:
                        role = "Must-have"
                    elif attribute in CABINET_LOOKUP:
                        role = "Lookup"
                    worksheet.write_string(header_row, column, attribute, priority_headers[role])
            else:
                worksheet.write_row(header_row, 0, headers, header_format)
            worksheet.freeze_panes(header_row + 1, 2 if name == "Comparison" else 0)
            worksheet.autofilter(header_row, 0, header_row + len(rows), len(headers) - 1)
            for column, width in enumerate(widths):
                worksheet.set_column(column, column, width, wrap_format if column >= wrap_from else None)
            if len(headers) > len(widths):
                worksheet.set_column(len(widths), len(headers) - 1, 21, wrap_format)
            for row_index, row in enumerate(rows):
                row_number = header_row + 1 + row_index
                worksheet.write_row(row_number, 0, row)
                if name == "Comparison" and pdf_folder:
                    pdf = quote(pdf_link(pdf_folder, output_dir or path.parent, row[0]), safe="/:")
                    for column, (key, value) in enumerate(zip(attribute_keys, row[2:]), 2):
                        if not value:
                            continue
                        sources = comparison_sources[row_index][key]
                        _, spec = sources[0]
                        fragment = f"page={spec.page}"
                        if spec.top is not None:
                            fragment += f"&zoom=125,0,{max(0, round(spec.top) - 4)}"
                        cells = ", ".join(f"F{source_row} (p. {source.page})" for source_row, source in sources)
                        tip = f"All specs: {cells}"
                        if len(tip) > 255:
                            tip = tip[:252] + "..."
                        worksheet.write_url(row_number, column, f"external:{pdf}#{fragment}",
                                            wrap_format, string=value, tip=tip)
                # "#" would be read as a position inside the file, so leave those as text.
                if pdf_folder and "#" not in row[0]:
                    link = pdf_link(pdf_folder, output_dir or path.parent, row[0])
                    worksheet.write_url(row_number, 0, f"external:{link}", string=row[0])


def write_full_text(path, sheets):
    with path.open("w", encoding="utf-8") as output:
        for sheet in sheets:
            output.write(f"===== {sheet.filename} =====\nProduct: {sheet.product}\n")
            for page, text in sheet.pages:
                output.write(f"\n--- Page {page} ---\n{text.rstrip()}\n")
            for spec in sheet.specs:
                if len(spec.value) > EXCEL_TEXT_LIMIT:
                    output.write(f"\nFull value, page {spec.page}, {spec.spec_type} / {spec.attribute}:\n{spec.value}\n")
            for attribute, value in sheet.comparison.items():
                if len(value) > EXCEL_TEXT_LIMIT and any(
                    spec.attribute.casefold() == attribute.casefold() and spec.value != value for spec in sheet.specs
                ):
                    output.write(f"\nFull comparison value, {attribute}:\n{value}\n")
            if sheet.issues:
                output.write("\nIssues:\n" + "\n".join(sheet.issues) + "\n")
            output.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_folder", type=Path, help="Folder containing the PDFs")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Output folder (default: output)")
    args = parser.parse_args()

    if not args.pdf_folder.is_dir():
        parser.error(f"Not a folder: {args.pdf_folder}")
    paths = sorted(
        (path for path in args.pdf_folder.iterdir() if path.is_file() and path.suffix.lower() == ".pdf"),
        key=lambda path: (path.name.casefold(), path.name),
    )
    if not paths:
        parser.error(f"No PDFs found in {args.pdf_folder}")

    # Each PDF is independent, so read several at once. map() keeps the file order.
    workers = min(4, os.cpu_count() or 1, len(paths))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        sheets = list(pool.map(read_datasheet, paths))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output_dir) as staging:
        workbook_path = Path(staging) / "datasheets.xlsx"
        text_path = Path(staging) / "datasheets.txt"
        write_workbook(workbook_path, sheets, args.pdf_folder, args.output_dir)
        use_forward_slashes(workbook_path)
        write_full_text(text_path, sheets)
        for path in (workbook_path, text_path):
            path.replace(args.output_dir / path.name)

    flagged = sum(bool(sheet.issues) for sheet in sheets)
    row_count = sum(len(sheet.specs) for sheet in sheets)
    print(f"Processed {len(sheets)} PDFs and extracted {row_count} rows. {flagged} file(s) marked CHECK.")
    print(f"Reports saved in {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
