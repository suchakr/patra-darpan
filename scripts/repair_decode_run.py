"""Compose verified Decode Lab chunks and optionally recover missing ranges."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from lib.config import DECODE_LAB_ROOT
from lib.decode_lab.assembler import assemble_run
from lib.decode_lab.economics import refresh_default
from lib.decode_lab.chunk_integrity import audit_document_chunks, inspect_chunk, read_jsonl
from lib.decode_lab.costs import duration_seconds, summarize_fallbacks


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


@dataclass
class Chunk:
    doc_dir: Path
    run_id: str
    state: dict[str, Any]
    records: list[dict[str, Any]]
    priority: int

    @property
    def start(self) -> int:
        return self.state["page_start"]

    @property
    def end(self) -> int:
        return self.state["page_end"]


def valid_chunks(run_dir: Path, priority: int) -> dict[str, list[Chunk]]:
    rows = read_jsonl(run_dir / "fallbacks.jsonl")
    manifest_path = run_dir / "run-manifest.json"
    run_id = json.loads(manifest_path.read_text()).get("run_id", run_dir.name) if manifest_path.exists() else run_dir.name
    result: dict[str, list[Chunk]] = {}
    for path in sorted(run_dir.rglob("extraction-state.json")):
        state = json.loads(path.read_text(encoding="utf-8"))
        doc_id = state["doc_id"]
        doc_rows = [r for r in rows if r.get("doc_id") == doc_id]
        rejected: set[tuple[int, int]] = set()
        # A repair range is deliberately a fragment of the original document.
        # Auditing it as a whole document invents page gaps and cannot verify its
        # source because source.json lives in the base run. Validate the chunk
        # artifacts here. The completed composite rechecks full coverage and
        # physical source/slice hashes against the copied base source.json.
        is_range_fragment = "ranges" in path.relative_to(run_dir).parts
        if path.parent.parent.name == "by-doc" and not is_range_fragment:
            audit = audit_document_chunks(path.parent.parent.parent, doc_id, records=doc_rows)
            rejected = {(e["page_start"], e["page_end"]) for e in audit["errors"]
                        if "page_start" in e and "page_end" in e}
            if any(e["type"] == "physical_page_input_source_unverifiable" for e in audit["errors"]):
                rejected.update((c["page_start"], c["page_end"]) for c in state.get("gemini_chunks", [])
                                if c.get("page_input"))
        for chunk in state.get("gemini_chunks", []):
            if (chunk["page_start"], chunk["page_end"]) in rejected:
                continue
            inspected = inspect_chunk(path.parent, chunk, doc_rows)
            if inspected["errors"]:
                continue
            matching = [r for r in doc_rows if r.get("page_start") == chunk["page_start"]
                        and r.get("page_end") == chunk["page_end"]
                        and ((r.get("fallback_type") in ("gemini_pdf_extract", "visual_pdf_transcription")
                              and r.get("output_sha256") == inspected["gemini_artifact_sha256"])
                             or (r.get("fallback_type") == "deterministic_postprocess"
                                 and r.get("output_sha256") == inspected["cleaned_artifact_sha256"]
                                 and r.get("input_sha256") == inspected["gemini_artifact_sha256"]))]
            result.setdefault(doc_id, []).append(Chunk(path.parent, run_id, chunk, matching, priority))
    return result


def select_chunks(base_run: Path, repair_runs: list[Path], *,
                  replace_ranges: dict[str, list[tuple[int, int]]] | None = None
                  ) -> tuple[dict[str, list[Chunk]], dict[str, list[tuple[int, int]]]]:
    replace_ranges = replace_ranges or {}
    for doc_id, ranges in replace_ranges.items():
        path = base_run / "by-doc" / doc_id / "extraction-state.json"
        if not path.is_file():
            raise ValueError(f"Replacement document not in base run: {doc_id}")
        state = json.loads(path.read_text(encoding="utf-8"))
        boundaries = {(c["page_start"], c["page_end"]) for c in state["gemini_chunks"]}
        if any(pair not in boundaries for pair in ranges):
            raise ValueError(f"Replacement ranges must match complete base chunk boundaries: {doc_id}: {ranges}")
    base = valid_chunks(base_run, 0)
    repairs: dict[str, list[Chunk]] = {}
    for priority, run in enumerate(repair_runs, 1):
        for doc_id, chunks in valid_chunks(run, priority).items():
            repairs.setdefault(doc_id, []).extend(chunks)
    selected: dict[str, list[Chunk]] = {}
    missing: dict[str, list[tuple[int, int]]] = {}
    for doc_dir in sorted((base_run / "by-doc").iterdir()):
        if not (doc_dir / "extraction-state.json").is_file():
            continue
        state = json.loads((doc_dir / "extraction-state.json").read_text(encoding="utf-8"))
        doc_id = doc_dir.name
        selected[doc_id] = []
        originals = []
        next_page = 1
        for original in sorted(state["gemini_chunks"], key=lambda c: c["page_start"]):
            if original["page_start"] < next_page or original["page_end"] > state["page_count"]:
                raise ValueError(f"Invalid or overlapping base chunk state: {doc_id}: {original}")
            if original["page_start"] > next_page:
                originals.append({"page_start": next_page, "page_end": original["page_start"] - 1})
            originals.append(original)
            next_page = original["page_end"] + 1
        if next_page <= state["page_count"]:
            originals.append({"page_start": next_page, "page_end": state["page_count"]})
        for original in originals:
            start, end = original["page_start"], original["page_end"]
            existing = next((c for c in base.get(doc_id, []) if (c.start, c.end) == (start, end)), None)
            if existing is not None and (start, end) not in replace_ranges.get(doc_id, []):
                selected[doc_id].append(existing)
                continue
            candidates = [c for c in repairs.get(doc_id, []) if start <= c.start <= c.end <= end]
            cursor = start
            while cursor <= end:
                options = sorted((c for c in candidates if c.start == cursor),
                                 key=lambda c: (c.priority, c.end), reverse=True)
                if options:
                    chosen = options[0]
                    selected[doc_id].append(chosen)
                    cursor = chosen.end + 1
                else:
                    next_start = min((c.start for c in candidates if c.start > cursor), default=end + 1)
                    missing.setdefault(doc_id, []).append((cursor, next_start - 1))
                    cursor = next_start
    return selected, missing


def extract_missing(base_run: Path, output_run: Path, missing: dict[str, list[tuple[int, int]]], budget: float) -> Path:
    from dotenv import load_dotenv
    from lib.decode_lab.gemini_extract import extract_document
    from lib.decode_lab.model_configs import ModelConfig

    load_dotenv(PROJECT_ROOT / ".env", override=False)
    sweep = output_run / "sweeps" / "3.8-standard"
    sweep.mkdir(parents=True)
    config = ModelConfig("3.8-flash-med", "gemini-3.8-flash", "MEDIUM", 5, max_output_tokens=32768)
    records: list[dict[str, Any]] = []
    started = datetime.now(UTC).isoformat()
    manifest = {
        "run_id": f"{output_run.name}-3.8-standard", "status": "running", "started_at": started,
        "extractor": "gemini:3.8-flash-med", "service_tier_requested": "standard",
        "max_estimated_cost_usd": budget, "selected_doc_ids": sorted(missing),
    }
    write_json(sweep / "run-manifest.json", manifest)
    try:
        for doc_id, ranges in missing.items():
            source_dir = base_run / "by-doc" / doc_id
            source = json.loads((source_dir / "source.json").read_text(encoding="utf-8"))
            state = json.loads((source_dir / "extraction-state.json").read_text(encoding="utf-8"))
            pending = [(start, min(start + config.chunk_size - 1, end))
                       for first, end in ranges for start in range(first, end + 1, config.chunk_size)]
            while pending:
                if (summarize_fallbacks(records).get("known_estimated_cost_usd") or 0) >= budget:
                    raise RuntimeError("Repair sweep reached its estimated-cost guard.")
                start, end = pending.pop(0)
                current = extract_document(
                    pdf_path=Path(source["local_pdf_path"]), page_count=state["page_count"], doc_id=doc_id,
                    config=config, work_dir=sweep / "ranges" / f"p{start:04d}-p{end:04d}" / "by-doc" / doc_id / "fallbacks",
                    service_tier="standard", bypass_cache=True, page_ranges=[(start, end)], max_attempts_per_chunk=1,
                )
                records.extend(current)
                (sweep / "fallbacks.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
                manifest["cost_summary"] = summarize_fallbacks(records)
                write_json(sweep / "run-manifest.json", manifest)
                failed = [r for r in current if r.get("status") == "failure"]
                # Shrink only unusable content ranges, retaining each paid attempt.
                if start < end and any(any(word in r.get("status_reason", "").lower()
                                          for word in ("no text", "content", "recitation", "max_tokens")) for r in failed):
                    pending[0:0] = [(page, page) for page in range(start, end + 1)]
        manifest["status"] = "complete"
    except Exception:
        manifest["status"] = "failed"
        raise
    finally:
        manifest["finished_at"] = datetime.now(UTC).isoformat()
        manifest["cost_summary"] = summarize_fallbacks(records)
        write_json(sweep / "run-manifest.json", manifest)
    return sweep


def compose_run(base_run: Path, repair_runs: list[Path], output_run: Path, *, allow_api: bool = False,
                budget: float = 1.0, replace_ranges: dict[str, list[tuple[int, int]]] | None = None) -> dict[str, Any]:
    if output_run.exists():
        raise FileExistsError(f"Output already exists; retain evidence and choose a new run ID: {output_run}")
    if output_run.resolve().is_relative_to(base_run.resolve()):
        raise ValueError("Composite output must be outside the source run.")
    selected, missing = select_chunks(base_run, repair_runs, replace_ranges=replace_ranges)
    output_run.parent.mkdir(parents=True, exist_ok=True)
    if missing and not allow_api:
        raise ValueError(f"Unrecovered ranges (use --extract-missing to call 3.8 Standard): {missing}")
    if missing:
        # Preserve the paid sweep even if composition later fails.
        output_run.mkdir()
        sweep = extract_missing(base_run, output_run, missing, budget)
        repair_runs = [*repair_runs, sweep]
        selected, missing = select_chunks(base_run, repair_runs, replace_ranges=replace_ranges)
        if missing:
            raise ValueError(f"Ranges still missing; retained sweep for pagewise follow-up: {missing}")
    # Historical sweeps/backups belong to their source run. Inheriting them
    # duplicates paid evidence in history and can masquerade as a fresh backup.
    def ignore_history(directory: str, names: list[str]) -> set[str]:
        if Path(directory) == base_run:
            return {name for name in names if name == "sweeps" or name.startswith("pre-")}
        return set()
    shutil.copytree(base_run, output_run, symlinks=True, dirs_exist_ok=True, ignore=ignore_history)
    all_rows = [r for r in read_jsonl(base_run / "fallbacks.jsonl") if r.get("page_start") is None]
    provenance = []
    for doc_id, chunks in selected.items():
        dest = output_run / "by-doc" / doc_id
        state = json.loads((dest / "extraction-state.json").read_text(encoding="utf-8"))
        active = []
        for chunk in chunks:
            chunk_state = {**chunk.state, "source_run_id": chunk.run_id, "source_doc_dir": str(chunk.doc_dir)}
            for kind in ("gemini_artifact", "cleaned_artifact"):
                name = chunk.state.get(kind) or f"{doc_id}-p{chunk.start:04d}-p{chunk.end:04d}_{'gemini' if kind == 'gemini_artifact' else 'cleaned'}.md"
                shutil.copy2(chunk.doc_dir / "fallbacks" / name, dest / "fallbacks" / name)
                chunk_state[kind] = name
            active.append(chunk_state)
            all_rows.extend({**r, "source_run_id": chunk.run_id} for r in chunk.records)
            provenance.append({"doc_id": doc_id, "page_start": chunk.start, "page_end": chunk.end,
                               "source_run_id": chunk.run_id, "source_doc_dir": str(chunk.doc_dir)})
        state["gemini_chunks"] = active
        state["updated_at"] = datetime.now(UTC).isoformat()
        write_json(dest / "extraction-state.json", state)
    (output_run / "fallbacks.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in all_rows), encoding="utf-8")
    original_manifest = json.loads((base_run / "run-manifest.json").read_text(encoding="utf-8"))
    manifest = {
        **original_manifest, "run_id": output_run.name, "kind": "verified_chunk_composite",
        "source_run_id": base_run.name, "repair_run_ids": [str(r) for r in repair_runs],
        "explicit_replacement_ranges": replace_ranges or {},
        "extractor": "composite: " + ", ".join(sorted({r["tool_or_model"] for r in all_rows
            if r.get("fallback_type") in ("gemini_pdf_extract", "visual_pdf_transcription") and r.get("tool_or_model")})),
        "service_tier_requested": "mixed: " + ", ".join(sorted({r["service_tier_requested"] for r in all_rows
            if r.get("service_tier_requested")})),
        "source_model_config": original_manifest.get("model_config"),
        "model_config": {"name": "verified-composite"},
        "command": ["scripts/repair_decode_run.py", "--base-run", str(base_run),
                    *[arg for run in repair_runs for arg in ("--repair-run", str(run))],
                    *[arg for doc, pairs in (replace_ranges or {}).items() for start, end in pairs
                      for arg in ("--replace-range", f"{doc}:{start}-{end}")],
                    "--run-id", output_run.name],
        "status": "assembling", "out_root": str(output_run.parent), "corpus_promotion": False,
        "started_at": datetime.now(UTC).isoformat(),
        "cost_summary": {"status": "no_new_api_calls", "api_calls": 0, "gemini_calls": 0, "estimated_cost_usd": 0},
        "sweep_costs": [json.loads((r / "run-manifest.json").read_text()).get("cost_summary")
                        for r in repair_runs if (r / "run-manifest.json").exists()],
    }
    write_json(output_run / "run-manifest.json", manifest)
    assemble_run(output_run)
    audits = [audit_document_chunks(output_run, doc_id, verify_assembly=True) for doc_id in selected]
    write_json(output_run / "chunk-integrity.json", {"documents": audits, "provenance": provenance})
    errors = [a for a in audits if a["errors"]]
    manifest["status"] = "failed" if errors else "complete"
    manifest["finished_at"] = datetime.now(UTC).isoformat()
    manifest["duration_seconds"] = duration_seconds(manifest["started_at"], manifest["finished_at"])
    manifest["chunk_integrity"] = {"document_count": len(audits), "error_count": sum(len(a["errors"]) for a in audits)}
    write_json(output_run / "run-manifest.json", manifest)
    if errors:
        raise ValueError(f"Composite integrity errors: {errors}")
    review = ["# Verified chunk repair", "", f"- Run: `{output_run.name}`", "- Human review decisions remain in the audit tool.",
              "- Original runs and responses are retained.", "", "| Document | Restored PDF pages | Source |", "|---|---|---|"]
    for row in provenance:
        if row["source_run_id"] != base_run.name:
            review.append(f"| `{row['doc_id']}` | {row['page_start']}-{row['page_end']} | `{row['source_run_id']}` |")
    review += ["", f"Verified {len(audits)} documents; no missing artifacts, invalid hashes, or coverage gaps.",
               "Short-output and CONTINUE warnings remain visible in chunk-integrity.json."]
    (output_run / "repair-review.md").write_text("\n".join(review) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Run after a Flex batch. Repairs must include both the raw extraction and its accepted cleaned artifact. "
        "Successful base chunks are retained unless explicitly rejected with --replace-range DOC:START-END. "
        "--extract-missing permits a bounded 3.8 Standard sweep; "
        "without it composition makes no model calls. Stage the verified result with build_decoded_corpus.py."
    ))
    parser.add_argument("--run-root", type=Path, default=DECODE_LAB_ROOT)
    parser.add_argument("--base-run", required=True)
    parser.add_argument("--repair-run", action="append", default=[])
    parser.add_argument("--replace-range", action="append", default=[], metavar="DOC:START-END",
                        help="Reject a known-wrong base chunk even when its files/hashes pass. Repeatable.")
    parser.add_argument("--run-id")
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--extract-missing", action="store_true")
    parser.add_argument("--max-estimated-cost-usd", type=float, default=1.0)
    args = parser.parse_args()
    if args.max_estimated_cost_usd <= 0:
        parser.error("Cost guard must be positive.")
    base = args.run_root / args.base_run
    repairs = [args.run_root / name for name in args.repair_run]
    replace_ranges: dict[str, list[tuple[int, int]]] = {}
    for spec in args.replace_range:
        try:
            doc_id, pair = spec.rsplit(":", 1)
            start, end = (int(n) for n in pair.split("-"))
            if not doc_id or start < 1 or end < start:
                raise ValueError()
            replace_ranges.setdefault(doc_id, []).append((start, end))
        except ValueError:
            parser.error(f"Invalid --replace-range {spec!r}; expected DOC:START-END.")
    if args.plan_only:
        selected, missing = select_chunks(base, repairs, replace_ranges=replace_ranges)
        print(json.dumps({"selected_chunks": {doc: len(chunks) for doc, chunks in selected.items()}, "missing_ranges": missing}, indent=2))
        return
    if not args.run_id or Path(args.run_id).name != args.run_id:
        parser.error("Provide a new single-directory --run-id.")
    manifest = compose_run(base, repairs, args.run_root / args.run_id,
                           allow_api=args.extract_missing, budget=args.max_estimated_cost_usd,
                           replace_ranges=replace_ranges)
    refresh_default(args.run_root)
    print(json.dumps({"run_id": manifest["run_id"], "status": manifest["status"], "chunk_integrity": manifest["chunk_integrity"]}, indent=2))


if __name__ == "__main__":
    main()
