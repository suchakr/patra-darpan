from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pypdf import PdfWriter

from lib.decode_lab.assembler import assemble_run
from lib.decode_lab.chunk_integrity import audit_document_chunks, sha256_text, text_content_error
from lib.decode_lab.gemini_extract import GeminiCallError, _cache_get, _call_gemini, _response_text, extract_document
from lib.decode_lab.model_configs import get_model_config
from scripts.build_decoded_corpus import _build_doc
from scripts.repair_decode_run import compose_run, extract_missing, select_chunks, valid_chunks
from lib.decode_lab.runner import _doc_is_complete


class ChunkIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_fixture(self, name: str, chunks: list[tuple[int, int, str | None]], *, model_layout: bool = False) -> Path:
        run = self.root / name
        doc = run / ("models/model" if model_layout else "by-doc") / "paper"
        (doc / "fallbacks").mkdir(parents=True)
        (run / "run-manifest.json").write_text(json.dumps({"run_id": name}))
        (doc / "source.json").write_text(json.dumps({"doc_id": "paper", "title": "Example paper"}))
        states, rows = [], []
        for start, end, text in chunks:
            tag = f"paper-p{start:04d}-p{end:04d}"
            state = {"page_start": start, "page_end": end, "status": "failure" if text is None else "success"}
            if text is not None:
                for suffix in ("gemini", "cleaned"):
                    filename = f"{tag}_{suffix}.md"
                    (doc / "fallbacks" / filename).write_text(text, encoding="utf-8")
                    state[f"{suffix}_artifact"] = filename
                digest = sha256_text(text)
                rows += [
                    {"doc_id": "paper", "page_start": start, "page_end": end, "fallback_id": f"{tag}-gemini-extract",
                     "fallback_type": "gemini_pdf_extract", "status": "partial", "output_sha256": digest},
                    {"doc_id": "paper", "page_start": start, "page_end": end, "fallback_id": f"{tag}-nakshatra-lookup",
                     "fallback_type": "deterministic_postprocess", "status": "success", "recommended_action": "accept",
                     "input_sha256": digest, "output_sha256": digest},
                ]
            states.append(state)
        (doc / "extraction-state.json").write_text(json.dumps({
            "doc_id": "paper", "page_count": max(end for _, end, _ in chunks), "gemini_chunks": states,
        }))
        (run / "fallbacks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        return run

    def test_whitespace_and_marker_only_are_unusable(self) -> None:
        for text in ("", " \n", "<!-- source: recovered -->\n<<<CONTINUE>>>", "```\n```"):
            self.assertIsNotNone(text_content_error(text))
        self.assertIsNone(text_content_error("ā ṛ 1"))

    def test_poisoned_legacy_cache_is_a_miss(self) -> None:
        key = "a" * 64
        (self.root / f"{key[:16]}.json").write_text(json.dumps({"cache_key": key, "response_text": "\n"}))
        with patch("lib.decode_lab.gemini_extract._CACHE_DIR", self.root):
            self.assertIsNone(_cache_get(key))

    def test_response_parser_ignores_whitespace_and_thoughts(self) -> None:
        response = SimpleNamespace(text=" \n", candidates=[SimpleNamespace(content=SimpleNamespace(parts=[
            SimpleNamespace(text="internal reasoning", thought=True), SimpleNamespace(text="\n", thought=False),
        ]))])
        self.assertIsNone(_response_text(response))

    def test_truncated_response_is_not_cached(self) -> None:
        response = SimpleNamespace(text="Some transcription", usage_metadata=None,
                                   candidates=[SimpleNamespace(finish_reason="MAX_TOKENS")])
        with patch("google.genai.Client") as client, patch("lib.decode_lab.gemini_extract._cache_put") as cache:
            client.return_value.models.generate_content.return_value = response
            with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}):
                with self.assertRaises(GeminiCallError):
                    _call_gemini(b"pdf", "prompt", get_model_config("3-flash-med"), bypass_cache=True)
            cache.assert_not_called()

    def test_empty_result_never_gets_success_state(self) -> None:
        pdf = self.root / "paper.pdf"
        writer = PdfWriter()
        for _ in range(5):
            writer.add_blank_page(width=100, height=100)
        writer.write(pdf)
        meta = {"cache_hit": False, "elapsed_seconds": 0, "usage": {}}
        work = self.root / "paper" / "fallbacks"
        with patch("lib.decode_lab.gemini_extract._upload_pdf", return_value=None), \
                patch("lib.decode_lab.gemini_extract._call_gemini", return_value=("\n", meta)):
            rows = extract_document(pdf_path=pdf, page_count=5, doc_id="paper", config=get_model_config("3-flash-med"),
                                    work_dir=work, bypass_cache=True, max_attempts_per_chunk=1)
        self.assertEqual([r["status"] for r in rows], ["failure"])
        state = json.loads((work.parent / "extraction-state.json").read_text())
        self.assertEqual(state["gemini_chunks"][0]["status"], "failure")

    def test_success_label_cannot_hide_empty_artifacts(self) -> None:
        run = self.run_fixture("empty", [(1, 5, "\n")])
        audit = audit_document_chunks(run, "paper")
        self.assertIn("empty_cleaned_artifact", [r["type"] for r in audit["errors"]])

    def test_missing_acceptance_and_file_are_reported(self) -> None:
        run = self.run_fixture("broken", [(1, 5, "Transcribed text")])
        rows = [json.loads(line) for line in (run / "fallbacks.jsonl").read_text().splitlines()]
        (run / "fallbacks.jsonl").write_text(json.dumps(rows[0]) + "\n")
        (run / "by-doc/paper/fallbacks/paper-p0001-p0005_cleaned.md").unlink()
        issues = {r["type"] for r in audit_document_chunks(run, "paper")["errors"]}
        self.assertTrue({"missing_cleaned_artifact", "missing_acceptance_record"} <= issues)
        assemble_run(run)
        self.assertIn("Incomplete extraction", (run / "by-doc/paper/document.md").read_text())

    def test_missing_all_records_cannot_silently_use_baseline_assembly(self) -> None:
        run = self.run_fixture("no-records", [(1, 1, "Transcribed content")])
        (run / "fallbacks.jsonl").write_text("")
        assemble_run(run)
        self.assertIn("Incomplete extraction", (run / "by-doc/paper/document.md").read_text())

    def test_coverage_gaps_and_overlaps_fail(self) -> None:
        run = self.run_fixture("gap", [(1, 1, "One"), (3, 4, "Three and four")])
        self.assertIn("page_gap_or_overlap", {r["type"] for r in audit_document_chunks(run, "paper")["errors"]})
        run = self.run_fixture("overlap", [(1, 3, "One through three"), (3, 4, "Three and four")])
        self.assertIn("page_gap_or_overlap", {r["type"] for r in audit_document_chunks(run, "paper")["errors"]})

    def test_pagewise_repairs_include_postprocess_and_real_files(self) -> None:
        base = self.run_fixture("base", [(1, 2, None), (3, 3, "Third page text")])
        repairs = self.run_fixture("repair", [(1, 1, "First page text"), (2, 2, "Second page text")], model_layout=True)
        output = self.root / "composite"
        result = compose_run(base, [repairs], output)
        self.assertEqual(result["status"], "complete")
        audit = audit_document_chunks(output, "paper", verify_assembly=True)
        self.assertEqual(audit["errors"], [])
        text = (output / "by-doc/paper/document.md").read_text()
        self.assertLess(text.index("First page text"), text.index("Second page text"))
        self.assertLess(text.index("Second page text"), text.index("Third page text"))
        self.assertEqual(len((output / "fallbacks.jsonl").read_text().splitlines()), 6)
        self.assertFalse((base / "by-doc/paper/document.md").exists())

    def test_empty_success_is_selected_for_recovery(self) -> None:
        base = self.run_fixture("base-empty", [(1, 5, "\n"), (6, 6, "Last page")])
        selected, missing = select_chunks(base, [])
        self.assertEqual(missing, {"paper": [(1, 5)]})
        self.assertEqual([(c.start, c.end) for c in selected["paper"]], [(6, 6)])

    def test_missing_chunk_states_become_repair_ranges(self) -> None:
        base = self.run_fixture("missing-states", [(3, 3, "Third page")])
        path = base / "by-doc/paper/extraction-state.json"
        state = json.loads(path.read_text())
        state["page_count"] = 5
        path.write_text(json.dumps(state))
        _, missing = select_chunks(base, [])
        self.assertEqual(missing, {"paper": [(1, 2), (4, 5)]})

    def test_successful_isolated_repair_range_is_selected(self) -> None:
        fixture = self.run_fixture("range-fixture", [(6, 10, "Recovered page range content")])
        run = self.root / "repair" / "sweeps" / "3.8-standard"
        fragment_doc = run / "ranges" / "p0006-p0010" / "by-doc" / "paper"
        fragment_doc.parent.mkdir(parents=True)
        shutil.copytree(fixture / "by-doc" / "paper", fragment_doc)
        (run / "fallbacks.jsonl").write_bytes((fixture / "fallbacks.jsonl").read_bytes())
        selected = valid_chunks(run, 1)
        self.assertEqual([(chunk.start, chunk.end) for chunk in selected["paper"]], [(6, 10)])

    def test_comparison_records_are_matched_by_artifact_hash(self) -> None:
        run = self.run_fixture("comparison", [(1, 1, "Model A transcription")])
        rows = [json.loads(line) for line in (run / "fallbacks.jsonl").read_text().splitlines()]
        other = [{**r, "output_sha256": "b" * 64, "input_sha256": "b" * 64} for r in rows]
        (run / "fallbacks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows + other))
        self.assertEqual(audit_document_chunks(run, "paper")["errors"], [])

    def test_unusable_repair_range_retries_only_its_pages(self) -> None:
        base = self.run_fixture("pagewise-base", [(1, 2, None), (3, 3, "Existing page three")])
        source = base / "by-doc/paper/source.json"
        source.write_text(json.dumps({"local_pdf_path": str(self.root / "paper.pdf")}))
        def respond(**kwargs):
            start, end = kwargs["page_ranges"][0]
            return [{"doc_id": "paper", "fallback_type": "gemini_pdf_extract", "cache_hit": False,
                     "status": "failure" if start != end else "partial", "status_reason": "no text",
                     "estimated_cost_usd": 0.01}]
        with patch("dotenv.load_dotenv"), patch("lib.decode_lab.gemini_extract.extract_document", side_effect=respond) as extract:
            extract_missing(base, self.root / "pagewise-output", {"paper": [(1, 2)]}, 1.0)
        self.assertEqual([call.kwargs["page_ranges"] for call in extract.call_args_list],
                         [[(1, 2)], [(1, 1)], [(2, 2)]])

    def test_cost_guard_is_checked_before_each_repair_call(self) -> None:
        base = self.run_fixture("budget-base", [(1, 2, None)])
        (base / "by-doc/paper/source.json").write_text(json.dumps({"local_pdf_path": "unused.pdf"}))
        failure = [{"fallback_type": "gemini_pdf_extract", "cache_hit": False, "status": "failure",
                    "status_reason": "no text", "estimated_cost_usd": 0.01}]
        output = self.root / "budget-output"
        with patch("dotenv.load_dotenv"), patch("lib.decode_lab.gemini_extract.extract_document", return_value=failure) as extract:
            with self.assertRaisesRegex(RuntimeError, "cost guard"):
                extract_missing(base, output, {"paper": [(1, 2)]}, 0.01)
        self.assertEqual(extract.call_count, 1)
        manifest = json.loads((output / "sweeps/3.8-standard/run-manifest.json").read_text())
        self.assertEqual(manifest["status"], "failed")

    def test_modified_assembly_is_rejected(self) -> None:
        run = self.run_fixture("assembled", [(1, 1, "First page text"), (2, 2, "Second page text")])
        assemble_run(run)
        self.assertEqual(audit_document_chunks(run, "paper", verify_assembly=True)["errors"], [])
        path = run / "by-doc/paper/document.md"
        path.write_text(path.read_text().replace("Second page text", ""))
        issues = {r["type"] for r in audit_document_chunks(run, "paper", verify_assembly=True)["errors"]}
        self.assertIn("assembled_document_hash_mismatch", issues)
        self.assertIn("assembled_chunk_hash_mismatch", issues)

    def test_failed_replacement_preserves_existing_decoded_document(self) -> None:
        run = self.run_fixture("bad-build", [(1, 5, "\n")])
        (run / "by-doc/paper/document.md").write_text("incomplete")
        decoded = self.root / "decoded"
        dest = decoded / "by-doc/paper"
        dest.mkdir(parents=True)
        (dest / "document.md").write_text("previous candidate")
        with self.assertRaises(ValueError):
            _build_doc(run_dir=run, run_id=run.name, decoded_root=decoded, by_doc_root=decoded / "by-doc",
                       doc_id="paper", allow_replace=True)
        self.assertEqual((dest / "document.md").read_text(), "previous candidate")

    def test_resume_requires_verified_artifacts_and_assembly(self) -> None:
        run = self.run_fixture("resume", [(1, 1, "First page")])
        doc = run / "by-doc/paper"
        (doc / "manifest.json").write_text(json.dumps({"status": "ok"}))
        assemble_run(run)
        self.assertTrue(_doc_is_complete(doc, require_document_md=True, extractor="gemini:3-flash-med"))
        (doc / "fallbacks/paper-p0001-p0001_cleaned.md").write_text("\n")
        self.assertFalse(_doc_is_complete(doc, require_document_md=True, extractor="gemini:3-flash-med"))

    def test_verified_build_records_chunk_integrity(self) -> None:
        run = self.run_fixture("valid-build", [(1, 1, "First page")])
        assemble_run(run)
        decoded = self.root / "decoded-valid"
        row = _build_doc(run_dir=run, run_id=run.name, decoded_root=decoded, by_doc_root=decoded / "by-doc",
                         doc_id="paper", allow_replace=False)
        self.assertEqual(row["status"], "ok")
        quality = json.loads((decoded / "by-doc/paper/quality.json").read_text())
        self.assertEqual(quality["chunk_integrity"]["errors"], [])


if __name__ == "__main__":
    unittest.main()
