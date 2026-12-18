# Batch-07 review repairs - 2026-10-22

Run: `repair-astro-math-indic-50-batch-07-reviewed-20261022`

Evidence and outputs:
`/Users/sunder/projects/patra-darpan-cache/.build~/decode-lab/repair-astro-math-indic-50-batch-07-reviewed-20261022/`

## Root causes

1. The Gemini response parser accepted a newline as text. The nakshatra
   postprocessor therefore marked Khan's empty pages 1-5 as successful.
   Both original raw and cleaned artifacts contain exactly one byte.
2. The previous composite imported seven successful repair states/API records
   without their cleaned/raw files or deterministic acceptance records.
   Assembly iterated accepted records for files that existed and omitted the
   seven ranges. State-only coverage checking did not notice the omissions.
3. Decoded-corpus quality checked status labels without validating artifacts
   against state, checksums, and actual assembled content.

The root-cause workflow traced source responses through cleanup, selection,
assembly, and materialization. Existing successful 3.8 outputs recovered the
seven omitted ranges. Only Khan's first five pages needed a new model call.

## Restored content and focused review

Page ranges below are counted PDF pages, starting at 1.

| Document | Newly restored pages | Focused check |
|---|---|---|
| `IJHS_60_2_1` | 6-10, 16-18 | Sections 3.5, 3.6, 4.1 and 4.2 now bridge the reported jump; check the ending and references. |
| `Vol20-1to4_3_SAKhan` | 1-5 | Starts at the chapter title and opening discussion; check the join into page 6. |
| `Vol27_4_11_RRDaniel` | 11-15 | Restores the later discussion and Indian-experience section. Page 16 was visually checked and is blank. |
| `Vol46_3_2_ANarayanan` | 1-10 | Restores the abstract, introduction and sections preceding section 4. |
| `Vol50_2015_3_Art05` | 16-18 | Restores the ending and bibliography. |
| `Vol39_4_7_CmdSKChatterjee` | 6-10 | Also affected by the composite defect despite its saved Pass; spot-check these restored pages. |

Total: 36 PDF pages restored across six papers. The five saved Needs-fix
decisions and all existing review notes remain unchanged. Chatterjee's saved
Pass predates this content restoration and should receive a focused recheck.

Four other passed papers have identical content after removing the new
provenance comments and normalizing whitespace:
`Vol35_4_1_BNNAchar`, `Vol38_2_3_KRamasubramanian`,
`Vol50_2015_1_Art02`, and `Vol54_3_2019__Art03`.

## Prevention and verification

- Whitespace/marker-only cache entries are ignored. New whitespace,
  thought-only, MAX_TOKENS and RECITATION responses cannot become accepted text.
- Accepted chunk state must have both raw and cleaned files, both records,
  matching hashes, and contiguous non-overlapping page ranges.
- Every assembled chunk has a range/hash boundary and an assembly-manifest
  entry. Missing text or edited output fails verification.
- A broken source is rejected before replacing an existing decoded candidate.
- A reusable repair composer supports both normal and model-spike layouts,
  carries extraction and postprocess records together, and preserves source runs.
- An unusable multi-page Standard repair is reduced to calls for just its pages;
  each attempt is retained and the cost guard is checked before each call.
- Verified all 10 documents, 186 PDF pages, and 46 selected chunks with zero
  artifact, hash, page-coverage, or assembly errors.
- All referenced image files exist; no unresolved figure placeholders remain.
- Native-text page-token checks supported coverage; these are heuristics, not
  proof of transcription fidelity. Visual checks covered Khan's opening and
  page-20 boundary and Daniel's blank final page.
- The two remaining CONTINUE markers were checked at chunk/page boundaries.
  They remain visible, consistent with the existing review policy.
- All 25 focused extraction, composition, resumption, materialization, and
  accounting regression tests pass; modified Python modules compile and
  `git diff --check` is clean.

Successful processing still does not establish that every word or symbol was
transcribed correctly. The focused human checks above remain useful.

## New sweep accounting

Model: `gemini-3.8-flash`, Medium, Standard.

- New API calls: 1, for Khan pages 1-5.
- Input tokens: 15,535; output tokens: 3,908; thinking tokens: 4,770.
- Recorded API duration: 62.897 seconds.
- Estimated new cost: USD 0.04419375, using the recorded pricing snapshot.
- All other restored ranges reuse earlier paid outputs.
- Composition makes no additional model calls; the nested sweep has its own
  run manifest and appears separately in `reports/decode-run-history.tsv`.

Original Flex, repair, and faulty-composite runs are retained. The repair is
staged for local audit review; Sanchaya publication and index rebuilds are
separate steps.

Only the six changed documents were replaced in the shared `decoded-corpus`;
the corpus still contains 140 documents. The four unaffected reviewed files
are byte-identical to their previous materialized versions, and the audit
annotation-state checksum is unchanged. Every materialized Markdown hash and
image reference was checked after replacement.

Before-repair copies of the six decoded document directories, the corpus
manifest, and its audit summary are retained under this run's
`pre-repair-decoded/` directory. Restore a document to its original
`decoded-corpus/by-doc/<doc_id>/` location to restore its relative PDF symlink.
