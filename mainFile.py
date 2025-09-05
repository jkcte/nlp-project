import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, NavigableString, Tag

BASE = "https://elibrary.judiciary.gov.ph"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

def norm_text(s: str) -> str:
    if not s:
        return ""
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\s*\n\s*", "\n", s)
    return s.strip()

def get_text_preserving_linebreaks(node: Tag) -> str:
    parts = []
    for el in node.descendants:
        if isinstance(el, NavigableString):
            parts.append(str(el))
        elif isinstance(el, Tag) and el.name == "br":
            parts.append("\n")
    return norm_text("".join(parts))

def dataScrape(month: str, year: int, page: int = 1):
    """Return all decision links for a given month/year page."""
    url = f"{BASE}/thebookshelf/docmonth/{month}/{year}/{page}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    if resp.status_code != 200:
        return []
    soup = BeautifulSoup(resp.text, "html.parser")

    root = soup.select_one("#content") or soup
    left = root.select_one("#left") if root else soup
    single = left.select_one(".single_content") if left else soup
    title_container = single.select_one("#container_title") if single else None
    scope = title_container or single or soup

    links = []
    for ul in scope.select("ul"):
        for a in ul.select("a[href]"):
            href = urljoin(BASE, a.get("href"))
            links.append(href)

    # Deduplicate
    seen, ordered = set(), []
    for href in links:
        if href not in seen:
            ordered.append(href)
            seen.add(href)
    return ordered

def scrape_article(url: str):
    """Extract title, name, and content paragraphs from a document page."""
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    root = soup.select_one(".single_content")
    if not root:
        raise RuntimeError("Could not find .single_content for " + url)

    # Title
    title = ""
    for c in root.select("center"):
        t = norm_text(get_text_preserving_linebreaks(c))
        if t:
            title = t
            break

    # Name
    author_name = ""
    for p in root.find_all("p", recursive=False):
        t = norm_text(get_text_preserving_linebreaks(p))
        if t:
            author_name = t
            break

    # Content
    content_paragraphs = []
    for div in root.find_all("div", attrs={"align": "justify"}):
        for p in div.find_all("p"):
            t = norm_text(get_text_preserving_linebreaks(p))
            if t:
                content_paragraphs.append(t)

    if not content_paragraphs:
        ps = root.find_all("p")
        if len(ps) > 1:
            for p in ps[1:]:
                t = norm_text(get_text_preserving_linebreaks(p))
                if t:
                    content_paragraphs.append(t)

    doc_id = urlparse(url).path.strip("/").split("/")[-1]

    return {
        "url": url,
        "doc_id": doc_id,
        "title": title,
        "name": author_name,
        "content_paragraphs": content_paragraphs,
        "content_text": "\n\n".join(content_paragraphs),
    }

def scrape_all_years(start_year=1996, end_year=2025,
                     months=MONTHS, out_dir="elibrary_json"):
    """Iterate all years and months, scrape latest doc per month, save JSON."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    records = []

    for year in range(start_year, end_year + 1):
        for mon in months:
            try:
                links = dataScrape(mon, year)
                if not links:
                    continue
                latest_url = links[0]  # assume newest-first
                rec = scrape_article(latest_url)
                rec["month"] = mon
                rec["year"] = year
                records.append(rec)

                # Save per-doc JSON
                per_doc = Path(out_dir) / f"{year}_{mon}_{rec['doc_id']}.json"
                with open(per_doc, "w", encoding="utf-8") as f:
                    json.dump(rec, f, ensure_ascii=False, indent=2)

                print(f"[{year}-{mon}] Saved {rec['doc_id']}")

            except Exception as e:
                print(f"[{year}-{mon}] ERROR: {e}")

    # Save combined JSON
    master_file = Path(out_dir) / f"elibrary_latest_{start_year}_{end_year}.json"
    with open(master_file, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"\nAll done! Combined JSON -> {master_file}")

if __name__ == "__main__":
    scrape_all_years(1996, 2025)
