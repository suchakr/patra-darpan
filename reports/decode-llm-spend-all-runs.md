# Decode Lab · Gemini usage

**$8.220619 known estimate** across 65 runs. Priced attempts 593/887. 102 local cache hits. Unpriced attempts remain unknown. Provider credits and invoice adjustments are outside these estimates.

[Run ledger](decode-run-history.tsv) · [PDF ranges](decode-llm-spend-all-runs-pages.tsv)

## Production and experiments

| Batch | Docs | Unique pages | First pass held | Retried/repaired pages | Priced/attempts | First or pilot USD | Repair USD | Known USD | ¢/page | Run min | Min/100 pp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Calendar | 10 | 159 | 100.0% | 0 (0.0%) | 35/35 | $0.424917 | — | $0.424917 | 0.267 | 21.3 | 13.4 |
| Experiments | 12 | 349 | — | 5 (1.4%) | 26/30 | $1.024201 | — | $1.024201 | 0.293 | 13.5 | 3.9 |
| Other runs | 54 | 1041 | — | 90 (8.6%) | 27/259 | — | $0.224347 | $0.224347 | 0.022 | 105.4 | 10.1 |
| astro-math-indic-50-batch-01 | 10 | 117 | 100.0% | 0 (0.0%) | 26/26 | $0.278711 | — | $0.278711 | 0.238 | 12.8 | 11.0 |
| astro-math-indic-50-batch-02 | 10 | 176 | 100.0% | 0 (0.0%) | 34/34 | $0.390002 | — | $0.390002 | 0.222 | 0.5 | 0.3 |
| astro-math-indic-50-batch-03 | 10 | 165 | 100.0% | 0 (0.0%) | 38/38 | $0.445097 | — | $0.445097 | 0.270 | 21.3 | 12.9 |
| astro-math-indic-50-batch-04 | 10 | 151 | 100.0% | 0 (0.0%) | 49/49 | $0.539903 | — | $0.539903 | 0.358 | 6.8 | 4.5 |
| astro-math-indic-50-batch-05 | 10 | 160 | 100.0% | 0 (0.0%) | 37/37 | $0.431750 | — | $0.431750 | 0.270 | 22.2 | 13.9 |
| astro-math-indic-50-batch-06 | 10 | 238 | 73.1% | 49 (20.6%) | 65/76 | $0.520638 | $0.394333 | $0.914971 | 0.384 | 52.1 | 21.9 |
| astro-math-indic-50-batch-07 | 10 | 186 | 78.0% | 66 (35.5%) | 50/76 | $0.404658 | $0.370693 | $0.775351 | 0.417 | 41.4 | 22.3 |
| astro-math-indic-50-batch-08 | 10 | 270 | 88.9% | 30 (11.1%) | 60/63 | $0.607206 | $0.194402 | $0.801608 | 0.297 | 14.0 | 5.2 |
| jyotisha-10-batch-01 | 10 | 149 | 89.9% | 15 (10.1%) | 34/44 | $0.279541 | $0.382033 | $0.661574 | 0.444 | 43.6 | 29.3 |
| rni-remaining-30-batch-01 | 10 | 165 | 100.0% | 0 (0.0%) | 38/38 | $0.381743 | — | $0.381743 | 0.231 | 0.2 | 0.1 |
| rni-remaining-30-batch-02 | 10 | 160 | 81.2% | 30 (18.8%) | 37/41 | $0.292456 | $0.242032 | $0.534488 | 0.334 | 3.8 | 2.4 |
| rni-remaining-30-batch-03 | 10 | 159 | 87.4% | 20 (12.6%) | 37/41 | $0.298320 | $0.093635 | $0.391955 | 0.247 | 1.4 | 0.9 |

Batch names follow run IDs. Other runs include standalone repairs. Unique pages count once per source checksum and physical position within each group. Legacy requests use document ID when no checksum was recorded. Ranges are inclusive PDF positions requested, with no guarantee of legacy transcription coverage. First pass held estimates pages without a logged failure or subsequent repair. It is an extraction-history proxy and does not measure transcription accuracy. Retry counts include explicit repair sweeps and logged repeated attempts. Run minutes sum recorded API-run durations and exclude waits between sweeps and human review.

## Model and requested tier

| Model | Tier | Priced/attempts | Known USD |
|---|---|---:|---:|
| gemini-2.5-flash | standard | 0/1 | — |
| gemini-3-flash-preview | flex | 540/687 | $5.909609 |
| gemini-3-flash-preview | standard | 0/141 | — |
| gemini-3.8-flash | flex | 0/3 | — |
| gemini-3.8-flash | standard | 47/48 | $1.641947 |
| gemini-4-argon | standard | 3/3 | $0.192126 |
| gemini-4-neon | flex | 0/1 | — |
| gemini-4-neon | standard | 3/3 | $0.476937 |

## Recorded tokens

- Input tokens 5,135,914
- Cached input 2,192,609
- Output tokens 1,963,762
- Thinking tokens 1,888,160

Cached input is part of input. Prices use saved call estimates. A range may bundle retries. Composite copies add no cost. The page appendix records checksum provenance. Historical ranges without an embedded hash can use the corresponding current decoded manifest hash.

Across 13 named production batches, P95 summed processing time was 52.1 minutes. This excludes review and is only a planning proxy for SLA.
