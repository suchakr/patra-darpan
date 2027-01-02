# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "pandas",
# ]
# ///

import pandas as pd
import json
import os
import pathlib
import re
import sys
from datetime import UTC, datetime

# Paths
BASE_DIR = pathlib.Path(__file__).parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from lib.config import EXPORTS_DIR, resolve_shared_asset_root


TSV_PATH = EXPORTS_DIR / "index.tsv"
OUTPUT_JS_PATH = BASE_DIR / "web" / "assets" / "js" / "data.js"
OUTPUT_P60_JS_PATH = BASE_DIR / "web" / "assets" / "js" / "p60.js"
SYMLINK_DIR = BASE_DIR / "web" / "assets" / "pdfs"
CAHC_RNI_URL_PREFIX = "https://cahc.jainuniversity.ac.in/assets/cached_papers/rni/"

# Shared PDF asset directories — canonical local PDF home
CORPUS_ROOT = resolve_shared_asset_root()
CORPUS_IJHS = CORPUS_ROOT / "ijhs"
CORPUS_OTHER = CORPUS_ROOT / "other"

ARTICLE_SOURCES = {"atharvaforum", "swarajya", "techvaidya", "theweek"}
ARTICLE_JOURNALS = {
    "AJPEM",
    "APJEM",
    "Asian Journal of Professional Ethics and Management",
    "Saṃskṛta-Bhavitavyam 70.8",
    "Sambhashana Sandesha, January 2027, pp. 22–25",
    "The Atharva Forum",
}
NEWS_TITLE_PATTERNS = [
    r"^contents?$",
    r"^annual contents\b",
    r"^cumulative index\b",
    r"^index$",
    r"^notes?$",
    r"^notes? and news$",
    r"^news\b",
    r"^announcements?$",
    r"^notices?\b",
    r"^notice of journals\b",
    r"^new publications$",
    r"^book received\b",
    r"^books received\b",
    r"^reviews?$",
    r"^book reviews?$",
    r"^book review\b",
    r"^editorial$",
    r"^guest editorial$",
    r"^erratum$",
    r"^obituary\b",
    r"^orbituay\b",
    r"^conferences?$",
    r"^correspondence\b",
    r"^session\b.*discussion$",
    r"^discussions?$",
    r"^supplements?$",
    r"^academy publications?\b",
    r"^projects approved\b",
    r"^indian national commission\b",
    r"^chama newsletter$",
    r"^form iv$",
    r"^awards and honours$",
]

def setup_symlink():
    """Creates a relative symlink web/assets/pdfs -> shared PDF asset root."""
    if not CORPUS_ROOT.exists():
        print(f"Warning: Corpus root not found at {CORPUS_ROOT}")
        return

    target_link = SYMLINK_DIR
    relative_target = os.path.relpath(CORPUS_ROOT, target_link.parent)

    if target_link.exists() or target_link.is_symlink():
        target_link.unlink()

    try:
        target_link.symlink_to(relative_target)
        print(f"Symlink created: {target_link} -> {relative_target}")
    except Exception as e:
        print(f"Failed to create symlink: {e}")

def find_local_path(url_filename, gcs_key=""):
    """
    Tries to find the file in the corpus directories.
    Returns the path RELATIVE to the 'pdfs' symlink (which points to 'corpus/').
    Uses gcs_key to determine the right subdirectory.
    """
    if not isinstance(url_filename, str) and not gcs_key:
        return None

    # If we have a gcs_key, use it directly
    if gcs_key:
        # gcs_key is like 'ijhs/Vol01_1_1.pdf' or 'other/ajpem_2022.pdf'
        local_path = CORPUS_ROOT / gcs_key
        if local_path.exists():
            return f"assets/pdfs/{gcs_key}"

    # Fallback: extract filename from URL and search both dirs
    if isinstance(url_filename, str):
        filename = url_filename.split('/')[-1]
        if filename:
            if (CORPUS_IJHS / filename).exists():
                return f"assets/pdfs/ijhs/{filename}"
            if (CORPUS_OTHER / filename).exists():
                return f"assets/pdfs/other/{filename}"

    return None

def content_kind_for_paper(paper):
    """Return display-only kind without changing corpus root metadata."""
    title = str(paper.get("title") or "").strip()
    if any(re.search(pattern, title, re.IGNORECASE) for pattern in NEWS_TITLE_PATTERNS):
        return "news"
    if str(paper.get("source") or "").strip().lower() in ARTICLE_SOURCES:
        return "article"
    if str(paper.get("journal") or "").strip() in ARTICLE_JOURNALS:
        return "article"
    return "paper"

def p60_link_for_paper(paper):
    """Return the durable P60 link target for a projected paper row."""
    remote_url = str(paper.get("remoteUrl") or "")
    ju_url = str(paper.get("juUrl") or "")

    if ju_url.startswith(CAHC_RNI_URL_PREFIX):
        return ju_url
    if remote_url.startswith(CAHC_RNI_URL_PREFIX):
        return remote_url
    if paper.get("entry_type") == "link":
        return remote_url
    return ju_url or remote_url

def p60_sort_key(row):
    try:
        year = int(float(row.get("year") or 0))
    except (TypeError, ValueError):
        year = 0
    published_on = str(row.get("published_on") or "")
    try:
        published_value = int(published_on.replace("-", ""))
    except ValueError:
        published_value = 0
    return (-year, -published_value, -int(row.get("_source_index", 0)))

def build_p60_projection(papers):
    rows = []
    for source_index, paper in enumerate(papers):
        if not paper.get("cahc_authored"):
            continue

        url = p60_link_for_paper(paper)
        if not url:
            continue

        rows.append(
            {
                "year": paper.get("year", ""),
                "published_on": paper.get("published_on", ""),
                "category": paper.get("subject", "") or "General",
                "title": paper.get("title", ""),
                "author": paper.get("author", ""),
                "source": paper.get("journal", ""),
                "url": url,
                "entry_type": paper.get("entry_type", ""),
                "cahc_authored": True,
                "content_kind": paper.get("content_kind", "paper"),
                "_source_index": source_index,
            }
        )

    rows.sort(key=p60_sort_key)
    for row in rows:
        row.pop("_source_index", None)
    return {
        "generatedAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "rowCount": len(rows),
        "rows": rows,
    }

def write_p60_projection(papers):
    payload = build_p60_projection(papers)
    js_content = (
        "window.PATRA_DARPAN_P60 = "
        f"{json.dumps(payload, indent=2)};\n"
        "window.dispatchEvent(new CustomEvent('patra-darpan:p60-ready', "
        "{ detail: window.PATRA_DARPAN_P60 }));\n"
    )

    with open(OUTPUT_P60_JS_PATH, "w") as f:
        f.write(js_content)

    print(
        f"Patra Darpan P60 projection JS written to {OUTPUT_P60_JS_PATH} "
        f"({payload['rowCount']} rows)"
    )

def main():
    print(f"Reading projected index TSV from {TSV_PATH}")
    if not TSV_PATH.exists():
        print("TSV file not found!")
        sys.exit(1)
    print(f"Using shared asset root {CORPUS_ROOT}")

    df = pd.read_csv(TSV_PATH, sep='\t')
    
    papers = []
    found_count = 0
    
    for _, row in df.iterrows():
        # Helper to clean numeric strings (remove .0)
        def clean_num(v):
            if pd.isna(v) or str(v).lower() == 'nan': return ""
            s = str(v)
            if s.endswith('.0'): return s[:-2]
            return s

        paper = {
            "journal": clean_num(row.get("journal", "")),
            "title": clean_num(row.get("paper", "Untitled")),
            "author": clean_num(row.get("author", "Unknown")),
            "category": clean_num(row.get("category", "Uncategorized")),
            "subject": clean_num(row.get("subject", "General")),
            "year": clean_num(row.get("year", "")),
            "published_on": clean_num(row.get("published_on", "")),
            "remoteUrl": row.get("url", ""),
            "juUrl": clean_num(row.get("ju_url", "")),
            "size": row.get("size_in_kb", 0),
            "cahc_authored": str(row.get("cahc_authored", "false")).lower() == "true",
            "entry_type": clean_num(row.get("entry_type", "pdf")),
            "source": clean_num(row.get("source", "insa")),
            "gcs_key": clean_num(row.get("gcs_key", "")),
        }
        paper["content_kind"] = content_kind_for_paper(paper)

        # Normalization: If primary is JU but secondary is empty, use primary for JU features
        if "jainuniversity" in str(paper["remoteUrl"]) and not paper["juUrl"]:
            paper["juUrl"] = paper["remoteUrl"]
        
        # Fix size: Ensure it's numeric and non-NaN
        try:
            if pd.isna(paper["size"]) or str(paper["size"]).lower() == 'nan':
                paper["size"] = 0
            else:
                paper["size"] = float(paper["size"])
        except:
            paper["size"] = 0
        
        # Try to parse year from journal string if missing (e.g. IJHS-1-1966-Issue-1)
        if not paper["year"] or paper["year"] == "nan":
            parts = paper["journal"].split('-')
            for part in parts:
                if part.isdigit() and len(part) == 4:
                    paper["year"] = part
                    break
        
        # Resolve local path
        gcs_key = clean_num(row.get("gcs_key", ""))
        local_path = find_local_path(paper["remoteUrl"], gcs_key)
        if local_path:
            paper["localPath"] = local_path
            found_count += 1

            # If size is 0/missing in metadata, try to get it from local disk
            if paper["size"] <= 0:
                abspath = CORPUS_ROOT / gcs_key if gcs_key else None
                if abspath and abspath.exists():
                    paper["size"] = abspath.stat().st_size / 1024.0
        else:
            paper["localPath"] = None
            
        papers.append(paper)

    print(
        f"Processed {len(papers)} papers. Found local PDF for {found_count} of them."
    )
    
    # Write to JS
    js_content = f"const PAPERS = {json.dumps(papers, indent=2)};\n"
    
    with open(OUTPUT_JS_PATH, "w") as f:
        f.write(js_content)
    
    print(f"Patra Darpan data JS written to {OUTPUT_JS_PATH}")

    write_p60_projection(papers)
    
    # Setup Symlink
    setup_symlink()

if __name__ == "__main__":
    main()
