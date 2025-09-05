date = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
link = 'https://elibrary.judiciary.gov.ph/thebookshelf/docmonth/' ## + month/year/1

import asyncio
from urllib.parse import urljoin
from playwright.async_api import async_playwright

START_URL = "https://elibrary.judiciary.gov.ph/thebookshelf/docmonth/Jan/2025/1"
BASE = "https://elibrary.judiciary.gov.ph"

CSS_CHAIN = "#content #left .single_content"  # we'll verify #container_title under this

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await ctx.new_page()
        await page.goto(START_URL, wait_until="domcontentloaded")

        # Narrow to the intended section
        section = page.locator(CSS_CHAIN).first
        if not await section.count():
            # fallback: start from #content
            section = page.locator("#content").first

        # (optional) confirm a container title exists somewhere below
        has_title = await section.locator("#container_title").count()
        if not has_title:
            # still proceed; not all months may have this node
            pass

        # Collect all anchors under any ULs within the section
        anchors = section.locator("ul a")
        n = await anchors.count()

        items = []
        for i in range(n):
            a = anchors.nth(i)
            href = await a.get_attribute("href")
            text = (await a.text_content() or "").strip()
            if href:
                items.append({
                    "text": text,
                    "href": urljoin(BASE, href)
                })

        # Deduplicate while keeping order
        seen = set()
        unique = []
        for it in items:
            if it["href"] not in seen:
                unique.append(it)
                seen.add(it["href"])

        for it in unique:
            print(f'{it["text"]} -> {it["href"]}')

        await ctx.close()
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run())
