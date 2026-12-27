# Rapidflare datasheet catalog

This Python pipeline turns 20 NVIDIA and partner datasheets into a searchable Excel catalog. Every extracted spec includes its source PDF and physical page number. The included [Excel catalog](output/datasheets.xlsx) contains **20 products and 466 spec rows**.

## Run it

Install Git and Python 3.10 or newer. The clone includes the source PDFs in `docs/datasheets/`.

### macOS and Linux

```sh
git clone https://github.com/ShaanRaza/rapidflare-datasheet-extractor
cd rapidflare-datasheet-extractor
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python extract_datasheets.py docs/datasheets --output-dir check-output
```

### Windows PowerShell

```powershell
git clone https://github.com/ShaanRaza/rapidflare-datasheet-extractor
cd rapidflare-datasheet-extractor
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe extract_datasheets.py docs/datasheets --output-dir check-output
```

You can pass any other folder of PDFs in place of `docs/datasheets`. The run writes `check-output/datasheets.xlsx` and `check-output/datasheets.txt`, so the committed `output/datasheets.xlsx` is preserved. Start with the **Summary** sheet and investigate each **CHECK** entry before using the corresponding values. The text report preserves page text outside the tables, including product descriptions, and holds any extracted values too long for Excel.

File names in the newly generated Excel catalog link to the source PDFs in `docs/datasheets/` when you use the commands above. The committed workbook's file links still point to the original `datasheets/` location.

Each populated Comparison spec links to its PDF with the page and table-row position in the link. The hyperlink tooltip identifies the exact value cell in All specs. If multiple source rows contribute to one Comparison cell, the link opens the first and the tooltip lists the source cells. Excel and the PDF viewer must honor the PDF page and zoom parameters for the row jump to work.

### Run the tests and source check

Run these from the same clone after generating the workbook. Setting `SAMPLE_PDF` includes the real Aetina datasheet test.

**macOS and Linux**

```sh
./.venv/bin/python -m pip install pytest openpyxl pypdf reportlab pillow
SAMPLE_PDF=docs/datasheets/Aetina_AIB_MN33_S1_datasheet.pdf ./.venv/bin/python -m pytest -q
./.venv/bin/python tests/check.py docs/datasheets check-output/datasheets.xlsx
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install pytest openpyxl pypdf reportlab pillow
$env:SAMPLE_PDF = 'docs/datasheets/Aetina_AIB_MN33_S1_datasheet.pdf'
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:SAMPLE_PDF
.\.venv\Scripts\python.exe tests/check.py docs/datasheets check-output/datasheets.xlsx
```

Expect **36 passed** with the sample set, or **35 passed and 1 skipped** without it.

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

### End-to-end runtime with the focused Comparison

I alternated 16 timed runs per version after warming up both versions on the same Mac. Each timed command read the same 20 PDFs and wrote the Excel workbook and full-text report. Both versions extracted 466 specs.

| Version | Comparison attributes | Median runtime | Middle 50% of runs |
| --- | ---: | ---: | ---: |
| Earlier | 77 | 0.415 s | 0.412–0.418 s |
| Focused | 35 | 0.415 s | 0.413–0.417 s |

The runtime difference was within normal run-to-run variation. The benchmark workbook shrank from 31,701 to 30,511 bytes, about 4%.

## What is the catalog format you designed, and why did you choose it?

The catalog is one Excel file with three sheets, and each sheet answers a different question.

| Sheet | What it contains | Question it answers |
| --- | --- | --- |
| **Summary** | One row per PDF: row count, status and issues | Did the run work, and which files need checking? |
| **All specs** | 466 source rows covering 77 distinct, case-insensitively counted attributes, with file, product, page, spec type and original value | Where did this fact come from? |
| **Comparison** | 20 product rows and 37 columns: File name, Product name, and 35 selected attributes in buyer priority order | Which product suits the buyer? |

Comparison puts the fields that drive a buying decision together so buyers can screen products without scrolling through lookup-only attributes. All specs retains the full source record. Values stay as text, including units, performance basis, operating modes, and conditions.

The numbered band at the top of Comparison shows the seven field groups in priority order. The field names and filters are on the next row. Both header rows and the product reference columns stay visible while scrolling.

The cabinet legend marks amber **Must-have** fields for screening, blue **Shortlist** fields for comparing eligible products, and gray **Lookup** fields for specific follow-up questions. These roles apply to the 24 V, four-camera, 55 °C cabinet example. A blank must-have field needs verification before a product can qualify.

## Which information matters for the agent, and why

I chose the fields around a factory vision buyer who needs a complete fanless Jetson system for a 24 V cabinet, four directly powered Ethernet cameras, and operation at 55 °C.

| Priority | Information | Why the agent needs it | Stated for (of 20) |
| --- | --- | --- | --- |
| 1 | Device type, platform, module family | A bare module and a ready-to-install system are different purchases | Platform and family: 20, device type: 15 |
| 2 | AI performance, performance basis, power mode, memory | Establish a compute shortlist with separate standard and Super mode ratings | Standard TOPS: 15, Super mode TOPS: 5, memory: 19 |
| 3 | Camera connectivity: Ethernet ports, PoE ports and standard, PoE budget, MIPI, GMSL | Whether the cameras can be connected and powered | Ethernet ports: 5, PoE ports: 4 |
| 4 | System operating conditions, module thermal limits, cooling, IP rating | Screen the intended installation and check the separate thermal limits that apply to modules | System operating temperature: 6, cooling: 4, IP rating: 2 |
| 5 | Power input, consumption, and power envelope | Check the DC supply voltage and the separate power requirements in watts | Input: 5, envelope: 14 |
| 6 | SDK support and lifecycle status | Check software compatibility and whether the product is suitable for a new order | SDK: 3, lifecycle: 5 (3 EOL) |
| 7 | Form factor, dimensions, mounting type | Check that the hardware fits in the enclosure and can be mounted as required | Form factor: 12, dimensions: 6, mounting: 3 |

Weight, certifications, shock, vibration, and CUDA core count stay in **All specs** for direct lookup.

A blank cell means the catalog has no extracted value for that field. Five partner products have a blank Device Type. Deployment details such as cooling, power input, and port counts are documented for only a few products.

### How the LLM should use the workbook

1. **Shortlist in Comparison.** Use the 35 selected attributes to screen the 20 products. Start with the buyer’s must-haves, then rank products that pass using the relevant shortlist fields. For the cabinet example, check device type and Jetson platform, 24 V input, cooling and temperature conditions, and the PoE port count, standard, and power budget. A blank or a conditional value that does not cover the requested setup leaves that requirement unverified. Surface it as a follow-up before calling the product a match.
2. **Look up details in All specs.** Match the shortlisted product by product name and filename. Search all 77 distinct attributes for the buyer’s follow-up question, including details such as CUDA core count, storage, certifications, and vibration. If the catalog has no verified value for the question, say what is missing.
3. **Cite the source for each spec.** Use the filename and physical PDF page from the exact All specs row that supports the claim. Keep the unit, performance mode, and operating conditions with the value. When Comparison includes a qualification from PDF prose, such as Seeed’s optional PoE, carry it into the answer and cite the page that states it.

### What the cabinet screen returned

The 20 supplied datasheets establish **no confirmed match**. Neousys is the only product with four documented PoE ports. Its sheet leaves the required fanless configuration at 55 °C and the total PoE budget open.

| Candidate | What the supplied datasheet establishes |
| --- | --- |
| Neousys NRU-120S | Four PoE ports and 8–35 V input. Cooling is listed as `Fan/Fanless` and the 70 °C maximum depends on power mode and installed peripherals. The sheet lists JetPack 4.4 and end-of-life status. `Neousys_NRU_120S_datasheet.pdf`, pp. 1–2. |
| Vecow EAC-2100 | Fanless with 9–50 V input. It has four Ethernet ports, two PoE ports, and four GMSL camera inputs. The device falls short of four directly powered Ethernet cameras. `Vecow_EAC_2100_datasheet.pdf`, p. 1. |
| Aetina AIB-MN33-S1 | Described as a carrier board plus Jetson platform, with 12–24 V input, 78 W maximum consumption, and two PoE ports. `Aetina_AIB_MN33_S1_datasheet.pdf`, p. 1. |
| Seeed reComputer Industrial J2012 | Fanless with 12–24 V input and one optional PoE port. Its 60 °C maximum requires airflow. `Seeed_Studio_reComputer_Industrial_J2012_datasheet.pdf`, p. 1. |
| AI Blox MX1010-1 | Fanless with 12–24 V input and one Ethernet port. The table indicates PoE support and leaves the PoE port count unstated. `AI_Blox_Blox_MX1010_1_datasheet.pdf`, p. 1. |

The same distinctions matter when configuring a shortlist. Jetson Orin NX 16GB lists 100 TOPS with a 10–25 W power envelope and 157 TOPS in Super mode with a 10–40 W envelope. Its 105 °C junction limit applies to the module. Jetson AGX Thor T5000 also publishes FP4 TFLOPS, which has its own column. These ratings guide a shortlist. Application throughput requires a workload benchmark. `NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf`, p. 1. `NVIDIA_Jetson_AGX_Thor_T5000_datasheet.pdf`, p. 1.

## Where did the extraction fall short?

- **Optional features**. The Seeed reComputer Industrial J2012 table says PoE `Yes`, and the description on page 1 says `PoE opt`. Comparison shows `Yes (optional, p. 1)` and All specs retains `Yes` from the table. The qualification rule recognizes the supplied wording. Other wording may require source review.
- **Device type:** 5 partner products (Aetina, AI Blox, Neousys, Seeed Studio and Vecow) do not state it in their tables.

## What would break with a different datasheet layout?

| If a new datasheet... | Then... |
| --- | --- |
| Has tables without borders | The script may not find them |
| Uses different or reordered columns | The table may be skipped |
| Is a scanned image | There is no text to read without OCR |
| Uses one selected label for two different specs | The Comparison cell shows both values |

If two rows give different values for a selected attribute such as `Max Operating Temp (device)`, Comparison shows both values with their spec types and pages. The file is marked CHECK and All specs keeps both rows.

## Where would an LLM have helped?

An LLM could map unfamiliar headings (`RAM` to `Memory`), spot words such as "optional" in a description and suggest a missing device type, quoting the sentence it relied on. For example, the Aetina description calls it a carrier board plus Jetson Orin NX platform. It would only suggest: a person checks each suggestion against the PDF, then the manufacturer's page or an engineer. The Neousys NRU-120S description only lists test references, so it could not settle that product's type.

## What did you notice when you reviewed your own catalog, and what would you change about how it is structured?

The focused Comparison has **237 populated cells out of 700** across its 35 specification columns and 20 product rows. Separate module and system fields make the relevant limits easier to find. A future numeric filter could index values and units separately while retaining the source strings for citation.

Details worth keeping in view:

- The Aetina AIB-MN33-S1 gives **31 rows on page 1 and 15 on page 2**, with **70 TOPS** (standard) and **117 TOPS** (Super mode) in separate columns.
- Similar names can hide distinct SKUs. The IGX T5000 datasheet gives separate part numbers for IGX T5000 and Jetson T5000 on page 1. The product name and filename identify the catalog row.
- Physical fit can require checking a second page. Vecow lists its dimensions and wall-mount and DIN-rail options on page 2.

The final bundle passed **36 pytest tests**, including the real Aetina sample and a regression test for Comparison column selection and order. An independent pypdf check found all **466 exported rows** on their recorded pages. The 20 Summary rows and all All specs cells also matched the previous workbook.

## Demo Pack

The Sales Demo Pack is submitted separately. It includes the five recorded ChatGPT answers and links to the [generated Excel catalog](output/datasheets.xlsx).
