# Rapidflare datasheet catalog

This Python pipeline turns 20 NVIDIA and partner datasheets into a searchable Excel catalog. Every extracted spec includes its source PDF and physical page number. The included [Excel catalog](output/datasheets.xlsx) contains **20 products and 466 spec rows**.

## Run it

Use Python 3.10 or newer. Put the supplied PDFs in a `datasheets/` folder in the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python extract_datasheets.py datasheets
```

The run writes `output/datasheets.xlsx` and `output/datasheets.txt`. To choose another destination, pass `--output-dir /path/to/results`. Start with the **Summary** sheet and investigate each **CHECK** entry before using the corresponding values. The text report preserves page text outside the tables, including product descriptions, and holds any extracted values too long for Excel.

File names in the Excel catalog link to the source PDFs. To use the links, place the PDFs in a `datasheets/` folder in the repository root.

### Run the tests and source check

```sh
python -m pip install pytest openpyxl pypdf reportlab pillow
pytest -q
python check.py /path/to/datasheets output/datasheets.xlsx
```

The real-sample test runs only when `SAMPLE_PDF` is set:

```sh
SAMPLE_PDF=/path/to/Aetina_AIB_MN33_S1_datasheet.pdf pytest -q
```

Expect **35 passed** with the sample set, or **34 passed and 1 skipped** without it.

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

For a factory vision buyer, the attributes that matter most are exact model and platform, system type, cooling, voltage, operating conditions and camera connectivity. The catalog keeps the datasheets' own attribute names rather than merging them, so Ethernet port count and PoE port count stay separate. An Ethernet port may carry data without powering a camera. The Comparison sheet currently lists attributes in the order they appear in the PDFs; ordering them by buyer priority is one of the changes I'd make (see below).

## Which information matters for the agent, and why

I assumed the agent helps a buyer or sales engineer choose hardware for a factory vision system. I picked information by the question it answers.

| Priority | Information | Why the agent needs it | Stated for (of 20) |
| --- | --- | --- | --- |
| 1 | Device type, platform, module family | A bare module and a ready-to-install system are different purchases | Platform and family: 20, device type: 15 |
| 2 | AI performance, power mode, memory | Whether the models can run. Standard and Super mode TOPS must not be mixed | TOPS: 15, memory: 19 |
| 3 | Camera connectivity: Ethernet ports, PoE ports and standard, PoE budget, MIPI, GMSL | Whether the cameras can be connected and powered | Ethernet ports: 5, PoE ports: 4 |
| 4 | Operating temperature and its conditions, cooling, IP rating | Whether it will survive in the cabinet or on the factory floor | Temperature: 6, cooling: 4, IP rating: 2 |
| 5 | Power input and power envelope | Whether the site's supply can run it | Input: 5, envelope: 14 |
| 6 | Lifecycle status | The agent should not recommend an end-of-life product without saying so | 5 (3 of them EOL) |

Weight, certifications, shock and vibration ratings and similar details stay in **All specs** for direct lookup, but they are not the first filters.

A missing value means "not stated", not "No". The agent should say it does not know. Deployment details are sparse: many of the 20 are modules or kits, and only a few datasheets state cooling, power input or port counts.

## Extraction limits

- **Table layout.** The parser expects the supplied bordered, three-column `Spec type | Attribute | Value` tables. A borderless table, a reordered schema, or columns that shift across pages can prevent extraction. The script can recover matching headerless continuations and some merged or split cells. It flags inferred values for review.
- **Scans and prose.** Image-only pages need OCR. Some installation qualifiers appear in the description rather than a table cell and are available in the page text report. A blank catalog cell can mean the document omitted the value or the extractor could not establish it.
- **Where an LLM could help.** For unfamiliar layouts, an LLM could propose mappings from vendor-specific headings to standard attributes and surface conditions buried in prose, such as optional PoE, airflow, or power-mode limits. Those proposals would need to be verified against the exact PDF page before use.

## What I found reviewing the catalog

- The Aetina AIB-MN33-S1 sample contains **31 rows on page 1 and 15 on page 2**. Its **70 TOPS** standard rating and **117 TOPS** Super mode rating appear in separate columns. The wrapped vibration value stays on one row.
- The Vecow EAC-2100 sheet lists **four Ethernet ports and two PoE ports** on page 1. That distinction changes the answer for a buyer who needs to power four cameras directly. The Neousys NRU-120S lists four PoE ports, but its cooling configuration and temperature conditions still need verification before recommending it for a fanless cabinet.
- The **Comparison** sheet has **77 spec columns** across modules, kits, and partner systems. A future version could keep the raw, sourced rows and add a smaller buyer-facing comparison with an explicit device type, numeric ranges, separate units, and columns for relevant operating modes and conditions. I would order the columns by buyer priority and distinguish a published negative from an unverified or inapplicable field.

The final bundle passed **35 pytest tests**, including the real Aetina sample. An independent pypdf check could locate all **466 exported rows** in the text of their recorded pages. That check verifies that exported text is present. Expected row counts and source spot checks help detect missing rows or a table included by mistake.
