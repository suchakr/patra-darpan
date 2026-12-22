"""Project Decode Lab evidence into additive usage and current review metrics."""
import csv
import json
import math
import re
from collections import defaultdict
from decimal import Decimal


from lib.config import DECODE_LAB_ROOT, DECODED_CORPUS_ROOT, PROJECT_ROOT, REPORTS_DIR
from lib.decode_lab.costs import write_run_history

STATE = PROJECT_ROOT / "tools/audit-decoder/.state"
PREFIX = "decode-llm-spend-all-runs"


def batch(run):
    if run.startswith(("pilot-", "spike-")):
        return "Experiments"
    if "batch06" in run or run.startswith("repair-batch-06"):
        return "astro-math-indic-50-batch-06"
    match = re.search(r"(?:astro-math-indic-50|jyotisha-10|rni-remaining-30)-batch-\d+", run)
    if match:
        return match[0]
    return "Calendar" if "astro-calendar" in run else "Other runs"


def flagged(note, count):
    if note.get("review_status") not in ("needs-fix", "minor", "bad-source"):
        return set()
    pages = set()
    for part in re.split(r"[,;]", note.get("page", "")):
        m = re.fullmatch(r"\s*(\d{1,6})(?:\s*[-–]\s*(\d{1,6}))?\s*", part)
        if not m:
            return None
        a, b = int(m[1]), int(m[2] or m[1])
        if not 1 <= a <= b <= count:
            return None
        pages.update(range(a, b + 1))
    return pages


def review_allowance(page_count, missing_ranges=0):
    return None if missing_ranges else 2 * page_count


def lines(path):
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                yield json.loads(line)


def ranges(root, runs, source_sha_by_doc):
    for run in runs:
        # Composite packets carry copies of earlier calls.
        if not (int(run["api_calls"]) or int(run["cache_hits"])):
            continue
        path = root / run["run_dir"].removeprefix(".build~/decode-lab/")
        for x in lines(path / "fallbacks.jsonl"):
            if x.get("fallback_type") != "gemini_pdf_extract":
                continue
            hit = bool(x.get("cache_hit"))
            usage = {} if hit else x.get("usage") or {}
            cost = 0 if hit else x.get("estimated_cost_usd")
            attempts = 0 if hit else int(x.get("attempt_count") or 1)
            source = x.get("page_input") or {}
            source_sha = source.get("source_pdf_sha256")
            checksum_basis = "page-input" if source_sha else None
            if not source_sha:
                source_sha, checksum_basis = source_sha_by_doc.get((run["run_id"], x["doc_id"]), (None, None))
            if not source_sha:
                source_sha, checksum_basis = source_sha_by_doc.get((None, x["doc_id"]), (None, None))
            yield dict(run_id=run["run_id"], batch=batch(run["run_id"]),
                       doc_id=x["doc_id"], event_time=x.get("created_at"),
                       pdf_page_start_1based=x["page_start"], pdf_page_end_1based=x["page_end"],
                       numbering=source.get("page_numbering", "legacy-request"),
                       source_sha256=source_sha, checksum_basis=checksum_basis or "unavailable",
                       model=x["tool_or_model"], service_tier=x.get("service_tier_requested"),
                       status=x["status"], cache_hit=hit, api_attempts=attempts,
                       priced_attempts=(0 if hit else int(x["cost_attempt_count"])
                                        if x.get("cost_attempt_count") is not None
                                        else int(cost is not None)),
                       cost_status="cache" if hit else x.get("cost_status", "unknown"),
                       input_tokens=usage.get("prompt_token_count"),
                       cached_input=usage.get("cached_content_token_count"),
                       output_tokens=usage.get("candidates_token_count"),
                       thinking_tokens=usage.get("thoughts_token_count"), estimated_cost_usd=cost)


def usd(rows):
    return sum((Decimal(str(x["estimated_cost_usd"] or 0)) for x in rows), Decimal())


def write_table(path, rows):
    with path.open("w", newline="") as out:
        if rows:
            writer = csv.DictWriter(out, list(rows[0]), delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows({key: value if value not in (None, "") else "NA"
                              for key, value in row.items()} for row in rows)


def unique_pages(rows):
    return {(x["source_sha256"] or x["doc_id"], p) for x in rows
            for p in range(x["pdf_page_start_1based"], x["pdf_page_end_1based"] + 1)}


def summary(rows):
    if not rows:
        return "0/0", "—"
    calls = sum(x["api_attempts"] for x in rows)
    priced = sum(x["priced_attempts"] for x in rows)
    return f"{priced}/{calls}", f"${usd(rows):.6f}" if priced or not calls else "—"


def refresh(local_only=False):
    root = DECODE_LAB_ROOT
    if not root.is_dir() or not any(root.glob("*/run-manifest.json")):
        raise ValueError("Missing Decode Lab evidence")
    ledger = REPORTS_DIR / "decode-run-history.tsv"
    if not local_only:
        write_run_history(root, ledger)
    with ledger.open() as f:
        runs = list(csv.DictReader(f, delimiter="\t"))
    source_sha_by_doc = {}
    for run in runs:
        folder = root / run["run_dir"].removeprefix(".build~/decode-lab/")
        for doc in lines(folder / "documents.jsonl"):
            if doc.get("sha256"):
                source_sha_by_doc[(run["run_id"], doc["doc_id"])] = (doc["sha256"], "run-documents")
        for manifest_path in folder.rglob("by-doc/*/manifest.json"):
            try:
                doc_manifest = json.loads(manifest_path.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            if doc_manifest.get("source_pdf_sha256"):
                source_sha_by_doc.setdefault((run["run_id"], doc_manifest.get("doc_id", manifest_path.parent.name)),
                                             (doc_manifest["source_pdf_sha256"], "run-document-manifest"))
    for path in (DECODED_CORPUS_ROOT / "by-doc").glob("*/manifest.json"):
        try:
            manifest = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        digest = manifest.get("source_pdf_sha256")
        if digest:
            source_sha_by_doc.setdefault((None, manifest.get("doc_id", path.parent.name)),
                                         (digest, "current-decoded-manifest"))
    rows = list(ranges(root, runs, source_sha_by_doc))
    groups = defaultdict(list)
    models = defaultdict(list)
    by_run = defaultdict(list)
    docs = defaultdict(list)
    sources = {}
    durations = defaultdict(float)
    for run in runs:
        if int(run["api_calls"]) and run["duration_seconds"]:
            durations[batch(run["run_id"])] += float(run["duration_seconds"]) / 60
        folder = root / run["run_dir"].removeprefix(".build~/decode-lab/")
        for doc in lines(folder / "documents.jsonl"):
            if doc.get("sha256") and doc.get("page_count"):
                sources[doc["sha256"]] = doc["page_count"]
    for x in rows:
        groups[x["batch"]].append(x)
        models[x["model"], x["service_tier"]].append(x)
        by_run[x["run_id"]].append(x)
        docs[x["doc_id"]].append(x)
    for run in runs:
        events = by_run[run["run_id"]]
        if (usd(events) != Decimal(run["known_estimated_cost_usd"] or 0)
                or sum(x["api_attempts"] for x in events) != int(run["api_calls"])
                or sum(x["cache_hit"] for x in events) != int(run["cache_hits"])):
            raise ValueError(f"Usage mismatch in {run['run_id']}")
    if local_only:
        return review_report(docs, sources, durations)
    write_table(REPORTS_DIR / f"{PREFIX}-pages.tsv", rows)
    coverage, amount = summary(rows)
    report = ["# Decode Lab · Gemini usage", "",
              f"**{amount} known estimate** across {len(runs)} runs. Priced attempts {coverage}. "
              f"{sum(x['cache_hit'] for x in rows)} local cache hits. Unpriced attempts remain unknown. "
              "Provider credits and invoice adjustments are outside these estimates.", "",
              "[Run ledger](decode-run-history.tsv) · [PDF ranges](decode-llm-spend-all-runs-pages.tsv)", "",
              "## Production and experiments", "",
              "| Batch | Docs | Unique pages | First pass held | Retried/repaired pages | Priced/attempts | First or pilot USD | Repair USD | Known USD | ¢/page | Run min | Min/100 pp |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    timings = []
    for name, group in sorted(groups.items()):
        fixes = [x for x in group if x["run_id"].startswith("repair-")]
        first = [x for x in group if not x["run_id"].startswith("repair-")]
        pages = unique_pages(group)
        initial = unique_pages(first)
        failed = unique_pages([x for x in first if x["status"] == "failure"])
        clean = initial - failed - unique_pages(fixes)
        success = f"{100*len(clean)/len(initial):.1f}%" if initial and name not in ("Experiments","Other runs") else "—"
        retry = unique_pages(fixes + [x for x in first if x["api_attempts"] > 1])
        minutes = durations[name]
        if minutes and name not in ("Experiments", "Other runs"):
            timings.append(minutes)
        share, total = summary(group)
        rate = f"{100*usd(group)/len(pages):.3f}" if total != "—" and pages else "—"
        report.append(f"| {name} | {len({x['doc_id'] for x in group})} | {len(pages)} | {success} | {len(retry)} ({100*len(retry)/len(pages):.1f}%) | {share} | {summary(first)[1]} | {summary(fixes)[1]} | {total} | {rate} | {minutes:.1f} | {minutes*100/len(pages):.1f} |")
    report += ["", "Batch names follow run IDs. Other runs include standalone repairs. "
               "Unique pages count once per source checksum and physical position within each group. Legacy requests use document ID when no checksum was recorded. "
               "Ranges are inclusive PDF positions requested, with no guarantee of legacy transcription coverage. "
               "First pass held estimates pages without a logged failure or subsequent repair. It is an extraction-history proxy and does not measure transcription accuracy. Retry counts include explicit repair sweeps and logged repeated attempts. "
               "Run minutes sum recorded API-run durations and exclude waits between sweeps and human review.", "",
               "## Model and requested tier", "",
               "| Model | Tier | Priced/attempts | Known USD |","|---|---|---:|---:|"]
    for (model, tier), group in sorted(models.items()):
        share, total = summary(group)
        report.append(f"| {model} | {tier} | {share} | {total} |")
    report += ["", "## Recorded tokens", ""]
    for key in ("input_tokens", "cached_input", "output_tokens", "thinking_tokens"):
        report.append(f"- {key.replace('_',' ').capitalize()} {sum(x[key] or 0 for x in rows):,}")
    report += ["", "Cached input is part of input. Prices use saved call estimates. "
               "A range may bundle retries. Composite copies add no cost. "
               "The page appendix records checksum provenance. Historical ranges without an embedded hash can use the corresponding current decoded manifest hash.", ""]
    if timings:
        report.append(f"Across {len(timings)} named production batches, P95 summed processing time was {sorted(timings)[math.ceil(.95*len(timings))-1]:.1f} minutes. This excludes review and is only a planning proxy for SLA.")
    (REPORTS_DIR / f"{PREFIX}.md").write_text("\n".join(report)+"\n")
    review_report(docs, sources, durations)


def review_report(docs, sources, durations):
    if not (DECODED_CORPUS_ROOT / "manifest.jsonl").exists():
        return
    notes = json.loads((STATE/"state.json").read_text())["annotations"] if (STATE/"state.json").exists() else {}
    sets = PROJECT_ROOT / "decode-lab/sets"
    kinds = defaultdict(set)
    for kind in ("digital", "raster"):
        for line in (sets/f"astro-math-indic-{kind}.txt").read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                kinds[kind].add(line.split("#")[0].strip())
    records = {}
    totals = defaultdict(list)
    for item in lines(DECODED_CORPUS_ROOT/"manifest.jsonl"):
        key = item["doc_id"]
        folder = DECODED_CORPUS_ROOT/"by-doc"/key
        m = json.loads((folder/"manifest.json").read_text())
        digest = m.get("source_pdf_sha256")
        q = json.loads((folder/"quality.json").read_text())
        integrity = q.get("chunk_integrity") or {}
        count = sources.get(digest) or integrity.get("page_count") or 0
        events = [x for x in docs.get(key, []) if x["batch"] != "Experiments"
                  and x["source_sha256"] in (None, digest)]
        cost = summary(events)[1] if events else "—"
        records[key] = dict(batch=batch(m["run_id"]), minutes=round(durations[batch(m["run_id"])],1), pages=count, cost=cost, sha256=digest, coverage=summary(events)[0])
        if not count:
            continue
        note = notes.get(key, {})
        assessed = bool(integrity.get("chunks")) and not (
            integrity.get("errors") or integrity.get("warnings") or q.get("errors") or q.get("warnings")
        )
        data = (digest or key, count, events, assessed, note.get("review_status") == "pass", flagged(note,count))
        totals["All"].append(data)
        totals[batch(m["run_id"])].append(data)
        memberships = [kind for kind, ids in kinds.items() if key in ids]
        for kind in memberships or ["outside"]:
            totals["Selection set · " + kind].append(data)
    STATE.mkdir(exist_ok=True, parents=True)
    (STATE/"metrics.json").write_text(json.dumps(records))
    report = ["# Current decoded papers · local review snapshot", "",
              "| Group | PDFs | Pages | Clean checks | Pass PDFs | Pass pages | Known USD | Priced/attempts | ¢/pass page | Flagged pages | 2× allowance | Missing page ranges |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for label, items in sorted(totals.items()):
        seen, flags = {}, set()
        events = []
        missing = clean = 0
        for sha, count, calls, checked, passed, pages in items:
            seen[sha] = count, passed or seen.get(sha,(0,False))[1]
            events.extend(calls)
            clean += int(checked)
            missing += pages is None
            flags.update((sha,p) for p in pages or ())
        n = sum(c for c,_ in seen.values())
        accepted = sum(c for c,a in seen.values() if a)
        coverage, amount = summary(events)
        if not events:
            amount = "—"
        rate = f"{100*usd(events)/accepted:.3f}" if accepted and amount != "—" else "—"
        allowance_value = review_allowance(len(flags), missing)
        allowance = str(allowance_value) if allowance_value is not None else "incomplete"
        report.append(f"| {label} | {len(seen)} | {n} | {clean} | {sum(1 for _, passed in seen.values() if passed)} | {accepted} | {amount} | {coverage} | {rate} | {len(flags)} | {allowance} | {missing} |")
    report += ["", "Selection-set rows can overlap. Rates show known cost per human-passed page with pass-page counts beside them. A partial review can make this rate appear high. "
               "Clean means chunk checks recorded with no quality or integrity warnings/errors. Pass reflects local decisions. "
               "Minor, Needs fix and Bad source supply distinct flagged PDF pages. The doubled allowance can exceed the document page count as a safety margin. "
               "Unreviewed papers have unknown workload. Flags reflect current notes only, so they measure outstanding work and exclude resolved issues."]
    (STATE/"review.md").write_text("\n".join(report)+"\n")


def refresh_default(root):
    if root.resolve() == DECODE_LAB_ROOT.resolve():
        refresh()

if __name__ == "__main__":
    refresh()
