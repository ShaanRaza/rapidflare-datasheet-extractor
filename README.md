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

The catalog is one Excel file with three sheets, and each sheet answers a different question.

| Sheet | What it contains | Question it answers |
| --- | --- | --- |
| **Summary** | One row per PDF: row count, status and issues | Did the run work, and which files need checking? |
| **All specs** | One row per spec: file, product, page, spec type, attribute and value | Where did this fact come from? |
| **Comparison** | One row per product and one column per attribute | Which product suits the buyer? |

I chose this so that a fact can be traced to its page and products can still be compared. Values stay as text, so the script does not change `8 GB` or `-25 °C`.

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

**Where it fell short**

- **Optional features:** the Seeed reComputer Industrial J2012 table says PoE `Yes`, but its description says `PoE opt` (optional). Specs come only from tables, so "optional" was lost. The order configuration should be confirmed before promising PoE.
- **Device type:** 5 partner products (Aetina, AI Blox, Neousys, Seeed Studio and Vecow) do not state it in their tables.

**What would break with a different layout**

| If a new datasheet... | Then... |
| --- | --- |
| Has tables without borders | The script may not find them |
| Uses different or reordered columns | The table may be skipped |
| Is a scanned image | There is no text to read without OCR |
| Uses one name for two different specs | Both land in one column |

For example (made-up values), `Max Temp` of `80 °C` under `Thermal` and `70 °C` under `Environmental` share one Comparison cell, showing both with spec type and page. The file is marked CHECK, and **All specs** keeps both rows.

**Where an LLM would have helped**

An LLM could map unfamiliar headings (`RAM` to `Memory`), spot words such as "optional" in a description and suggest a missing device type, quoting the sentence it relied on. For example, the Aetina description calls it a carrier board plus Jetson Orin NX platform. It would only suggest: a person checks each suggestion against the PDF, then the manufacturer's page or an engineer. The Neousys NRU-120S description only lists test references, so it could not settle that product's type.

## What did you notice when you reviewed your own catalog, and what would you change about how it is structured?

The data is traceable, but the comparison is hard to read. These changes are ideas that I have not built yet.

| What I noticed | What I would change |
| --- | --- |
| Only about 30% of the cells in 77 comparison columns are filled | Split by `Device Type`: modules and kits (15 products, 29 columns, 55% filled) and no stated type (5 products, 61 columns, 74% filled) |
| Specs with the same name share a column | Name columns like `Thermal / Max Temp` |
| Numbers are stored with units, so sorting and filtering are unreliable | Store `8` and `GB` separately |
| A blank could be read as "No" | Write "Not stated" |
| Columns follow the order found in the PDFs | Order them by buyer priority |

Details worth keeping in view:

- The Aetina AIB-MN33-S1 gives **31 rows on page 1 and 15 on page 2**, with **70 TOPS** (standard) and **117 TOPS** (Super mode) in separate columns.
- The Vecow EAC-2100 has **four Ethernet ports but only two PoE ports**, which matters to a buyer powering four cameras.
- The Neousys NRU-120S has four PoE ports, but its cooling and temperature conditions need checking before recommending it for a fanless cabinet.

The final bundle passed **35 pytest tests**, including the real Aetina sample. An independent pypdf check could locate all **466 exported rows** in the text of their recorded pages. That check verifies that exported text is present. Expected row counts and source spot checks help detect missing rows or a table included by mistake.
