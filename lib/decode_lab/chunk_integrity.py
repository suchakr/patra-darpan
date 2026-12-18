"""Verify Gemini page coverage against real artifacts, not success labels alone."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from lib.decode_lab.pdf_chunks import page_content_error, read_pdf, slice_pdf, validate_page_input


def text_content_error(text: str) -> str | None:
    body = re.sub(r"<!--.*?-->", "", text.replace("<!-- blank-page -->", "Blank page"), flags=re.S)
    body = body.replace("<<<CONTINUE>>>", "")
    if not any(char.isalnum() for char in body):
        return "Extraction contains no transcribed content (empty, whitespace, or markers only)."
    return None


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def inspect_chunk(
    doc_dir: Path, chunk: dict[str, Any], records: list[dict[str, Any]]
) -> dict[str, Any]:
    """Check a chunk and both extraction/postprocess records, including hashes."""
    start, end = chunk.get("page_start"), chunk.get("page_end")
    result: dict[str, Any] = {"page_start": start, "page_end": end, "errors": [], "warnings": []}
    errors = result["errors"]
    if chunk.get("status") != "success":
        errors.append("chunk_not_successful")
        return result
    tag = f"{doc_dir.name}-p{start:04d}-p{end:04d}"
    names = {
        "gemini_artifact": chunk.get("gemini_artifact", f"{tag}_gemini.md"),
        "cleaned_artifact": chunk.get("cleaned_artifact", f"{tag}_cleaned.md"),
    }
    texts: dict[str, str] = {}
    for kind, name in names.items():
        if not isinstance(name, str) or Path(name).name != name:
            errors.append(f"invalid_{kind}_path")
            continue
        path = doc_dir / "fallbacks" / name
        result[kind] = name
        if not path.is_file():
            errors.append(f"missing_{kind}")
            continue
        text = path.read_text(encoding="utf-8")
        texts[kind] = text
        result[f"{kind}_sha256"] = sha256_text(text)
        if text_content_error(text):
            errors.append(f"empty_{kind}")
    rows = [r for r in records if r.get("page_start") == start and r.get("page_end") == end]
    raw_rows = [r for r in rows if r.get("fallback_type") in ("gemini_pdf_extract", "visual_pdf_transcription")]
    accepted_rows = [r for r in rows if r.get("fallback_type") == "deterministic_postprocess"
                     and r.get("status") == "success" and r.get("recommended_action") == "accept"]
    # Comparison packets may contain several models for the same page range.
    raw = next((r for r in reversed(raw_rows) if r.get("output_sha256") == result.get("gemini_artifact_sha256")),
               raw_rows[-1] if raw_rows else None)
    accepted = next((r for r in reversed(accepted_rows)
                     if r.get("output_sha256") == result.get("cleaned_artifact_sha256")
                     and r.get("input_sha256") == result.get("gemini_artifact_sha256")),
                    accepted_rows[-1] if accepted_rows else None)
    if raw is None:
        errors.append("missing_extraction_record")
    elif raw.get("output_sha256") != result.get("gemini_artifact_sha256"):
        errors.append("raw_hash_mismatch")
    if accepted is None:
        errors.append("missing_acceptance_record")
    else:
        if accepted.get("output_sha256") != result.get("cleaned_artifact_sha256"):
            errors.append("cleaned_hash_mismatch")
        if accepted.get("input_sha256") != result.get("gemini_artifact_sha256"):
            errors.append("postprocess_input_hash_mismatch")
    cleaned = texts.get("cleaned_artifact", "")
    result["extraction_method"] = raw.get("tool_or_model") if raw else None
    page_input = raw.get("page_input") if raw else None
    if page_input is not None or chunk.get("page_input") is not None:
        result["page_input"] = page_input
        if not validate_page_input(page_input, start, end) or page_input != chunk.get("page_input"):
            errors.append("invalid_physical_page_input_provenance")
        elif raw.get("input_sha256") != page_input["input_pdf_sha256"]:
            errors.append("input_pdf_hash_mismatch")
        for kind, text in texts.items():
            if page_content_error(text, start, end):
                errors.append(f"invalid_page_markers_{kind}")
    else:
        result["warnings"].append("legacy_full_pdf_page_selection_unverified")
    result["content_chars"] = len(cleaned.strip())
    if cleaned.strip() and len(cleaned.strip()) < 100:
        result["warnings"].append("short_chunk_text_requires_source_check")
    if "<<<CONTINUE>>>" in cleaned:
        result["warnings"].append("continue_marker")
    return result


def audit_document_chunks(
    run_dir: Path,
    doc_id: str,
    *,
    records: list[dict[str, Any]] | None = None,
    verify_assembly: bool = False,
) -> dict[str, Any]:
    doc_dir = run_dir / "by-doc" / doc_id
    rows = records if records is not None else read_jsonl(run_dir / "fallbacks.jsonl")
    rows = [r for r in rows if r.get("doc_id") == doc_id]
    report: dict[str, Any] = {"doc_id": doc_id, "chunks": [], "errors": [], "warnings": []}
    state_path = doc_dir / "extraction-state.json"
    if not state_path.exists():
        if any(r.get("page_start") is not None for r in rows):
            report["errors"].append({"type": "missing_extraction_state"})
        return report
    state = json.loads(state_path.read_text(encoding="utf-8"))
    chunks = state.get("gemini_chunks")
    if not isinstance(chunks, list) or not chunks:
        report["errors"].append({"type": "missing_chunk_states"})
        return report
    page_count = state.get("page_count", 0)
    report["page_count"] = page_count
    cursor = 1
    for chunk in sorted(chunks, key=lambda c: c.get("page_start", 0)):
        start, end = chunk.get("page_start"), chunk.get("page_end")
        if not isinstance(start, int) or not isinstance(end, int) or start < 1 or end < start or end > page_count:
            report["errors"].append({"type": "invalid_chunk_range", "chunk": chunk})
            continue
        if start != cursor:
            report["errors"].append({"type": "page_gap_or_overlap", "expected_start": cursor, "actual_start": start})
        cursor = max(cursor, end + 1)
        inspected = inspect_chunk(doc_dir, chunk, rows)
        report["chunks"].append(inspected)
        for kind in ("errors", "warnings"):
            report[kind].extend({"type": issue, "page_start": start, "page_end": end}
                                for issue in inspected[kind])
    if cursor != page_count + 1:
        report["errors"].append({"type": "page_coverage_incomplete", "next_page": cursor, "page_count": page_count})
    _audit_page_inputs(doc_dir, report)
    _audit_duplicate_chunks(doc_dir, report)
    if verify_assembly:
        _audit_assembly(doc_dir, report)
    return report


def _audit_page_inputs(doc_dir: Path, report: dict[str, Any]) -> None:
    chunks = [c for c in report["chunks"] if c.get("page_input") and not c["errors"]]
    if not chunks:
        return
    try:
        source = json.loads((doc_dir / "source.json").read_text(encoding="utf-8"))
        source_bytes = Path(source["local_pdf_path"]).read_bytes()
        reader = read_pdf(source_bytes, report["page_count"])
        digest = hashlib.sha256(source_bytes).hexdigest()
        for chunk in chunks:
            payload = chunk["page_input"]
            if (payload["source_pdf_sha256"] != digest
                    or payload["input_pdf_sha256"] != hashlib.sha256(
                        slice_pdf(reader, chunk["page_start"], chunk["page_end"])).hexdigest()):
                report["errors"].append({"type": "physical_page_input_source_mismatch",
                                         "page_start": chunk["page_start"], "page_end": chunk["page_end"]})
    except (OSError, KeyError, ValueError) as exc:
        report["errors"].append({"type": "physical_page_input_source_unverifiable", "reason": str(exc)})


def _audit_duplicate_chunks(doc_dir: Path, report: dict[str, Any]) -> None:
    """Flag extensive reused prose in disjoint ranges; hashes alone cannot do this."""
    seen: list[tuple[dict[str, Any], set[tuple[str, ...]]]] = []
    for chunk in report["chunks"]:
        if chunk["errors"]:
            continue
        text = (doc_dir / "fallbacks" / chunk["cleaned_artifact"]).read_text(encoding="utf-8")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        normalized = "".join(c for c in unicodedata.normalize("NFKD", text).casefold()
                             if not unicodedata.combining(c))
        words = re.findall(r"\w+", normalized)
        shingles = {tuple(words[i:i + 5]) for i in range(len(words) - 4)}
        if len(shingles) < 150:
            continue
        for earlier, earlier_shingles in seen:
            if chunk["page_start"] <= earlier["page_end"]:
                continue
            overlap = len(shingles & earlier_shingles) / min(len(shingles), len(earlier_shingles))
            if overlap >= 0.90:
                report["errors"].append({
                    "type": "suspected_duplicate_chunk_content", "page_start": chunk["page_start"],
                    "page_end": chunk["page_end"], "overlaps_content_of": [earlier["page_start"], earlier["page_end"]],
                    "shingle_containment": round(overlap, 4),
                })
        seen.append((chunk, shingles))


def _audit_assembly(doc_dir: Path, report: dict[str, Any]) -> None:
    manifest_path = doc_dir / "assembly-manifest.json"
    md_path = doc_dir / "document.md"
    if not manifest_path.exists() or not md_path.exists():
        report["errors"].append({"type": "missing_assembly_manifest_or_document"})
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    markdown = md_path.read_text(encoding="utf-8")
    if sha256_text(markdown) != manifest.get("document_md_sha256"):
        report["errors"].append({"type": "assembled_document_hash_mismatch"})
    blocks = re.findall(
        r"<!-- decode-chunk: pages=(\d+)-(\d+) source_sha256=([0-9a-f]{64}) -->\n(.*?)\n<!-- /decode-chunk -->",
        markdown, flags=re.S,
    )
    actual = [(int(start), int(end), source_sha, sha256_text(text)) for start, end, source_sha, text in blocks]
    expected = [(c["page_start"], c["page_end"], c.get("cleaned_artifact_sha256")) for c in report["chunks"]]
    if [item[:3] for item in actual] != expected:
        report["errors"].append({"type": "assembled_chunk_coverage_mismatch"})
    declared = [(c["page_start"], c["page_end"], c["source_sha256"], c["assembled_sha256"])
                for c in manifest.get("chunks", [])]
    if actual != declared:
        report["errors"].append({"type": "assembled_chunk_hash_mismatch"})
