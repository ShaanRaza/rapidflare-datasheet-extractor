"""Independent check of the All specs sheet against the PDFs, using pypdf.

Usage: python tests/check.py <pdf_folder> <datasheets.xlsx>
Writes review.csv: rows whose spec type + attribute + value could not be found,
together with the page text, ready for a human (or LLM) to judge.
It checks that extracted rows exist in the PDF. It cannot find missed rows.
"""
import csv
import sys
import unicodedata
from pathlib import Path

import openpyxl
from pypdf import PdfReader


def squash(text):
    return "".join(unicodedata.normalize("NFKC", str(text or "")).split())


def main(folder, workbook):
    cache, failed, total = {}, [], 0
    sheet = openpyxl.load_workbook(workbook, read_only=True)["All specs"]
    for name, _, page, spec_type, attribute, value in list(sheet.values)[1:]:
        total += 1
        if name not in cache:
            cache[name] = [p.extract_text() or "" for p in PdfReader(Path(folder) / name).pages]
        text = cache[name][int(page) - 1]
        if squash(spec_type) + squash(attribute) + squash(value) not in squash(text):
            failed.append([name, page, spec_type, attribute, value, text])
    with open("review.csv", "w", newline="", encoding="utf-8-sig") as out:
        writer = csv.writer(out)
        writer.writerow(["file", "page", "spec_type", "attribute", "value", "page_text"])
        writer.writerows(failed)
    print(f"{total - len(failed)}/{total} rows confirmed; {len(failed)} to review in review.csv")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
