from abc import ABC, abstractmethod
from typing import List
from playwright.async_api import Page
from models.series import Series
from models.season import Season
from models.episode import Episode

class BaseScraperPlugin(ABC):
    @property
    @abstractmethod
    def plugin_name(self) -> str:
        """Name of the plugin / target website."""
        pass

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this plugin is designed to handle the given series URL."""
        pass

    @abstractmethod
    async def scrape_series(self, page: Page, url: str) -> Series:
        """
        Navigate to the series main page, scrape series information,
        and discover the list of available seasons.
        """
        pass

    @abstractmethod
    async def scrape_season(self, page: Page, season: Season, series_url: str) -> List[Episode]:
        """
        Scrape/extract all episodes belonging to a given season.
        Returns a list of Episode models.
        """
        pass

    @abstractmethod
    async def extract_download_url(self, page: Page, episode_url: str) -> str:
        """
        Navigate to the episode page, interact with play buttons/download buttons
        if needed, handle any page popups/overlays, and extract the raw streaming (.m3u8)
        or direct file download link.
        """
        pass

    async def download_episode_file(self, page: Page, episode_url: str, dest_path) -> bool:
        """
        Optional: Download the episode file directly using Playwright's native download
        handling (click button -> save_as). Returns True if the download was handled
        natively, False if the caller should fall back to URL extraction + aiohttp.
        Subclasses can override this to provide native browser download support.
        """
        return False
