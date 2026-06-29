from typing import Optional
from pydantic import BaseModel, Field

class Episode(BaseModel):
    season_number: int = Field(..., description="The season number this episode belongs to")
    episode_number: int = Field(..., description="The episode number")
    title: str = Field(..., description="Title or label of the episode")
    url: str = Field(..., description="URL of the page containing the episode player or download links")
    download_url: Optional[str] = Field(default=None, description="Direct download URL or streaming URL")
    status: str = Field(default="pending", description="Download status: pending, downloading, completed, failed")
    filepath: Optional[str] = Field(default=None, description="Local destination file path if completed")
    error_message: Optional[str] = Field(default=None, description="Error details if download failed")
