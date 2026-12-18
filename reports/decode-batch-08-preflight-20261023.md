# Batch 08 preflight - 2026-10-23

Status: completed and staged for local review; see `decode-batch-08-20261023.md`.
User explicitly approved PDF-slice transmission to
Google Gemini, the USD 3 estimated-cost guard, and the 50-page ceiling. The
preflight itself made no Gemini calls; subsequent execution has a separate ledger.

## Proposed selection

Continue the existing ordered digital/raster campaign pools, excluding the
original 50-set, all Batch 01-07 members and the 140 materialized documents.
Use five digital and five raster papers, each no longer than 50 pages.

| Document | Type | Physical PDF pages |
| --- | --- | ---: |
| `Vol47_4_10_Malaya` | digital | 34 |
| `Vol50_2015_2_Art07` | digital | 47 |
| `IJHS_60_2_2` | digital | 14 |
| `IJHS_58_3_1` | digital | 14 |
| `Vol51_2016_1_Art10` | digital | 9 |
| `Vol30_2and3and4_2_LCJain` | raster | 29 |
| `Vol20-1to4_11_RNRai` | raster | 29 |
| `Vol19_2_6_RMercier` | raster | 29 |
| `Vol36_3and4_7_ProjectReport` | raster | 32 |
| `Vol20-1to4_14_JCBhattacharyya` | raster | 33 |
| **Total** | **5 digital / 5 raster** | **270** |

`pdfinfo` and `pypdf` agree on all ten counts. Source files exist, and source
SHA-256 checksums were read during preflight. The proposed 50-page ceiling
defers `$Ancient_Indian_Astronomy_in_Vedic_Texts` (78 pages). Including that
monograph instead of the 9-page Canopus paper makes the batch 339 pages.

The main checkout's primary_pdf_profiles view has no populated profile_version
rows, so it cannot currently regenerate a ranked selection. This preflight uses
the already-generated ordered digital/raster pool files and checks the actual
local PDFs directly; it does not change the metadata database or semantic worktree.

## Execution gates

1. Get approval to send the selected PDF slices to Google Gemini, 3 Flash Medium
   Flex first, and 3.8 Standard only for failed/invalid ranges. Proposed estimated
   cost guard: USD 3 across the batch, using recorded pricing snapshots. This is
   not a provider-enforced billing cap; missing usage must remain explicitly unknown.
2. Start with one small opening slice. Check the live response's ordered physical
   page markers and transcription against its PDF before continuing all ten.
3. Every request sends only the physical PDF slice, never the whole PDF plus an
   ambiguous range. Preserve source/slice hashes, page mapping, raw response and
   cleaned output, acceptance records, token usage and sweep cost provenance.
4. Run Flex, then a separate bounded Standard repair sweep over only failed or
   invalid ranges. Reduce a failing multi-page repair to its individual pages;
   do not re-extract successful chunks or silently edit old evidence.
5. Verify contiguous physical-page coverage, every page's content/blank marker,
   raw/cleaned hashes, assembled chunk coverage, source-derived payload hashes,
   missing figures and suspected duplicate content. Compare pagewise native-text
   anchors where useful; visually inspect first/last pages and suspect joins.
6. Compose a new candidate with complete raw/cleaned/acceptance provenance,
   including mixed-model repairs. Run integrity checks again after assembly.
   Do not inherit historical sweeps/backups into the new run or double-charge them.
7. Stage only new Batch 08 documents in shared decoded-corpus after checks pass.
   Keep unresolved warnings visible. No human Pass decision is inferred from
   successful generation; no Sanchaya upload, search/vector rebuild, commit or push.

## Verified so far

- The 37 preflight extraction/composition/materialization/accounting tests pass;
  an added explicit SDK-retry test brings the execution check to 38 passing tests.
- The existing 140 decoded documents and all audit annotations are untouched.
- There have been no new API calls, tokens or costs for this preflight.
- The live page-slice canary returned physical PDF markers 1-5 while retaining
  printed pages 737-741. A missing equation numerator found during visual review
  was not resolved by the 3.8 Standard retry; both paid responses were retained
  and two source-checked local amendments were recorded separately (a numerator
  and an adjacent omitted equation). This is
  not a word-for-word certification of either model's other content.
