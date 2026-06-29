import re
from pathlib import Path

class FolderManager:
    def __init__(self, base_download_path: str):
        """Initialize FolderManager with local base download directory."""
        self.base_download_path = Path(base_download_path)

    def get_episode_path(self, series_title: str, season_number: int, episode_number: int, source_url: str) -> Path:
        """
        Generate and return the target filesystem Path for an episode download.
        Cleans folder/file naming and enforces standard zero-padding:
        e.g., downloads/Show Name/Season 01/S01E01.mp4
        """
        # Sanitize series title for OS filesystem safety
        safe_title = re.sub(r'[\\/*?:"<>|]', "", series_title).strip()
        
        # Season zero-padding (e.g. Season 01)
        season_folder = f"Season {season_number:02d}"
        
        # Check source_url to decide file extension
        # Defaults to .mp4. If .m3u8 streaming, it gets outputted to .mp4.
        ext = ".mp4"
        url_lower = source_url.lower()
        for suffix in [".mkv", ".avi", ".mov", ".ts", ".mp4"]:
            if url_lower.split("?")[0].endswith(suffix):
                ext = suffix
                break

        filename = f"S{season_number:02d}E{episode_number:02d}{ext}"
        
        return self.base_download_path / safe_title / season_folder / filename
