import json
import tempfile
import unittest
from pathlib import Path

from lib.decode_lab.economics import batch, flagged, ranges, review_allowance, summary, unique_pages, write_table


class EconomicsTests(unittest.TestCase):
    def test_page_table_uses_explicit_unknown_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"pages.tsv"
            write_table(path, [{"page": 1, "cost": None}])
            self.assertEqual(path.read_text(), "page\tcost\n1\tNA\n")

    def test_batch_lineage(self):
        for name in ("repair-batch-06-sweep", "repair-Vol52-batch06-pagewise",
                     "build-astro-math-indic-50-batch-06-flex"):
            self.assertEqual(batch(name), "astro-math-indic-50-batch-06")
        self.assertEqual(batch("spike-neon-jyotisha-test"), "Experiments")

    def test_review_ranges(self):
        def note(page):
            return flagged({"review_status": "needs-fix", "page": page}, 8)
        self.assertEqual(note("1, 3–5,4"), {1, 3, 4, 5})
        for invalid in ("", "1-9", "5-3", "0", "unknown"):
            self.assertIsNone(note(invalid))
        self.assertEqual(flagged({"review_status": "pass"}, 8), set())
        self.assertEqual(review_allowance(3), 6)
        self.assertEqual(review_allowance(8), 16)
        self.assertIsNone(review_allowance(3, missing_ranges=1))

    def test_retries_and_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            row = dict(doc_id="A", page_start=2, page_end=4, status="partial",
                       fallback_type="gemini_pdf_extract", tool_or_model="test",
                       attempt_count=3, estimated_cost_usd=0.25, cost_attempt_count=1,
                       page_input={"source_pdf_sha256": "same"})
            events = [row, dict(row, cache_hit=True, doc_id="B")]
            (Path(tmp)/"fallbacks.jsonl").write_text("\n".join(map(json.dumps,events)))
            run = dict(api_calls="3", cache_hits="1", run_id="base", run_dir=".")
            rows = list(ranges(Path(tmp), [run, dict(run, api_calls="0", cache_hits="0")], {}))
            self.assertEqual(len(rows), 2)
            self.assertEqual(len(unique_pages(rows)), 3)
            self.assertEqual(summary(rows), ("1/3", "$0.250000"))
            self.assertEqual(summary([dict(rows[0], priced_attempts=0, estimated_cost_usd=None)]), ("0/3", "—"))

    def test_legacy_page_range_uses_run_document_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = dict(doc_id="A", page_start=3, page_end=4, status="partial",
                          fallback_type="gemini_pdf_extract", tool_or_model="test",
                          attempt_count=1, estimated_cost_usd=0.1, cost_attempt_count=1)
            (root/"fallbacks.jsonl").write_text(json.dumps(record))
            run = dict(api_calls="1", cache_hits="0", run_id="base", run_dir=".")
            rows = list(ranges(root, [run], {("base", "A"): ("pdf-sha", "run-documents")}))
            self.assertEqual(rows[0]["source_sha256"], "pdf-sha")
            self.assertEqual(rows[0]["checksum_basis"], "run-documents")
