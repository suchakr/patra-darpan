# Batch 08 - 2026-10-23

Status: completed and staged locally for review. No human Pass decision inferred.

## Approved scope

- Set: `astro-math-indic-50-batch-08`: ten new papers, five digital and five raster.
- 270 physical PDF pages, 57 initial ranges, 9-47 pages per paper. The 78-page
  Vedic astronomy monograph is deferred under the approved 50-page ceiling.
- User approved sending PDF slices to Google Gemini: 3 Flash Medium Flex first,
  with 3.8 Flash Medium Standard for failed or invalid ranges.
- USD 3 estimated-cost guard across paid sweeps. Known estimates and missing
  usage are separate; unknown Flex/Standard requests reserve USD 0.08/0.20 each
  in the conservative guard ledger. These allowances are not billed-cost claims.
- Maximum three calls in flight. Each call has a 32,768-output-token limit.
  SDK-hidden retries are disabled after the first canary; retries are explicitly
  controlled and recorded. HTTP timeout is 180 seconds per subsequent request.

## Batch 7 safeguards exercised

- Actual physical page slices, original source positions, ordered page markers,
  source/slice hashes and per-page content checks; no whole-PDF page selection.
- Each range's original response, cleaned artifact, state and call records are
  retained before aggregate state is updated. Failed requests are not success.
- Flex failures are parked for a separate Standard sweep. Successful ranges are
  retained. Content failures in multi-page Standard repairs reduce only that
  range to individual pages.
- New composite assembly must retain both extraction and acceptance records,
  actual mixed-model provenance and non-overlapping contiguous page coverage.
- Source-derived payload hashes, duplicate-prose screening and figure-link checks
  run before materialization. Native-text page anchors and source-image checks
  supplement structural validation; they do not prove every symbol is correct.
- The existing 140 decoded documents and human annotations are snapshot-hashed
  and are not to be overwritten. No Sanchaya export, index rebuild, commit or push.

## Live canary

`Vol47_4_10_Malaya`, PDF pages 1-5, printed pages 737-741.

- Flex returned all five ordered physical-page markers and the correct source
  span. Opening text and page-5 endpoint were checked against rendered scans.
- A page-5 equation lost the numerator `J_i` in a fraction. A 3.8 Standard retry
  also misread that expression. Both paid outputs are preserved.
- Two local source-checked amendments restore that numerator and an omitted
  adjacent first-difference equation in a derivative of the Flex text. The
  higher-resolution check is retained in a versioned second local repair. It has explicit `visual_pdf_transcription`/local-amendment
  provenance, not a claim that Gemini produced the corrected text or that the
  entire five-page range was independently retranscribed.
- Flex canary: 3,189 input, 3,260 output, 2,349 thinking tokens; USD 0.00921075.
- Standard canary retry: 3,189 input, 4,166 output, 8,881 thinking tokens;
  USD 0.051318. Local amendment: zero API calls/cost.

## Retained run roots

All are under `/Users/sunder/projects/patra-darpan-cache/.build~/decode-lab/`:

- `build-astro-math-indic-50-batch-08-local-20261023`
- `build-astro-math-indic-50-batch-08-3flash-med-flex-physical-20261023`
- `repair-astro-math-indic-50-batch-08-38-standard-physical-20261023`
- `repair-astro-math-indic-50-batch-08-local-source-check-20261023`
- `repair-astro-math-indic-50-batch-08-local-source-check-20261023-v2`
- Final candidate planned as `repair-astro-math-indic-50-batch-08-verified-physical-20261023`.

## Results

- All ten papers are staged in shared `decoded-corpus/by-doc/<doc_id>/`: corpus
  count 140 -> 150. The prior 140 Markdown hashes and annotation state/log hashes
  are unchanged. Only new documents were added; no existing candidate replaced.
- 270 physical PDF pages, 57 selected chunks: 51 Flex chunks (240 pages), five
  Standard chunks (25 pages), one locally source-amended canary chunk (five pages).
- Flex returned text for 52/57 ranges. Three ranges failed with 503 and two
  returned no text with RECITATION. All five were recovered by 3.8 Standard;
  none needed pagewise fallback in this batch. Successful Flex chunks were retained.
- Standard made six recorded calls: the initial canary retry, which was not
  selected, and five useful recovery calls. The local source amendments made
  no API calls and are not attributed to Standard.
- Zero chunk-artifact, source/slice-hash, assembly, coverage or suspected-duplicate
  errors. All 63 image references resolve, with no unresolved figure placeholders.
  Full-page figure-render fallbacks remain visible as review warnings rather than
  being presented as precise figure crops.
- Checked all five raster endings against source-derived final-page anchors.
  The native-text screen covered 113 sufficiently text-rich pages; one low-recall
  page was visually investigated. Its leading paragraph continuation is under
  the preceding marker and footnote 6 is at the end of its chunk. No text is
  missing, but this placement drift remains documented in `native-page-screen.json`.
- One CONTINUE marker remains in `IJHS_60_2_2` at the PDF 5/6 boundary. Native
  text and the next chunk confirm the sentence resumes correctly; it is not a gap.
- The 38 focused regression tests pass, including disabling hidden SDK retries.
  Python compilation and `git diff --check` pass.

## Usage and estimated cost by sweep

Recorded token counts exclude the three 503 responses with no provider usage.
Prices are the versioned 2026-10-21 snapshot, not a claim about the final invoice.

| Sweep | Recorded calls | Input tokens | Output tokens | Thinking tokens | Known estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 Flash Medium Flex | 57 | 168,805 | 201,980 | 174,690 | 0.60720625 |
| 3.8 Flash Medium Standard | 6 | 19,608 | 27,319 | 20,600 | 0.19440225 |
| Local source amendments | 0 | 0 | 0 | 0 | 0 |
| **Total** | **63** | **188,413** | **229,299** | **195,290** | **0.80160850** |

Three Flex 503 requests have unknown cost, not zero cost. Their conservative
guard provision is USD 0.24, producing a final guard-accounted amount of
USD 1.04160850 against the approved USD 3 limit. This provision is not a charge.
The first canary used the SDK's then-default retry policy, so its wire-level
retry count is not known; subsequent requests had retries explicitly disabled.
The counts above are the persisted SDK calls/attempts, not independent billing logs.

All range records survived a post-Flex JSON list/tuple planning error; that
bookkeeping issue was corrected without repeating any Flex calls.

## Review handoff and boundary

Save pending notes and refresh `http://127.0.0.1:8765/`, then choose
`astro-math-indic-50-batch-08`. The Insiders button opens the staged Markdown.
All ten remain subject to the human-review gate. The small canary demonstrates
that Standard improves recovery but does not guarantee equation fidelity;
mathematics-heavy pages still deserve selective review.

Evidence in the final candidate includes `chunk-integrity.json`,
`batch-verification.json`, `native-page-screen.json`, `staging-verification.json`,
the before-batch manifests and retained operational/source-check evidence.
Original Flex/Standard responses and both local amendment versions remain intact.

No Sanchaya upload, vector/search rebuild, commit, push, or production change.
