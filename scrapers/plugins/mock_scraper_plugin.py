import asyncio
import logging
from typing import List
from playwright.async_api import Page
from scrapers.plugins.base_plugin import BaseScraperPlugin
from models.series import Series
from models.season import Season
from models.episode import Episode
from browser.popup_handler import PopupHandler

logger = logging.getLogger("TvDownloader.MockScraper")

class MockScraperPlugin(BaseScraperPlugin):
    @property
    def plugin_name(self) -> str:
        return "MockScraperPlugin"

    def can_handle(self, url: str) -> bool:
        # Check if the URL contains mock-series-site.com
        return "mock-series-site.com" in url.lower()

    async def scrape_series(self, page: Page, url: str) -> Series:
        logger.info(f"MockScraper scraping series main page: {url}")
        # Navigate to a blank page and construct our mock HTML
        await page.goto("about:blank")
        
        # Inject cookie banner, overlays, and season links to test our browser handlers
        mock_html = """
        <html>
            <head><title>Mock Series Show</title></head>
            <body>
                <div id="cookie-banner" style="position:fixed;bottom:0;width:100%;background:#333;color:white;padding:20px;text-align:center;z-index:9999;">
                    We use cookies. <button id="accept-cookies-btn">Accept Cookies</button>
                </div>
                <div id="annoying-overlay" style="position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.5);z-index:9998;display:flex;justify-content:center;align-items:center;">
                    <div style="background:white;padding:20px;border-radius:8px;">
                        <h3>Subscribe to our newsletter!</h3>
                        <button id="close-overlay-btn" onclick="document.getElementById('annoying-overlay').remove()">Close</button>
                    </div>
                </div>
                <h1>Mock Series Show</h1>
                <div class="seasons-container">
                    <a class="season-link" href="https://mock-series-site.com/series/mock-show/season/1" data-season="1">Season 1</a>
                    <a class="season-link" href="https://mock-series-site.com/series/mock-show/season/2" data-season="2">Season 2</a>
                </div>
            </body>
        </html>
        """
        await page.set_content(mock_html)
        
        # Interact with the elements as if we were a user
        logger.info("Dismissing cookie banners and overlays on series page...")
        await PopupHandler.dismiss_cookie_banners(page)
        await PopupHandler.remove_overlays(page)
        
        # Extract title and seasons
        title_element = await page.query_selector("h1")
        title = await title_element.inner_text() if title_element else "Mock Show"
        
        season_elements = await page.query_selector_all(".season-link")
        seasons = []
        for index, el in enumerate(season_elements, start=1):
            seasons.append(Season(season_number=index, episodes=[]))
            
        logger.info(f"Discovered series '{title}' with {len(seasons)} seasons.")
        return Series(title=title, url=url, seasons=seasons)

    async def scrape_season(self, page: Page, season: Season, series_url: str) -> List[Episode]:
        logger.info(f"MockScraper scraping season {season.season_number} page...")
        await page.goto("about:blank")
        
        # Let's generate a few episodes per season
        num_episodes = 3 if season.season_number == 1 else 2
        episode_links_html = ""
        for i in range(1, num_episodes + 1):
            ep_url = f"https://mock-series-site.com/series/mock-show/s{season.season_number}e{i}"
            episode_links_html += f'<p><a class="episode-link" href="{ep_url}">S{season.season_number:02d}E{i:02d} - Mock Episode {i}</a></p>\n'
            
        mock_html = f"""
        <html>
            <body>
                <h1>Season {season.season_number} Episodes</h1>
                <div class="episodes-container">
                    {episode_links_html}
                </div>
            </body>
        </html>
        """
        await page.set_content(mock_html)
        
        episode_elements = await page.query_selector_all(".episode-link")
        episodes = []
        for index, el in enumerate(episode_elements, start=1):
            title = await el.inner_text()
            href = await el.get_attribute("href") or ""
            episodes.append(Episode(
                season_number=season.season_number,
                episode_number=index,
                title=title,
                url=href
            ))
            
        logger.info(f"Discovered {len(episodes)} episodes for Season {season.season_number}.")
        return episodes

    async def extract_download_url(self, page: Page, episode_url: str) -> str:
        logger.info(f"MockScraper extracting download URL for episode: {episode_url}")
        await page.goto("about:blank")
        
        # Determine if we should mock a file download (.mp4) or a streaming download (.m3u8)
        # We can map even episode numbers to m3u8 and odd episode numbers to mp4!
        # Let's check episode number from URL
        is_m3u8 = False
        if "s1e2" in episode_url.lower() or "s2e2" in episode_url.lower():
            is_m3u8 = True
            
        target_dl = (
            "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8"
            if is_m3u8
            else "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4"
        )
        
        # Build mock HTML with an "ad popup" simulation button
        mock_html = f"""
        <html>
            <body>
                <h1>Episode Player Page</h1>
                <button id="download-btn" onclick="window.open('https://spammyspammyads.com/ad-landing-page', '_blank');">Click to Reveal Download Link</button>
                <div id="download-link-container" style="display:none;">
                    <a id="real-download-link" href="{target_dl}">Download File</a>
                </div>
                <script>
                    document.getElementById('download-btn').addEventListener('click', () => {{
                        setTimeout(() => {{
                            document.getElementById('download-link-container').style.display = 'block';
                        }}, 200);
                    }});
                </script>
            </body>
        </html>
        """
        await page.set_content(mock_html)
        
        # Click the download button, which will trigger the popup ad tab
        logger.info("Clicking download button (simulating ad spawn)...")
        await page.click("#download-btn")
        
        # Let the popup handler do its work and wait a second for the container to appear
        await asyncio.sleep(0.5)
        
        # Click the now-visible actual download link, or just extract its href
        link_element = await page.query_selector("#real-download-link")
        download_url = await link_element.get_attribute("href") if link_element else target_dl
        
        logger.info(f"Successfully extracted download URL: {download_url}")
        return download_url
