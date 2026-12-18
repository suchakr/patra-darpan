# RNI remaining-30 campaign - 2026-10-24

Status: complete and staged locally for human review. All three batches are
available in the audit tool; no human Pass decision is inferred.

## Scope and authorization

The live Sanchaya catalogue query for normalized author
`author:1931ae5f31ce47ffe44a8a3c` (R N Iyengar) returned 40 records, of which
30 have `indexed_in_release=0`. All 30 have local PDFs and none is in the shared
decoded-corpus manifest. Selection is pinned to catalogue revision
`c48048a49f536b8d1a8d893b0244a9e7c3102feed54d8388b2b8e51b86156e73`.
Additional local author variants/co-authorship records are outside this exact
30-record campaign; catalogue author normalization is not changed by this run.

Sundar approved PDF-slice transmission to Gemini, 3 Flash Medium Flex first,
3.8 Flash Medium Standard only for failed/invalid ranges, and a USD 9 total
estimated-cost guard. This is an application guard, not a provider billing cap.
Outputs stay local for human review: no Sanchaya publication, index rebuild,
production change, commit or push is included.

## Selection and physical-page preflight

| Set | PDFs | Physical pages |
| --- | ---: | ---: |
| `rni-remaining-30-batch-01` | 10 | 165 |
| `rni-remaining-30-batch-02` | 10 | 160 |
| `rni-remaining-30-batch-03` | 10 | 159 |
| Total | 30 | 484 |

`pdfinfo` and `pypdf` agree on every count. The 110 initial ranges contain at
most five physical source pages each. The 78-page astronomy volume is included
in this author-specific campaign. Source paths, PDF SHA-256s, selection SQL,
catalogue provenance and exact set membership are recorded in
`rni-remaining-30-plan-20261024.json`.

## Execution and review boundary

- Reuse Batch 08's guarded extraction driver and current physical-page pipeline.
  All 38 focused integrity/page-slice/accounting regression tests passed before
  execution. Hidden SDK retries are disabled; explicit calls have a 180-second
  timeout and 32,768-output-token limit, with at most three in flight.
- A three-page live canary precedes the full Flex sweeps. Standard repairs only
  failed/invalid ranges; invalid multi-page responses can shrink to single pages.
- Preserve every response, physical-page mapping, source/slice hash, cleaned
  artifact, acceptance record, token usage and separate sweep ledger. Successful
  chunks are not re-extracted. Estimates use the recorded pricing snapshot;
  absent provider usage stays unknown, with conservative guard provisions.
- Check ordered complete page coverage, raw/cleaned/assembly provenance,
  suspected repeated chunks, resolvable figure links and native-text coverage.
  Structural checks do not certify every equation or glyph.
- Preserve the existing 150 decoded Markdown files and all audit annotations.
  New candidates may be staged in the shared corpus for review, but never
  automatically marked Pass or copied to Sanchaya.

Campaign evidence and budget:
`/Users/sunder/projects/patra-darpan-cache/.build~/decode-lab/campaign-rni-remaining-30-20261024/`.
Each batch retains separate local, Flex, Standard-repair and verified-composite
run packets under the same Decode Lab root.

## Results

- All 30 selected PDFs were converted and staged: shared decoded corpus
  150 -> 180 documents. The original 150 Markdown hashes and audit annotations
  were preserved. Only new documents were added; none was published to Sanchaya.
- All 484 physical pages are covered by 110 selected chunks: 100 Flex chunks
  (434 pages), ten Standard chunks (50 pages). The canary is included in these
  counts, not charged a second time.
- Flex made 110 recorded attempts: 100 usable, two no-text RECITATION failures,
  seven 503 capacity failures and one 504 deadline failure. Standard recovered
  all ten failed ranges in ten calls. No successful Flex range was rerun; no
  single-page repair or extra model-comparison spike was needed.
- Zero missing page ranges, invalid raw/cleaned/source-slice/assembly hashes,
  suspected duplicated chunks, missing image files or unresolved figure
  placeholders. All 141 Markdown image references resolve. Page-render figure
  fallbacks remain documented in quality warnings; these are not presented as
  141 precise figure crops. The materialized manifest reports zero errors.
- The native-word screen covered 411 sufficiently text-rich pages. Six low
  recall alarms were investigated: one was footnotes moved to the end of the
  same range; five were legacy Devanagari fonts whose native extraction emits
  Latin mojibake. Source images and specific dispositions are retained. These
  checks establish coverage, not word-for-word Sanskrit or equation fidelity.
- Checked source-derived endings for the 78-page volume, the 39-page raster
  paper, the 32-page Hindu time paper and the 22-page Narada front-matter PDF.
  No missing opening/final-page issue like Batch 7 was found.
- `google-genai` 2.32.0 was used. The 38 focused regression tests passed before
  execution; no library/runner implementation change was required for this
  campaign. Its bounded operational driver/template are retained in the cache.

## Usage and estimated cost

All figures below come from persisted call records and the versioned
2026-10-21 pricing snapshot, not a provider invoice. Eight Flex errors supplied
no usage metadata; their costs are unknown, not zero. Each is provisioned at
USD 0.08 for the application guard. Provider-internal/wire-level billing is
not independently verified by these records.

| Batch | Pages | Flex calls | Standard calls | Known estimated USD | Unknown-usage calls | Guard-accounted USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 | 165 | 38 | 0 | 0.381743 | 0 | 0.381743 |
| 02 | 160 | 35 | 6 | 0.534488 | 4 | 0.854488 |
| 03 | 159 | 37 | 4 | 0.391955 | 4 | 0.711955 |
| Total | 484 | 110 | 10 | 1.308186 | 8 | 1.948186 |

| Sweep | Calls | Recorded input tokens | Recorded output tokens | Recorded thinking tokens | Known estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 Flash Medium Flex | 110 | 296,787 | 333,882 | 264,999 | 0.97251825 |
| 3.8 Flash Medium Standard | 10 | 32,322 | 40,603 | 42,444 | 0.33566775 |
| Total | 120 | 329,109 | 374,485 | 307,443 | 1.30818600 |

Final guard accounting: USD 1.308186 known estimate + USD 0.64 unknown-call
provision = USD 1.948186 against the approved USD 9. No calls remain in flight.
The provision is not a billed-cost claim. Sweep manifests, per-range receipts,
`campaign-budget.json`, `campaign-verification.json` and
`reports/decode-run-history.tsv` retain the detailed accounting.

## Focused human-review notes

Coverage alarms are explained, but two specific fidelity notes remain visible
in `campaign-verification.json` rather than being hidden behind a success label:

1. `$Ancient_Indian_Astronomy_in_Vedic_Texts`, physical page 28, footnote 36:
   model text has `devāatāḥ`; source image reads `devatāḥ`. The original model
   output is unchanged. Footnotes 36-39 themselves are all retained at the end
   of physical range 26-30, as prompted.
2. `profile_of_indian_astronomy_before_siddhantic_period`, physical page 8:
   spot-check the dense Sanskrit Maniketu/Arundhati passage, particularly the
   taraka compound. Native text is corrupt because of font encoding; source
   renders are retained for comparison. This is not a missing-page flag.

These are targeted review notes, not a certificate that every other glyph or
equation is correct. All 30 remain subject to the normal human-review gate.

## Review handoff

Open `http://127.0.0.1:8765/` and select each
`rni-remaining-30-batch-01`, `-02` and `-03` set. The existing localhost server
was started and its read-only APIs confirmed all three sets and 180 documents.
The Insiders action uses each staged `document.md`. Source Markdown/media live
under `/Users/sunder/projects/patra-darpan-cache/decoded-corpus/by-doc/<doc_id>/`.

No automatic Pass decisions, Sanchaya upload, retrieval/vector/Zoekt rebuild,
production operation, commit or push was performed for this campaign.
