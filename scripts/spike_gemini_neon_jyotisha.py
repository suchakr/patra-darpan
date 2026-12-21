"""Compare Neon Flex with the established Flash Flex extraction on three PDF slices.

Outputs stay in a separate Decode Lab run. This script never assembles or
promotes a document. The dollar guard is an estimate, not a provider cap.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.config import DECODE_LAB_ROOT, EXPORTS_DIR, resolve_shared_asset_root
from lib.decode_lab.costs import PRICING_TABLE_VERSION, summarize_fallbacks
from lib.decode_lab.gemini_extract import extract_document
from lib.decode_lab.model_configs import ModelConfig, get_model_config
from lib.decode_lab.runner import _load_index_records

load_dotenv(ROOT / ".env", override=False)

SAMPLES = (
    ("$T_A_T_T_V_A_D_E_P_A_H_Journal_of_Academy", 1, 5),
    ("Vol08_1and2_2_KDSwaminathan", 1, 5),
    ("Vol49_2_3_KPlofker", 1, 5),
)
MODELS = (
    get_model_config("3-flash-med"),
    ModelConfig("4-neon-med", "gemini-4-neon", "MEDIUM", 5, max_output_tokens=32768),
)


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _pages(path: Path) -> int:
    output = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True, check=True).stdout
    return int(next(line.split(":", 1)[1] for line in output.splitlines() if line.startswith("Pages:")))


def _estimate(rows: list[dict]) -> float:
    return sum(float(r.get("estimated_cost_usd") or 0) for r in rows if r.get("fallback_type") == "gemini_pdf_extract")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=f"spike-neon-jyotisha-{datetime.now(UTC):%Y%m%dT%H%M%SZ}")
    parser.add_argument("--out-root", type=Path, default=DECODE_LAB_ROOT)
    parser.add_argument("--max-estimated-cost-usd", type=float, default=2.0)
    parser.add_argument("--neon-tier", choices=("flex", "standard"), default="flex")
    parser.add_argument("--neon-only", action="store_true", help="Run Neon against an already captured Flash baseline")
    parser.add_argument("--first-sample-only", action="store_true")
    parser.add_argument("--skip-first-sample", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.max_estimated_cost_usd <= 0:
        parser.error("cost guard must be positive")
    run = args.out_root / args.run_id
    if run.exists() and not args.dry_run:
        parser.error(f"run already exists: {run}")
    if args.first_sample_only and args.skip_first_sample:
        parser.error("choose only one sample filter")
    selected_samples = SAMPLES[:1] if args.first_sample_only else SAMPLES[1:] if args.skip_first_sample else SAMPLES
    models = MODELS[1:] if args.neon_only else MODELS
    ids = [row[0] for row in selected_samples]
    indexed = _load_index_records(EXPORTS_DIR / "index.tsv", resolve_shared_asset_root(), ids)
    samples = []
    for doc_id, start, end in selected_samples:
        record = indexed.get(doc_id)
        if record is None or not record.local_pdf_path.is_file():
            parser.error(f"PDF unavailable: {doc_id}")
        count = _pages(record.local_pdf_path)
        if end > count:
            parser.error(f"range exceeds PDF: {doc_id}")
        samples.append({"doc_id": doc_id, "title": record.title, "page_start": start,
                        "page_end": end, "page_count": count, "source_pdf": str(record.local_pdf_path),
                        "source_sha256": hashlib.sha256(record.local_pdf_path.read_bytes()).hexdigest()})
    if args.dry_run:
        print(json.dumps({"run_dir": str(run), "samples": samples,
                          "models": [m.model_name for m in models],
                          "neon_tier": args.neon_tier, "estimated_cost_guard_usd": args.max_estimated_cost_usd}, indent=2))
        return
    if not os.environ.get("GEMINI_API_KEY"):
        parser.error("GEMINI_API_KEY unavailable")
    run.mkdir(parents=True)
    rows: list[dict] = []
    report = {"run_id": args.run_id, "status": "running", "samples": samples,
              "models": [m.model_name for m in models], "neon_tier": args.neon_tier,
              "pricing_table_version": PRICING_TABLE_VERSION,
              "estimated_cost_guard_usd": args.max_estimated_cost_usd,
              "calls": [], "corpus_promotion": False}
    _write(run / "run-manifest.json", report)
    try:
        for sample in samples:
            for model in models:
                tier = args.neon_tier if model.name == "4-neon-med" else "flex"
                doc_id = sample["doc_id"]
                current = extract_document(
                    pdf_path=indexed[doc_id].local_pdf_path, page_count=sample["page_count"],
                    doc_id=doc_id, config=model,
                    work_dir=run / "models" / model.name / doc_id / "fallbacks",
                    service_tier=tier, bypass_cache=True,
                    page_ranges=[(sample["page_start"], sample["page_end"])],
                    max_attempts_per_chunk=1,
                )
                rows.extend(current)
                with (run / "fallbacks.jsonl").open("a", encoding="utf-8") as output:
                    for item in current:
                        output.write(json.dumps(item, ensure_ascii=False) + "\n")
                api = next((item for item in current if item.get("fallback_type") == "gemini_pdf_extract"), None)
                report["calls"].append({"doc_id": doc_id, "pages": [sample["page_start"], sample["page_end"]],
                                        "model": model.model_name, "tier": tier, "record": api})
                report["known_estimated_cost_usd"] = round(_estimate(rows), 8)
                _write(run / "run-manifest.json", report)
                if api is None or api.get("cost_status") != "estimated":
                    raise RuntimeError("usage/cost unavailable; stopping before another call")
                if _estimate(rows) >= args.max_estimated_cost_usd:
                    raise RuntimeError("estimated-cost guard reached")
        report["status"] = "complete"
    except Exception as exc:
        report["status"] = "stopped"
        report["stop_reason"] = f"{type(exc).__name__}: {exc}"
    report["summary_by_model"] = {m.name: summarize_fallbacks([
        row for row in rows if row.get("tool_or_model_version") == m.name]) for m in models}
    report["finished_at"] = datetime.now(UTC).isoformat()
    _write(run / "run-manifest.json", report)
    print(json.dumps({"run_dir": str(run), "status": report["status"],
                      "known_estimated_cost_usd": report.get("known_estimated_cost_usd", 0),
                      "stop_reason": report.get("stop_reason")}, indent=2))


if __name__ == "__main__":
    main()
