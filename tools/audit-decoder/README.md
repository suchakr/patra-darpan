# audit-decoder

Local review workbench for comparing decoded Markdown against source PDFs.

Run from the repository root:

```bash
python3 tools/audit-decoder/server.py
```

Then open the printed local URL.

The tool reads `$PATRA_DARPAN_CACHE/decoded-corpus/manifest.jsonl` and each
`$PATRA_DARPAN_CACHE/decoded-corpus/by-doc/<doc-id>/manifest.json`. Review state is kept inside
`tools/audit-decoder/.state/`, which is ignored by git.

The Markdown pane defaults to raw text. Rendered preview uses browser-loaded
`markdown-it` and KaTeX CDN assets when available; raw text remains the audit
source of truth.

## Review and costs

Choose **Pass** and **Save** to accept a paper. New has no saved note, Notes
includes Minor and Unreviewed, and Fix includes Needs fix and Bad source.
Click the detail line under a title to open machine diagnostics. PDF links
appear when a diagnostic supplies a page. Machine warnings remain after Pass.

The dropdown shows passed / distinct selected IDs, including pending conversions.
The strip below counts decoded members only. Search narrows the filter pills.
Sets overlap. Global totals count papers once. Costs exclude experiments and
unknown charges. Minutes sum recorded API runs for a matching batch.

For Minor, Needs fix or Bad source, enter physical PDF pages such as `2, 5-7`.
The local [review snapshot](.state/review.md) doubles distinct flagged pages
for planning. An unspecified range leaves the estimate incomplete. Saving or
clearing a note refreshes this snapshot. It measures current flags only.

Default conversion, repair and corpus build commands refresh the
[spend report](../../reports/decode-llm-spend-all-runs.md) and local metrics.
Regenerate from the full shared cache with
`uv run python scripts/run_decode_lab.py --history-only`. Reload the browser
after new runs. No model calls are required.
