import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

import typer
from InquirerPy import inquirer
from InquirerPy.validator import PathValidator
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeRemainingColumn,
)
from rich.status import Status
from rich.table import Table

from spotidown import __author__, __github__, __version__
from spotidown.batch import (
    BatchInputError,
    describe_plan,
    read_target_list,
    summarize_dry_run,
)
from spotidown.config import DEFAULT_CONFIG, load_config, save_config
from spotidown.downloader import (
    SUPPORTED_FORMATS,
    AudioDownloader,
    DownloadError,
    is_youtube_video_url,
)
from spotidown.logger import get_logger, setup_logging
from spotidown.search import MusicSearcher
from spotidown.spotify import SpotifyClient
from spotidown.tagger import AudioTagger
from spotidown.updater import check_for_updates, open_release_page
from spotidown.utils import collection_output_dir

logger = get_logger(__name__)

LOGO = """[bold green]
 ███████╗██████╗  ██████╗ ████████╗██╗██████╗  ██████╗ ██╗    ██╗███╗   ██╗
 ██╔════╝██╔══██╗██╔═══██╗╚══██╔══╝██║██╔══██╗██╔═══██╗██║    ██║████╗  ██║
 ███████╗██████╔╝██║   ██║   ██║   ██║██║  ██║██║   ██║██║ █╗ ██║██╔██╗ ██║
 ╚════██║██╔═══╝ ██║   ██║   ██║   ██║██║  ██║██║   ██║██║███╗██║██║╚██╗██║
 ███████║██║     ╚██████╔╝   ██║   ██║██████╔╝╚██████╔╝╚███╔███╔╝██║ ╚████║
 ╚══════╝╚═╝      ╚═════╝    ╚═╝   ╚═╝╚═════╝  ╚═════╝  ╚══╝╚══╝ ╚═╝  ╚═══╝[/bold green]"""

app = typer.Typer(
    help="🎵 SpotiDown - The ultimate Spotify & Music CLI downloader.",
    no_args_is_help=False
)
console = Console()

# Settings are loaded from ~/.spotidown/config.json and saved back on change.
CONFIG: Dict = {}

def parse_audio_format(value: str) -> str:
    """Normalize and validate a --format value."""
    fmt = (value or "").lower().strip()
    if fmt not in SUPPORTED_FORMATS:
        raise typer.BadParameter(
            f"unsupported format '{value}'. Choose one of: {', '.join(SUPPORTED_FORMATS)}"
        )
    return fmt


def load_config_safely() -> Dict:
    """Load persisted settings, falling back to defaults when the file is unreadable."""
    try:
        return load_config()
    except Exception:
        logger.exception("Could not load saved settings, using defaults")
        return dict(DEFAULT_CONFIG)


def get_default_downloads() -> str:
    """Returns the path to the user's Downloads folder."""
    return str(Path.home() / "Downloads")

def ask_download_directory() -> str:
    """Prompts user to select download location."""
    default_path = get_default_downloads()
    use_default_path = inquirer.confirm(
        message=f"Save to default Downloads folder? ({default_path})",
        default=True
    ).execute()

    if use_default_path:
        return default_path
    else:
        return inquirer.filepath(
            message="Enter download directory:",
            default=os.getcwd(),
            validate=PathValidator(is_dir=True, message="Must be a valid directory"),
            only_directories=True,
        ).execute()

@dataclass
class TrackResult:
    """Outcome of one track, including the reason when it failed."""

    success: bool = False
    skipped: bool = False
    path: str | None = None
    error: str | None = None


def process_single_track(
    track_meta: Dict,
    downloader: AudioDownloader,
    tagger: AudioTagger
) -> TrackResult:
    """Download and tag a single track, keeping the failure reason."""
    try:
        download_path, is_skipped = downloader.search_and_download(track_meta)
    except DownloadError as exc:
        logger.warning("Download failed for %s: %s", track_meta.get("name"), exc)
        return TrackResult(error=str(exc))
    except Exception as exc:
        logger.exception("Unexpected error on %s", track_meta.get("name"))
        return TrackResult(error=f"{type(exc).__name__}: {exc}")

    if is_skipped:
        return TrackResult(skipped=True, path=download_path)
    if not download_path or not os.path.exists(download_path):
        return TrackResult(error="File was not written to disk")
    if not tagger.tag_file(download_path, track_meta, fetch_lyrics=True):
        logger.warning("Tags were not written to %s", download_path)
    return TrackResult(success=True, path=download_path)


def print_download_result(
    location: str,
    skipped: bool,
    title: str | None = None,
    error: str | None = None,
) -> None:
    """Show the same result panel for Spotify and YouTube downloads."""
    track_line = f"🎵 [bold white]{title}[/bold white]\n" if title else ""
    if error:
        message = (
            f"[bold red]❌ Download failed[/bold red]\n{track_line}"
            f"⚠️ Reason: [red]{error}[/red]"
        )
        color = "red"
    elif skipped:
        message = f"[bold yellow]⏩ Already downloaded — skipped[/bold yellow]\n{track_line}📁 Location: [yellow]{location}[/yellow]"
        color = "yellow"
    else:
        message = f"[bold green]✅ Downloaded successfully![/bold green]\n{track_line}📁 Saved to: [yellow]{location}[/yellow]"
        color = "green"
    console.print(Panel.fit(message, border_style=color))


def download_youtube_video(
    url: str, output_dir: str, audio_format: str,
    enable_sponsorblock: bool, skip_existing: bool, smart_folders: bool
) -> None:
    """Download one YouTube video's audio and report its actual output path."""
    downloader = AudioDownloader(
        output_dir=output_dir,
        audio_format=audio_format,
        enable_sponsorblock=enable_sponsorblock,
        skip_existing=skip_existing,
        smart_folders=smart_folders,
    )
    try:
        with Status(f"[cyan]Downloading YouTube audio [{audio_format.upper()}]...", spinner="bouncingBar", console=console):
            path, skipped = downloader.download_youtube_url(url)
    except DownloadError as exc:
        print_download_result(output_dir, skipped=False, error=str(exc))
        return
    print_download_result(path, skipped)

def download_batch_parallel(
    tracks: List[Dict],
    output_dir: str,
    audio_format: str = "mp3",
    enable_sponsorblock: bool = True,
    skip_existing: bool = True,
    smart_folders: bool = False,
    max_workers: int = 3
):
    """Downloads multiple tracks concurrently with a rich progress bar and skip detection."""
    downloader = AudioDownloader(
        output_dir=output_dir,
        audio_format=audio_format,
        enable_sponsorblock=enable_sponsorblock,
        skip_existing=skip_existing,
        smart_folders=smart_folders
    )
    tagger = AudioTagger()

    skipped_count = 0
    downloaded_count = 0
    failed_count = 0

    console.print(f"[cyan]⚡ Starting turbo-download ({len(tracks)} tracks, {max_workers} threads, [{audio_format.upper()} format])...[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=None, complete_style="green", finished_style="bold green"),
        MofNCompleteColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        main_task = progress.add_task("[bold cyan]Downloading collection...", total=len(tracks))

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_track = {
                executor.submit(process_single_track, t, downloader, tagger): t
                for t in tracks
            }

            for future in as_completed(future_to_track):
                track = future_to_track[future]
                try:
                    result = future.result()
                    if result.skipped:
                        skipped_count += 1
                    elif result.success:
                        downloaded_count += 1
                    else:
                        failed_count += 1
                        console.print(
                            f"[yellow]⚠️ Failed: {track.get('name')} — {result.error}[/yellow]"
                        )
                except Exception as e:
                    failed_count += 1
                    logger.exception("Worker crashed on %s", track.get("name"))
                    console.print(f"[red]❌ Error on {track.get('name')}: {e}[/red]")
                finally:
                    progress.advance(main_task)

    stats_msg = f"[bold green]Done![/bold green] Downloaded: [green]{downloaded_count}[/green]"
    if skipped_count > 0:
        stats_msg += f" | Skipped (already exist): [cyan]{skipped_count}[/cyan]"
    if failed_count > 0:
        stats_msg += f" | Failed: [red]{failed_count}[/red]"

    console.print(Panel.fit(
        f"{stats_msg}\n📁 Location: [yellow]{output_dir}[/yellow]",
        border_style="green"
    ))

# -----------------------------------------------------------------------------
# DIRECT CLI COMMANDS
# -----------------------------------------------------------------------------

def download_target(
    target: str,
    *,
    output_dir: str,
    audio_format: str,
    enable_sponsorblock: bool,
    skip_existing: bool,
    smart_folders: bool,
    threads: int,
) -> bool:
    """
    Resolve one target (YouTube URL, Spotify URL or search query) and download it.

    Returns True when nothing failed, so batch mode can keep a tally.
    """
    if is_youtube_video_url(target):
        download_youtube_video(
            target, output_dir, audio_format,
            enable_sponsorblock, skip_existing, smart_folders,
        )
        return True

    if "spotify.com" in target:
        try:
            with Status("[cyan]Fetching Spotify metadata...", spinner="dots", console=console):
                metadata = SpotifyClient().get_metadata(target)
        except Exception as exc:
            logger.warning("Spotify metadata failed for %s: %s", target, exc)
            console.print(f"[red]❌ Could not read {target}: {exc}[/red]")
            return False

        item_type = metadata["type"]
        if item_type == "track":
            tracks_to_download = [metadata]
        else:
            tracks_to_download = metadata.get("tracks", [])
            output_dir = collection_output_dir(output_dir, metadata["name"], smart_folders)
            os.makedirs(output_dir, exist_ok=True)
            console.print(
                f"[bold white]{item_type.capitalize()}: {metadata['name']}[/bold white] "
                f"💿 ({len(tracks_to_download)} tracks)"
            )
    else:
        with Status(f"[cyan]Searching for '{target}'...", spinner="dots", console=console):
            results = MusicSearcher().search(target, limit=1)
        if not results:
            console.print(f"[red]❌ Track not found: '{target}'[/red]")
            return False
        tracks_to_download = [results[0]]

    if len(tracks_to_download) == 1:
        track = tracks_to_download[0]
        with Status(
            f"[cyan]Downloading '{track['name']}' [{audio_format.upper()}]...",
            spinner="bouncingBar", console=console,
        ):
            downloader = AudioDownloader(
                output_dir=output_dir,
                audio_format=audio_format,
                enable_sponsorblock=enable_sponsorblock,
                skip_existing=skip_existing,
                smart_folders=smart_folders,
            )
            result = process_single_track(track, downloader, AudioTagger())
        print_download_result(
            result.path or output_dir,
            skipped=result.skipped,
            title=track.get("name"),
            error=result.error,
        )
        return result.success or result.skipped

    download_batch_parallel(
        tracks=tracks_to_download,
        output_dir=output_dir,
        audio_format=audio_format,
        enable_sponsorblock=enable_sponsorblock,
        skip_existing=skip_existing,
        smart_folders=smart_folders,
        max_workers=threads,
    )
    return True


def _run_target_list(
    targets: List[str],
    dry_run: bool,
    audio_format: str,
    output_dir: str,
    enable_sponsorblock: bool,
    skip_existing: bool,
    smart_folders: bool,
    threads: int,
) -> None:
    """Handle a --list file: dry-run summary, or one target after another."""
    if dry_run:
        lines = [
            describe_plan(
                target,
                is_youtube=is_youtube_video_url(target),
                is_spotify="spotify.com" in target,
                output_dir=output_dir,
                fmt=audio_format,
                smart_folders=smart_folders,
            )
            for target in targets
        ]
        summarize_dry_run(targets, lines)
        return

    failed: List[str] = []
    for index, target in enumerate(targets, 1):
        console.print(f"\n[bold cyan]({index}/{len(targets)})[/bold cyan] {target}")
        if not download_target(
            target,
            output_dir=output_dir,
            audio_format=audio_format,
            enable_sponsorblock=enable_sponsorblock,
            skip_existing=skip_existing,
            smart_folders=smart_folders,
            threads=threads,
        ):
            failed.append(target)

    ok_count = len(targets) - len(failed)
    message = f"[bold green]Batch finished[/bold green] — ok: {ok_count}/{len(targets)}"
    if failed:
        message += "\n[red]Failed:[/red]\n" + "\n".join(f"  - {t}" for t in failed)
    console.print(Panel.fit(message, border_style="green" if not failed else "yellow"))
    if failed:
        raise typer.Exit(1)


@app.command("download")
def download_cli(
    target: Optional[str] = typer.Argument(
        None, help="Spotify/YouTube video URL or song name to search"
    ),
    list_file: Optional[str] = typer.Option(
        None, "--list", "-l", help="File with one URL or search query per line"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show what would be downloaded, download nothing"
    ),
    format: str = typer.Option(
        "mp3", "--format", "-f",
        help="Audio format: " + ", ".join(SUPPORTED_FORMATS),
        case_sensitive=False,
    ),
    output: str | None = typer.Option(None, "--output", "-o", help="Target output folder"),
    sponsorblock: bool = typer.Option(True, help="Enable SponsorBlock (cut non-music audio)"),
    skip_existing: bool = typer.Option(True, help="Skip already downloaded files"),
    smart_folders: bool = typer.Option(False, help="Organize into Artist/Album folders"),
    threads: int = typer.Option(3, "--threads", "-t", min=1, max=16, help="Parallel download threads"),
):
    """Download from a Spotify/YouTube URL or a song search query."""
    format = parse_audio_format(format)
    output_dir = output or get_default_downloads()

    if list_file:
        try:
            targets = read_target_list(list_file)
        except BatchInputError as exc:
            console.print(f"[red]❌ {exc}[/red]")
            raise typer.Exit(1) from exc
        if not targets:
            console.print(f"[yellow]Nothing to do: {list_file} has no entries.[/yellow]")
            return
        _run_target_list(targets, dry_run, format, output_dir, sponsorblock,
                         skip_existing, smart_folders, threads)
        return

    if not target:
        console.print("[red]❌ Provide a URL, a search query or --list FILE.[/red]")
        raise typer.Exit(1)

    if dry_run:
        summarize_dry_run([target], [
            describe_plan(
                target,
                is_youtube=is_youtube_video_url(target),
                is_spotify="spotify.com" in target,
                output_dir=output_dir,
                fmt=format,
                smart_folders=smart_folders,
            )
        ])
        return

    download_target(
        target,
        output_dir=output_dir,
        audio_format=format,
        enable_sponsorblock=sponsorblock,
        skip_existing=skip_existing,
        smart_folders=smart_folders,
        threads=threads,
    )

@app.command("search")
def search_cli(query: str = typer.Argument(..., help="Search query for songs")):
    """Search for songs and display results with metadata."""
    with Status(f"[cyan]Searching for '{query}'...", spinner="dots", console=console):
        searcher = MusicSearcher()
        results = searcher.search(query, limit=10)

    if not results:
        console.print(f"[red]No results found for '{query}'.[/red]")
        return

    table = Table(title=f"Search Results for: {query}", border_style="cyan")
    table.add_column("#", style="dim")
    table.add_column("Title", style="bold white")
    table.add_column("Artist", style="green")
    table.add_column("Album", style="yellow")
    table.add_column("Year", style="magenta")

    for idx, item in enumerate(results, 1):
        artists = ", ".join(item.get("artists", []))
        table.add_row(str(idx), item.get("name"), artists, item.get("album") or "-", str(item.get("release_date") or "-"))

    console.print(table)

@app.command("bot")
def bot_cli(
    token: str = typer.Option(..., "--token", "-t", help="Telegram Bot Token"),
    output: str | None = typer.Option(None, "--output", "-o", help="Folder to save bot downloads"),
    cleanup: bool = typer.Option(False, "--cleanup", help="Delete local files after sending them"),
):
    """Start SpotiDown as a Telegram Bot server."""
    from spotidown.bot import run_telegram_bot
    out_dir = output or get_default_downloads()
    run_telegram_bot(token, out_dir, cleanup=cleanup)

@app.command("upgrade")
def upgrade_cli(
    directory: str = typer.Argument(..., help="Path to music folder to scan and upgrade"),
    format: str = typer.Option(
        "mp3", "--format", "-f",
        help="Target audio format: " + ", ".join(SUPPORTED_FORMATS),
        case_sensitive=False,
    ),
    min_bitrate: int = typer.Option(320, "--min-bitrate", "-b", help="Target minimum bitrate in kbps (default: 320)"),
    backup: bool = typer.Option(True, "--backup/--no-backup", help="Backup original low quality files to _backup_low_quality"),
    smart_folders: bool = typer.Option(False, "--smart-folders", help="Organize upgraded songs into Artist/Album folders"),
    threads: int = typer.Option(3, "--threads", "-t", min=1, max=16, help="Parallel download threads"),
    sponsorblock: bool = typer.Option(True, help="Enable SponsorBlock audio cleanup"),
    retag_only: bool = typer.Option(
        False, "--retag-only",
        help="Only fix tags/cover art, never re-download a track whose audio is already good",
    ),
):
    """Scan a local music folder and automatically upgrade low-quality tracks to 320kbps/FLAC with HD covers & lyrics."""
    from spotidown.upgrader import run_library_upgrader
    run_library_upgrader(
        directory_path=directory,
        target_format=parse_audio_format(format),
        min_bitrate=min_bitrate,
        backup=backup,
        smart_folders=smart_folders,
        threads=threads,
        enable_sponsorblock=sponsorblock,
        retag_only=retag_only,
    )

@app.command("update")
def update_cli():
    """Check for updates from GitHub releases."""
    with Status("[cyan]Checking for updates...", spinner="dots", console=console):
        has_update, latest_version, release_url = check_for_updates(__version__)

    if has_update:
        console.print(Panel.fit(
            f"[bold green]🚀 New version available![/bold green]\n\n"
            f"Current version: [yellow]v{__version__}[/yellow] → Latest: [bold green]v{latest_version}[/bold green]\n"
            f"Download from: [cyan]{release_url}[/cyan]",
            title="Update Available",
            border_style="green"
        ))
        if inquirer.confirm("Would you like to open the release page in your browser?", default=True).execute():
            open_release_page()
    else:
        console.print(f"[green]✅ You are using the latest version of SpotiDown (v{__version__})![/green]")

# -----------------------------------------------------------------------------
# INTERACTIVE MODE
# -----------------------------------------------------------------------------

@app.command("interactive", hidden=True)
def interactive():
    """Start the interactive mode for downloading tracks."""
    CONFIG.update(load_config_safely())
    console.clear()
    console.print(LOGO)

    # Animated check for updates & system initialization
    has_update = False
    latest_version = None
    release_url = None

    with Status("[bold cyan]✨ Checking for updates & initializing SpotiDown engine...", spinner="dots12", console=console):
        time.sleep(0.5)
        try:
            has_update, latest_version, release_url = check_for_updates(__version__)
        except Exception as exc:
            logger.warning("Update check failed: %s", exc)

    if has_update:
        console.print(Panel.fit(
            f"[bold yellow]🚀 New update available: v{latest_version}![/bold yellow] (Current: v{__version__})\n"
            f"🔗 Download: [cyan]{release_url}[/cyan]",
            title="Update Notification",
            border_style="yellow"
        ))
    else:
        console.print(f"[bold green]✔ SpotiDown v{__version__} is up to date![/bold green] [dim]• Created with ❤️ by [cyan]{__author__}[/cyan][/dim]\n")

    console.print(Panel(
        f"[bold white]🎵 SpotiDown - Ultimate Music & Spotify Downloader[/bold white]\n"
        f"[dim]• High-Res Covers • Synced Lyrics (LRC) • Smart Folders • Lossless FLAC/MP3 • SponsorBlock • Telegram Bot[/dim]\n"
        f"[dim cyan]GitHub: {__github__}[/dim cyan]",
        border_style="green"
    ))

    while True:
        try:
            format_display = CONFIG["format"].upper()
            action = inquirer.select(
                message="\nWhat would you like to do?",
                choices=[
                    "🔍 Search and download a track",
                    "🔗 Download from Spotify or YouTube URL",
                    "🩺 Upgrade Local Music Library (Auto-Replace Low Quality)",
                    "🤖 Start Telegram Bot",
                    f"⚙️ Settings [Current format: {format_display}]",
                    "❌ Exit"
                ],
                pointer="> ",
            ).execute()

            if action == "❌ Exit":
                console.print("[dim]Goodbye! 👋[/dim]")
                raise typer.Exit()

            # -------------------------------------------------------------
            # SETTINGS
            # -------------------------------------------------------------
            if action.startswith("⚙️ Settings"):
                from spotidown.auth import SpotifyAuthenticator
                auth = SpotifyAuthenticator()
                auth_status = "Logged In" if auth.creds else "Not Logged In"

                setting_choice = inquirer.select(
                    message="Settings options:",
                    choices=[
                        f"Change Audio Format (Current: {CONFIG['format'].upper()})",
                        f"Toggle SponsorBlock (Current: {'ON' if CONFIG['sponsorblock'] else 'OFF'})",
                        f"Toggle Smart Skip Existing (Current: {'ON' if CONFIG['skip_existing'] else 'OFF'})",
                        f"Toggle Smart Folders (Current: {'ON' if CONFIG['smart_folders'] else 'OFF'})",
                        f"🔐 Spotify Auth (Status: {auth_status})",
                        "🔄 Check for Updates",
                        "ℹ️ About SpotiDown",
                        "⬅️ Back"
                    ]
                ).execute()

                if setting_choice.startswith("Change Audio Format"):
                    new_fmt = inquirer.select(
                        message="Select default audio format:",
                        choices=[
                            "MP3 (320 kbps - universal)",
                            "FLAC (Lossless audio)",
                            "M4A (AAC - Apple Music / iPhone)",
                            "OPUS (High efficiency)"
                        ]
                    ).execute()
                    if "MP3" in new_fmt:
                        CONFIG["format"] = "mp3"
                    elif "FLAC" in new_fmt:
                        CONFIG["format"] = "flac"
                    elif "M4A" in new_fmt:
                        CONFIG["format"] = "m4a"
                    elif "OPUS" in new_fmt:
                        CONFIG["format"] = "opus"
                    save_config(CONFIG)
                    console.print(f"[green]✅ Format changed to: {CONFIG['format'].upper()}[/green]")
                elif setting_choice.startswith("Toggle SponsorBlock"):
                    CONFIG["sponsorblock"] = not CONFIG["sponsorblock"]
                    save_config(CONFIG)
                    console.print(f"[green]✅ SponsorBlock is now: {'ON' if CONFIG['sponsorblock'] else 'OFF'}[/green]")
                elif setting_choice.startswith("Toggle Smart Skip"):
                    CONFIG["skip_existing"] = not CONFIG["skip_existing"]
                    save_config(CONFIG)
                    console.print(f"[green]✅ Smart Skip Existing is now: {'ON' if CONFIG['skip_existing'] else 'OFF'}[/green]")
                elif setting_choice.startswith("Toggle Smart Folders"):
                    CONFIG["smart_folders"] = not CONFIG["smart_folders"]
                    save_config(CONFIG)
                    console.print(f"[green]✅ Smart Folders is now: {'ON' if CONFIG['smart_folders'] else 'OFF'}[/green]")
                elif setting_choice.startswith("🔐 Spotify Auth"):
                    if auth.creds:
                        if inquirer.confirm("You are already logged in. Do you want to logout?", default=False).execute():
                            auth.logout()
                            console.print("[green]✅ Successfully logged out.[/green]")
                    else:
                        console.print(Panel.fit(
                            "[bold white]To download private playlists and liked songs, you need a free Spotify Developer App.[/bold white]\n"
                            "1. Go to [cyan]https://developer.spotify.com/dashboard[/cyan]\n"
                            "2. Create an App, set Redirect URI to [yellow]http://localhost:8080[/yellow]\n"
                            "3. Copy your Client ID and Client Secret.",
                            border_style="blue"
                        ))
                        client_id = inquirer.text(message="Enter Client ID:").execute()
                        client_secret = inquirer.text(message="Enter Client Secret:").execute()
                        if client_id and client_secret:
                            auth.save_credentials(client_id.strip(), client_secret.strip())
                            console.print("[green]✅ Credentials saved! Now when you download, you will be authenticated.[/green]")
                elif setting_choice.startswith("🔄 Check for Updates"):
                    with Status("[cyan]Checking for updates...", spinner="dots", console=console):
                        has_update, latest_version, release_url = check_for_updates(__version__)
                    if has_update:
                        console.print(Panel.fit(
                            f"[bold green]🚀 New version available: v{latest_version}[/bold green] (Current: v{__version__})\n"
                            f"Download from: [cyan]{release_url}[/cyan]",
                            title="Update Available",
                            border_style="green"
                        ))
                        if inquirer.confirm("Open release page in browser?", default=True).execute():
                            open_release_page()
                    else:
                        console.print(f"[green]✅ You are using the latest version (v{__version__})![/green]")
                elif setting_choice.startswith("ℹ️ About SpotiDown"):
                    console.print(Panel.fit(
                        f"[bold green]🎵 SpotiDown[/bold green] v{__version__}\n\n"
                        f"👤 [bold]Author:[/bold] {__author__}\n"
                        f"🔗 [bold]GitHub:[/bold] [cyan]{__github__}[/cyan]\n"
                        f"📄 [bold]License:[/bold] MIT License\n\n"
                        f"[dim]The ultimate music & Spotify CLI downloader.[/dim]",
                        title="About SpotiDown",
                        border_style="green"
                    ))
                continue

            # -------------------------------------------------------------
            # 0. UPGRADE LOCAL MUSIC LIBRARY
            # -------------------------------------------------------------
            if action.startswith("🩺 Upgrade Local Music Library"):
                console.print(Panel.fit(
                    "[bold white]Scan your music folder to automatically detect and upgrade low-quality tracks to 320kbps/FLAC with HD covers & lyrics.[/bold white]",
                    border_style="blue"
                ))
                music_dir = inquirer.filepath(
                    message="Enter or select music directory to scan:",
                    default=os.getcwd(),
                    validate=PathValidator(is_dir=True, message="Must be a valid directory"),
                    only_directories=True,
                ).execute()

                if not music_dir:
                    continue

                do_backup = inquirer.confirm(
                    message="Backup original low-quality files to '_backup_low_quality' folder?",
                    default=True
                ).execute()

                from spotidown.upgrader import run_library_upgrader
                try:
                    run_library_upgrader(
                        directory_path=music_dir,
                        target_format=CONFIG["format"],
                        min_bitrate=320,
                        backup=do_backup,
                        smart_folders=CONFIG["smart_folders"],
                        threads=CONFIG["threads"],
                        enable_sponsorblock=CONFIG["sponsorblock"]
                    )
                except KeyboardInterrupt:
                    console.print("\n[yellow]Upgrade cancelled by user.[/yellow]")
                except Exception as e:
                    console.print(f"[red]❌ Error during upgrade: {e}[/red]")
                continue

            # -------------------------------------------------------------
            # 1. START TELEGRAM BOT
            # -------------------------------------------------------------
            if action == "🤖 Start Telegram Bot":
                console.print(Panel.fit(
                    "You need a Telegram Bot Token from [cyan]@BotFather[/cyan] on Telegram.",
                    border_style="blue"
                ))
                bot_token = inquirer.text(message="Enter Bot Token:").execute()
                if not bot_token or not bot_token.strip():
                    continue

                output_dir = ask_download_directory()

                from spotidown.bot import run_telegram_bot
                try:
                    run_telegram_bot(bot_token.strip(), output_dir)
                except KeyboardInterrupt:
                    console.print("\n[yellow]Bot stopped.[/yellow]")
                except Exception as e:
                    console.print(f"[red]❌ Error running bot: {e}[/red]")
                continue

            # -------------------------------------------------------------
            # 1. SEARCH & DOWNLOAD
            # -------------------------------------------------------------
            if action == "🔍 Search and download a track":
                query = inquirer.text(message="Enter track name or artist:").execute()
                if not query or not query.strip():
                    continue

                with Status(f"[cyan]Searching for '{query}'...", spinner="dots", console=console):
                    searcher = MusicSearcher()
                    results = searcher.search(query.strip(), limit=7)

                if not results:
                    console.print(f"[red]❌ No results found for '{query}'.[/red]")
                    continue

                choices = []
                for item in results:
                    artists = ", ".join(item.get("artists", []))
                    album_info = f" ({item.get('album')})" if item.get("album") else ""
                    year_info = f" [{item.get('release_date')}]" if item.get("release_date") else ""
                    label = f"{artists} - {item.get('name')}{album_info}{year_info}"
                    choices.append(label)
                choices.append("⬅️ Back to Main Menu")

                selected_label = inquirer.select(
                    message="Select track to download:",
                    choices=choices,
                    pointer="> "
                ).execute()

                if selected_label == "⬅️ Back to Main Menu":
                    continue

                selected_idx = choices.index(selected_label)
                selected_track = results[selected_idx]

                output_dir = ask_download_directory()
                console.print()

                with Status(f"[cyan]Downloading '{selected_track['name']}' [{CONFIG['format'].upper()}]...", spinner="bouncingBar", console=console):
                    downloader = AudioDownloader(
                        output_dir=output_dir,
                        audio_format=CONFIG["format"],
                        enable_sponsorblock=CONFIG["sponsorblock"],
                        skip_existing=CONFIG["skip_existing"],
                        smart_folders=CONFIG["smart_folders"]
                    )
                    tagger = AudioTagger()
                    result = process_single_track(selected_track, downloader, tagger)

                print_download_result(
                    result.path or output_dir,
                    skipped=result.skipped,
                    title=selected_track.get("name"),
                    error=result.error,
                )

            # -------------------------------------------------------------
            # 2. DOWNLOAD FROM URL
            # -------------------------------------------------------------
            elif action == "🔗 Download from Spotify or YouTube URL":
                url = inquirer.text(message="Enter Spotify or YouTube video URL:").execute()
                if not url or not url.strip():
                    continue

                output_dir = ask_download_directory()
                console.print()

                if is_youtube_video_url(url.strip()):
                    download_youtube_video(
                        url.strip(), output_dir, CONFIG["format"],
                        CONFIG["sponsorblock"], CONFIG["skip_existing"], CONFIG["smart_folders"]
                    )
                    continue

                with Status("[cyan]Fetching metadata from Spotify...", spinner="dots", console=console) as status:
                    client = SpotifyClient()
                    metadata = client.get_metadata(url.strip())

                    item_type = metadata["type"]
                    if item_type == "track":
                        status.update(f"[green]Found Track:[/green] {metadata['artists'][0]} - {metadata['name']}")
                        console.print(f"[bold white]{metadata['artists'][0]} - {metadata['name']}[/bold white] 📀")
                        tracks_to_download = [metadata]
                    else:
                        item_type_str = item_type.capitalize()
                        count = len(metadata.get('tracks', []))
                        status.update(f"[green]Found {item_type_str}:[/green] {metadata['name']} ({count} tracks)")
                        console.print(f"[bold white]{item_type_str}: {metadata['name']}[/bold white] 💿 ({count} tracks)")
                        tracks_to_download = metadata.get('tracks', [])

                        output_dir = collection_output_dir(
                            output_dir, metadata["name"], CONFIG["smart_folders"]
                        )
                        os.makedirs(output_dir, exist_ok=True)

                if len(tracks_to_download) == 1:
                    with Status(f"[cyan]Downloading '{tracks_to_download[0]['name']}' [{CONFIG['format'].upper()}]...", spinner="bouncingBar", console=console):
                        downloader = AudioDownloader(
                            output_dir=output_dir,
                            audio_format=CONFIG["format"],
                            enable_sponsorblock=CONFIG["sponsorblock"],
                            skip_existing=CONFIG["skip_existing"],
                            smart_folders=CONFIG["smart_folders"]
                        )
                        tagger = AudioTagger()
                        result = process_single_track(tracks_to_download[0], downloader, tagger)

                    print_download_result(
                        result.path or output_dir,
                        skipped=result.skipped,
                        title=tracks_to_download[0].get("name"),
                        error=result.error,
                    )
                else:
                    download_batch_parallel(
                        tracks=tracks_to_download,
                        output_dir=output_dir,
                        audio_format=CONFIG["format"],
                        enable_sponsorblock=CONFIG["sponsorblock"],
                        skip_existing=CONFIG["skip_existing"],
                        smart_folders=CONFIG["smart_folders"],
                        max_workers=CONFIG["threads"]
                    )

        except KeyboardInterrupt:
            console.print("\n[dim]Goodbye! 👋[/dim]")
            break
        except typer.Exit:
            break
        except Exception as e:
            console.print(f"\n[bold red]❌ Error:[/bold red] {e}")

def version_callback(value: bool):
    if value:
        console.print(f"[bold green]SpotiDown[/bold green] v{__version__} by [cyan]{__author__}[/cyan]")
        console.print(f"GitHub: [link={__github__}]{__github__}[/link]")
        raise typer.Exit()

@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: bool | None = typer.Option(
        None,
        "--version",
        "-v",
        help="Show version and author information.",
        callback=version_callback,
        is_eager=True
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        help="Print detailed errors to the terminal and keep a log file.",
    ),
):
    """
    SpotiDown - Beautiful Spotify & Music downloader by ApvCode.
    If no arguments are provided, it starts interactive mode.
    """
    setup_logging(verbose)
    logger.debug("SpotiDown %s starting (verbose=%s)", __version__, verbose)
    if ctx.invoked_subcommand is None:
        interactive()
