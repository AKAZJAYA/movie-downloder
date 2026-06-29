from playwright.async_api import Page
from models.series import Series
from scrapers.registry import get_plugin_for_url

class SeriesScraper:
    async def scrape(self, page: Page, url: str) -> Series:
        """
        Identify the correct scraper plugin and scrape series details
        such as title and list of seasons.
        """
        plugin = get_plugin_for_url(url)
        if not plugin:
            raise ValueError(f"No suitable plugin found for URL: {url}")
        
        # Scrape the series metadata
        return await plugin.scrape_series(page, url)
