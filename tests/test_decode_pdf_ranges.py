from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from lib.decode_lab.chunk_integrity import audit_document_chunks
from lib.decode_lab.assembler import assemble_run
from lib.decode_lab.gemini_extract import GeminiCallError, _cache_key, _call_gemini, extract_document
from lib.decode_lab.model_configs import get_model_config
from lib.decode_lab.pdf_chunks import page_content_error, read_pdf, slice_pdf
from scripts.repair_decode_run import compose_run, select_chunks
from tests import test_decode_chunk_integrity as fixtures


class PdfRangeTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pdf = self.root / "paper.pdf"
        writer = PdfWriter()
        for number in range(1, 29):
            page = writer.add_blank_page(width=100, height=100)
            stream = DecodedStreamObject()
            # Distinguishable page bytes, even where printed numbering conflicts.
            stream.set_data(f"% physical source position {number}; printed number {number + 20}\n".encode())
            page[NameObject("/Contents")] = writer._add_object(stream)
        writer.set_page_label(0, 27, prefix="printed-", start=21)
        writer.write(self.pdf)
        self.config = get_model_config("3-flash-med")

    def fixture(self, name, chunks):
        helper = fixtures.ChunkIntegrityTests()
        helper.root = self.root
        return helper.run_fixture(name, chunks)

    def test_slice_contains_exact_physical_pages_without_original_page_labels(self):
        reader = read_pdf(self.pdf.read_bytes(), 28)
        payload = slice_pdf(reader, 26, 28)
        sliced = PdfReader(io.BytesIO(payload))
        self.assertEqual(len(sliced.pages), 3)
        self.assertNotIn("/PageLabels", sliced.trailer["/Root"])
        for index, page in enumerate(sliced.pages, 26):
            self.assertIn(f"physical source position {index};".encode(), page.get_contents().get_data())
        self.assertEqual(payload, slice_pdf(read_pdf(self.pdf.read_bytes(), 28), 26, 28))

    def test_invalid_counts_and_ranges_fail_before_api(self):
        with patch("lib.decode_lab.gemini_extract._call_gemini") as call:
            with self.assertRaisesRegex(ValueError, "page-count mismatch"):
                extract_document(pdf_path=self.pdf, page_count=27, doc_id="paper", config=self.config,
                                 work_dir=self.root / "invalid/fallbacks")
            call.assert_not_called()
        reader = read_pdf(self.pdf.read_bytes(), 28)
        for start, end in [(0, 1), (2, 1), (28, 29)]:
            with self.assertRaises(ValueError):
                slice_pdf(reader, start, end)

    def test_prompt_uses_attachment_positions_and_original_source_markers(self):
        prompt = self.config.prompt_for_pages(26, 28)
        self.assertIn("Convert ONLY pages 1–3", prompt)
        self.assertIn("physical source PDF positions 26–28", prompt)
        self.assertIn("26, 27, 28", prompt)
        self.assertIn("Never select pages using printed", prompt)

    def test_marker_validation_catches_missing_reordered_and_empty_pages(self):
        valid = "<!-- pdf-page: 26 -->\nA\n<!-- pdf-page: 27 -->\nB\n<!-- pdf-page: 28 -->\nC"
        self.assertIsNone(page_content_error(valid, 26, 28))
        for text in [valid.replace("pdf-page: 27", "pdf-page: 7"),
                     valid.replace("pdf-page: 27", "pdf-page: 28"),
                     valid.replace("\nB\n", "\n\n"), "preamble\n" + valid]:
            self.assertIsNotNone(page_content_error(text, 26, 28))
        self.assertIsNone(page_content_error("<!-- pdf-page: 28 -->\n<!-- blank-page -->", 28, 28))

    def test_extraction_sends_three_pages_not_full_pdf_and_records_input_hash(self):
        text = "\n".join(f"<!-- pdf-page: {n} -->\nTranscription of page {n}." for n in range(26, 29))
        meta = {"cache_hit": False, "elapsed_seconds": 0, "usage": {}}
        work = self.root / "extracted/by-doc/paper/fallbacks"
        with patch("lib.decode_lab.gemini_extract._upload_pdf") as upload, \
             patch("lib.decode_lab.gemini_extract._call_gemini", return_value=(text, meta)) as call:
            records = extract_document(pdf_path=self.pdf, page_count=28, doc_id="paper", config=self.config,
                                       work_dir=work, bypass_cache=True, page_ranges=[(26, 28)])
        upload.assert_not_called()
        payload = call.call_args.args[0]
        self.assertEqual(len(PdfReader(io.BytesIO(payload)).pages), 3)
        self.assertNotIn("uploaded_file", call.call_args.kwargs)
        self.assertEqual(call.call_args.kwargs["page_range"], (26, 28))
        raw = records[0]
        self.assertEqual(raw["input_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(raw["page_input"]["source_pdf_sha256"], hashlib.sha256(self.pdf.read_bytes()).hexdigest())
        self.assertEqual(raw["page_input"]["input_page_count"], 3)
        state = json.loads((work.parent / "extraction-state.json").read_text())
        self.assertEqual(state["gemini_chunks"][0]["page_input"], raw["page_input"])
        # Auditing recomputes payloads from the real source, not just state labels.
        (work.parent / "source.json").write_text(json.dumps({"local_pdf_path": str(self.pdf)}))
        run = self.root / "extracted"
        (run / "fallbacks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        audit = audit_document_chunks(run, "paper")
        self.assertNotIn("physical_page_input_source_mismatch", [e["type"] for e in audit["errors"]])
        with patch("lib.decode_lab.image_extract.replace_figure_placeholders", side_effect=lambda text, *a, **kw: text) as figures:
            assemble_run(run)
        self.assertEqual(figures.call_args.kwargs["printed_page_offset"], 0)
        raw["page_input"]["source_pdf_sha256"] = "a" * 64
        state["gemini_chunks"][0]["page_input"] = raw["page_input"]
        (work.parent / "extraction-state.json").write_text(json.dumps(state))
        (run / "fallbacks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        self.assertIn("physical_page_input_source_mismatch", [e["type"] for e in audit_document_chunks(run, "paper")["errors"]])

    def test_new_cache_identity_cannot_reuse_old_whole_pdf_result(self):
        payload = slice_pdf(read_pdf(self.pdf.read_bytes(), 28), 26, 28)
        old = _cache_key(self.config.name, self.config.model_name, "Convert ONLY pages 26–28", self.pdf.read_bytes())
        new = _cache_key(self.config.name, self.config.model_name, self.config.prompt_for_pages(26, 28), payload)
        self.assertNotEqual(old, new)

    def test_invalid_markers_are_not_cached_and_poisoned_cache_is_ignored(self):
        response = SimpleNamespace(text="Wrong page transcription", usage_metadata=None,
                                   candidates=[SimpleNamespace(finish_reason="STOP")])
        with patch("google.genai.Client") as client, patch("lib.decode_lab.gemini_extract._cache_put") as cache, \
             patch("lib.decode_lab.gemini_extract._cache_lookup", return_value=("Wrong cached content", {"legacy_cache_hit": False})), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}):
            client.return_value.models.generate_content.return_value = response
            with self.assertRaisesRegex(GeminiCallError, "Invalid page content"):
                _call_gemini(b"payload", "prompt", self.config, page_range=(26, 28))
            cache.assert_not_called()
            client.return_value.models.generate_content.assert_called_once()

    def test_sdk_does_not_add_unrecorded_retries(self):
        response = SimpleNamespace(text="Transcribed source content", usage_metadata=None,
                                   candidates=[SimpleNamespace(finish_reason="STOP")])
        with patch("google.genai.Client") as client, patch("lib.decode_lab.gemini_extract._cache_put"), \
             patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}):
            client.return_value.models.generate_content.return_value = response
            _call_gemini(b"payload", "prompt", self.config, bypass_cache=True)
            options = client.call_args.kwargs["http_options"]
            self.assertEqual(options.retry_options.attempts, 1)
            self.assertEqual(options.timeout, 180_000)

    def test_known_bad_success_can_be_replaced_without_editing_original_run(self):
        base = self.fixture("base", [(1, 1, "Keep this page"), (2, 3, "Wrong successful content")])
        repair = self.fixture("repair", [(2, 2, "Restored second page"), (3, 3, "Restored third page")])
        before = (base / "by-doc/paper/extraction-state.json").read_bytes()
        _, missing = select_chunks(base, [], replace_ranges={"paper": [(2, 3)]})
        self.assertEqual(missing, {"paper": [(2, 3)]})
        output = self.root / "composed"
        compose_run(base, [repair], output, replace_ranges={"paper": [(2, 3)]})
        text = (output / "by-doc/paper/document.md").read_text()
        self.assertNotIn("Wrong successful", text)
        self.assertIn("Keep this page", text)
        self.assertIn("Restored third", text)
        self.assertEqual(before, (base / "by-doc/paper/extraction-state.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "boundaries"):
            select_chunks(base, [], replace_ranges={"paper": [(2, 2)]})
        with self.assertRaisesRegex(ValueError, "not in base"):
            select_chunks(base, [], replace_ranges={"unknown": [(2, 3)]})

    def test_extensive_duplicate_content_in_disjoint_chunks_blocks_assembly(self):
        prose = " ".join(f"unique{i} scientific discussion alpha beta" for i in range(100))
        run = self.fixture("duplicate", [(1, 5, prose), (6, 8, prose + " Extra ending")])
        errors = audit_document_chunks(run, "paper")["errors"]
        self.assertIn("suspected_duplicate_chunk_content", [e["type"] for e in errors])
        _, missing = select_chunks(run, [])
        self.assertEqual(missing, {"paper": [(6, 8)]})

    def test_short_repeated_headers_are_not_duplicate_content(self):
        run = self.fixture("headers", [(1, 1, "History of astronomy"), (2, 2, "History of astronomy")])
        self.assertEqual(audit_document_chunks(run, "paper")["errors"], [])

    def test_composing_an_existing_mixed_model_run_keeps_actual_raw_records(self):
        base = self.fixture("mixed", [(1, 1, "Existing fallback text")])
        (base / "pre-repair-decoded").mkdir()
        (base / "sweeps").mkdir()
        path = base / "by-doc/paper/extraction-state.json"
        state = json.loads(path.read_text())
        state["tool_or_model"] = "original-flex-model"
        path.write_text(json.dumps(state))
        path = base / "fallbacks.jsonl"
        rows = [json.loads(s) for s in path.read_text().splitlines()]
        rows[0]["tool_or_model"] = "actual-standard-repair-model"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        output = self.root / "mixed-composite"
        compose_run(base, [], output)
        self.assertFalse((output / "pre-repair-decoded").exists())
        self.assertFalse((output / "sweeps").exists())
        self.assertEqual(audit_document_chunks(output, "paper", verify_assembly=True)["errors"], [])
        self.assertIn("actual-standard-repair-model", (output / "fallbacks.jsonl").read_text())


if __name__ == "__main__":
    unittest.main()
