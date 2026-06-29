import asyncio
import logging
from pathlib import Path
from rich.console import Console
from rich.prompt import Prompt
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn, SpinnerColumn
from rich.logging import RichHandler

from config.config_manager import load_config, AppConfig
from browser.browser_manager import BrowserManager
from scrapers.series_scraper import SeriesScraper
from scrapers.season_scraper import SeasonScraper
from scrapers.episode_scraper import EpisodeScraper
from storage.folder_manager import FolderManager
from storage.download_history import DownloadHistory
from models.series import Series

# Initialize Rich Console
console = Console()

def setup_logging(base_dir: Path) -> None:
    """Setup logging to write to logs/app.log and console."""
    log_dir = base_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"
    
    # Root logging config
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            RichHandler(console=console, rich_tracebacks=True, show_time=False, level=logging.INFO)
        ]
    )
    # Silence third-party logs
    logging.getLogger("pyee").setLevel(logging.WARNING)

async def main() -> None:
    # Set workspace path
    workspace_dir = Path("/Users/akazjaya/Documents/Projects/movie downloder")
    
    # Load configuration
    config_path = workspace_dir / "config" / "settings.json"
    config = load_config(config_path)
    
    # Configure logs
    setup_logging(workspace_dir)
    logging.info("Starting Automated TV Series Downloader & Organizer...")

    console.print("[bold magenta]==================================================[/bold magenta]")
    console.print("[bold white]    Automated TV Series Downloader & Organizer     [/bold white]")
    console.print("[bold magenta]==================================================[/bold magenta]\n")

    # Ask user for series url
    series_url = Prompt.ask("[bold cyan]Enter series URL[/bold cyan]")
    if not series_url.strip():
        console.print("[red]Invalid series URL. Exiting.[/red]")
        return

    # Initialize Managers
    folder_manager = FolderManager(workspace_dir / config.download_path)
    history = DownloadHistory(workspace_dir / "download_history.json")
    
    series_scraper = SeriesScraper()
    season_scraper = SeasonScraper()
    episode_scraper = EpisodeScraper()

    # Browser management context
    async with BrowserManager(config) as browser_manager:
        # Extract target domain to filter out bad ad popups
        from urllib.parse import urlparse
        domain = urlparse(series_url).netloc
        if domain:
            browser_manager.set_target_domain(domain)
            
        # Discover Series structure
        console.print("\n[yellow]Discovering series details, please wait...[/yellow]")
        page = await browser_manager.new_page()
        try:
            series: Series = await series_scraper.scrape(page, series_url)
        except Exception as e:
            console.print(f"[bold red]Discovery failed: {e}[/bold red]")
            logging.exception("Failed to scrape series main page")
            return
        finally:
            await page.close()

        # Iterate and discover episodes in each season
        total_episodes = 0
        for season in series.seasons:
            console.print(f"[yellow]Discovering episodes for Season {season.season_number:02d}...[/yellow]")
            page = await browser_manager.new_page()
            try:
                episodes = await season_scraper.scrape(page, season, series_url)
                season.episodes = episodes
                total_episodes += len(episodes)
            except Exception as e:
                console.print(f"[red]Error scraping Season {season.season_number:02d}: {e}[/red]")
                logging.error(f"Error scraping Season {season.season_number:02d}: {e}")
            finally:
                await page.close()

        # Display discovered show metadata
        console.print("\n[bold green]Series Discovered Successfully![/bold green]")
        console.print(f"[bold white]Series Found:[/bold white] {series.title}")
        console.print(f"[bold white]Seasons:[/bold white] {len(series.seasons)}")
        console.print(f"[bold white]Episodes:[/bold white] {total_episodes}\n")

        if total_episodes == 0:
            console.print("[red]No episodes found. Exiting.[/red]")
            return

        # Start downloading automatically - one episode at a time (sequential)
        console.print("[bold green]Starting download automatically...[/bold green]\n")
        
        completed = 0
        failed = 0
        
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            # Overall progress bar
            overall_task = progress.add_task(
                f"[bold white]Overall Progress[/bold white]",
                total=total_episodes
            )
            
            for season in series.seasons:
                for episode in season.episodes:
                    task_label = f"S{episode.season_number:02d}E{episode.episode_number:02d}"
                    
                    # Check history first
                    if history.is_completed(series_url, episode.season_number, episode.episode_number):
                        logging.info(f"Skipping completed episode: {task_label}")
                        completed += 1
                        progress.update(overall_task, advance=1)
                        continue
                    
                    # Add progress task for this episode
                    ep_task = progress.add_task(
                        f"[yellow]{task_label}[/yellow] - Navigating...",
                        total=100
                    )
                    
                    try:
                        # Determine destination path
                        dest_path = folder_manager.get_episode_path(
                            series.title, episode.season_number, episode.episode_number, episode.url
                        )
                        
                        # Open a fresh page for each episode
                        page = await browser_manager.new_page()
                        
                        try:
                            progress.update(ep_task, description=f"[yellow]{task_label}[/yellow] - Clicking download...")
                            
                            # Use Playwright native download (click button -> save_as)
                            await episode_scraper.download_episode_file(
                                page, episode.url, series_url, dest_path
                            )
                            
                            # Success!
                            history.mark_completed(series_url, episode.season_number, episode.episode_number, dest_path)
                            progress.update(ep_task, description=f"[green]{task_label}[/green] - Done ✓", completed=100)
                            completed += 1
                            
                        finally:
                            await page.close()
                    
                    except Exception as e:
                        error_msg = str(e)
                        logging.error(f"Failed downloading {task_label}: {error_msg}")
                        history.mark_failed(series_url, episode.season_number, episode.episode_number, error_msg)
                        progress.update(ep_task, description=f"[red]{task_label}[/red] - Failed: {error_msg[:30]}...", completed=0)
                        failed += 1
                    
                    progress.update(overall_task, advance=1)

        console.print(f"\n[bold green]Download complete![/bold green]")
        console.print(f"[white]  Completed: {completed}  |  Failed: {failed}  |  Total: {total_episodes}[/white]")
        console.print(f"[white]  Check download history and logs/app.log for details.[/white]")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[red]Process aborted by user.[/red]")
