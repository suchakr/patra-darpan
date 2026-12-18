# Khan pagination repair - 2026-10-23

Document: `Vol20-1to4_3_SAKhan` - Development of Zij Literature in India.

## Finding

The prior extraction labelled PDF pages 26-28 transcribed printed pages 26-28,
which are physically PDF pages 6-8. Thus it duplicated earlier material and
omitted printed pages 46-48: Appendix A entries 37-86 and all 26 Appendix B entries.
The PDF has 28 pages. The large opening `2` is a chapter number.

The whole PDF was supplied to the model with an ambiguous page-range prompt.
Existing file/hash/range checks proved artifact consistency but not page identity.
The new duplicate-content check detects the faulty last chunk with 92.02%
normalized five-word-phrase containment against the earlier pages 6-10 chunk.

## Repair and evidence

Candidate run:
`/Users/sunder/projects/patra-darpan-cache/.build~/decode-lab/repair-astro-math-indic-50-batch-07-khan-pagination-20261023-v2/`

Local source transcription and page render evidence:
`/Users/sunder/projects/patra-darpan-cache/.build~/decode-lab/repair-khan-physical-pages-local-20261023/`

- Transcribed the three actual local scanned pages, preserving source lists and
  diacritics. Provenance explicitly says `visual_pdf_transcription`, not Gemini.
- Restored Appendix A entries 37-86 and Appendix B entries 1-26. Added separate
  physical-PDF and printed-page comments to these three pages.
- Replaced only Khan in shared decoded-corpus. Earlier five chunk bodies are
  unchanged; the other 139 materialized Markdown files are byte-identical.
- Kept original runs and failed composition evidence. Before-copy of Khan and
  top-level corpus manifests is in the candidate run's `pre-pagination-decoded/`.
- The existing Needs-fix annotation and all review-state/log bytes were preserved.
  Successful generation does not change human approval.
- The PDF page 20/21 join was visually checked in diagnosis: the remaining
  CONTINUE marker occurs at a correct page boundary, not a missing paragraph.
- All ten composite documents pass artifact, assembly and duplicate checks.
  This is not a new word-for-word certification of every legacy chunk.
- `verification.json` records hashes, restored ranges, unchanged-document checks,
  backup location and zero new API calls/cost.

The paid 3.8 Standard request was blocked before execution by automatic approval
review because it would transmit PDF pages to an external service. The bounded
repair was instead completed from local scans. No new Gemini tokens or cost.

## Prevention

- Physically slice source pages before sending them to Gemini; never attach the
  whole document for a chunk request. Validate source page count before API use.
- Explicit ordered physical-page markers and content checks on every page;
  invalid responses cannot be accepted or cached. Blank pages require an explicit
  blank-page marker. These are framing checks, not semantic proof of completeness.
- Record source/slice hashes and page mapping, and recompute input hashes during
  auditing. Pin the PDF serializer for reproducibility. New prompt/payload cache
  identity does not reuse legacy whole-PDF results.
- Preserve physical figure numbering; disable printed-offset inference for
  chunks with the new physical-input contract.
- Block extensive duplicate content in disjoint ranges; legacy full-PDF chunks
  remain labelled unverified for page selection in integrity reports.
- Add `--replace-range DOC:START-END` to reject known-wrong successful chunks
  without editing original evidence.
- Fix a second composition bug exposed here: mixed-model raw records were
  filtered against the original run's model name, losing valid repair provenance.
  Selection now follows actual artifact hashes rather than that stale model name.
- Do not inherit historical sweeps/backups into new composites. Existing verbatim
  sweep copies are deduplicated in cost history so they are not charged twice.

## Verification and boundaries

All 37 focused extraction/composition/materialization/accounting regression tests pass.
They cover sliced payload contents and page labels, deterministic slice hashes,
page markers and blanks, poisoned/old cache separation, source hash tampering,
wrong-success replacement, duplicate detection, and recomposition of a mixed-model
run. The updated Gemini path was tested with mocked API responses, not a live paid
call. Python compilation and `git diff --check` pass.

No Sanchaya upload, vector/search rebuild, commit, or push. Current audit tabs
were not reloaded, to protect unsaved annotation text. Save notes and refresh or
reselect Khan to see the staged repair; reopen document.md in Insiders if needed.
