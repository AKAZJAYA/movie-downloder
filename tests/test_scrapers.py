import pytest
from scrapers.registry import get_plugin_for_url
from scrapers.plugins.mock_scraper_plugin import MockScraperPlugin

def test_mock_plugin_resolution() -> None:
    """Test that URL resolution successfully matches the target domain to the mock plugin."""
    url = "https://mock-series-site.com/series/test-series-title"
    plugin = get_plugin_for_url(url)
    
    assert plugin is not None
    assert isinstance(plugin, MockScraperPlugin)
    assert plugin.plugin_name == "MockScraperPlugin"

def test_invalid_plugin_resolution() -> None:
    """Test that URLs from non-registered sites return None."""
    url = "https://legit-site.com/series/popular-show"
    plugin = get_plugin_for_url(url)
    
    assert plugin is None
