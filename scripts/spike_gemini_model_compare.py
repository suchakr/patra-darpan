"""Bounded Gemini 3.8 Flash vs Gemini 4 Argon Decode Lab spike.

This is an experiment runner, not a corpus-promotion path. It sends only the
listed page ranges, writes evidence under the shared Decode Lab run root, and
stops if usage/cost cannot be measured or the estimated-cost guard is crossed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from lib.config import DECODE_LAB_ROOT, EXPORTS_DIR, resolve_shared_asset_root
from lib.decode_lab.costs import PRICING_SOURCE_URL, summarize_fallbacks
from lib.decode_lab.gemini_extract import extract_document
from lib.decode_lab.model_configs import ModelConfig
from lib.decode_lab.runner import _load_index_records


load_dotenv(PROJECT_ROOT / ".env", override=False)


DEFAULT_TIER = "flex"
MAX_OUTPUT_TOKENS = 32768
SAMPLES = (
    ("Vol28_2_3_BDatta", 1, 5),
    ("Vol24_4_4_SNSen", 1, 5),
    ("Vol26_3_2_VNSharma", 1, 5),
)
MODELS = (
    ModelConfig(
        name="3.8-flash-med",
        model_name="gemini-3.8-flash",
        thinking_level="MEDIUM",
        chunk_size=5,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    ),
    ModelConfig(
        name="4-argon-med",
        model_name="gemini-4-argon",
        thinking_level="MEDIUM",
        chunk_size=5,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    ),
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _page_count(pdf_path: Path) -> int:
    result = subprocess.run(
        ["pdfinfo", str(pdf_path)], capture_output=True, text=True, check=True
    )
    for line in result.stdout.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    raise RuntimeError(f"pdfinfo did not report a page count: {pdf_path}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _review_markdown(
    run_dir: Path,
    run_id: str,
    tier: str,
    samples: list[dict[str, Any]],
    records: list[dict[str, Any]],
    summaries: dict[str, dict[str, Any]],
    status: str,
) -> str:
    lines = [
        "# Gemini model comparison spike",
        "",
        f"- Run: `{run_id}`",
        f"- Status: `{status}`",
        f"- Service tier: `{tier}` for both models",
        f"- Shared prompt: Decode Lab academic transcription prompt; five-page ranges",
        f"- Output limit: {MAX_OUTPUT_TOKENS:,} tokens per call (including model thinking)",
        "- Corpus promotion: none; these are review candidates only",
        "",
        "## Matched-call results",
        "",
        "| Document / pages | 3.8 Flash | 3.8 cost | Argon | Argon cost | Coverage | Fidelity | Structure | Notes |",
        "|---|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for sample in samples:
        doc_id = sample["doc_id"]
        page_start = sample["page_start"]
        page_end = sample["page_end"]
        result_cells: dict[str, tuple[str, str]] = {}
        for model in ("3.8-flash-med", "4-argon-med"):
            match = next(
                (
                    row
                    for row in records
                    if row.get("doc_id") == doc_id
                    and row.get("page_start") == page_start
                    and row.get("page_end") == page_end
                    and row.get("tool_or_model_version") == model
                    and row.get("fallback_type") == "gemini_pdf_extract"
                ),
                None,
            )
            if match is None:
                result_cells[model] = ("not run", "unknown")
                continue
            status_text = match.get("status_reason", match.get("status", "unknown"))
            cost = match.get("estimated_cost_usd")
            cost_text = f"${cost:.6f}" if isinstance(cost, (int, float)) else "unknown"
            artifact = ""
            output_path = (
                Path("models") / model / doc_id / "fallbacks"
                / f"{doc_id}-p{page_start:04d}-p{page_end:04d}_gemini.md"
            )
            if (run_dir / output_path).exists():
                artifact = f" ([output]({output_path.as_posix()}))"
            result_cells[model] = (f"{status_text}{artifact}", cost_text)
        lines.append(
            f"| `{doc_id}` pp. {page_start}-{page_end} "
            f"({sample['page_count']}p) | {result_cells['3.8-flash-med'][0]} "
            f"| {result_cells['3.8-flash-med'][1]} "
            f"| {result_cells['4-argon-med'][0]} "
            f"| {result_cells['4-argon-med'][1]} | _ / 2 | _ / 2 | _ / 2 |  |"
        )
    lines.extend(
        [
            "",
            "## Review rubric",
            "",
            "Score each dimension 0-2 for each output: 0 = unusable or materially incomplete; "
            "1 = usable with localized repair; 2 = faithful with no material omissions.",
            "",
            "- **Coverage:** all printed text, footnotes, tables, and figures from the five pages are represented.",
            "- **Fidelity:** wording, diacritics, Indic/Greek glyphs, and mathematical notation match the PDF.",
            "- **Structure:** headings, reading order, tables, figure markers, and page transitions are sound.",
            "",
            "## Token and cost summary",
            "",
            "| Model | API calls | Status | Input tokens | Cached input | Output tokens | Thinking tokens | Estimated USD |",
            "|---|---:|---|---:|---:|---:|---:|---:|",
        ]
    )
    for model in ("3.8-flash-med", "4-argon-med"):
        summary = summaries.get(model, {})
        api_calls = summary.get("api_calls", 0)
        estimated = summary.get("estimated_cost_usd")
        cost_text = (
            f"${estimated:.6f}"
            if api_calls and estimated is not None
            else "unknown"
            if api_calls
            else "—"
        )
        status_text = summary.get("status", "not run") if api_calls else "not run"
        lines.append(
            f"| `{model}` | {api_calls} | {status_text} "
            f"| {summary.get('recorded_input_tokens', 0)} "
            f"| {summary.get('recorded_cached_input_tokens', 0)} "
            f"| {summary.get('recorded_output_tokens', 0)} "
            f"| {summary.get('recorded_thinking_tokens', 0)} | {cost_text} |"
        )
    lines.extend(
        [
            "",
            f"Pricing source: {PRICING_SOURCE_URL} (versioned in each call record).",
            "",
            "## Reviewer decision",
            "",
            "- Preferred model: _pending review_",
            "- Reason: _pending review_",
            "- Proceed to remaining failed chunks: _pending review_",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-id",
        default=f"spike-gemini-38-argon-{datetime.now(UTC):%Y%m%d}",
    )
    parser.add_argument("--out-root", type=Path, default=DECODE_LAB_ROOT)
    parser.add_argument("--tier", choices=("standard", "flex"), default=DEFAULT_TIER)
    parser.add_argument("--max-estimated-cost-usd", type=float, default=1.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.max_estimated_cost_usd <= 0:
        parser.error("--max-estimated-cost-usd must be positive")
    run_dir = args.out_root / args.run_id
    if run_dir.exists() and not args.dry_run:
        parser.error(f"Run directory already exists; choose a new --run-id: {run_dir}")

    selected = [doc_id for doc_id, _, _ in SAMPLES]
    records_by_id = _load_index_records(
        EXPORTS_DIR / "index.tsv", resolve_shared_asset_root(), selected
    )
    missing = sorted(set(selected) - records_by_id.keys())
    if missing:
        parser.error(f"Documents missing from exports/index.tsv: {', '.join(missing)}")

    sample_rows: list[dict[str, Any]] = []
    for doc_id, start_page, end_page in SAMPLES:
        record = records_by_id[doc_id]
        if not record.local_pdf_path.is_file():
            parser.error(f"Source PDF not found: {record.local_pdf_path}")
        count = _page_count(record.local_pdf_path)
        if end_page > count:
            parser.error(
                f"Requested pages {start_page}-{end_page} exceed {doc_id} page count {count}"
            )
        sample_rows.append(
            {
                "doc_id": doc_id,
                "title": record.title,
                "source_pdf": str(record.local_pdf_path),
                "source_sha256": _sha256(record.local_pdf_path),
                "page_count": count,
                "page_start": start_page,
                "page_end": end_page,
            }
        )

    if args.dry_run:
        print(f"run_id={args.run_id} tier={args.tier} output_cap={MAX_OUTPUT_TOKENS}")
        for model in MODELS:
            print(f"model={model.name} api_model={model.model_name} thinking={model.thinking_level}")
        for sample in sample_rows:
            print(
                f"doc_id={sample['doc_id']} pages={sample['page_start']}-{sample['page_end']} "
                f"of {sample['page_count']} source={sample['source_pdf']}"
            )
        print(f"planned_api_calls={len(MODELS) * len(sample_rows)} estimated_cost_guard=${args.max_estimated_cost_usd:.2f}")
        return

    if not os.environ.get("GEMINI_API_KEY"):
        parser.error("GEMINI_API_KEY is not present in the process environment")

    run_dir.mkdir(parents=True)
    started_at = _now()
    all_records: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    manifest: dict[str, Any] = {
        "schema_version": "decode-lab-model-spike.v1",
        "run_id": args.run_id,
        "kind": "bounded_model_comparison_spike",
        "status": "running",
        "started_at": started_at,
        "finished_at": None,
        "service_tier_requested": args.tier,
        "max_estimated_cost_usd": args.max_estimated_cost_usd,
        "max_output_tokens_per_call": MAX_OUTPUT_TOKENS,
        "prompt": "Decode Lab shared extraction prompt; identical across models",
        "pricing_source": PRICING_SOURCE_URL,
        "pricing_table_version": "2026-10-21",
        "models": [
            {
                "config_name": model.name,
                "api_model": model.model_name,
                "thinking_level": model.thinking_level,
            }
            for model in MODELS
        ],
        "samples": sample_rows,
        "completed_calls": calls,
        "corpus_promotion": False,
    }
    _write_json(run_dir / "run-manifest.json", manifest)

    stop_reason: str | None = None
    try:
        for sample in sample_rows:
            record = records_by_id[sample["doc_id"]]
            for model in MODELS:
                work_dir = run_dir / "models" / model.name / sample["doc_id"] / "fallbacks"
                current = extract_document(
                    pdf_path=record.local_pdf_path,
                    page_count=sample["page_count"],
                    doc_id=sample["doc_id"],
                    config=model,
                    work_dir=work_dir,
                    service_tier=args.tier,
                    bypass_cache=True,
                    page_ranges=[(sample["page_start"], sample["page_end"])],
                    max_attempts_per_chunk=1,
                )
                all_records.extend(current)
                with (run_dir / "fallbacks.jsonl").open("a", encoding="utf-8") as output:
                    for item in current:
                        output.write(json.dumps(item, ensure_ascii=False) + "\n")

                api_record = next(
                    (item for item in current if item.get("fallback_type") == "gemini_pdf_extract"),
                    None,
                )
                per_call = summarize_fallbacks([api_record] if api_record else [])
                calls.append(
                    {
                        "model": model.model_name,
                        "config_name": model.name,
                        "doc_id": sample["doc_id"],
                        "page_start": sample["page_start"],
                        "page_end": sample["page_end"],
                        "result_status": api_record.get("status") if api_record else "missing_record",
                        "finish_reason": (
                            api_record.get("status_reason") if api_record else "no API record"
                        ),
                        "cost_summary": per_call,
                    }
                )

                summaries = {
                    config.name: summarize_fallbacks(
                        [item for item in all_records if item.get("tool_or_model_version") == config.name]
                    )
                    for config in MODELS
                }
                total_known = sum(
                    float(row.get("estimated_cost_usd") or 0)
                    for row in all_records
                    if row.get("fallback_type") == "gemini_pdf_extract"
                )
                manifest["completed_calls"] = calls
                manifest["cost_summary_by_model"] = summaries
                manifest["known_estimated_cost_usd"] = round(total_known, 8)
                manifest["review_path"] = "review.md"
                _write_json(run_dir / "run-manifest.json", manifest)
                (run_dir / "review.md").write_text(
                    _review_markdown(
                        run_dir, args.run_id, args.tier, sample_rows, all_records, summaries, "running"
                    ),
                    encoding="utf-8",
                )

                if not api_record or api_record.get("cost_status") != "estimated":
                    stop_reason = (
                        "Stopped because this call's provider usage/cost was not fully recorded."
                    )
                    break
                if total_known >= args.max_estimated_cost_usd:
                    stop_reason = "Stopped after reaching the estimated-cost guard."
                    break
            if stop_reason:
                break
    except Exception as exc:
        stop_reason = f"Runner error: {type(exc).__name__}: {exc}"

    manifest["finished_at"] = _now()
    manifest["status"] = "complete" if stop_reason is None else "stopped"
    manifest["stop_reason"] = stop_reason
    manifest["completed_calls"] = calls
    manifest["cost_summary_by_model"] = {
        model.name: summarize_fallbacks(
            [item for item in all_records if item.get("tool_or_model_version") == model.name]
        )
        for model in MODELS
    }
    manifest["overall_cost_summary"] = summarize_fallbacks(all_records)
    _write_json(run_dir / "run-manifest.json", manifest)
    (run_dir / "review.md").write_text(
        _review_markdown(
            run_dir,
            args.run_id,
            args.tier,
            sample_rows,
            all_records,
            manifest["cost_summary_by_model"],
            manifest["status"],
        ),
        encoding="utf-8",
    )
    print(f"run_status={manifest['status']} run_dir={run_dir}")
    if stop_reason:
        print(f"stop_reason={stop_reason}")


if __name__ == "__main__":
    main()
