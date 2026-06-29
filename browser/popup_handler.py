import asyncio
import logging
import urllib.parse
from typing import Optional
from playwright.async_api import Page, BrowserContext

logger = logging.getLogger("TvDownloader.PopupHandler")

class PopupHandler:
    def __init__(self, context: BrowserContext, target_domain: Optional[str] = None):
        """
        PopupHandler listens to new pages created in the context and closes them
        if they appear to be advertisement popups/popunders.
        """
        self.context = context
        self.target_domain = target_domain
        self.context.on("page", self.handle_new_page)
        logger.info(f"PopupHandler initialized. Target domain filter: {self.target_domain or 'None (closing all popups)'}")

    async def handle_new_page(self, page: Page) -> None:
        """Handle pages opened via window.open, target='_blank', or popups."""
        if getattr(self.context, "disable_popup_filter", False):
            logger.debug("[PopupHandler] Popup filtering is temporarily disabled on context. Skipping check.")
            return
        try:
            # Check if parent page (opener) has popup filtering disabled
            opener = await page.opener()
            if opener is not None and getattr(opener, "disable_popup_filter", False):
                logger.debug("[PopupHandler] Parent page has popup filtering disabled. Skipping check.")
                return
        except Exception as e:
            logger.debug(f"[PopupHandler] Error checking opener: {e}")
            
        try:
            # Let the page initialize and start loading its URL
            await asyncio.sleep(0.5)
            url = page.url
            
            # Verify if there is an opener (means it was spawned from our main page)
            opener = await page.opener()
            if opener is not None:
                if self.target_domain:
                    parsed_url = urllib.parse.urlparse(url)
                    netloc = parsed_url.netloc.lower()
                    # If the popup's domain is not the target domain (or subdomain), close it
                    if netloc and self.target_domain.lower() not in netloc:
                        logger.warning(f"[PopupHandler] Closing ad tab: {url}")
                        await page.close()
                        return
                else:
                    logger.warning(f"[PopupHandler] Closing unsolicited popup tab: {url}")
                    await page.close()
                    return
        except Exception as e:
            logger.debug(f"[PopupHandler] Exception in handle_new_page: {e}")

    @staticmethod
    async def dismiss_cookie_banners(page: Page) -> None:
        """Attempt to find and click cookie agreement or consent buttons."""
        selectors = [
            "button:has-text('accept')",
            "button:has-text('Accept')",
            "button:has-text('agree')",
            "button:has-text('Agree')",
            "button:has-text('allow')",
            "button:has-text('Allow')",
            "button:has-text('consent')",
            "button:has-text('Consent')",
            "a:has-text('Accept')",
            "button[id*='accept']",
            "button[class*='accept']",
            "[id*='cookie'] button",
            "[class*='cookie'] button"
        ]
        for selector in selectors:
            try:
                element = page.locator(selector).first
                if await element.is_visible(timeout=500):
                    logger.info(f"[PopupHandler] Auto-clicking cookie banner/consent: {selector}")
                    await element.click(timeout=1000)
                    await asyncio.sleep(0.5)
                    break
            except Exception:
                continue

    @staticmethod
    async def remove_overlays(page: Page) -> None:
        """Remove common overlay backdrops or dialog screens blocking interaction."""
        try:
            # JavaScript helper to find fixed/absolute fullscreen divs and remove them
            js_script = """
            () => {
                const overlays = document.querySelectorAll('div[class*="backdrop"], div[class*="overlay"], div[id*="overlay"], div[id*="backdrop"]');
                let count = 0;
                overlays.forEach(el => {
                    const style = window.getComputedStyle(el);
                    if (style.position === 'fixed' || style.position === 'absolute') {
                        el.remove();
                        count++;
                    }
                });
                return count;
            }
            """
            removed_count = await page.evaluate(js_script)
            if removed_count > 0:
                logger.info(f"[PopupHandler] Removed {removed_count} visual overlays.")
        except Exception as e:
            logger.debug(f"[PopupHandler] Error while trying to remove overlays: {e}")
