from typing import List
from pydantic import BaseModel, Field
from models.season import Season

class Series(BaseModel):
    title: str = Field(..., description="Title of the series")
    url: str = Field(..., description="Base URL of the series")
    seasons: List[Season] = Field(default_factory=list, description="List of seasons in this series")
