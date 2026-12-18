from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

from lib.config import EXPORTS_DIR, REFERENCE_LEGACY_DIR, SQLITE_PATH


INDEX_COLUMNS = [
    "journal",
    "paper",
    "subject",
    "category",
    "author",
    "url",
    "size_in_kb",
    "year",
    "ju_url",
    "cahc_authored",
    "entry_type",
    "source",
    "gcs_key",
    "gcs_synced",
    "published_on",
]


LEGACY_INDEX_PATH = REFERENCE_LEGACY_DIR / "index.tsv"

# Projection-only fallback for rows without a key match in legacy index.tsv.
# Keep this small. If it grows beyond a handful of entries, promote it into a
# more explicit enrichment source.
INDEX_ENRICHMENT_FALLBACKS: dict[
    tuple[str, str, str, str], dict[str, str]
] = {
    (
        "SwarajyaMag",
        "Did India Lack Historical Consciousness, Or Is It Just That India Understood Time Differently?",
        "https://swarajyamag.com/ideas/did-india-lack-historical-consciousness-or-is-it-just-that-india-understood-time-differently",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "SwarajyaMag",
        "How Ancient India Predicted Rains Before The Arrival Of Modern Science",
        "https://swarajyamag.com/ideas/how-ancient-india-predicted-rains-before-the-arrogance-of-modern-science",
        "link",
    ): {"subject": "Agriculture", "category": "Indic"},
    (
        "SwarajyaMag",
        "Krishna Is Shiva: A Philosophical Secret Hidden in a Sanskrit Poem",
        "https://swarajyamag.com/ideas/krishna-is-shiva-a-philosophical-secret-hidden-in-a-sanskrit-poem",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "SwarajyaMag",
        "Vivaan, Aarav, Kalu, Chhotu... India's Naming Crisis That Rajasthan Is Trying To Fix",
        "https://swarajyamag.com/ideas/indias-naming-crisis-rajasthan-is-trying-to-fix-it-urban-india-doesnt-even-know-it-has-the-problem",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "SwarajyaMag",
        "When Time Was Measured In Sound",
        "https://swarajyamag.com/ideas/when-time-was-measured-in-sound",
        "link",
    ): {"subject": "Astronomy", "category": "Indic"},
    (
        "SwarajyaMag",
        "Can You Mock God? This Sanskrit Poet Did - And That's Worship",
        "https://swarajyamag.com/ideas/can-you-mock-god-this-sanskrit-poet-did-and-thats-worship",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "SwarajyaMag",
        "The Queen Who Wrote The War: Gangādevī And Her Madhurāvijayam",
        "https://swarajyamag.com/culture/the-queen-who-wrote-the-war-gangdev-and-her-madhurvijayam",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "SwarajyaMag",
        "The Proofs Historians Said Indian Mathematics Lacked",
        "https://swarajyamag.com/ideas/the-proofs-historians-said-indian-mathematics-lacked",
        "link",
    ): {"subject": "Math", "category": "Indic"},
    (
        "SwarajyaMag",
        "Be Everyone’s Pupil: An Eleventh-Century Kashmir Poet On What Makes A Student",
        "https://swarajyamag.com/ideas/be-everyones-pupil-an-eleventh-century-kashmir-poet-on-what-makes-a-student",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "The Week",
        "The princess who beat the deepfake: Knowledge first, the blink later",
        "https://www.theweek.in/news/sci-tech/2026/12/03/mythology-of-deepfakes-nala-damayanti.html",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "The Week",
        "The swindlers who never lied",
        "https://www.theweek.in/news/biz-tech/2026/11/25/sebi-whatsapp-investment-fraud-warning.html",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "SwarajyaMag",
        "India Spoke Of ‘Deshabhasha’ Long Before ‘Mother Tongue’ Came Along",
        "https://swarajyamag.com/ideas/india-spoke-of-deabh-long-before-mother-tongue-came-along",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "The Atharva Forum",
        "Why Retell a Story Everyone Knows?",
        "https://zenodo.org/records/21870633/files/Why_Retell_a_Story_Everyone_Knows.pdf?download=1",
        "pdf",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "TechVaidya Global",
        "ಧ್ರುವ ನಕ್ಷತ್ರ: ಕೇವಲ ಭಕ್ತಿಯ ಕಥೆಯೋ ಅಥವಾ 5000 ವರ್ಷಗಳ ಹಿಂದಿನ ಖಗೋಳ ವಿಸ್ಮಯವೋ?",
        "https://www.techvaidyaglobal.com/news/dhruva-nakshatra-ancient-indian-astronomy-thuban-star-science",
        "link",
    ): {"subject": "Astronomy", "category": "Indic"},
    (
        "Saṃskṛta-Bhavitavyam 70.8",
        "सुजयभारतमनः (Sujayabhāratamanaḥ)",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/bhavitavyam_2025_sujayabharatamanah.pdf",
        "link",
    ): {"subject": "Math", "category": "Indic"},
    (
        "AJPEM",
        "Understanding Ethical Communication through the prism of Ancient Sanskrit Literature",
        "https://osf.io/gy7qs/files/qnf5u",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "AJPEM",
        "Dysfunctional Meetings: Exploring ancient Sanskrit satires on meeting conundrums",
        "https://medium.com/@warija/dysfunctional-meetings-280a267e3208",
        "link",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "AJPEM",
        "Śukanāsopadeśa for Project Managers",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/ajpem_2025_sukanasopdesa.pdf",
        "pdf",
    ): {"subject": "Philosophy", "category": "Indic"},
    (
        "IJHS-31-1996-Issue-4",
        "BookReview",
        "https://insa.nic.in/(S(eh1ucortlbqqezipwgliy3mn))/writereaddata/UpLoadedFiles/IJHS/Vol31_4_7_BookReview.pdf",
        "pdf",
    ): {"subject": "General", "category": "Other"},
    (
        "IJHS-47-2012-Issue-3",
        "The Violin and the Genesis of the Bose Institute in Calcutta",
        "https://insa.nic.in/(S(eh1ucortlbqqezipwgliy3mn))/writereaddata/UpLoadedFiles/IJHS/Vol47_3_4_PKBandyopadhyay.pdf",
        "pdf",
    ): {"subject": "Music", "category": "Indic"},
    (
        "IJHS-36-2001-Issue-3&4",
        "SADRATNAMĀLĀ OF ŚANKARAVARMAN",
        "https://insa.nic.in/(S(eh1ucortlbqqezipwgliy3mn))/writereaddata/UpLoadedFiles/IJHS/sadratnamaala-ihjs-2001-issue3&4.pdf",
        "pdf",
    ): {"subject": "Astronomy", "category": "Indic"},
    (
        "Karnataka Sanskrit 8.1",
        "The Scope of Aṣṭādaśavarṇana in the Mahākāvya Mathurābhyudaya",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/The_Scope_of_Ashtadashavarnana.pdf",
        "pdf",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "Shodhsamhita XI.2",
        "A Comparative Analysis of the Kaṁsavadha Episode Across Various Purāṇic Texts",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/A_Comparitive_analysis_of_Kamsavadha_episode_in_Puranic_Texts.pdf",
        "pdf",
    ): {"subject": "Culture", "category": "Indic"},
    (
        "ICON 2023",
        "Issues in the computational processing of Upamā alaṅkāra",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/slc-2023.icon-1.18.pdf",
        "pdf",
    ): {"subject": "Linguistics", "category": "Indic"},
    (
        "Saṃbhāṣā 39",
        "A Study of the Vaiyākaraṇa Śābdabodha of the Sentences Having Upamā Alaṅkāra",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/slc-sambh_39_29.pdf",
        "pdf",
    ): {"subject": "Linguistics", "category": "Indic"},
    (
        "WSC-CSDH 2025",
        "An introduction to computational identification and classification of Upamā alaṅkāra",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/slc-2025.wsc-csdh.1.pdf",
        "pdf",
    ): {"subject": "Linguistics", "category": "Indic"},
    (
        "SLC",
        "IC analysis in Encyclopaedic Dictionary of Sanskrit on Historical Principles with special reference to Upamā alaṅkāra",
        "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/slc-upama-analysis.pdf",
        "pdf",
    ): {"subject": "Linguistics", "category": "Indic"},
    (
        "Shodhasamhita X.1",
        "Vāstuvidyā of Garga; Review of the Manuscript Vṛddhagarga Saṁhitā from Nepal",
        "https://storage.googleapis.com/cahcblr-pdfs/assets/other/shodhasamhita_2023_vastuvidya_of_garga.pdf",
        "pdf",
    ): {"subject": "Arts", "category": "Indic"},
}


def _load_legacy_enrichment() -> dict[tuple[str, str, str, str], dict[str, str]]:
    if not LEGACY_INDEX_PATH.exists():
        return {}

    with LEGACY_INDEX_PATH.open(newline="", encoding="utf-8") as handle:
        rows = csv.DictReader(handle, delimiter="\t")
        return {
            (
                row.get("journal", ""),
                row.get("paper", ""),
                row.get("url", ""),
                row.get("entry_type", ""),
            ): {
                "subject": row.get("subject", ""),
                "category": row.get("category", ""),
            }
            for row in rows
        }


def _source_label(source_type: str, remote_url: str) -> str:
    if source_type == "portal_ijhs_metadata":
        return "insa"
    if source_type == "curated_pdf_metadata":
        return "insa"
    if source_type == "curated_link_metadata":
        host = urlparse(remote_url).netloc.lower()
        if "swarajyamag.com" in host:
            return "swarajya"
        if "theweek.in" in host:
            return "theweek"
        if "atharvaforum.substack.com" in host:
            return "atharvaforum"
        if "techvaidyaglobal.com" in host:
            return "techvaidya"
        return "curated_link"
    return source_type


def export_index_tsv(output_path: Path | None = None) -> Path:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        output_path = EXPORTS_DIR / "index.tsv"

    legacy_enrichment = _load_legacy_enrichment()

    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT
                d.doc_id,
                d.entry_type,
                d.title,
                d.author_display,
                d.year,
                d.journal_label,
                d.cahc_authored,
                d.source_root,
                ds.source_type,
                ds.raw_metadata_json,
                ar.local_rel_path,
                ar.remote_url,
                ar.gcs_key,
                ar_mirror.remote_url AS mirror_url
            FROM documents d
            JOIN document_sources ds ON ds.doc_id = d.doc_id
            JOIN asset_refs ar ON ar.doc_id = d.doc_id
            LEFT JOIN asset_refs ar_mirror
              ON ar_mirror.doc_id = d.doc_id
             AND ar_mirror.asset_role = 'mirror_pdf'
            WHERE ar.asset_id = d.doc_id || ':primary'
            ORDER BY ds.source_path, ds.source_row_id
            """
        ).fetchall()
    finally:
        conn.close()

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=INDEX_COLUMNS, delimiter="\t")
        writer.writeheader()

        for row in rows:
            raw = json.loads(row["raw_metadata_json"])
            remote_url = row["remote_url"] or ""
            row_key = (
                row["journal_label"] or "",
                row["title"] or "",
                remote_url,
                row["entry_type"] or "",
            )
            enrichment = legacy_enrichment.get(row_key)
            if not enrichment or (
                not enrichment.get("subject", "").strip()
                and not enrichment.get("category", "").strip()
            ):
                enrichment = INDEX_ENRICHMENT_FALLBACKS.get(
                    row_key, {"subject": "", "category": ""}
                )
            size_in_kb = raw.get("size_in_kb", "")
            if row["entry_type"] == "link" and not str(size_in_kb).strip():
                size_in_kb = "0"
            writer.writerow(
                {
                    "journal": row["journal_label"] or "",
                    "paper": row["title"] or "",
                    "subject": enrichment["subject"],
                    "category": enrichment["category"],
                    "author": row["author_display"] or "",
                    "url": remote_url,
                    "size_in_kb": size_in_kb,
                    "year": row["year"] or "",
                    "published_on": raw.get("published_on", "") or "",
                    "ju_url": row["mirror_url"] or "",
                    "cahc_authored": "true" if row["cahc_authored"] else "false",
                    "entry_type": row["entry_type"] or "",
                    "source": _source_label(row["source_type"], remote_url),
                    "gcs_key": row["gcs_key"] or "",
                    "gcs_synced": "false",
                }
            )

    return output_path
