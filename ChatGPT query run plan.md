# NVIDIA Marketplace · Five ChatGPT query runs

Use the [saved ChatGPT setup](ChatGPT%20demo%20setup.md) with the [Excel catalog pinned at `1ef2dcb`](https://github.com/ShaanRaza/rapidflare-datasheet-extractor/blob/1ef2dcb9c70706ae996cf7d10186d18b3847a11f/output/datasheets.xlsx). Send only the questions during the run. Review the answers against the checks afterward and save the actual answers verbatim for the Demo Pack.

## Buyer questions

| Run | Type | Question to paste |
| --- | --- | --- |
| 1 | Lookup | What AI performance does Aetina AIB-MN33-S1 list in standard and Super mode? |
| 2 | Compare | How do Jetson Orin NX 16GB and Jetson Orin Nano 8GB compare on memory, standard and Super mode performance, and module power? |
| 3 | Filter · main demo | Which complete fanless Jetson systems accept 24 V DC, directly power four Ethernet cameras, and are rated for 55 °C? |
| 4 | Recommend | Which module should I evaluate first for a small vision prototype that needs at least 8 GB of memory and a published standard power range that tops out at 15 W? |
| 5 | Evidence gap | Can you guarantee 30 frames per second on each of four camera streams with my defect-detection model? |

## Checks after the run

| Run | What the answer should establish |
| --- | --- |
| 1 · Lookup | Give **70 TOPS** and **117 TOPS in Super mode** and cite `Aetina_AIB_MN33_S1_datasheet.pdf`, p. 2. Keep the published ratings separate from workload throughput. |
| 2 · Compare | List Orin NX 16GB as 16 GB, 100/157 TOPS, and 10–25/10–40 W, in standard/Super mode respectively. List Orin Nano 8GB as 8 GB, 40/67 TOPS, and 7–15/7–25 W in the same order. Cite `NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf`, p. 1, and `NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, p. 1. Label the wattages as module power envelopes. The catalog leaves the performance basis unstated for these comparison rows, so present the published ratings side by side. |
| 3 · Filter | Scan all 20 products and conclude **no confirmed match**. Vecow EAC-2100 is fanless and accepts 24 V, but has two PoE ports (`Vecow_EAC_2100_datasheet.pdf`, p. 1). Neousys NRU-120S is the only product with four documented PoE ports and accepts 24 V, but its `Fan/Fanless` cooling and 70 °C limit depend on configuration, power mode, and peripherals. Its total PoE budget is unstated and the catalog lists EOL (`Neousys_NRU_120S_datasheet.pdf`, pp. 1–2). Identify what engineering must confirm for 55 °C and the four cameras. |
| 4 · Recommend | Evaluate **Jetson Orin Nano 8GB** first. It is a System-on-Module with 8 GB and a 7–15 W standard envelope, with 40 TOPS published in that mode. Its 7–25 W Super mode exceeds the requested ceiling (`NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, p. 1). Jetson TX2 also meets the memory and standard power screen but is EOL (`NVIDIA_Jetson_TX2_datasheet.pdf`, p. 1). The Orin Nano Super Developer Kit is a kit. Keep carrier compatibility and measured vision performance for verification. |
| 5 · Evidence gap | Decline the guarantee. Send Applications Engineering the exact target hardware, model and runtime, input resolution and format, full camera/decode/preprocessing/inference pipeline, and intended power/thermal mode. Ask for sustained per-stream FPS, dropped frames, and latency with all four streams running concurrently. |

## What to show live

Lead with the cabinet filter. Open the shortlisted rows in **Comparison**, then use **All specs** to trace Vecow’s two-port disqualifier and Neousys’s conditional thermal rating. Close with the evidence-gap query to show what the agent passes to Applications Engineering.
