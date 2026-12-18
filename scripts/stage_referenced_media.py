#!/usr/bin/env python3
"""Dry-run or force-stage only media visibly linked by exported Markdown."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.retrieval_media_git import (
    DEFAULT_MAX_GIT_BYTES,
    MediaStageReport,
    stage_referenced_media,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Derive a media allowlist from visible Markdown image links in Sanchaya. "
            "Only JPG/JPEG/WebP targets are staged; unreferenced media stays untouched."
        )
    )
    parser.add_argument(
        "--sanchaya-root",
        type=Path,
        default=Path(os.environ.get("SANCHAYA_REPO_ROOT", "~/projects/sanchaya")).expanduser(),
    )
    parser.add_argument("--doc-id", action="append", default=[], help="Limit to this paper (repeatable).")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Stage the allowlisted files. Without this flag the command is a dry-run.",
    )
    return parser.parse_args()


def print_report(report: MediaStageReport, *, apply: bool) -> None:
    mode = "Staged" if apply and report.applied else "Dry-run"
    print(
        f"{mode}: docs={len(report.selected_doc_ids)} image-links={report.image_link_count} "
        f"unique-media={len(report.media_paths)} media-bytes={report.media_bytes:,}"
    )
    formats = ", ".join(
        f"{suffix.lstrip('.').upper()}={count}"
        for suffix, count in sorted(report.media_formats.items())
    )
    print(f"Formats: {formats or 'none'}")
    print(
        f"Git object-store estimate: before={report.object_bytes_before:,} bytes "
        f"projected={report.projected_object_bytes:,} bytes "
        f"limit={DEFAULT_MAX_GIT_BYTES:,} bytes (conservative; includes 10 MiB reserve)"
    )
    print(f"Unreferenced tracked media to untrack: {len(report.stale_tracked_paths)}")
    for path in report.media_paths[:10]:
        print(f"MEDIA {path}")
    if len(report.media_paths) > 10:
        print(f"... {len(report.media_paths) - 10} more media paths")
    unresolved = [warning for warning in report.warnings if "unresolved image placeholder" in warning]
    other_warnings = [warning for warning in report.warnings if warning not in unresolved]
    if unresolved:
        print(f"Unresolved image placeholders skipped: {len(unresolved)}")
        for warning in unresolved[:5]:
            print(f"WARNING {warning}", file=sys.stderr)
        if len(unresolved) > 5:
            print(f"WARNING ... {len(unresolved) - 5} more unresolved placeholders", file=sys.stderr)
    for warning in other_warnings:
        print(f"WARNING {warning}", file=sys.stderr)
    for error in report.errors:
        print(f"ERROR {error}", file=sys.stderr)


def main() -> int:
    args = parse_args()
    report = stage_referenced_media(
        args.sanchaya_root,
        args.doc_id or None,
        apply=args.apply,
    )
    print_report(report, apply=args.apply)
    return 0 if report.ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
