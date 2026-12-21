# Jyotiṣa batch 01

Converted and integrity-checked ten papers, totaling 149 physical PDF pages. The candidates are materialized in the shared decoded corpus for review. No files were published to Sañcaya.

| Paper | Physical pages | Flex result |
|---|---:|---|
| Vṛddhagārgīya Jyotiṣa, Part 1: Introduction | 39 | 7 Flex ranges, 1 cached comparison range |
| Vṛddhagārgīya Jyotiṣa, Part 2: Nakṣatra-karma-guṇa | 30 | 6 Flex ranges |
| Vṛddhagārgīya Jyotiṣa, Part 3: Tithi-karma-guṇa | 16 | 3 Flex ranges, 1 repaired |
| Akṣara: the Basic Unit of Time Measure in Ancient India | 15 | 1 Flex range, 2 repaired |
| Sanskrit Astronomical Tables: The State of the Field | 10 | 1 cached comparison range, 1 Flex range |
| Kapāla Yantra at Sawai Jai Singh’s Jaipur Observatory | 6 | 2 Flex ranges |
| The Origin of the 28 Nakṣatras in Early Indian Astronomy and Astrology | 8 | 2 Flex ranges |
| Jyotiṣa in Kerala | 9 | 1 cached comparison range, 1 Flex range |
| Probable Rationale for Unequal Nakṣatra Divisions in Jain Astronomy | 6 | 2 Flex ranges |
| Evaluation of the Accuracy of Measurements in Indian Astronomy I: Samanta Candrasekhara | 10 | 2 Flex ranges |

## Integrity and repairs

- Final composite `repair-jyotisha-10-batch-01-verified-composite-20261221` has ten documents, 149-page coverage, 37 selected chunks, zero integrity errors, and zero chunk-integrity warnings.
- Three Flex ranges exhausted retries with 503 responses: Akṣara PDF pages 6–10 and 11–15, and Part 3 PDF pages 11–15.
- 3.8 Standard recovered the two Akṣara ranges. Its five-page attempt for Part 3 timed out, so it was retried as five one-page ranges. All five completed.
- Repair selection initially rejected valid isolated range artifacts because the repair tool audited each range as a complete document. Updated `valid_chunks` to validate range artifacts individually and rely on the final composite audit for whole-document coverage and source hashes. Added a regression test.

## Usage estimate

| Sweep | Calls | Input tokens | Output tokens | Thinking tokens | Known estimated USD |
|---|---:|---:|---:|---:|---:|
| 3 Flash Medium Flex | 36 API attempts, 3 local cache hits | 79,773 | 94,919 | 78,146 | 0.279541 |
| 3.8 Standard, initial failed-range sweep | 3 | 6,507 | 14,560 | 20,740 | 0.137255 |
| 3.8 Standard, pagewise retry | 5 | 5,500 | 6,321 | 57,853 | 0.244778 |

Known estimated cost is **$0.661574**. Ten failed calls (nine 503 attempts and one 504) returned no usage metadata and are excluded from that estimate. Three Flash results came from the earlier comparison pilot’s local cache. Prices use the recorded 2026-12-21 snapshot. This is token-based estimated spend, not a billing statement.

## Review shortlist

The decoded-corpus quality report has figure page-render warnings at these source PDF pages. The audit tool shows the Markdown and source PDF side by side.

- Vṛddhagārgīya Jyotiṣa, Part 1: p. 39
- Samanta Candrasekhara measurements: p. 8
- Kapāla Yantra: p. 2, including a hidden Fig. 1 reference
- Sanskrit Astronomical Tables: pp. 5–6, including a hidden Fig. 2 reference
- Akṣara time measure: pp. 3 and 12

The three 3.8 repair spans are also good review targets because the source changes model there. All ten documents remain unreviewed in the annotation tool.

## Review tool

The local audit decoder is running at `http://127.0.0.1:8765/`. Search the document list for run ID `repair-jyotisha-10-batch-01-verified-composite-20261221` to show these ten papers.

## Run packets

- Flex: `build-jyotisha-10-batch-01-3flash-flex-20261221`
- 3.8 failed-range sweep: `repair-jyotisha-10-batch-01-verified-20261221/sweeps/3.8-standard`
- 3.8 pagewise retry: `repair-jyotisha-10-batch-01-pagewise-20261221/sweeps/3.8-standard`
- Verified composite: `repair-jyotisha-10-batch-01-verified-composite-20261221`
