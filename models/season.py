from typing import List
from pydantic import BaseModel, Field
from models.episode import Episode

class Season(BaseModel):
    season_number: int = Field(..., description="The season number")
    episodes: List[Episode] = Field(default_factory=list, description="List of episodes in this season")
