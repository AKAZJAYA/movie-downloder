from scrapers.series_scraper import SeriesScraper
from scrapers.season_scraper import SeasonScraper
from scrapers.episode_scraper import EpisodeScraper
from scrapers.registry import get_plugin_for_url

__all__ = ["SeriesScraper", "SeasonScraper", "EpisodeScraper", "get_plugin_for_url"]
