import json
from pathlib import Path
from pydantic import BaseModel, Field

class AppConfig(BaseModel):
    headless: bool = Field(default=False, description="Run browser in headless mode")
    max_retries: int = Field(default=3, description="Maximum number of retries for downloads")
    download_path: str = Field(default="./downloads", description="Path to save downloads")
    parallel_downloads: int = Field(default=2, description="Number of parallel downloads")

def load_config(config_path: Path) -> AppConfig:
    """Load configuration from settings.json or return default settings if not found."""
    if not config_path.exists():
        # Create directory and write default configuration
        config_path.parent.mkdir(parents=True, exist_ok=True)
        default_config = AppConfig()
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(default_config.model_dump(), f, indent=2)
        return default_config

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Support both Pydantic v1 and v2 syntax if user has an older version
            if hasattr(AppConfig, "model_validate"):
                return AppConfig.model_validate(data)
            return AppConfig(**data)
    except Exception as e:
        print(f"Error loading configuration: {e}. Using default values.")
        return AppConfig()
