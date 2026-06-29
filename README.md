# Automated TV Series Downloader & Organizer

A modular, robust, and asynchronous Python 3.12+ command-line application using Playwright to automate downloading and organizing TV series episodes. It handles popup ads automatically, parses direct files and `.m3u8` streaming sources, tracks download history to resume interrupted tasks, and organizes files into clean nested season folders.

---

## Key Features

1. **Anti-Popup & Ad-Block System**: Intercepts new tab creation requests and shuts down malicious popup pages dynamically.
2. **Overlay & Cookie Banner Dismissal**: Automates dismissal of screen overlays and clicks common cookie-accept triggers.
3. **M3U8 (HLS) Streaming Support**: Automatically downloads, joins, and muxes video segments into standard `.mp4` using `ffmpeg`.
4. **Resumable Downloads**: Checks `download_history.json` to skip completed files and resumes interrupted downloading queues.
5. **Dynamic Scraper Plugins**: Extensible plugin architecture. Adding scraper support for new websites requires creating a subclass under `scrapers/plugins/` without modifying core code.
6. **Rich Interactive Console CLI**: Shows gorgeous tables and multi-threaded progress bars for active downloads.

---

## Directory Structure

```text
movie downloder/
├── main.py                   # CLI and orchestration entry point
├── requirements.txt          # Python library dependencies
├── README.md                 # Project guide
├── config/
│   ├── settings.json         # Configuration file (headless mode, parallel tasks etc.)
│   └── config_manager.py     # Configuration parsing and validation via Pydantic
├── models/
│   ├── episode.py            # Episode data model
│   ├── season.py             # Season data model
│   ├── series.py             # Series data model
│   └── __init__.py
├── browser/
│   ├── browser_manager.py    # Playwright browser startup and evasion settings
│   ├── popup_handler.py      # Ad blocker, overlay removal, cookie banner solver
│   └── __init__.py
├── scrapers/
│   ├── series_scraper.py     # Coordinator for series scraping
│   ├── season_scraper.py     # Coordinator for season scraping
│   ├── episode_scraper.py    # Coordinator for episode page links
│   ├── registry.py           # Registry mapping URLs to target plugins
│   ├── __init__.py
│   └── plugins/
│       ├── base_plugin.py    # Abstract base class for plugins
│       ├── mock_scraper_plugin.py # Mock plugin simulating redirects and ads
│       └── __init__.py
├── downloaders/
│   ├── downloader.py         # Abstract downloader with retry & exponential backoff
│   ├── file_downloader.py    # aiohttp file downloader
│   ├── m3u8_downloader.py    # ffmpeg stream downloader
│   └── __init__.py
├── storage/
│   ├── folder_manager.py     # Path calculations (Zero-padded folder structures)
│   ├── download_history.py   # download_history.json manager
│   └── __init__.py
└── tests/
    ├── test_downloaders.py   # pytest downloader tests
    └── test_scrapers.py      # pytest scraper resolution tests
```

---

## Installation & Setup

### 1. Clone & Install Dependencies
Ensure you have Python 3.12+ installed. Install the Python requirements:
```bash
pip install -r requirements.txt
```

### 2. Install Playwright Browsers
Playwright requires browser binaries to operate. Install them using:
```bash
playwright install chromium
```

### 3. Install FFmpeg (Required for M3U8 downloads)
FFmpeg is a system dependency and must be available in your system path.

* **macOS (Homebrew)**:
  ```bash
  brew install ffmpeg
  ```
* **Windows (Chocolatey / Scoop)**:
  ```bash
  choco install ffmpeg
  # or
  scoop install ffmpeg
  ```
* **Linux (Debian/Ubuntu)**:
  ```bash
  sudo apt update
  sudo apt install ffmpeg
  ```

To verify installation, run `ffmpeg -version` in your terminal.

---

## How to Run

1. Make sure your configurations in `config/settings.json` are set to your preference:
   ```json
   {
     "headless": false,
     "max_retries": 3,
     "download_path": "./downloads",
     "parallel_downloads": 2
   }
   ```
2. Start the program:
   ```bash
   python main.py
   ```
3. Enter the target URL. To test the mock plugin end-to-end (which simulates ad popups and pulls real video files), enter:
   ```text
   https://mock-series-site.com/series/my-awesome-show
   ```
4. Confirm download when prompted. Verify that the files are downloaded and structured in:
   `downloads/Mock Series Show/Season 01/` and `downloads/Mock Series Show/Season 02/`

---

## Developing Custom Site Plugins

Adding a scraper for a new website is straightforward:

1. Create a new python file in `scrapers/plugins/`, e.g., `mysite_plugin.py`.
2. Subclass `BaseScraperPlugin` and implement the abstract methods:
   ```python
   from scrapers.plugins.base_plugin import BaseScraperPlugin
   from models.series import Series
   from models.season import Season
   from models.episode import Episode
   from playwright.async_api import Page
   from typing import List

   class MySitePlugin(BaseScraperPlugin):
       @property
       def plugin_name(self) -> str:
           return "MySiteScraper"

       def can_handle(self, url: str) -> bool:
           return "mysite.com" in url

       async def scrape_series(self, page: Page, url: str) -> Series:
           # Scrape series details and return Series object
           pass

       async def scrape_season(self, page: Page, season: Season, series_url: str) -> List[Episode]:
           # Scrape episodes for the season
           pass

       async def extract_download_url(self, page: Page, episode_url: str) -> str:
           # Extract direct file link or .m3u8 stream url
           pass
   ```
3. Register your plugin in `scrapers/registry.py`:
   ```python
   from scrapers.plugins.mysite_plugin import MySitePlugin

   PLUGINS: List[BaseScraperPlugin] = [
       MySitePlugin(),
       MockScraperPlugin()
   ]
   ```

---

## Testing

To run the unit test suite:
```bash
pytest
```
