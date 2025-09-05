import json
import re
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup, NavigableString, Tag

URL = "https://elibrary.judiciary.gov.ph/thebookshelf/showdocs/1/69834"
OUTFILE = "elibrary_69834.json"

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

def scrape_article(url: str):
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    root = soup.select_one(".single_content")
    if not root:
        raise RuntimeError("Could not find .single_content")

    # Title from the first non-empty <center> under .single_content
    title = ""
    for c in root.select("center"):
        text = norm_text(get_text_preserving_linebreaks(c))
        if text:
            title = text
            break

    # Name from the first non-empty direct child <p> of .single_content
    # (fix: use recursive=False instead of invalid '> p')
    author_name = ""
    for p in root.find_all("p", recursive=False):
        t = norm_text(get_text_preserving_linebreaks(p))
        if t:
            author_name = t
            break

    # Content: all <p> inside div[align="justify"] under .single_content
    content_paragraphs = []
    for div in root.find_all("div", attrs={"align": "justify"}):
        for p in div.find_all("p"):
            t = norm_text(get_text_preserving_linebreaks(p))
            if t:
                content_paragraphs.append(t)

    # Fallback: if nothing found, take all <p> after the first direct-child <p>
    if not content_paragraphs:
        ps_all = root.find_all("p")
        if len(ps_all) > 1:
            for p in ps_all[1:]:
                t = norm_text(get_text_preserving_linebreaks(p))
                if t:
                    content_paragraphs.append(t)

    data = {
        "url": url,
        "doc_id": urlparse(url).path.strip("/").split("/")[-1],
        "title": title,
        "name": author_name,
        "content_paragraphs": content_paragraphs,
        "content_text": "\n\n".join(content_paragraphs),
    }

    with open(OUTFILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return data

if __name__ == "__main__":
    article = scrape_article(URL)
    print(f"Saved JSON -> {OUTFILE}")
    print(f"Title: {article['title'][:80]}{'...' if len(article['title'])>80 else ''}")
    print(f"Name: {article['name']}")
    print(f"Paragraphs: {len(article['content_paragraphs'])}")
