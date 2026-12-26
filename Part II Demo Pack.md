# NVIDIA Marketplace · Part II Demo Pack

Pre-call brief for the Director of Applications Engineering and Sales

[Excel catalog pinned at commit `1ef2dcb`](https://github.com/ShaanRaza/rapidflare-datasheet-extractor/blob/1ef2dcb9c70706ae996cf7d10186d18b3847a11f/output/datasheets.xlsx) · 20 products · 466 sourced specs

## Buyer use cases

- **Factory cabinet shortlist.** A buyer needs a complete fanless Jetson system that accepts 24 V DC, directly powers four PoE cameras, and can operate at 55 °C. Start here and show what each near-match still needs.
- **Low-power vision prototype.** A Sales engineer needs a Jetson module with at least 8 GB and a published standard module power envelope ending at 15 W. Use the lookup and comparison to show where the ratings and modes come from.
- **Engineering handoff.** A prospect asks for 30 FPS per stream on four concurrent cameras using a custom defect-detection model. Turn the request into a benchmark for Applications Engineering.

## Questions for Sales

- Which camera models, PoE classes and peak watts should we assume? Must all cameras connect directly, or would an external PoE switch be acceptable?
- Is 55 °C the air temperature inside the cabinet? What enclosure, airflow, input-voltage tolerance and supply-current limit should we use?
- Is the buyer evaluating a module with a carrier or ordering a complete system? Which SKUs and regions should we show, and who confirms lifecycle, order options, and availability?
- Which recurring questions should the Marketplace answer directly, and what evidence should an Applications Engineering handoff contain?

## Assumptions

The example buyers are fictional. ChatGPT used the pinned workbook and the verified PDF excerpts in the demo setup. PDF citations use physical page numbers. A blank means the catalog has no verified answer. Published lifecycle labels need a current Sales check. Supply, cooling, PoE budget, and operating conditions must hold together for the exact ordered configuration. Performance at the target frame rate requires a benchmark.

## Captured ChatGPT runs

The five questions and answers appear verbatim below. Queries 3–5 use the final rerun answers from the revised prompt. Verification notes are grouped in the appendix.

### 1. Lookup

**Query**

What AI performance does Aetina AIB-MN33-S1 list in standard and Super mode?

**Captured answer**

**AIB-MN33-S1 lists 70 TOPS in standard mode and 117 TOPS in Super mode**, but the basis for those TOPS figures (precision, sparse or dense) is not stated.

| Metric             | Standard    | Super mode | Source                                 |
| ------------------ | ----------- | ---------- | -------------------------------------- |
| Max AI performance | 70 TOPS     | 117 TOPS   | Aetina_AIB_MN33_S1_datasheet.pdf, p. 2 |
| Max FP32           | 1.56 TFLOPS | 2.4 TFLOPS | Aetina_AIB_MN33_S1_datasheet.pdf, p. 2 |

The listed module is Jetson Orin NX 8GB (same file, p. 2).

**To confirm:** ask Aetina for the TOPS basis, and check with Applications Engineering that your ordered configuration supports Super mode. These peak figures don't establish FPS; that needs a benchmark with your model, camera pipeline and target frame rate.

### 2. Compare

**Query**

How do Jetson Orin NX 16GB and Jetson Orin Nano 8GB compare on memory, standard and Super mode performance, and module power?

**Captured answer**

Here are the published ratings side by side, unranked because the TOPS basis is not stated for either module.

| Spec (standard / Super mode) | Jetson Orin NX 16GB                              | Jetson Orin Nano 8GB                              |
| ---------------------------- | ------------------------------------------------ | ------------------------------------------------- |
| Memory                       | 16 GB                                            | 8 GB                                              |
| Max AI performance           | 100 / 157 TOPS                                   | 40 / 67 TOPS                                      |
| Module power envelope        | 10–25 / 10–40 W                                  | 7–15 / 7–25 W                                     |
| Source                       | `NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf`, p. 1 | `NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, p. 1 |

**To confirm:**

- **TOPS basis:** NVIDIA should confirm precision and sparse or dense for each rating. A ranking for your use would need both modules benchmarked with the same model, precision, camera pipeline and power mode.
- **System power:** these envelopes cover the module only. Confirm total power draw with the chosen carrier or system vendor.

### 3. Filter · Main demo

**Query**

Which complete fanless Jetson systems accept 24 V DC, directly power four Ethernet cameras, and are rated for 55 °C?

**Captured answer**

**No confirmed match.** I screened all 20 products for a complete fanless Jetson system that accepts 24 V DC, directly powers four Ethernet cameras, and is rated for 55 °C in that configuration.

| Candidate | Result | PDF source |
| --- | --- | --- |
| Neousys NRU-120S (**EOL**) | Accepts 8–35 V and has four PoE ports. Cooling is listed as `Fan/Fanless`, and the 70 °C maximum depends on power mode and installed peripherals. The catalog leaves device type and total PoE budget unstated. | `Neousys_NRU_120S_datasheet.pdf`, p. 1 for specs and p. 2 for EOL. |
| Vecow EAC-2100 | Fanless and accepts 9–50 V. It has four Ethernet ports and only two PoE ports, so it falls short. | `Vecow_EAC_2100_datasheet.pdf`, p. 1. |
| Aetina AIB-MN33-S1 | Has two PoE ports. The description identifies a carrier-board-plus-Jetson platform; a complete fanless system is unverified. | `Aetina_AIB_MN33_S1_datasheet.pdf`, p. 1. |
| Seeed reComputer Industrial J2012 (**EOL**) | Lists one optional PoE port. Its 60 °C maximum requires airflow. | `Seeed_Studio_reComputer_Industrial_J2012_datasheet.pdf`, p. 1 for specs and the optional PoE note, p. 2 for EOL. |
| AI Blox MX1010-1 | Lists PoE support and one Ethernet port. It cannot connect four cameras directly on that port. | `AI_Blox_Blox_MX1010_1_datasheet.pdf`, p. 1. |

**Still to confirm:** For the NRU-120S (**EOL**), Applications Engineering should verify fanless operation at 55 °C with the intended power mode, peripherals, and enclosure, and check the combined draw of all four cameras against the delivered PoE budget. Sales should confirm the configuration and sourcing.

Would you consider an external PoE switch if direct camera powering is flexible?

### 4. Recommend

**Query**

Which module should I evaluate first for a small vision prototype that needs at least 8 GB of memory and a published standard power range that tops out at 15 W?

**Captured answer**

**Evaluate Jetson Orin Nano 8GB first in standard mode.** Its 8 GB of memory and 7–15 W standard module power envelope meet your requirements. Lifecycle is **not stated** in the catalog. [`NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, p. 1]

| Module | Published specs and trade-off | PDF source |
| --- | --- | --- |
| Jetson Orin Nano 8GB | 8 GB, 7–15 W standard, 40 TOPS standard. Super mode lists 67 TOPS and a 7–25 W envelope, which exceeds your ceiling. The TOPS basis is unstated in the catalog. | `NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, p. 1. |
| Jetson TX2 (**EOL**) | 8 GB and 7.5–15 W meet the same screen. Its published 0.666 FP32 TFLOPS uses a different measure, so it does not establish a performance ranking against the Orin Nano. | `NVIDIA_Jetson_TX2_datasheet.pdf`, p. 1. |

The 15 W ceiling applies to the **module’s standard envelope**. Confirm full-system power and camera compatibility with the carrier vendor, lifecycle with Sales, and measured performance on your vision pipeline with Applications Engineering.

### 5. Evidence gap

**Query**

Can you guarantee 30 frames per second on each of four camera streams with my defect-detection model?

**Captured answer**

**No. The catalog does not establish 30 FPS on each of four concurrent streams with your defect-detection model.** Applications Engineering would need to benchmark the exact deployment.

Ask engineering to run all four streams together and verify **at least 30 FPS per stream after temperatures stabilize**. Measure dropped frames and capture-to-output latency per stream.

**Still needed:** the exact target hardware and software, the defect-detection model and precision, camera resolution and format, the full video pipeline, the intended power mode and enclosure conditions, and your acceptable latency and frame-drop limits.

## Appendix · Reviewer notes

### 1. Lookup

Both TOPS ratings, the two FP32 figures, and the module name match the source rows on page 2. The catalog leaves the TOPS basis unstated. The additional FP32 and FPS detail is accurate but optional for this lookup.

### 2. Compare

All ten values match the workbook's source rows, and both filenames and page numbers are correct. The answer keeps the modes separate and treats the power ranges as module envelopes. The blank performance-basis field supports leaving the results unranked. In a live explanation, say that the basis is unstated in the catalog to make the scope precise.

### 3. Filter

The no-match conclusion holds across all 20 products. Each model-specific inclusion or exclusion in the answer has the exact PDF filename and physical page in its row. It preserves Seeed’s optional PoE and airflow qualifier, Vecow’s two-port disqualifier, and the NRU-120S EOL status and unresolved fanless and PoE requirements. The answer reports a catalog-wide outcome for the remaining products and asks one decision-changing follow-up.

### 4. Recommend

Jetson Orin Nano 8GB and Jetson TX2 are the only modules meeting the memory and standard power requirements in the workbook. Both cited pages and all listed values match. The opening explicitly says the recommended module’s lifecycle is not stated. The answer flags TX2 as EOL, separates the Super-mode envelope, and leaves the different compute metrics unranked.

### 5. Evidence gap

The workbook contains no benchmark for the requested workload. The answer carries forward four concurrent streams at 30 FPS per stream, requests only missing inputs, and assumes no hardware, memory requirement, or power ceiling from Query 4.
