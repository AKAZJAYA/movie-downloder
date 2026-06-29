from typing import List
from playwright.async_api import Page
from models.season import Season
from models.episode import Episode
from scrapers.registry import get_plugin_for_url

class SeasonScraper:
    async def scrape(self, page: Page, season: Season, series_url: str) -> List[Episode]:
        """
        Identify the correct scraper plugin and scrape all episodes
        within the given season.
        """
        plugin = get_plugin_for_url(series_url)
        if not plugin:
            raise ValueError(f"No suitable plugin found for URL: {series_url}")
        
        # Scrape and return the list of Episode objects
        return await plugin.scrape_season(page, season, series_url)
