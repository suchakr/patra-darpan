"""Derive and stage the media allowlist from rendered Markdown image links."""

from __future__ import annotations

import hashlib
import posixpath
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


DEFAULT_MAX_GIT_BYTES = 1_000_000_000
PACK_SAFETY_RESERVE_BYTES = 10 * 1024 * 1024
ALLOWED_MEDIA_SUFFIXES = {".jpg", ".jpeg", ".webp"}
HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
IMAGE_RE = re.compile(r"(?<!\\)!\[[^\]]*\]\(([^)]+)\)")
UNRESOLVED_RE = re.compile(
    r"placeholder|figure-[^/]+-(?:top|middle|bottom)(?:\.[^/]*)?$", re.IGNORECASE
)


@dataclass
class MediaStageReport:
    selected_doc_ids: list[str] = field(default_factory=list)
    image_link_count: int = 0
    media_paths: list[str] = field(default_factory=list)
    media_formats: dict[str, int] = field(default_factory=dict)
    media_bytes: int = 0
    stale_tracked_paths: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    object_bytes_before: int = 0
    projected_object_bytes: int = 0
    object_bytes_after: int | None = None
    applied: bool = False

    @property
    def ok(self) -> bool:
        return not self.errors


def _git(repo: Path, *args: str, input_bytes: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def _strip_nonrendered_markdown(markdown: str) -> str:
    """Remove comments and fenced/inline code before looking for rendered images."""

    markdown = HTML_COMMENT_RE.sub("", markdown)
    visible_lines: list[str] = []
    fence_char: str | None = None
    fence_length = 0
    for line in markdown.splitlines():
        match = FENCE_OPEN_RE.match(line)
        if fence_char is None and match:
            fence_char = match.group(1)[0]
            fence_length = len(match.group(1))
            visible_lines.append("")
            continue
        if fence_char is not None:
            closing = re.match(r"^ {0,3}(`+|~+)\s*$", line)
            if closing and closing.group(1)[0] == fence_char and len(closing.group(1)) >= fence_length:
                fence_char = None
                fence_length = 0
            visible_lines.append("")
            continue
        visible_lines.append(line)

    visible = "\n".join(visible_lines)
    # Inline code spans do not render Markdown syntax inside them.
    return re.sub(r"(`+)(.*?)\1", "", visible, flags=re.DOTALL)


def _git_object_id(repo: Path, path: Path, object_format: str) -> tuple[str, int]:
    size = path.stat().st_size
    digest = hashlib.new(object_format)
    digest.update(f"blob {size}\0".encode("ascii"))
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest(), size


def _object_store_bytes(repo: Path) -> int:
    result = _git(repo, "count-objects", "-v")
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git count-objects failed: {detail}")
    values: dict[str, int] = {}
    for line in result.stdout.decode("ascii", "replace").splitlines():
        key, separator, value = line.partition(":")
        if separator and key in {"size", "size-pack"}:
            values[key] = int(value.strip())
    if "size" not in values or "size-pack" not in values:
        raise RuntimeError("git count-objects did not report loose and packed object sizes")
    # Git reports these values in KiB. Counting loose plus packed objects is a
    # conservative estimate of the eventual pack, with tree/commit reserve added.
    return (values["size"] + values["size-pack"]) * 1024


def _tracked_media_paths(repo: Path) -> list[str]:
    result = _git(repo, "ls-files", "-z", "--", "patra-darpan/papers")
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git ls-files failed: {detail}")
    paths = [p.decode("utf-8") for p in result.stdout.split(b"\0") if p]
    return [p for p in paths if "/media/" in p]


def _head_tracked_media_paths(repo: Path) -> set[str]:
    result = _git(repo, "ls-tree", "-r", "--name-only", "-z", "HEAD", "--", "patra-darpan/papers")
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git ls-tree failed: {detail}")
    paths = {p.decode("utf-8") for p in result.stdout.split(b"\0") if p}
    return {p for p in paths if "/media/" in p}


def _staged_media_paths(repo: Path) -> list[str]:
    result = _git(repo, "diff", "--cached", "--name-only", "-z")
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git diff --cached failed: {detail}")
    paths = [p.decode("utf-8") for p in result.stdout.split(b"\0") if p]
    return [p for p in paths if "/media/" in p]


def _existing_object_ids(repo: Path, object_ids: list[str]) -> set[str]:
    if not object_ids:
        return set()
    payload = ("\n".join(object_ids) + "\n").encode("ascii")
    result = _git(
        repo,
        "cat-file",
        "--batch-check=%(objectname) %(objecttype) %(objectsize)",
        input_bytes=payload,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git cat-file failed: {detail}")
    present: set[str] = set()
    for line in result.stdout.decode("ascii", "replace").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] == "blob":
            present.add(parts[0])
    return present


def _run_git_paths(repo: Path, command: str, paths: list[str]) -> None:
    """Run add/rm in bounded chunks so large corpora do not exceed ARG_MAX."""

    for start in range(0, len(paths), 200):
        chunk = [f":(literal){path}" for path in paths[start : start + 200]]
        if command == "add":
            result = _git(repo, "add", "-f", "--", *chunk)
        elif command == "rm":
            result = _git(repo, "rm", "--cached", "--force", "--", *chunk)
        else:
            raise ValueError(f"unsupported Git path command: {command}")
        if result.returncode:
            detail = result.stderr.decode("utf-8", "replace").strip()
            raise RuntimeError(f"git {command} failed: {detail}")


def plan_referenced_media(
    sanchaya_root: Path,
    doc_ids: list[str] | None = None,
) -> MediaStageReport:
    """Derive the allowlist from rendered links so it cannot drift from Markdown."""

    repo = sanchaya_root.expanduser().resolve()
    report = MediaStageReport()
    repo_check = _git(repo, "rev-parse", "--show-toplevel")
    if repo_check.returncode:
        report.errors.append(f"not a Git repository: {repo}")
        return report
    git_root = Path(repo_check.stdout.decode("utf-8").strip()).resolve()
    if git_root != repo:
        report.errors.append(f"Sanchaya root is not the Git root: {git_root}")
        return report

    papers_root = repo / "patra-darpan" / "papers"
    if doc_ids:
        selected = sorted(set(doc_ids))
        for doc_id in selected:
            if not doc_id or doc_id in {".", ".."} or "/" in doc_id or "\\" in doc_id:
                report.errors.append(f"invalid document ID: {doc_id!r}")
        if report.errors:
            return report
        markdown_paths = [papers_root / doc_id / "document.md" for doc_id in selected]
    else:
        markdown_paths = sorted(papers_root.glob("*/document.md"))
        selected = [path.parent.name for path in markdown_paths]
    report.selected_doc_ids = selected
    if not markdown_paths:
        report.errors.append(f"no exported document.md files found under {papers_root}")
        return report

    media_file_sizes: dict[str, int] = {}
    for markdown_path in markdown_paths:
        if not markdown_path.is_file():
            report.errors.append(f"missing exported Markdown: {markdown_path}")
            continue
        doc_dir = markdown_path.parent.resolve()
        media_root = doc_dir / "media"
        markdown = _strip_nonrendered_markdown(markdown_path.read_text(encoding="utf-8"))
        for match in IMAGE_RE.finditer(markdown):
            raw_target = match.group(1).strip()
            if raw_target.startswith("<") and ">" in raw_target:
                raw_target = raw_target[1 : raw_target.index(">")]
            else:
                raw_target = raw_target.split(maxsplit=1)[0]
            parsed = urlsplit(raw_target)
            if parsed.scheme or parsed.netloc:
                continue
            relative = unquote(parsed.path)
            if not relative:
                continue
            if UNRESOLVED_RE.search(relative):
                report.warnings.append(
                    f"{markdown_path.parent.name}: unresolved image placeholder {relative}"
                )
                continue
            if "\\" in relative or relative.startswith("/"):
                report.errors.append(f"{markdown_path.parent.name}: unsafe image path {relative!r}")
                continue
            normalized = posixpath.normpath(relative)
            if normalized == ".." or normalized.startswith("../"):
                report.errors.append(f"{markdown_path.parent.name}: image path escapes paper: {relative}")
                continue
            if not normalized.startswith("media/"):
                report.errors.append(
                    f"{markdown_path.parent.name}: local image is outside media/: {relative}"
                )
                continue
            candidate = doc_dir.joinpath(*PurePosixPath(normalized).parts)
            try:
                media_root_resolved = media_root.resolve(strict=True)
                resolved = candidate.resolve(strict=True)
                media_root_resolved.relative_to(doc_dir)
                resolved.relative_to(media_root_resolved)
            except (OSError, ValueError):
                report.errors.append(f"{markdown_path.parent.name}: missing or escaping image: {relative}")
                continue
            path_cursor = doc_dir
            has_symlink_component = False
            for part in PurePosixPath(normalized).parts:
                path_cursor /= part
                if path_cursor.is_symlink():
                    has_symlink_component = True
                    break
            if not resolved.is_file() or has_symlink_component:
                report.errors.append(f"{markdown_path.parent.name}: image is not a regular file: {relative}")
                continue
            suffix = resolved.suffix.lower()
            if suffix not in ALLOWED_MEDIA_SUFFIXES:
                report.errors.append(
                    f"{markdown_path.parent.name}: referenced image must be JPG/JPEG/WebP, got {relative}"
                )
                continue
            report.image_link_count += 1
            relative_repo_path = resolved.relative_to(repo).as_posix()
            media_file_sizes[relative_repo_path] = resolved.stat().st_size

    report.media_paths = sorted(media_file_sizes)
    report.media_bytes = sum(media_file_sizes.values())
    report.media_formats = {}
    for path in report.media_paths:
        suffix = PurePosixPath(path).suffix.lower()
        report.media_formats[suffix] = report.media_formats.get(suffix, 0) + 1
    try:
        tracked = _tracked_media_paths(repo)
        head_tracked = _head_tracked_media_paths(repo)
        scope = set(selected)
        tracked_in_scope = [
            path
            for path in tracked
            if len(PurePosixPath(path).parts) >= 5
            and (not doc_ids or PurePosixPath(path).parts[2] in scope)
        ]
        report.stale_tracked_paths = sorted(set(tracked_in_scope) - set(report.media_paths))
        report.object_bytes_before = _object_store_bytes(repo)
        object_format_result = _git(repo, "rev-parse", "--show-object-format")
        if object_format_result.returncode:
            raise RuntimeError("cannot determine Git object format")
        object_format = object_format_result.stdout.decode("ascii").strip()

        candidate_files = [repo / path for path in report.media_paths]
        # Include the paper text and catalog manifest in the cap estimate for
        # new/updated exports, even though this command stages media only.
        candidate_files.extend(path for path in markdown_paths if path.is_file())
        catalog_manifest = repo / "patra-darpan" / "catalog" / "corpus-manifest.jsonl"
        if catalog_manifest.is_file():
            candidate_files.append(catalog_manifest)
        unique_objects: dict[str, int] = {}
        for path in candidate_files:
            oid, size = _git_object_id(repo, path, object_format)
            unique_objects.setdefault(oid, size)
        present = _existing_object_ids(repo, list(unique_objects))
        new_bytes = sum(size for oid, size in unique_objects.items() if oid not in present)
        report.projected_object_bytes = (
            report.object_bytes_before + new_bytes + PACK_SAFETY_RESERVE_BYTES
        )
        if report.projected_object_bytes >= DEFAULT_MAX_GIT_BYTES:
            report.errors.append(
                "projected Git object store would reach the 1,000,000,000-byte limit: "
                f"{report.projected_object_bytes:,} bytes"
            )
    except (OSError, RuntimeError, ValueError) as exc:
        report.errors.append(str(exc))
    return report


def stage_referenced_media(
    sanchaya_root: Path,
    doc_ids: list[str] | None = None,
    *,
    apply: bool = False,
) -> MediaStageReport:
    """Stage the derived allowlist; leave all unreferenced worktree media alone."""

    repo = sanchaya_root.expanduser().resolve()
    report = plan_referenced_media(repo, doc_ids)
    if not apply or not report.ok:
        return report

    try:
        staged_media = _staged_media_paths(repo)
        allowlist = set(report.media_paths)
        tracked = set(_tracked_media_paths(repo))
        head_tracked = _head_tracked_media_paths(repo)
        stale = set(report.stale_tracked_paths)
        for path in staged_media:
            if path in allowlist:
                staged_blob = _git(repo, "rev-parse", f":{path}")
                working_blob = _git(repo, "hash-object", "--", path)
                if (
                    staged_blob.returncode
                    or working_blob.returncode
                    or staged_blob.stdout.strip() != working_blob.stdout.strip()
                ):
                    report.errors.append(f"refusing to overwrite staged media change: {path}")
            elif path not in tracked:
                if path in head_tracked and path not in allowlist:
                    # An earlier invocation may have staged this stale path's removal.
                    continue
                report.errors.append(f"unrelated media is already staged: {path}")
            else:
                report.errors.append(f"unreferenced tracked media has a staged change: {path}")
        if report.errors:
            return report

        new_paths = [path for path in report.media_paths if path not in staged_media]
        _run_git_paths(repo, "add", new_paths)
        tracked_now = set(_tracked_media_paths(repo))
        stale_now = [path for path in report.stale_tracked_paths if path in tracked_now]
        if stale_now:
            _run_git_paths(repo, "rm", stale_now)

        report.object_bytes_after = _object_store_bytes(repo)
        if report.object_bytes_after + PACK_SAFETY_RESERVE_BYTES >= DEFAULT_MAX_GIT_BYTES:
            report.errors.append(
                "Git object store is at or above the 1,000,000,000-byte limit after staging: "
                f"{report.object_bytes_after:,} bytes"
            )
            return report
        report.applied = True
    except (OSError, RuntimeError, ValueError) as exc:
        report.errors.append(str(exc))
    return report
