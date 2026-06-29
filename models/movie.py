from dataclasses import dataclass

@dataclass
class Movie:
    """Represents a single movie for downloading."""
    title: str
    url: str
    year: str = ""
    quality: str = ""
    duration: str = ""
