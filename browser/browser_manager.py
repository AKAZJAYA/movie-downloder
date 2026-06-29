import logging
from typing import Optional
from playwright.async_api import async_playwright, Playwright, Browser, BrowserContext, Page
from browser.popup_handler import PopupHandler
from config.config_manager import AppConfig

logger = logging.getLogger("TvDownloader.BrowserManager")

class BrowserManager:
    def __init__(self, config: AppConfig):
        self.config = config
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._popup_handler: Optional[PopupHandler] = None

    async def __aenter__(self) -> "BrowserManager":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.stop()

    async def start(self) -> None:
        """Start Playwright and launch the browser."""
        try:
            logger.info("Starting Playwright...")
            self._playwright = await async_playwright().start()
            
            logger.info(f"Launching browser (headless={self.config.headless})...")
            # We use Chromium with evasion arguments
            self._browser = await self._playwright.chromium.launch(
                headless=self.config.headless,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-infobars"
                ]
            )
            
            # Setup context with standard dimensions and user-agent
            user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            self._context = await self._browser.new_context(
                user_agent=user_agent,
                viewport={"width": 1280, "height": 720},
                accept_downloads=True
            )
            
            # Evasion: remove navigator.webdriver to bypass automation detection
            await self._context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            # Mock DisableDevtool to prevent ReferenceError when the script is blocked
            await self._context.add_init_script("window.DisableDevtool = () => {};")
            
            # Intercept and block disable-devtool scripts to allow the user/developer to inspect the page
            await self._context.route(
                "**/disable-devtool*",
                lambda route: route.abort()
            )
            
            # Initialize PopupHandler to listen to all events in this context
            self._popup_handler = PopupHandler(self._context)
            logger.info("Browser context and PopupHandler successfully started.")
        except Exception as e:
            logger.error(f"Failed to start browser: {e}")
            await self.stop()
            raise e

    async def stop(self) -> None:
        """Close browser context and stop Playwright."""
        logger.info("Shutting down BrowserManager...")
        if self._context:
            try:
                await self._context.close()
            except Exception as e:
                logger.debug(f"Error closing context: {e}")
            self._context = None
        if self._browser:
            try:
                await self._browser.close()
            except Exception as e:
                logger.debug(f"Error closing browser: {e}")
            self._browser = None
        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception as e:
                logger.debug(f"Error stopping playwright: {e}")
            self._playwright = None
        logger.info("BrowserManager shut down.")

    async def new_page(self) -> Page:
        """Create and configure a new page under the managed context."""
        if not self._context:
            raise RuntimeError("Browser context is not initialized. Start the browser first.")
        page = await self._context.new_page()
        page.set_default_timeout(30000)
        return page

    def set_target_domain(self, domain: str) -> None:
        """Configure target domain filter to enable smart popup closing."""
        if self._popup_handler:
            self._popup_handler.target_domain = domain
            logger.info(f"Updated PopupHandler target domain filter: {domain}")
