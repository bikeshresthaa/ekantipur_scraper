# Ekantipur Scraper

Python scraper for [ekantipur.com](https://www.ekantipur.com/) that collects:

- Top 5 articles from the **Entertainment** section
- Latest **Cartoon of the Day**

The script writes the scraped result to `output.json`.

## What It Extracts

### Entertainment News (Top 5)

Each item includes:

- `title`
- `image_url`
- `category`
- `author`

### Cartoon of the Day

Includes:

- `title`
- `image_url`
- `author`

## Tech Stack

- Python 3.10+
- [Playwright](https://playwright.dev/python/)
- [uv](https://docs.astral.sh/uv/) for dependency/project management

## Clone the Repository (SSH)

```bash
git clone git@github.com:bikeshresthaa/ekantipur_scraper.git
cd ekantipur_scraper
```

## Run with uv

### 1) Install dependencies

```bash
uv sync
```

### 2) Install Playwright browser binaries (Chromium)

```bash
uv run playwright install chromium
```

### 3) Run the scraper

```bash
uv run python scraper.py
```

After successful run, you should see:

```text
Done! Results saved to output.json
```

## Output

The result is saved to:

- `output.json`

Sample structure:

```json
{
  "entertainment_news": [
    {
      "title": "...",
      "image_url": "...",
      "category": "...",
      "author": "..."
    }
  ],
  "cartoon_of_the_day": {
    "title": "...",
    "image_url": "...",
    "author": "..."
  }
}
```
