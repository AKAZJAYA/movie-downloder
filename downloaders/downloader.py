from abc import ABC, abstractmethod
import asyncio
import logging
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger("TvDownloader.BaseDownloader")

class BaseDownloader(ABC):
    def __init__(self, max_retries: int = 3, progress_callback: Optional[Callable[[str, float], None]] = None):
        """
        Base Downloader setting up retries and progress reporting callback.
        progress_callback signature: fn(label: str, percentage: float)
        """
        self.max_retries = max_retries
        self.progress_callback = progress_callback
        self.headers: Optional[dict] = None
        self.cookies: Optional[dict] = None

    @abstractmethod
    async def _download(self, url: str, dest_path: Path) -> None:
        """Subclasses implement this method to carry out the actual download protocol."""
        pass

    async def download(self, url: str, dest_path: Path) -> None:
        """
        Public method to execute download with automatic retry and exponential backoff.
        """
        attempt = 0
        backoff_seconds = 5 # Starts at 5s, then 10s, 20s
        
        # Ensure target folder is created beforehand
        dest_path.parent.mkdir(parents=True, exist_ok=True)

        while True:
            try:
                logger.info(f"Starting download: {url} -> {dest_path}")
                if self.progress_callback:
                    self.progress_callback("Connecting...", 0.0)
                await self._download(url, dest_path)
                logger.info(f"Download completed successfully: {dest_path}")
                if self.progress_callback:
                    self.progress_callback("Completed", 100.0)
                return
            except Exception as e:
                attempt += 1
                if attempt > self.max_retries:
                    logger.error(f"Download failed permanently for {url} after {self.max_retries} attempts. Error: {e}")
                    if self.progress_callback:
                        self.progress_callback("Failed", -1.0)
                    raise e

                logger.warning(
                    f"Download attempt {attempt} failed for {url}. "
                    f"Retrying in {backoff_seconds} seconds... Error: {e}"
                )
                if self.progress_callback:
                    self.progress_callback(f"Retry in {backoff_seconds}s...", 0.0)
                await asyncio.sleep(backoff_seconds)
                backoff_seconds *= 2
