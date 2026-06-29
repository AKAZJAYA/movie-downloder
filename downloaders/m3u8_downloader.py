import asyncio
import logging
import re
import shutil
from pathlib import Path
from downloaders.downloader import BaseDownloader

logger = logging.getLogger("TvDownloader.M3u8Downloader")

class M3u8Downloader(BaseDownloader):
    async def _download(self, url: str, dest_path: Path) -> None:
        """Download m3u8 stream using ffmpeg subprocess and mux to mp4."""
        # 1. Check if ffmpeg is installed
        if not shutil.which("ffmpeg"):
            raise RuntimeError("ffmpeg executable not found in system PATH. M3U8 downloading requires ffmpeg installed.")

        # Use temporary file format to prevent partial video files
        temp_path = dest_path.with_suffix(dest_path.suffix + ".tmp.mp4")

        # Construct headers for ffmpeg if available
        header_lines = []
        if self.headers:
            for k, v in self.headers.items():
                header_lines.append(f"{k}: {v}")
        if self.cookies:
            cookie_str = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
            header_lines.append(f"Cookie: {cookie_str}")

        # ffmpeg command to download and copy stream without recoding
        cmd = ["ffmpeg", "-y"]
        if header_lines:
            headers_val = "\r\n".join(header_lines) + "\r\n"
            cmd.extend(["-headers", headers_val])

        cmd.extend([
            "-i", url,
            "-c", "copy",
            "-bsf:a", "aac_adtstoasc",
            str(temp_path)
        ])

        logger.info(f"Spawning ffmpeg process: {' '.join(cmd)}")

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        # Regex parsers for ffmpeg logging outputs
        duration_regex = re.compile(r"Duration:\s*(\d{2}):(\d{2}):(\d{2})\.(\d{2})")
        time_regex = re.compile(r"time=\s*(\d{2}):(\d{2}):(\d{2})\.(\d{2})")
        
        total_seconds = None

        try:
            # ffmpeg writes all logging information to stderr
            while True:
                line_bytes = await process.stderr.readline()
                if not line_bytes:
                    break
                
                line = line_bytes.decode("utf-8", errors="ignore").strip()
                
                # Check for stream duration to establish total progress ceiling
                if total_seconds is None:
                    duration_match = duration_regex.search(line)
                    if duration_match:
                        h, m, s, _ = map(int, duration_match.groups())
                        total_seconds = h * 3600 + m * 60 + s
                        logger.debug(f"Detected total stream duration: {total_seconds} seconds")

                # Parse current downloaded time status
                time_match = time_regex.search(line)
                if time_match:
                    h, m, s, _ = map(int, time_match.groups())
                    current_seconds = h * 3600 + m * 60 + s
                    
                    if total_seconds and total_seconds > 0:
                        percentage = (current_seconds / total_seconds) * 100.0
                        percentage = min(100.0, max(0.0, percentage))
                        if self.progress_callback:
                            self.progress_callback(f"Downloading stream ({percentage:.1f}%)", percentage)
                    else:
                        if self.progress_callback:
                            self.progress_callback(f"Downloading stream ({h:02d}:{m:02d}:{s:02d})", 50.0)

            # Wait for the process to conclude
            returncode = await process.wait()
            
            if returncode != 0:
                if temp_path.exists():
                    temp_path.unlink()
                raise RuntimeError(f"ffmpeg process failed with exit code: {returncode}")

            # Atomically rename temp file
            if temp_path.exists():
                if dest_path.exists():
                    dest_path.unlink()
                temp_path.rename(dest_path)
                logger.info(f"Stream download and merge complete: {dest_path}")
            else:
                raise FileNotFoundError("Merged mp4 stream file not created by ffmpeg.")
                
        except Exception as e:
            # Clean up temp file in case of cancelation or exception
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except Exception:
                    pass
            raise e
