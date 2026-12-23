# Rapidflare datasheet catalog

This Python pipeline turns 20 NVIDIA and partner datasheets into a searchable Excel catalog. Every extracted spec includes its source PDF and physical page number. The included [Excel catalog](output/datasheets.xlsx) contains **20 products and 466 spec rows**.

## Run it

Use Python 3.10 or newer. Put the supplied PDFs in a local folder and pass that folder to the script.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python extract_datasheets.py /path/to/datasheets
```

The run writes `output/datasheets.xlsx` and `output/datasheets.txt`. To choose another destination, pass `--output-dir /path/to/results`. Start with the **Summary** sheet and investigate each **CHECK** entry before using the corresponding values. The text report preserves page text outside the tables, including product descriptions, and holds any extracted values too long for Excel.

## Workflow

```mermaid
flowchart LR
    A["Folder of datasheet PDFs"] --> B["Python reads each page with pdfplumber"]
    B --> C["Extract spec tables and source page numbers"]
    B --> D["Write full page text report"]
    C --> E["Check table shape, continuations, and duplicates"]
    E --> F["Write Summary, All specs, and Comparison to Excel"]
    F --> G["Review row counts and check specs against PDFs"]
    G --> H["Use the reviewed catalog for product comparison and agent answers"]
```

The PDF-to-Excel pipeline uses deterministic rules and makes no LLM or other AI model calls. A corrupt file gets its own CHECK entry and the batch keeps going.

## Catalog format and why I chose it

| Sheet | What it contains | Why it exists |
| --- | --- | --- |
| **Summary** | One row per PDF with row count, status, and issues. | A reviewer can reconcile the batch and locate files that need attention. |
| **All specs** | One row per spec, with file, product, physical PDF page, spec type, attribute, and value. | A reviewer or agent can trace a claim to the exact document page. Source values stay as text, preserving units, wording, and mode qualifiers. |
| **Comparison** | One row per product PDF and one column per attribute. | A buyer or sales engineer can compare products side by side. Attribute capitalization is grouped for comparison. Conflicting repeats show the values with spec type and page, and identical repeats are recorded in Summary. |

I prioritized exact model and platform, system type, cooling, voltage, operating conditions, and camera connectivity for a factory vision buyer. For example, Ethernet port count and PoE port count are separate because an Ethernet port may carry data without supplying camera power. I kept memory, rated AI performance, and operating mode for compute comparisons. The full spec sheet preserves the rest for lookup questions.

## Extraction limits

- **Table layout.** The parser expects the supplied bordered, three-column `Spec type | Attribute | Value` tables. A borderless table, a reordered schema, or columns that shift across pages can prevent extraction. The script can recover matching headerless continuations and some merged or split cells. It flags inferred values for review.
- **Scans and prose.** Image-only pages need OCR. Some installation qualifiers appear in the description rather than a table cell and are available in the page text report. A blank catalog cell can mean the document omitted the value or the extractor could not establish it.
- **Where an LLM could help.** For unfamiliar layouts, an LLM could propose mappings from vendor-specific headings to standard attributes and surface conditions buried in prose, such as optional PoE, airflow, or power-mode limits. Those proposals would need to be verified against the exact PDF page before use.

## What I found reviewing the catalog

- The Aetina AIB-MN33-S1 sample contains **31 rows on page 1 and 15 on page 2**. Its **70 TOPS** standard rating and **117 TOPS** Super mode rating appear in separate columns. The wrapped vibration value stays on one row.
- The Vecow EAC-2100 sheet lists **four Ethernet ports and two PoE ports** on page 1. That distinction changes the answer for a buyer who needs to power four cameras directly. The Neousys NRU-120S lists four PoE ports, but its cooling configuration and temperature conditions still need verification before recommending it for a fanless cabinet.
- The **Comparison** sheet has **77 spec columns** across modules, kits, and partner systems. A future version could keep the raw, sourced rows and add a smaller buyer-facing comparison with an explicit device type, numeric ranges, separate units, and columns for relevant operating modes and conditions. It would also distinguish a published negative from an unverified or inapplicable field.

The final bundle passed **34 pytest tests**, including the real Aetina sample. An independent pypdf check could locate all **466 exported rows** in the text of their recorded pages. That check verifies that exported text is present. Expected row counts and source spot checks help detect missing rows or a table included by mistake.
