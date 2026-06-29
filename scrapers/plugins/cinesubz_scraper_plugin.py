import asyncio
import logging
import re
from typing import List
from playwright.async_api import Page
from scrapers.plugins.base_plugin import BaseScraperPlugin
from models.series import Series
from models.season import Season
from models.episode import Episode
from browser.popup_handler import PopupHandler

logger = logging.getLogger("TvDownloader.CineSubzScraper")

class CineSubzScraperPlugin(BaseScraperPlugin):
    @property
    def plugin_name(self) -> str:
        return "CineSubzScraperPlugin"

    def can_handle(self, url: str) -> bool:
        """Handle URLs belonging to cinesubz.lk or cinesubz.net."""
        url_lower = url.lower()
        return "cinesubz.lk" in url_lower or "cinesubz.net" in url_lower

    async def scrape_series(self, page: Page, url: str) -> Series:
        logger.info(f"CineSubz scraping series page: {url}")
        await page.goto(url, wait_until="domcontentloaded")
        
        # Clear overlays and banners
        await PopupHandler.dismiss_cookie_banners(page)
        await PopupHandler.remove_overlays(page)

        # Extract Series Title
        h1_el = await page.query_selector("h1")
        if h1_el:
            title = await h1_el.inner_text()
        else:
            title = await page.title()
            
        # Clean title text to remove standard metadata suffixes
        title = re.sub(r"\s+-\s+Season\s+\d+", "", title, flags=re.IGNORECASE)
        title = re.sub(r"\s+Season\s+\d+", "", title, flags=re.IGNORECASE)
        title = title.replace("Complete TV Series With Sinhala Sub", "").strip()
        title = title.replace("With Sinhala Subtitles", "").strip()

        # Discover seasons via horizontal buttons (.season-btn)
        season_btns = await page.query_selector_all(".season-btn")
        seasons = []
        
        if season_btns:
            for btn in season_btns:
                snum_str = await btn.get_attribute("data-snum")
                if snum_str and snum_str.isdigit():
                    snum = int(snum_str)
                    seasons.append(Season(season_number=snum, episodes=[]))
        else:
            # Fallback: check for existence of season-listep elements
            for snum in range(1, 20):
                ul_el = await page.query_selector(f"#season-listep-{snum}")
                if ul_el:
                    seasons.append(Season(season_number=snum, episodes=[]))
                    
        seasons.sort(key=lambda s: s.season_number)
        
        if not seasons:
            seasons.append(Season(season_number=1, episodes=[]))
            
        logger.info(f"Discovered series '{title}' with {len(seasons)} seasons.")
        return Series(title=title, url=url, seasons=seasons)

    async def scrape_season(self, page: Page, season: Season, series_url: str) -> List[Episode]:
        logger.info(f"CineSubz scraping Season {season.season_number} episodes...")
        
        if page.url != series_url:
            await page.goto(series_url, wait_until="domcontentloaded")
            
        await PopupHandler.remove_overlays(page)

        # Target the corresponding season's episode list
        ul_id = f"#season-listep-{season.season_number}"
        ul_el = await page.query_selector(ul_id)
        if not ul_el:
            logger.warning(f"Could not find episode list container: {ul_id}")
            return []

        li_elements = await ul_el.query_selector_all("li")
        episodes = []
        
        # Regex to match season/episode numbers in URL, e.g. -1x2/ for Season 1, Episode 2
        ep_num_regex = re.compile(r"-(\d+)x(\d+)/?$")
        
        for index, li in enumerate(li_elements, start=1):
            a_el = await li.query_selector("a")
            if not a_el:
                continue
                
            href = await a_el.get_attribute("href") or ""
            title = await a_el.inner_text()
            title = title.strip()
            
            # Try to extract the episode number from the URL
            ep_num = index
            match = ep_num_regex.search(href)
            if match:
                ep_num = int(match.group(2))
                
            episodes.append(Episode(
                season_number=season.season_number,
                episode_number=ep_num,
                title=title,
                url=href
            ))
            
        episodes.sort(key=lambda e: e.episode_number)
        logger.info(f"Discovered {len(episodes)} episodes for Season {season.season_number}")
        return episodes

    async def _navigate_to_sonic_cloud(self, page: Page, episode_url: str) -> str:
        """Navigate through episode page -> redirect page -> sonic-cloud page.
        Returns the sonic-cloud URL."""
        logger.info(f"CineSubz navigating to download page for: {episode_url}")
        
        await page.goto(episode_url, wait_until="domcontentloaded")
        await PopupHandler.remove_overlays(page)
        
        # Locate the download button redirector
        download_btn = await page.query_selector(".download-button")
        if not download_btn:
            raise ValueError(f"Download button with class '.download-button' not found on {episode_url}")
            
        redirect_url = await download_btn.get_attribute("href")
        if not redirect_url:
            raise ValueError("Download button href attribute is missing or empty.")
            
        logger.info(f"Navigating to redirect landing page: {redirect_url}")
        
        # Navigate to the redirect landing page
        await page.goto(redirect_url, wait_until="domcontentloaded")
        await PopupHandler.remove_overlays(page)
        
        # Locate the link to the sonic-cloud download page
        final_link_el = await page.query_selector("a:has-text('Click Here')")
        if not final_link_el:
            all_links = await page.query_selector_all("a")
            for link in all_links:
                href = await link.get_attribute("href") or ""
                text = await link.inner_text() or ""
                if "click here" in text.lower() or "server" in href.lower():
                    final_link_el = link
                    break
                    
        if not final_link_el:
            raise ValueError(f"Could not find download link on landing page: {redirect_url}")
            
        sonic_cloud_url = await final_link_el.get_attribute("href")
        if not sonic_cloud_url:
            raise ValueError("Download link has no href.")
            
        logger.info(f"Sonic-cloud URL found: {sonic_cloud_url}")
        return sonic_cloud_url

    async def _click_direct_download_button(self, page: Page, sonic_cloud_url: str):
        """Navigate to sonic-cloud page, wait for countdown, click Direct Download (New).
        Returns the Playwright Download object."""
        
        # Temporarily disable popup blocker on this page
        page.disable_popup_filter = True
        
        try:
            logger.info("Loading sonic-cloud landing page...")
            await page.goto(sonic_cloud_url, wait_until="domcontentloaded")
            await PopupHandler.remove_overlays(page)
            
            # Step 1: Wait for the #box container to become visible
            # (the countdown hides #count and shows #box when it finishes)
            logger.info("Waiting for download box to appear (countdown finishing)...")
            try:
                await page.wait_for_selector("#box", state="visible", timeout=30000)
            except Exception as e:
                logger.warning(f"#box not visible after 30s, forcing it visible: {e}")
            
            # Step 2: Force the page into the correct state via JavaScript
            # - Hide countdown area, show download box, remove loading screen & overlays
            await page.evaluate("""() => {
                // Hide the countdown spinner
                const count = document.getElementById('count');
                if (count) count.style.display = 'none';
                
                // Show the download box
                const box = document.getElementById('box');
                if (box) box.style.display = 'block';
                
                // Enable the download links (remove disabled class)
                const dlLinks = document.getElementById('dl-links');
                if (dlLinks) dlLinks.classList.remove('disabled');
                
                // Remove loading screen
                const loadingScreen = document.getElementById('loading-screen');
                if (loadingScreen) loadingScreen.remove();
                
                // Remove countdown overlay
                const countdownOverlay = document.getElementById('countdown-overlay');
                if (countdownOverlay) countdownOverlay.style.display = 'none';
                
                // Remove any fixed/absolute overlays that might block clicks
                document.querySelectorAll('[style*="position: fixed"], [style*="position: absolute"]').forEach(el => {
                    const id = el.id || '';
                    if (!['box', 'dl-links', 'dl-links-wrapper', 'custom-alert', 'custom-alert-pix', 
                          'custom-alert-google', 'custom-alert-no-download'].includes(id) && 
                        !el.closest('#box')) {
                        el.remove();
                    }
                });
            }""")
            await asyncio.sleep(1)
            
            # Step 3: Find the Direct Download (New) button with retries
            # First, attempt to extract the real button ID from the obfuscated script
            real_btn_id = await page.evaluate(r"""() => {
                const scripts = Array.from(document.querySelectorAll('script'));
                for (const script of scripts) {
                    const content = script.textContent || '';
                    if (content.includes('isR2Pub') && content.includes('_0x')) {
                        const localMatch = content.match(/id:\\s*(_0x[a-f0-9]+)\\(0xbc\\)/);
                        if (!localMatch) continue;
                        let funcName = localMatch[1];
                        let iterations = 0;
                        while (typeof window[funcName] !== 'function' && iterations < 5) {
                            const aliasMatch = content.match(new RegExp(`(?:const|let|var|\\\\s)\\\\s*\${funcName}\\\\s*=\\\\s*(_0x[a-f0-9]+)`));
                            if (aliasMatch) {
                                funcName = aliasMatch[1];
                            } else {
                                break;
                            }
                            iterations++;
                        }
                        if (typeof window[funcName] === 'function') {
                            return window[funcName](0xbc);
                        }
                    }
                }
                return null;
            }""")
            
            if real_btn_id:
                logger.info(f"Identified real download button ID: #{real_btn_id}")
                btn_selector = f"#{real_btn_id}"
            else:
                logger.warning("Could not identify real button ID, falling back to class selector.")
                btn_selector = 'button.direct-download'
                
            max_retries = 3
            
            for attempt in range(1, max_retries + 1):
                logger.info(f"Attempt {attempt}/{max_retries}: Looking for Direct Download button...")
                
                try:
                    # Wait for button to exist
                    await page.wait_for_selector(btn_selector, timeout=10000)
                    
                    # Scroll button into view via JavaScript
                    await page.evaluate(f"""() => {{
                        const btn = document.querySelector('{btn_selector}');
                        if (btn) {{
                            btn.scrollIntoView({{ behavior: 'instant', block: 'center' }});
                            // Make absolutely sure it's visible
                            btn.style.opacity = '1';
                            btn.style.visibility = 'visible';
                            btn.style.display = '';
                            btn.style.pointerEvents = 'auto';
                        }}
                    }}""")
                    await asyncio.sleep(0.5)
                    
                    btn = page.locator(btn_selector).first
                    
                    # Click and capture download event
                    logger.info("Clicking 'Direct Download (New)' button...")
                    async with page.expect_download(timeout=30000) as download_info:
                        # Try force click first
                        try:
                            await btn.click(force=True, timeout=5000)
                        except Exception as click_err:
                            logger.warning(f"Force click failed: {click_err}. Trying JS click...")
                            # Fallback: click via JavaScript directly
                            await page.evaluate(f"""() => {{
                                const btn = document.querySelector('{btn_selector}');
                                if (btn) btn.click();
                            }}""")
                    
                    download = await download_info.value
                    logger.info(f"Download started! URL: {download.url}")
                    return download
                    
                except Exception as e:
                    logger.warning(f"Attempt {attempt} failed: {e}")
                    if attempt < max_retries:
                        logger.info("Waiting before retry...")
                        await asyncio.sleep(2)
                        # Re-force the box visible state
                        await page.evaluate("""() => {
                            const count = document.getElementById('count');
                            if (count) count.style.display = 'none';
                            const box = document.getElementById('box');
                            if (box) box.style.display = 'block';
                            const dlLinks = document.getElementById('dl-links');
                            if (dlLinks) dlLinks.classList.remove('disabled');
                        }""")
                    else:
                        raise RuntimeError(f"Failed to click Direct Download button after {max_retries} attempts: {e}")
            
        finally:
            page.disable_popup_filter = False
            # Clean up tabs opened by this page
            for p in page.context.pages:
                try:
                    opener = await p.opener()
                    if opener == page:
                        await p.close()
                except Exception:
                    pass

    async def extract_download_url(self, page: Page, episode_url: str) -> str:
        """Extract the download URL (legacy method, used as fallback)."""
        sonic_cloud_url = await self._navigate_to_sonic_cloud(page, episode_url)
        try:
            download = await self._click_direct_download_button(page, sonic_cloud_url)
            url = download.url
            # Cancel the Playwright download since we only need the URL here
            await download.cancel()
            return url
        except Exception as e:
            logger.warning(f"Could not click download button: {e}")
            return sonic_cloud_url

    async def scrape_movie(self, page: Page, url: str) -> Movie:
        logger.info(f"CineSubz scraping movie page: {url}")
        await page.goto(url, wait_until="domcontentloaded")
        
        # Clear overlays and banners
        await PopupHandler.dismiss_cookie_banners(page)
        await PopupHandler.remove_overlays(page)

        # Extract Movie Title
        h1_el = await page.query_selector("h1")
        if h1_el:
            title = await h1_el.inner_text()
        else:
            title = await page.title()
            
        # Clean title text
        title = title.replace("Sinhala Subtitles | සිංහල උපසිරැසි සමඟ", "").strip()
        title = title.replace("With Sinhala Subtitles", "").strip()

        logger.info(f"Discovered movie '{title}'.")
        return Movie(title=title, url=url)

    async def download_file(self, page: Page, content_url: str, dest_path) -> bool:
        """Generic download handler for both movies and episodes."""
        from pathlib import Path
        dest_path = Path(dest_path)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        
        sonic_cloud_url = await self._navigate_to_sonic_cloud(page, content_url)
        download = await self._click_direct_download_button(page, sonic_cloud_url)
        
        logger.info(f"Saving download to: {dest_path}")
        await download.save_as(str(dest_path))
        
        # Verify file size is reasonable (> 1MB for video)
        file_size = dest_path.stat().st_size
        if file_size < 1_000_000:
            dest_path.unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded file is too small ({file_size} bytes), likely not a video.")
        
        logger.info(f"Download complete! File size: {file_size / (1024*1024):.1f} MB -> {dest_path}")
        return True

    # Maintain compatibility with old method names if needed, but use download_file internally
    async def download_episode_file(self, page: Page, episode_url: str, dest_path) -> bool:
        return await self.download_file(page, episode_url, dest_path)

