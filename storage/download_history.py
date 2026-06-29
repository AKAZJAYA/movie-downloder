import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger("TvDownloader.DownloadHistory")

class DownloadHistory:
    def __init__(self, history_file_path: Path):
        """Initialize and load download history records."""
        self.history_file_path = Path(history_file_path)
        self.history: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Load history records from JSON file. Initializes empty dict if file not found."""
        if self.history_file_path.exists():
            try:
                with open(self.history_file_path, "r", encoding="utf-8") as f:
                    self.history = json.load(f)
                logger.info(f"Loaded {len(self.history)} records from download history.")
            except Exception as e:
                logger.error(f"Failed to load download history: {e}. Starting fresh.")
                self.history = {}
        else:
            self.history = {}

    def save(self) -> None:
        """Persist current history records back to JSON file."""
        try:
            self.history_file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.history_file_path, "w", encoding="utf-8") as f:
                json.dump(self.history, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save download history: {e}")

    def _get_key(self, series_url: str, season_number: int, episode_number: int) -> str:
        """Generate a unique tracking key for an episode."""
        return f"{series_url}#S{season_number:02d}E{episode_number:02d}"

    def is_completed(self, series_url: str, season_number: int, episode_number: int) -> bool:
        """
        Check if the episode was previously completed and the downloaded file
        still exists on disk. If file is missing, returns False to trigger re-download.
        """
        key = self._get_key(series_url, season_number, episode_number)
        record = self.history.get(key)
        if record and record.get("status") == "completed":
            filepath_str = record.get("filepath")
            if filepath_str:
                filepath = Path(filepath_str)
                if filepath.exists():
                    return True
                else:
                    logger.warning(f"Episode {season_number:02d}x{episode_number:02d} marked completed but file is missing. Will re-download.")
        return False

    def mark_completed(self, series_url: str, season_number: int, episode_number: int, filepath: Path) -> None:
        """Mark an episode as completed with its local file path and completion timestamp."""
        key = self._get_key(series_url, season_number, episode_number)
        self.history[key] = {
            "status": "completed",
            "filepath": str(filepath.resolve()),
            "completed_at": datetime.now().isoformat(),
            "error": None
        }
        self.save()
        logger.info(f"Marked S{season_number:02d}E{episode_number:02d} as completed in history.")

    def mark_failed(self, series_url: str, season_number: int, episode_number: int, error_message: str) -> None:
        """Mark an episode as failed with the error message and failed timestamp."""
        key = self._get_key(series_url, season_number, episode_number)
        self.history[key] = {
            "status": "failed",
            "filepath": None,
            "failed_at": datetime.now().isoformat(),
            "error": error_message
        }
        self.save()
        logger.info(f"Marked S{season_number:02d}E{episode_number:02d} as failed in history.")
