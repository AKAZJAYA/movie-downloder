import logging
import aiohttp
from pathlib import Path
from downloaders.downloader import BaseDownloader

logger = logging.getLogger("TvDownloader.FileDownloader")

class FileDownloader(BaseDownloader):
    async def _download(self, url: str, dest_path: Path) -> None:
        """Download file from url to dest_path using aiohttp chunk-by-chunk."""
        temp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")
        
        # Define connection timeout
        timeout = aiohttp.ClientTimeout(total=1800, connect=30) # 30 min total download timeout
        
        async with aiohttp.ClientSession(timeout=timeout, cookies=self.cookies) as session:
            async with session.get(url, headers=self.headers) as response:
                if response.status != 200:
                    raise RuntimeError(f"Server returned HTTP status code {response.status}")
                
                # Verify we didn't receive an HTML error or landing page
                content_type = response.headers.get("content-type", "").lower()
                if "text/html" in content_type:
                    raise RuntimeError("Server returned HTML page instead of video binary. Session or link may have expired.")
                
                # Fetch content length
                total_size = int(response.headers.get("content-length", 0))
                downloaded_size = 0
                
                logger.info(f"Downloading direct file. Size: {total_size} bytes.")
                
                # Stream write chunks to a temp file
                with open(temp_path, "wb") as f:
                    async for chunk in response.content.iter_chunked(1024 * 64): # 64KB chunks
                        f.write(chunk)
                        downloaded_size += len(chunk)
                        
                        # Trigger progress callback if content size is known
                        if total_size > 0 and self.progress_callback:
                            percentage = (downloaded_size / total_size) * 100.0
                            self.progress_callback(f"Downloading ({percentage:.1f}%)", percentage)
                        elif self.progress_callback:
                            # For files with chunked transfer encoding (unknown size)
                            mb_downloaded = downloaded_size / (1024 * 1024)
                            self.progress_callback(f"Downloaded {mb_downloaded:.1f} MB", 50.0) # generic progress

        # Atomically rename temp file to target filename
        if temp_path.exists():
            if dest_path.exists():
                dest_path.unlink() # Remove old version if it exists
            temp_path.rename(dest_path)
            logger.info(f"Direct file download complete: {dest_path}")
        else:
            raise FileNotFoundError("Temp file was not created. Download failed.")
