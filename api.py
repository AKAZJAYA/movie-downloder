import asyncio
import logging
import uuid
from typing import Dict, Any, Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from pathlib import Path
from config.config_manager import load_config
from browser.browser_manager import BrowserManager
from scrapers.registry import get_plugin_for_url
from models.series import Series
from models.movie import Movie

# --- Setup ---
app = FastAPI(title="MovieDownloader API")

# Workspace setup
WORKSPACE_DIR = Path("/home/akaz/Documents/Projects/movie-downloder")
CONFIG_PATH = WORKSPACE_DIR / "config" / "settings.json"
config = load_config(CONFIG_PATH)

# Serve the frontend
app.mount("/static", StaticFiles(directory=str(WORKSPACE_DIR / "static")), name="static")

# Enable CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global State to track downloads
download_tasks: Dict[str, Any] = {}

logger = logging.getLogger("api")

# --- Schemas ---
class DownloadRequest(BaseModel):
    url: str

class AnalysisResponse(BaseModel):
    title: str
    content_type: str # "movie" or "series"
    url: str

# --- Helper Functions ---
async def update_task_progress(task_id: str, progress: int, status: str, error: Optional[str] = None):
    if task_id in download_tasks:
        download_tasks[task_id]["progress"] = progress
        download_tasks[task_id]["status"] = status
        if error:
            download_tasks[task_id]["error"] = error

# --- Background Worker ---
async def run_download_process(task_id: str, url: str):
    try:
        plugin = get_plugin_for_url(url)
        if not plugin:
            update_task_progress(task_id, 0, "failed", "No suitable scraper plugin found for this URL.")
            return

        async with BrowserManager(config) as browser_manager:
            from urllib.parse import urlparse
            domain = urlparse(url).netloc
            if domain:
                browser_manager.set_target_domain(domain)

            page = await browser_manager.new_page()
            
            try:
                is_movie = "/movies/" in url.lower()
                
                if is_movie:
                    movie: Movie = await plugin.scrape_movie(page, url)
                    download_tasks[task_id]["title"] = movie.title
                    update_task_progress(task_id, 10, "downloading")
                    
                    from storage.folder_manager import FolderManager
                    folder_manager = FolderManager(WORKSPACE_DIR / config.download_path)
                    dest_path = folder_manager.get_episode_path("Movie", 0, 0, movie.url)
                    
                    await plugin.download_file(page, movie.url, dest_path)
                    update_task_progress(task_id, 100, "completed")
                
                else:
                    series: Series = await plugin.scrape_series(page, url)
                    download_tasks[task_id]["title"] = series.title
                    update_task_progress(task_id, 10, "downloading")
                    
                    from storage.folder_manager import FolderManager
                    from storage.download_history import DownloadHistory
                    folder_manager = FolderManager(WORKSPACE_DIR / config.download_path)
                    history = DownloadHistory(WORKSPACE_DIR / "download_history.json")
                    
                    total_episodes = 0
                    for season in series.seasons:
                        episodes = await plugin.scrape_season(page, season, url)
                        season.episodes = episodes
                        total_episodes += len(episodes)
                    
                    if total_episodes == 0:
                        update_task_progress(task_id, 0, "failed", "No episodes found.")
                        return

                    completed_count = 0
                    for season in series.seasons:
                        for episode in season.episodes:
                            if history.is_completed(url, episode.season_number, episode.episode_number):
                                completed_count += 1
                                continue
                            
                            dest_path = folder_manager.get_episode_path(series.title, episode.season_number, episode.episode_number, episode.url)
                            await plugin.download_file(page, episode.url, dest_path)
                            history.mark_completed(url, episode.season_number, episode.episode_number, dest_path)
                            completed_count += 1
                            
                            progress_pct = int((completed_count / total_episodes) * 100)
                            update_task_progress(task_id, progress_pct, "downloading")

                    update_task_progress(task_id, 100, "completed")
            
            finally:
                await page.close()

    except Exception as e:
        logger.exception(f"Download task {task_id} failed")
        update_task_progress(task_id, 0, "failed", str(e))

@app.get("/analyze")
async def analyze_url(url: str):
    plugin = get_plugin_for_url(url)
    if not plugin:
        raise HTTPException(status_code=400, detail="Unsupported URL or site.")
    
    async with BrowserManager(config) as browser_manager:
        page = await browser_manager.new_page()
        try:
            if "/movies/" in url.lower():
                movie = await plugin.scrape_movie(page, url)
                return AnalysisResponse(title=movie.title, content_type="movie", url=url)
            else:
                series = await plugin.scrape_series(page, url)
                return AnalysisResponse(title=series.title, content_type="series", url=url)
        finally:
            await page.close()

@app.post("/download")
async def start_download(request: DownloadRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    download_tasks[task_id] = {
        "url": request.url,
        "title": "Analyzing...",
        "progress": 0,
        "status": "pending",
        "error": None
    }
    background_tasks.add_task(run_download_process, task_id, request.url)
    return {"task_id": task_id, "message": "Download started in background."}

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    if task_id not in download_tasks:
        raise HTTPException(status_code=404, detail="Task not found.")
    return download_tasks[task_id]

@app.get("/tasks")
async def list_tasks():
    return download_tasks

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
