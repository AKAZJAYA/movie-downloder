from pathlib import Path
from playwright.async_api import Page
from scrapers.registry import get_plugin_for_url

class EpisodeScraper:
    async def extract_download_url(self, page: Page, episode_url: str, series_url: str) -> str:
        """
        Identify the correct scraper plugin and extract the direct stream/download URL
        for the given episode URL.
        """
        plugin = get_plugin_for_url(series_url)
        if not plugin:
            raise ValueError(f"No suitable plugin found for URL: {series_url}")
        
        # Extract and return the direct stream or download URL
        return await plugin.extract_download_url(page, episode_url)

    async def download_episode_file(self, page: Page, episode_url: str, series_url: str, dest_path: Path) -> bool:
        """
        Try to download the episode file using the plugin's native browser download.
        Returns True if handled natively, False if caller should fall back to URL+aiohttp.
        """
        plugin = get_plugin_for_url(series_url)
        if not plugin:
            raise ValueError(f"No suitable plugin found for URL: {series_url}")
        
        return await plugin.download_episode_file(page, episode_url, dest_path)

