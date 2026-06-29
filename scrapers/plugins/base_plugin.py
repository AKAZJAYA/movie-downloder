from abc import ABC, abstractmethod
from typing import List, Union
from playwright.async_api import Page
from models.series import Series
from models.season import Season
from models.episode import Episode
from models.movie import Movie

class BaseScraperPlugin(ABC):
    @property
    @abstractmethod
    def plugin_name(self) -> str:
        """Name of the plugin / target website."""
        pass

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this plugin is designed to handle the given URL."""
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
    async def scrape_movie(self, page: Page, url: str) -> Movie:
        """
        Navigate to the movie main page and scrape movie information.
        Returns a Movie model.
        """
        pass

    @abstractmethod
    async def extract_download_url(self, page: Page, content_url: str) -> str:
        """
        Navigate to the content page (episode or movie), interact with buttons,
        handle popups, and extract the final download link.
        """
        pass

    async def download_file(self, page: Page, content_url: str, dest_path) -> bool:
        """
        Optional: Download the file directly using Playwright's native download
        handling. Returns True if handled natively.
        """
        return False
