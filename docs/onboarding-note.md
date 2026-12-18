# Patra Darpan Semantic Index — Onboarding Note

This note is the lightweight memory for humans and new agents. It should
capture stable orientation, current operating rules, and a short decision log.
It should not become a full progress journal.

## Durable Memory

### What this repo is for

- Source PDFs live under the local corpus and are profiled into SQLite-backed
  metadata and reports.
- Decode Lab runs in the shared cache at
  `$PATRA_DARPAN_CACHE/.build~/decode-lab/<run-id>/` are the working evidence
  layer for extraction, assembly, and repair. The default cache is the sibling
  `/Users/sunder/projects/patra-darpan-cache/`; set `PATRA_DARPAN_CACHE` to
  override it.
- Accepted run output is materialized into
  `$PATRA_DARPAN_CACHE/decoded-corpus/` via
  `scripts/build_decoded_corpus.py`.
- The shared `decoded-corpus/` is the durable generated artifact that downstream indexing,
  review, and search experiments should consume.
- The main checkout's `.build~/` remains local machine state for the retrieval
  SQLite catalog and other main-local build outputs.
- Search Lab is the current lightweight retrieval surface at
  `web/search-lab.html`, backed by `web/assets/data/search-corpus.json` and the
  shared lexical engine in `web/assets/js/search-core.js`.
- `tools/audit-decoder/` is the local PDF/Markdown review workbench.

### Canonical references

- design contract: `docs/pdf-decoding-lab.md`
- progress / running status: `docs/decode-lab-status.md`
- durable corpus artifact contract: `docs/build-decoded-corpus-prd.md`
- repo-wide operational policy: `README.md`

### Operational conventions

- Use `uv run python ...` for project Python commands; do not default to system
  `python3` for repo workflows.
- Treat `$PATRA_DARPAN_CACHE/decoded-corpus/` as generated durable output, rebuilt from accepted
  runs rather than hand-edited source.
- Use `scratch~/` for disposable probes and experiment artifacts.
- Use `$PATRA_DARPAN_CACHE/.build~/` for Decode Lab run evidence and decode
  intermediate outputs; use the checkout's `.build~/` for main-local build state.
- Current recommended extractor for corpus-scale Decode Lab work is
  `gemini:3-flash-med`; HIGH thinking remains available for hard documents.

### Branch / worktree policy

- Do not assume the current branch name in this note is still current; check
  `git status --short --branch`.
- Repo policy prefers a fresh worktree for new feature work. See `README.md`
  before creating, reusing, renaming, or deleting worktrees.
- If a task is intentionally staying on the current branch, say so explicitly in
  the conversation rather than inferring it from old notes.

### Layout that matters

- `decode-lab/sets/` — tracked campaign-set definitions
- `scripts/` — CLI entry points and build utilities
- `lib/decode_lab/` — Decode Lab implementation
- `$PATRA_DARPAN_CACHE/decoded-corpus/` — durable generated corpus output
- `tools/audit-decoder/` — local PDF/Markdown review UI
- `tools/search-lab/` — local CLI/TUI retrieval validator
- `web/` — static browser retrieval/demo surfaces
- `scratch~/` — disposable experiments
- `$PATRA_DARPAN_CACHE/.build~/decode-lab/` — generated Decode Lab run evidence

### Current accepted / rejected paths

- Accepted: repo-controlled Decode Lab extraction feeding `decoded-corpus/`,
  then deterministic or inspectable downstream retrieval surfaces.
- Accepted: Search Lab as a lexical/static retrieval surface over decoded
  chunks.
- Rejected for now: Open WebUI Knowledge + local Ollama as the primary
  scholarly RAG evaluation surface.

## Brief Log

### 2026-04-27

- Open WebUI Knowledge with local Ollama was evaluated as a lightweight RAG
  shell over the audited 29-document Markdown set and is currently a no-go for
  controlled scholarly retrieval.
- Failure mode: embedding-model selection and reindexing were not verifiable in
  the UI, file-level citation behavior was unreliable, and answers could drift
  to generic model knowledge even when relevant corpus evidence existed.
- A later reingest appeared to improve one narrow retrieval case
  (`Yajnavalkya cycle` against `Vol28_1_2_SCKak`), but the overall setup
  remained too flaky to trust as a serious evaluation surface.
- Practical conclusion: prefer repo-controlled retrieval and evaluation paths
  instead of Open WebUI-driven RAG experiments.

### 2026-04-23

- Search Lab is live as an additive static retrieval surface over decoded
  chunks.
- The audited-set build is the current small, inspectable retrieval surface for
  browser and CLI/TUI validation.

## Historical Appendix

### Snapshot — 2026-04-18

Current working branch/worktree: `feat/pdf-semantic-index` in
`/Users/sunder/projects/patra-darpan-pdf-semantic-index`.

This note is a handoff snapshot. The authoritative design contract is
`docs/pdf-decoding-lab.md`; the running progress log is
`docs/decode-lab-status.md`.

What is now in place:

- Campaign sets are tracked text files under `decode-lab/sets/`.
  `micro-2`, `micro-5`, `astro-math-indic-10`,
  `astro-math-indic-digital`, and `astro-math-indic-raster` are present.
  The digital/raster astro-math-indic sets currently cover 184 and 248
  profile-matched documents respectively.
- PDF profile state lives in SQLite via `asset_refs` file facts,
  `pdf_profiles`, and the `primary_pdf_profiles` view.
- Full local PDF profiling completed for all primary PDFs:
  - primary PDF assets: 2004
  - profiled assets: 2004
  - failures: 0
  - document types: `digital` 960, `raster` 983, `mixed` 53, `unknown` 8
- Profile reports are generated at `reports/pdf-profile.tsv` and
  `reports/pdf-profile-audit.md`.
- Decode Lab runs are now upsert-by-default. Reusing a `--run-id` skips
  completed documents, retries unfinished/failed documents, and supports
  `--batch-size` / `--batch` for incremental work packets. `--resume` remains
  accepted as a compatibility alias; `--force` is still the destructive reset.
- Gemini response cache identity has been changed so `service_tier` is
  metadata, not semantic identity. New lookups first use the tierless cache key,
  then lazily promote legacy `standard`/`flex` cache hits.
- A durable generated artifact path now exists at
  `$PATRA_DARPAN_CACHE/decoded-corpus/`. It is ignored by git and built from
  accepted Decode Lab runs with
  `scripts/build_decoded_corpus.py`.
- The shared cache currently contains 120 decoded documents, and the generated
  Search Lab projection is built from that cache; all 120 top-level manifest
  rows currently report `ok`.
- The older 43-document checkpoint listed `Vol28_1_2_SCKak` with one
  failed-chunk warning; treat that note as historical and inspect the current
  shared-cache `quality.json` before relying on it.
- A local manual review workbench exists under `tools/audit-decoder/`. It reads
  `$PATRA_DARPAN_CACHE/decoded-corpus/manifest.jsonl`, shows PDF and Markdown side by side, stores
  local review state under `tools/audit-decoder/.state/`, and can export review
  notes to `reports/`.
- Campaign set generation is available:

```bash
uv run python scripts/generate_campaign_sets.py astro math indic raster native 10 --name astro-math-indic-10
```

The generator uses `exports/index.tsv` for `subject/category` and joins it
to SQLite `primary_pdf_profiles`. Positional words are hints; unique partials
such as `tab` -> `tables` are accepted. Existing `.txt` or `.notes.md` set
files are not overwritten unless `--force` is supplied.

Important commands:

```bash
uv run python scripts/build_corpus_metadata.py
uv run python scripts/profile_pdfs.py --progress-every 25
uv run python scripts/profile_pdfs.py --set micro-2
uv run python scripts/run_decode_lab.py --set micro-2 --run-id local-micro2 --assemble

GEMINI_API_KEY=... uv run python scripts/run_decode_lab.py \
  --set micro-2 --run-id flex-micro2-3flash-med \
  --extractor gemini:3-flash-med --tier flex --assemble

GEMINI_API_KEY=... uv run python scripts/run_decode_lab.py \
  --set astro-math-indic-raster \
  --run-id build-astro-math-indic-raster \
  --extractor gemini:3-flash-med --tier flex \
  --batch-size 10 --assemble

uv run python scripts/build_decoded_corpus.py \
  --from-run build-astro-math-indic-raster

python3 tools/audit-decoder/server.py
```

Run repair semantics:

- Existing `--run-id` is reused by default in upsert mode.
- Completed documents are skipped when their per-doc manifest, extraction state,
  and assembled Markdown are complete for the requested extractor.
- Use `--batch-size N` to process the next N unfinished documents in a selected
  set.
- Use `--repair` to make repair intent explicit in command history; it shares
  the same upsert mechanics.
- Use `--force` only when intentionally deleting/recreating the run.
- `--assemble` now assembles eagerly after each document. Use
  `--assemble --assemble-lazy` for the older batch-at-end behavior.
- Figure placeholders are repaired during assembly. If Gemini used printed
  article page numbers instead of counted PDF pages, assembler infers the
  offset from chunk headers and leaves `figure-placeholder-warning` comments
  for corrected or unresolved mappings.
- If a Gemini placeholder references a page with no extracted figure object,
  assembly can render that source page with `pdftoppm` as a page-image fallback
  and marks it with a `page-render-fallback` warning.

Current model decision: `gemini:3-flash-med` is the recommended default for
corpus-scale Decode Lab extraction. HIGH thinking remains available via
`gemini:3-flash` for hard documents.

Current caveats:

- Gemini token counts are still `NULL` unless explicitly populated with
  `profile_pdfs.py --token-count gemini`.
- `<<<CONTINUE>>>` marker classification is backlogged. The known examples
  appear to be chunk-boundary/reference-tail noise, but this should be
  classified before corpus-scale decode.
- `subject/category` are projection-time enrichment from `exports/index.tsv`,
  not first-class SQLite columns. For campaign set generation today, join
  `exports/index.tsv` to `primary_pdf_profiles`.
- `$PATRA_DARPAN_CACHE/decoded-corpus/` is local generated output, not tracked source. Its current
  status is useful for review, but it should be rebuilt from runs rather than
  hand-edited.
- `tools/audit-decoder/` is a local workbench only. It is deliberately outside
  the public `web/` app and outside the canonical corpus pipeline.

Recommended next workflow:

```bash
# Continue raster/digital corpus generation in manageable batches.
GEMINI_API_KEY=... uv run python scripts/run_decode_lab.py \
  --set astro-math-indic-raster \
  --run-id build-astro-math-indic-raster \
  --extractor gemini:3-flash-med \
  --tier flex \
  --batch-size 10 \
  --assemble

# Materialize accepted run output into durable generated artifacts.
uv run python scripts/build_decoded_corpus.py \
  --from-run build-astro-math-indic-raster

# Review the generated Markdown against source PDFs.
python3 tools/audit-decoder/server.py
```

---

Hi Ramana. Here's what this project is, what we've built so far, and how
the extraction pipeline works.

## What is Patra Darpan?

Patra Darpan is a corpus of ~2000 academic papers from the Indian Journal
for History of Science (IJHS). The papers cover Indian astronomy,
mathematics, medicine, and related history of science topics. Many papers
contain Sanskrit verses, IAST transliteration with diacritics (ā ī ū ṛ ṣ ṭ),
Greek astronomical symbols (α β γ δ), tables with nakṣatra data, and
mathematical expressions.

The live site is a search/browse interface backed by metadata in TSV files.
The PDFs themselves live in a local corpus (`../patra-darpan/corpus/ijhs/`).

## What is the Semantic Index initiative?

We want to make the **content** of these PDFs searchable — not just the
metadata. That means extracting the text, tables, and images from each PDF
into a structured Markdown representation that can be indexed for search.

The challenge: the corpus spans 60 years (1966–2026). Older papers are
scanned raster images. Newer ones are born-digital but sometimes have
broken font mappings that garble Indic text. Some papers have complex
tables with mixed scripts.

## The Decode Lab

Before building a search index over 2000 PDFs, we built a small
extraction lab on a 5-PDF micro-set to figure out what works. The lab is
in this repo under `lib/decode_lab/`.

The 5 test PDFs:
- `1.pdf` — 2021 born-digital, good English but garbled Sanskrit footnotes
- `01_58_4.pdf` — 2023 born-digital, clean
- `Vol01_1_8_AKBag.pdf` — 1966 scanned, zero text layer
- `Vol26_1_1_KDAbhyankar.pdf` — 1991 scanned, zero text layer
- `Vol44_4_1_PGondhalekar.pdf` — 2009 born-digital, clean text with tables

## The Extractor Design Pattern

The key insight: **local deterministic tools first, then Gemini for what
they can't handle.**

### Step 1: Local baseline (always runs, free, instant)

```
pdfinfo     → page count, producer metadata
pdffonts    → font inventory, Unicode map flags
pdfimages   → image inventory (page, dimensions)
pdftotext   → text extraction per page + bounding boxes
```

This gives us text for born-digital PDFs and tells us exactly where the
problems are: which pages have garbled text (control characters), which
fonts are missing Unicode maps, which pages are scanned with no text.

### Step 2: Risk detection (deterministic)

Instead of silently indexing garbage, we flag it:
- `control_characters` — garbled Indic/Sanskrit text
- `low_text_density` — scanned pages with zero or near-zero text
- `font_missing_unicode_map` — suspect fonts
- `private_use_glyphs` — non-standard Unicode characters

### Step 3: Gemini extraction (on-demand, cached)

Send the **source PDF directly** to Gemini (not rendered images) with a
page-range prompt. Process in 5-page chunks. The prompt is tuned for
this domain:

- IAST diacritics: exact UTF-8 Unicode
- Devanagari: original script, not romanised
- Greek letters: preserved
- Math: LaTeX notation
- Tables: Markdown pipe syntax with multi-row headers
- Footnotes: `[^n]` Markdown syntax
- Figures: `![caption](placeholder)` with position annotation

Four model presets for cost/quality tradeoff:
- `flash-lite` — cheapest, ~$5.65 for the full corpus
- `flash` — balanced
- `3-flash` — HIGH thinking, best quality, slower/higher cost
- `3-flash-med` — MEDIUM thinking, current recommended default

### Step 4: Nakṣatra lookup (deterministic, free)

A small Python dictionary of ~40 known OCR/encoding variants for the
27 traditional nakṣatra names. Fixes things like `Krttikā → Kṛttikā`
that Gemini sometimes misses. Applied automatically after every Gemini
call.

### Step 5: Image extraction

Gemini identifies figures and produces `![caption](figure-N-placeholder)`
with a metadata annotation:

```
![Fig. 1 Yearly variation of the nakṣatra location error...](images/p07_fig01.jpg)
<!-- figure-meta: page=7, position=bottom, type=graph -->
```

The actual image files come from `pdfimages` (Poppler), not from Gemini.
Two cases:

- **Native PDFs**: real figures are separate JPEG objects in the PDF.
  Watermarks/logos filtered by size. Extract with `pdfimages -j`,
  match to Gemini placeholders by page number.
- **Scanned PDFs**: every page IS the image. The rendered page scan
  becomes the figure image. Caption tells the reader where to look.

Image cache: `$PATRA_DARPAN_CACHE/.build~/images/<doc_id>/p07_fig01.jpg`. Extracted once per
PDF, shared across all runs. Run directories symlink to the cache.

### Step 6: Assembly

Concatenate the Gemini chunk outputs into one `document.md` per PDF.
This is what you read — a Markdown file with the full paper content.

## Table extraction outcomes

The nakṣatra table in `1.pdf` (27 rows, 11 columns, mixed IAST + Greek +
numerical data) was the hardest extraction target. We tested progressively:

1. **pdftotext baseline**: table structure detected (caption, bbox, 27 rows)
   but Indic text garbled as control characters, Greek letters missing.
2. **Tesseract**: `san` model hallucinated Devanagari over Latin text.
   `Devanagari` script model recovered structure but dropped all diacritics
   and mangled Greek letters (β→ß, δ→8, γ→y). Rejected.
3. **Gemini 2.0 Flash (plain prompt)**: recovered structure, but cedilla
   for ṣ (ş instead of ṣ), ß for β. Partial.
4. **Gemini 2.0 Flash (combined correction + extraction prompt)**: fixed
   all Greek letters. IAST vowel diacritics (ā ī ū) correct. Underdotted
   consonants (ṛ ṇ ḍ) still missed ~6 names.
5. **Nakṣatra lookup post-step**: deterministic fix for the remaining 6
   names. Final output: all 27 nakṣatra names correct IAST, all Greek
   letters correct, table structure preserved.
6. **Gemini 3 Flash with HIGH thinking**: produced correct IAST natively
   for most names. Lookup needed for only ~2-3 corrections. Also output
   Devanagari verses, LaTeX math, and proper footnote syntax.

Tested on 3 tables from 2 different PDFs with different corruption
patterns. The recipe generalises.

## What we learned

1. **pdftotext is excellent on clean born-digital PDFs.** 62% of the
   corpus is post-2000 and likely has good text layers. No need for
   Gemini on those unless they have font problems.

2. **Scanned PDFs need Gemini.** 25% of the corpus is pre-1990 raster.
   Gemini reads them well, including mathematical notation and Sanskrit.

3. **Broken font mappings are the hardest case.** Some born-digital PDFs
   have fonts that render correctly in viewers but produce control
   characters when text-extracted. Gemini handles these by reading the
   visual rendering.

4. **Caching is essential.** Every Gemini call is cached by SHA-256 of
   (model + prompt + PDF bytes). Re-runs cost nothing. Different model
   presets get separate cache entries.

5. **Gemini 3 Flash with HIGH thinking produces publication-quality
   Markdown** — Devanagari verses, IAST diacritics, LaTeX math, and
   structured tables all correct.

6. **Tesseract was tried and rejected.** The `san` and `san+hin` models
   hallucinated Devanagari over Latin text. The corpus is predominantly
   Latin+IAST+Greek, not native Devanagari.

## Cost analysis for the full 2000-document corpus

The corpus has ~2000 PDFs with this decade distribution:

```
1960s:   46    (raster, needs Gemini)
1970s:  181    (raster, needs Gemini)
1980s:  268    (raster, needs Gemini)
1990s:  257    (mixed — some raster, some early digital)
2000s:  359    (likely born-digital)
2010s:  611    (born-digital)
2020s:  232    (born-digital)
```

Split: ~25% pre-1990 raster, ~13% mixed 1990s, ~62% post-2000 digital.

Average paper is ~12 pages → ~3 Gemini calls per paper (5 pages/chunk).
For 2000 papers: ~6000 Gemini calls.

| Model | Thinking | Cost estimate | Quality |
| --- | --- | --- | --- |
| gemini-2.5-flash-lite | None | ~$6 | Good for clean digital, weaker on scans |
| gemini-2.5-flash | Built-in | ~$15-20 | Good balance |
| gemini-3-flash-preview | HIGH | ~$43 | Publication quality, best on all types |
| gemini-3-flash-preview | MEDIUM | lower than HIGH | Current default from micro-2 evaluation |

**Current recommendation: `gemini:3-flash-med` for corpus-scale Decode Lab
extraction.** The micro-2 comparison showed similar quality to HIGH thinking
with lower cost and roughly 3x faster API time. HIGH remains available for
specific difficult documents.

Alternative: use flash-lite for the 62% clean digital PDFs where
pdftotext already works, and 3-flash only for the 38% that need it.
This halves the cost but doubles the workflow complexity. We haven't
built this hybrid path yet.

All costs are one-time — the cache means re-runs are free.

## How to run it

```bash
# Deterministic only (no API, ~2 seconds)
uv run python scripts/run_decode_lab.py --run-id test1

# With Gemini extraction + assembly
GEMINI_API_KEY=... uv run python scripts/run_decode_lab.py \
  --run-id test1 --extractor gemini:3-flash-med --assemble

# Repair/resume a previous cloud run
GEMINI_API_KEY=... uv run python scripts/run_decode_lab.py \
  --run-id test1 --extractor gemini:3-flash-med --repair --assemble

# Incrementally process the next unfinished docs from a larger campaign set
GEMINI_API_KEY=... uv run python scripts/run_decode_lab.py \
  --set astro-math-indic-digital \
  --run-id build-astro-math-indic-digital \
  --extractor gemini:3-flash-med --tier flex \
  --batch-size 10 --assemble

# Just re-assemble a previous run
uv run python scripts/run_decode_lab.py --assemble-only --run-id test1

# Build durable decoded-corpus artifacts from an accepted run
uv run python scripts/build_decoded_corpus.py \
  --from-run build-astro-math-indic-digital

# Review built documents against source PDFs
python3 tools/audit-decoder/server.py

# See all options
uv run python scripts/run_decode_lab.py --help
```

Exploration/run output lands in `$PATRA_DARPAN_CACHE/.build~/decode-lab/<run_id>/`. Each doc gets:
- `document.md` — the readable Markdown (what you want to look at)
- `fallbacks/` — raw Gemini outputs and cleaned versions
- `review.md` — diagnostic summary
- `pages/` — per-page pdftotext baseline

Accepted run output is materialized into
`$PATRA_DARPAN_CACHE/decoded-corpus/by-doc/<doc_id>/`.
Each built doc gets:
- `document.md` — canonical readable Markdown for downstream consumers
- `manifest.json` — provenance, source PDF, run ID, extractor, hashes, media
- `quality.json` — warnings/errors such as `<<<CONTINUE>>>`, unresolved
  placeholders, figure warnings, and failed chunks
- `source.pdf` — symlink back to the local corpus PDF
- `media/` — copied figures/page renders referenced by `document.md`

## Code layout

```
lib/decode_lab/
  runner.py          — main pipeline orchestrator
  campaign_sets.py   — shared campaign set loader
  model_configs.py   — Gemini presets + the extraction prompt
  gemini_extract.py  — PDF-native page-chunk extraction with cache
  gemini_fallback.py — legacy per-page PNG fallback (kept for reference)
  nakshatra_lookup.py — deterministic Sanskrit name corrections
  assembler.py       — Markdown assembly from run artifacts

scripts/
  run_decode_lab.py  — CLI entry point
  profile_pdfs.py    — PDF profiling and reports
  generate_campaign_sets.py — campaign set generator
  build_decoded_corpus.py — materializes durable decoded-corpus output

tools/
  audit-decoder/     — local PDF/Markdown review workbench

docs/
  pdf-decoding-lab.md    — design contract and acceptance criteria
  decode-lab-status.md   — current progress and decisions
  build-decoded-corpus-prd.md — durable artifact contract
```

## What's next

1. Continue `astro-math-indic-digital` and `astro-math-indic-raster` through
   `gemini:3-flash-med --tier flex` in `--batch-size` chunks.
2. Rebuild `$PATRA_DARPAN_CACHE/decoded-corpus/` from accepted run output after each batch and
   review it with `tools/audit-decoder/`.
3. Investigate and repair the current decoded-corpus warning:
   `Vol28_1_2_SCKak` has one failed-chunk error.
4. Handle `<<<CONTINUE>>>` truncation marker classification before corpus scale.
5. Decide whether `decoded-corpus/` remains ignored/generated, becomes partly
   tracked, or moves to external storage after the 50-doc/full
   astro-math-indic experience.
6. Build the search index on top of the extracted Markdown.
