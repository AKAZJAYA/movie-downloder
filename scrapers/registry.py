import logging
from typing import List, Optional
from scrapers.plugins.base_plugin import BaseScraperPlugin
from scrapers.plugins.mock_scraper_plugin import MockScraperPlugin
from scrapers.plugins.cinesubz_scraper_plugin import CineSubzScraperPlugin

logger = logging.getLogger("TvDownloader.ScraperRegistry")

# List of registered scraper plugins
PLUGINS: List[BaseScraperPlugin] = [
    CineSubzScraperPlugin(),
    MockScraperPlugin()
]

def get_plugin_for_url(url: str) -> Optional[BaseScraperPlugin]:
    """Find and return a registered scraper plugin that can handle the target URL."""
    for plugin in PLUGINS:
        try:
            if plugin.can_handle(url):
                logger.info(f"Resolved URL to plugin '{plugin.plugin_name}': {url}")
                return plugin
        except Exception as e:
            logger.error(f"Error checking can_handle for plugin '{plugin.plugin_name}': {e}")
            continue
    logger.warning(f"No suitable scraper plugin found for URL: {url}")
    return None
