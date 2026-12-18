"""Model configurations for Gemini-based PDF extraction.

Four presets covering different cost/quality tradeoffs:

- ``flash-lite``  — cheapest, no thinking (~$5.65/corpus)
- ``flash``       — balanced, medium thinking
- ``3-flash-med`` — Gemini 3 Flash, medium thinking
- ``3-flash``     — Gemini 3 Flash, high thinking (~$43/corpus)

All presets share the same extraction prompt (derived from AI Studio
experimentation on 1.pdf and AKBag.pdf).  The only differences are
the API model name, thinking level, and page chunk size.

Usage::

    from lib.decode_lab.model_configs import get_model_config
    cfg = get_model_config("flash")
    # cfg.model_name, cfg.thinking_level, cfg.chunk_size, cfg.prompt
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# The universal extraction prompt (from AI Studio session)
# ---------------------------------------------------------------------------

EXTRACTION_PROMPT_TEMPLATE = """\
**Role:** You are a high-fidelity academic transcription engine \
specialising in Indology and the History of Science.

**Scope:** Convert ONLY pages {start}–{end} of the attached PDF.
Do not summarise or skip any content within this range.
If you approach your output limit, complete the current paragraph \
or table row and insert the marker <<<CONTINUE>>> then stop.
Do not attempt to continue beyond that marker.

**Script & Symbol Fidelity:**
- IAST diacritics: output exact UTF-8 Unicode (ā ī ū ṛ ḷ ṅ ñ ṭ \
  ḍ ṇ ś ṣ ḥ ṃ). Do not substitute visually similar characters.
- Devanagari: transcribe in original script, do not romanise.
- Greek astronomical symbols: preserve exactly (α β γ δ ε ζ η λ).
- Mathematics: use LaTeX ($...$ inline, $$...$$ display).

**Structure:**
- # for paper title, ## for numbered sections, ### for subsections
- Tables: pipe syntax with ALL header rows including sub-header \
  rows (e.g. a "Star Count" group header with VGJ|PT|AVP|SKA|SCP \
  sub-columns must appear as two separate header rows)
- Footnotes: [^n] inline, definitions at end of page range
- Figures: for each figure or diagram, output:
  ![caption](figure-N-placeholder)
  <!-- figure-meta: page=N, position=top|middle|bottom, type=graph|diagram|photograph -->
  Use the actual page number from the PDF. Do not skip figures.

**Ambiguity rule:** If a character is unclear due to scan quality, \
use Indological context for best reading or mark [?].
Ignore scan noise (dust, edges) but capture every printed character.

**Output:** Markdown only. No commentary. No preamble. \
Start directly with the first heading or paragraph of page {start}."""


# ---------------------------------------------------------------------------
# Model config dataclass
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ModelConfig:
    """Configuration for one Gemini model variant."""

    name: str
    model_name: str
    thinking_level: str | None  # None, "LOW", "MEDIUM", "HIGH"
    chunk_size: int  # pages per Gemini call
    prompt_template: str = EXTRACTION_PROMPT_TEMPLATE
    max_output_tokens: int | None = None

    def prompt_for_pages(self, start: int, end: int) -> str:
        """The attachment is a physical slice, not the complete source PDF."""
        if start < 1 or end < start:
            raise ValueError(f"Invalid PDF page range: {start}-{end}")
        count = end - start + 1
        return self.prompt_template.format(start=1, end=count) + (
            f"\n\n**Physical-page contract (overrides ambiguous page numbers above):**\n"
            f"The attachment contains ONLY {count} pages, sliced from physical source PDF "
            f"positions {start}–{end} (1-based). Transcribe EVERY attached page in order.\n"
            "Never select pages using printed page numbers, chapter numbers, or PDF page labels.\n"
            f"Before each page output exactly `<!-- pdf-page: N -->`, where N is its original "
            f"physical source position: {', '.join(str(n) for n in range(start, end + 1))}. "
            "Begin with the first marker, with no text before it.\n"
            "Preserve printed page numbers as source text; they do not change N. "
            "For a truly blank page, emit its marker followed by `<!-- blank-page -->`.\n"
            "For figure-meta page=N use the ORIGINAL physical source position, not printed "
            "pagination or attachment-local numbering.\n"
        )

    def prompt_sha256(self, start: int, end: int) -> str:
        """SHA-256 of the rendered prompt (for provenance)."""
        return hashlib.sha256(
            self.prompt_for_pages(start, end).encode("utf-8")
        ).hexdigest()


# ---------------------------------------------------------------------------
# Presets
# ---------------------------------------------------------------------------

_CONFIGS: dict[str, ModelConfig] = {
    "flash-lite": ModelConfig(
        name="flash-lite",
        model_name="gemini-2.5-flash-lite",
        thinking_level=None,
        chunk_size=5,
    ),
    "flash": ModelConfig(
        name="flash",
        model_name="gemini-2.5-flash",
        thinking_level=None,  # 2.5-flash uses built-in thinking, no explicit level
        chunk_size=5,
    ),
    "3-flash": ModelConfig(
        name="3-flash",
        model_name="gemini-3-flash-preview",
        thinking_level="HIGH",
        chunk_size=5,
    ),
    "3-flash-med": ModelConfig(
        name="3-flash-med",
        model_name="gemini-3-flash-preview",
        thinking_level="MEDIUM",
        chunk_size=5,
    ),
}

AVAILABLE_CONFIGS = list(_CONFIGS.keys())


def get_model_config(name: str) -> ModelConfig:
    """Return a ModelConfig by preset name.

    Raises ValueError if *name* is not a known preset.
    """
    if name not in _CONFIGS:
        raise ValueError(
            f"Unknown model config '{name}'. "
            f"Available: {', '.join(AVAILABLE_CONFIGS)}"
        )
    return _CONFIGS[name]
