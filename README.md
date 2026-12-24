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

File names in the Excel catalog link to the source PDFs. The links work when the PDFs are in the `datasheets/` folder.

### Run the tests and source check

```sh
python -m pip install pytest openpyxl pypdf reportlab pillow
pytest -q
python check.py datasheets output/datasheets.xlsx
```

The real-sample test runs only when `SAMPLE_PDF` is set:

```sh
SAMPLE_PDF=/path/to/Aetina_AIB_MN33_S1_datasheet.pdf pytest -q
```

Expect **35 passed** with the sample set, or **34 passed and 1 skipped** without it.

## Workflow

```mermaid
flowchart TD
    A["Folder of datasheet PDFs"] --> B{"Folder has PDFs?"}
    B -- No --> X["Stop with an error"]
    B -- Yes --> C["Read up to 4 PDFs in parallel with pdfplumber"]
    C --> D["Extract spec rows, page numbers and page text"]
    D --> E{"Problems or duplicates in this PDF?"}
    E -- Yes --> F["Mark the file CHECK"]
    E -- No --> G["Mark the file OK"]
    F --> H["Write Excel catalog and text report"]
    G --> H
    H --> I["Manual review against the PDFs"]
```

The PDF-to-Excel pipeline uses deterministic rules and makes no LLM or other AI model calls. A corrupt file gets its own CHECK entry and the batch keeps going.

Each PDF is independent, so separate worker processes read and check up to 4 at once, limited by the CPU cores and the number of files. The Excel catalog and text report are written only after every PDF has been read, and results stay in file name order.

### Why processes and not threads

I compared three ways of reading the 20 datasheets, with three runs of each:

| Method | Time to read all 20 PDFs | Results |
| --- | --- | --- |
| One at a time | about 0.80 s | Baseline |
| 2 threads | 0.90 s | Same as baseline |
| 2 processes | 0.51 s | Same as baseline |

These timings cover reading only, not writing the output files, and were measured on a 2-core Linux machine, so other computers will differ. PDF parsing here is CPU-bound, and in standard Python the Global Interpreter Lock lets only one thread run Python code at a time, so threads did not help. Processes can run on separate cores, which is why the script uses them. Threads would suit work that mostly waits, such as downloading files or calling an API.

## What is the catalog format you designed, and why did you choose it?

**In plain words**

The catalog is one Excel file with three sheets, and each sheet answers a different question.

| Sheet | Question it answers |
| --- | --- |
| **Summary** | Did the run work, and which files need checking? |
| **All specs** | Where did this fact come from? |
| **Comparison** | Which product suits the buyer? |

I chose this so that a fact can be traced to its page and products can still be compared. Values stay as text, so the script does not change `8 GB` or `-25 °C`.

**Details**

| Sheet | What it contains | Why it exists |
| --- | --- | --- |
| **Summary** | One row per PDF with row count, status, and issues. | A reviewer can reconcile the batch and locate files that need attention. |
| **All specs** | One row per spec, with file, product, physical PDF page, spec type, attribute, and value. | A reviewer or agent can trace a claim to the exact document page. Source values stay as text, preserving units, wording, and mode qualifiers. |
| **Comparison** | One row per product PDF and one column per attribute. | A buyer or sales engineer can compare products side by side. Attribute capitalization is grouped for comparison. Conflicting repeats show the values with spec type and page, and identical repeats are recorded in Summary. |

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

## Where did your extraction fall short, what would break if the datasheets came in a different layout, and where would an LLM have helped?

**In plain words**

My rules work for this datasheet layout. Where it fell short:

- **Optional features:** Seeed's table says PoE `Yes`, but its description says optional. Specs come only from tables, so "optional" was lost.
- **Device type:** 5 partner products do not state it in their tables.

What would break with a new datasheet:

| If a new datasheet... | Then... |
| --- | --- |
| Has tables without borders | The script may not find them |
| Uses different or reordered columns | The table may be skipped |
| Is a scanned image | There is no text to read |
| Uses one name for two different specs | Both land in one column |

An LLM would help with language and variety, for example seeing that `RAM` and `Memory` mean the same thing, or spotting "optional" in a sentence. It would only suggest; a person checks each suggestion against the PDF.

**Details**

- **Table layout.** The parser expects the supplied bordered, three-column `Spec type | Attribute | Value` tables. A borderless table, a reordered schema, or columns that shift across pages can prevent extraction. The script can recover matching headerless continuations and some merged or split cells. It flags inferred values for review.
- **Scans and prose.** Image-only pages need OCR. Some installation qualifiers appear in the description rather than a table cell and are available in the page text report. A blank catalog cell can mean the document omitted the value or the extractor could not establish it.
- **Comparison columns use only the attribute name.** `Spec type` is not part of the column, so two different specs that share a name, such as a `Max Temp` under both `Thermal` and `Environmental`, land in one column. Neither value is lost: identical values are noted in Summary, and different values are shown with spec type and page and marked CHECK. Columns named by both, such as `Thermal / Max Temp`, would be safer for more varied datasheets.

  For example (made-up values, not from the 20 datasheets), one PDF has these rows:

  | Page | Spec type | Attribute | Value |
  | --- | --- | --- | --- |
  | 1 | Thermal | Max Temp | 80 °C |
  | 2 | Environmental | Max Temp | 70 °C |

  The **Comparison** sheet has a single `Max Temp` column, so both go into one cell:

  | Product | Max Temp |
  | --- | --- |
  | Product A | 80 °C [Thermal, p. 1]<br>70 °C [Environmental, p. 2] |

  The file is marked CHECK, and **All specs** keeps both rows. A person has to decide whether these are the same limit or two different ones.

- **The Comparison sheet is sparse.** It has 77 columns for 20 products, and only about 30% of cells are filled, because modules, kits and partner systems describe different things. A future version could split it by `Device Type`: modules and kits (15 products, 29 columns, 55% filled) and products with no stated type (5 products, 61 columns, 74% filled). This has not been built.
- **Device type is missing for the 5 partner products** (Aetina, AI Blox, Neousys, Seeed Studio and Vecow), so the catalog alone does not say what kind of product each one is. This is where an LLM or a person is needed:
  - An LLM could read the datasheet's description, suggest a device type and quote the sentence it relied on. For example, the Aetina datasheet has no `Device Type` row, but its description calls it a carrier board plus Jetson Orin NX platform.
  - A person should confirm the suggestion. If the PDF is unclear, they should check the manufacturer's product page, then ask an engineer or the vendor.
  - The source of the answer should be recorded. An unconfirmed type should stay "Not stated" instead of being guessed.
- **Where an LLM could help.** For unfamiliar layouts, an LLM could propose mappings from vendor-specific headings to standard attributes and surface conditions buried in prose, such as optional PoE, airflow, or power-mode limits. Those proposals would need to be verified against the exact PDF page before use.

## What did you notice when you reviewed your own catalog, and what would you change about how it is structured?

**In plain words**

The data is traceable, but the comparison is hard to read. These changes are ideas that I have not built yet.

| What I noticed | What it means | What I would change |
| --- | --- | --- |
| Sparse comparison | About 70% of cells are blank | Split modules and kits from the other products |
| Shared columns | Same name, possibly different meaning | Name columns like `Thermal / Max Temp` |
| Numbers stored with units | `8 GB` is text, so sorting and filtering are unreliable | Store `8` and `GB` separately |
| Unclear blanks | A blank could be read as "No" | Write "Not stated" |

**Details**

- The Aetina AIB-MN33-S1 sample contains **31 rows on page 1 and 15 on page 2**. Its **70 TOPS** standard rating and **117 TOPS** Super mode rating appear in separate columns. The wrapped vibration value stays on one row.
- The Vecow EAC-2100 sheet lists **four Ethernet ports and two PoE ports** on page 1. That distinction changes the answer for a buyer who needs to power four cameras directly. The Neousys NRU-120S lists four PoE ports, but its cooling configuration and temperature conditions still need verification before recommending it for a fanless cabinet.
- The **Comparison** sheet has **77 spec columns** across modules, kits, and partner systems. A future version could keep the raw, sourced rows and add a smaller buyer-facing comparison with an explicit device type, numeric ranges, separate units, and columns for relevant operating modes and conditions. I would order the columns by buyer priority and distinguish a published negative from an unverified or inapplicable field.
- **Optional PoE is lost in the Seeed reComputer Industrial J2012 entry.** The table says PoE `Yes` (1 port, 802.3af), but the description above the table says `PoE opt`, meaning optional. The extractor takes specs from tables only, so the catalog does not carry that condition. An agent should not promise PoE from the catalog alone; the order configuration should be confirmed with Seeed or an engineer.
- **A description does not always identify the product.** Among the 5 partner products with no `Device Type`, the Neousys NRU-120S description only lists compliance and environmental test references. An LLM reading that description could not determine the product type, so a person would need to check the manufacturer's page or ask an engineer.

The final bundle passed **35 pytest tests**, including the real Aetina sample. An independent pypdf check could locate all **466 exported rows** in the text of their recorded pages. That check verifies that exported text is present. Expected row counts and source spot checks help detect missing rows or a table included by mistake.
