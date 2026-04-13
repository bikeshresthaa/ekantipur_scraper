"""
ekantipur.com Scraper
=====================
Extracts the top 5 entertainment news articles and the Cartoon of the Day
from ekantipur.com using Playwright (sync API).

Output: output.json
"""

import json
from typing import Optional, List, Dict
from playwright.sync_api import sync_playwright, Page
from urllib.parse import urljoin

# ── Configuration ─────────────────────────────────────────────────────────────

BASE_URL = "https://www.ekantipur.com/"

# Selectors for entertainment articles (found via DevTools on /entertainment page)
ARTICLE_CLASS = ".category"             # Each article card container
ARTICLE_TITLE_CLASS = "h2 a"           # Title lives inside an <a> inside <h2>
ARTICLE_IMAGE_CLASS = "img"            # First <img> inside the card
ARTICLE_AUTHOR_CLASS = ".author-name a" # Author link inside .author-name
ARTICLE_CATEGORY_CLASS = ".category-name a"  # Category label at the top of the page

# Selectors for Cartoon of the Day (found via DevTools — lives in a Swiper slider)
# Swiper dynamically adds 'swiper-slide-active' to whichever slide is currently visible,
# so we can target the active slide directly without looping through all slides.
CARTOON_ACTIVE_SLIDE_SELECTOR = "div.swiper-slide.c-slide.swiper-slide-active"
CARTOON_WRAPPER_CLASS = ".cartoon-wrapper"

# ── Utility Functions ─────────────────────────────────────────────────────────

def to_absolute_url(url: Optional[str], base_url: str = BASE_URL) -> Optional[str]:
    """
    Convert any URL variant to a full absolute URL.
    """
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if url.startswith("//"):
        return "https:" + url
    return urljoin(base_url, url)  # safely handles /path and relative paths


def extract_image_url(img_node, base_url: str = BASE_URL) -> Optional[str]:
    """
    Extract the best available image URL from an <img> element.

    Many news sites use lazy loading, meaning the real image URL is stored
    in data-src (or data-lazy-src) rather than src until the image scrolls
    into view. We check all three attributes in priority order.
    """
    if not img_node:
        return None

    # Try src first (already loaded), then lazy-load attributes as fallback
    raw_url = (
        attr_or_none(img_node, "src")
        or attr_or_none(img_node, "data-src")
        or attr_or_none(img_node, "data-lazy-src")
    )
    return to_absolute_url(raw_url, base_url)


def text_or_none(node) -> Optional[str]:
    """
    Safely get stripped text content from a DOM node.
    Returns None if the node is missing or its text is empty,
    preventing AttributeError crashes on optional page elements.
    """
    if not node:
        return None
    value = node.text_content()
    return value.strip() if value else None


def attr_or_none(node, attr: str) -> Optional[str]:
    """
    Safely get a stripped attribute value from a DOM node.
    Returns None if the node is missing or the attribute doesn't exist.
    Used for href, src, alt, data-src, etc.
    """
    if not node:
        return None
    value = node.get_attribute(attr)
    return value.strip() if value else None


# ── Scraping Functions ────────────────────────────────────────────────────────

def get_entertainment_top5(page: Page) -> List[Dict[str, Optional[str]]]:
    """
    Navigate to the Entertainment section and extract the top 5 articles.

    Each article returns:
      - title      : headline text
      - image_url  : absolute URL of the thumbnail image
      - category   : section label (e.g. 'मनोरञ्जन', 'बलिउड')
      - author      : byline name, or None if not listed
    """
    # Go directly to the entertainment sub-page instead of clicking the nav link,
    # which is more reliable and avoids nav interaction timing issues.
    page.goto(BASE_URL + "entertainment", wait_until="domcontentloaded")

    # Small wait to allow any JS-rendered content to settle.
    # A selector-based wait (wait_for_selector) would be more robust for production.
    page.wait_for_timeout(1200)

    # The category name is shown once at the top of the listing page,
    # so we read it once and reuse it for all articles.
    category_name = text_or_none(page.query_selector(ARTICLE_CATEGORY_CLASS))

    # Grab all article card nodes matching our container selector
    article_nodes = page.query_selector_all(ARTICLE_CLASS)

    results: List[Dict[str, Optional[str]]] = []

    # Slice to top 5 — the task only requires the leading articles
    for article in article_nodes[:5]:

        # Each field is wrapped in its own try/except so one missing element
        # doesn't skip the entire article — we get partial data instead.
        try:
            title = text_or_none(article.query_selector(ARTICLE_TITLE_CLASS))
        except Exception:
            title = None

        try:
            image_url = extract_image_url(article.query_selector(ARTICLE_IMAGE_CLASS))
        except Exception:
            image_url = None

        try:
            author = text_or_none(article.query_selector(ARTICLE_AUTHOR_CLASS))
        except Exception:
            author = None

        results.append({
            "title": title,
            "image_url": image_url,
            "category": category_name,  # same for all articles on this page
            "author": author,
        })

    return results


def get_cartoon_of_the_day(page: Page) -> Dict[str, Optional[str]]:
    """
    Extract the first (latest) Cartoon of the Day from ekantipur.com/cartoon.
 
    Why /cartoon instead of the homepage slider:
      The homepage Swiper slider shows the cartoon image but omits the
      cartoonist's name. The /cartoon listing page includes a description
      paragraph formatted as "Title - Author", giving us both fields.
 
    Page structure (found via DevTools):
      .cartoon-wrapper       → parent card for each cartoon entry
        .cartoon-image
          a[href]            → link to the full cartoon page
            img[src]         → the cartoon image
        .cartoon-description
          p                  → "Cartoon Title - Cartoonist Name"
 
    We only query_selector (not query_selector_all) to get the FIRST card,
    which is always the most recent cartoon.
    """
    page.goto(BASE_URL + "cartoon", wait_until="domcontentloaded")
 
    # Wait for at least one cartoon card to appear before querying
    page.wait_for_selector(CARTOON_WRAPPER_CLASS, timeout=10000)
 
    try:
        # Grab only the first cartoon card — it's the most recent one
        wrapper = page.query_selector(CARTOON_WRAPPER_CLASS)
 
        if not wrapper:
            return {"title": None, "image_url": None, "author": None}
 
        # ── Image ──────────────────────────────────────────────────────────────
        # The image is nested inside .cartoon-image > a > img
        img_node = wrapper.query_selector(".cartoon-image a img")
        image_url = extract_image_url(img_node)
 
        # ── Title & Author ─────────────────────────────────────────────────────
        # The <p> inside .cartoon-description holds a single string like:
        # "बुधबारको व्यङ्ग्यचित्र - कार्की"
        # Splitting on " - " gives us [title, author] cleanly.
        desc_node = wrapper.query_selector(".cartoon-description p")
        raw_text = text_or_none(desc_node)
 
        title, author = None, None
        if raw_text:
            parts = raw_text.split(" - ", maxsplit=1)  # maxsplit=1 avoids over-splitting
            title = parts[0].strip() if parts else None
            author = parts[1].strip() if len(parts) > 1 else None
 
        return {"title": title, "image_url": image_url, "author": author}
 
    except Exception as e:
        print(f"Error scraping cartoon: {e}")
        return {"title": None, "image_url": None, "author": None}


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> Dict:
    """
    Launch the browser, run both scrapers sequentially, and return the results.
    We reuse a single page object to avoid opening multiple browser tabs.
    """
    with sync_playwright() as p:
        # headless=True hides the browser window — set to False to watch/debug
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        entertainment = get_entertainment_top5(page)
        cartoon = get_cartoon_of_the_day(page)

        browser.close()

    return {
        "entertainment_news": entertainment,
        "cartoon_of_the_day": cartoon,
    }


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    output = main()

    # ensure_ascii=False is required to preserve Nepali (Devanagari) characters
    # in the JSON file — without it they would be escaped as \uXXXX sequences.
    with open("output.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("Done! Results saved to output.json")