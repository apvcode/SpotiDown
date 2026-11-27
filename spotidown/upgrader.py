import os
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Tuple

import mutagen
from mutagen.id3 import ID3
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
from rich.table import Table

from spotidown.downloader import AudioDownloader, DownloadError
from spotidown.logger import get_logger
from spotidown.search import MusicSearcher
from spotidown.tagger import AudioTagger
from spotidown.utils import relative_backup_path

logger = get_logger(__name__)
console = Console()

SUPPORTED_EXTENSIONS = {'.mp3', '.m4a', '.flac', '.opus', '.ogg', '.wav', '.wma', '.aac'}

class AudioFileInfo:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.filename = os.path.basename(filepath)
        self.extension = os.path.splitext(filepath)[1].lower()
        self.bitrate_kbps: int | None = None
        self.is_lossless: bool = False
        self.artist: str = ''
        self.title: str = ''
        self.album: str = ''
        self.duration_sec: float = 0.0
        self.has_cover: bool = False
        self._analyze()

    def _analyze(self):
        try:
            audio = mutagen.File(self.filepath)
            if audio is None:
                self._fallback_filename_parse()
                return

            if hasattr(audio, 'info') and audio.info is not None:
                self.duration_sec = getattr(audio.info, 'length', 0.0)

                # Check for lossless formats
                if self.extension in {'.flac', '.wav', '.alac'}:
                    self.is_lossless = True
                    self.bitrate_kbps = getattr(audio.info, 'bitrate', None)
                    if self.bitrate_kbps:
                        self.bitrate_kbps = int(self.bitrate_kbps // 1000)
                    else:
                        self.bitrate_kbps = 1411
                elif hasattr(audio.info, 'bitrate') and audio.info.bitrate:
                    self.bitrate_kbps = int(audio.info.bitrate // 1000)
                else:
                    if self.duration_sec > 0:
                        size_bytes = os.path.getsize(self.filepath)
                        self.bitrate_kbps = int((size_bytes * 8) / (self.duration_sec * 1000))

            self._extract_tags(audio)

        except Exception as exc:
            logger.warning("Could not analyze %s: %s", self.filepath, exc)
            self._fallback_filename_parse()

    def _extract_tags(self, audio):
        # FLAC / Ogg keep pictures on the file object, outside the tag dict.
        try:
            self.has_cover = bool(getattr(audio, 'pictures', None))
        except Exception as exc:
            logger.debug("Could not read pictures from %s: %s", self.filepath, exc)

        tags = getattr(audio, 'tags', None)
        if tags is None:
            self._fallback_filename_parse()
            return

        # ID3 Tags (MP3)
        if isinstance(tags, ID3) or hasattr(tags, 'getall'):
            title_tag = tags.get('TIT2')
            artist_tag = tags.get('TPE1') or tags.get('TPE2')
            album_tag = tags.get('TALB')
            if title_tag:
                self.title = str(title_tag.text[0]).strip()
            if artist_tag:
                self.artist = str(artist_tag.text[0]).strip()
            if album_tag:
                self.album = str(album_tag.text[0]).strip()
            if tags.get('APIC:') or tags.getall('APIC'):
                self.has_cover = True

        # MP4/M4A Tags
        if isinstance(tags, dict) or hasattr(tags, '__getitem__'):
            try:
                if '©nam' in tags:
                    self.title = str(tags['©nam'][0]).strip()
                elif 'title' in tags:
                    self.title = str(tags['title'][0]).strip()

                if '©ART' in tags:
                    self.artist = str(tags['©ART'][0]).strip()
                elif 'artist' in tags:
                    self.artist = str(tags['artist'][0]).strip()

                if '©alb' in tags:
                    self.album = str(tags['©alb'][0]).strip()
                elif 'album' in tags:
                    self.album = str(tags['album'][0]).strip()

                if 'covr' in tags:
                    self.has_cover = True
            except Exception as exc:
                logger.debug("Could not read MP4 tags from %s: %s", self.filepath, exc)

        if not self.title:
            self._fallback_filename_parse()

    def _fallback_filename_parse(self):
        base = os.path.splitext(self.filename)[0]
        cleaned = re.sub(r'^\d+[\s\.\-_]+', '', base).strip()
        cleaned = re.sub(r'\[.*?\]|\(.*?\)', '', cleaned).strip()

        if ' - ' in cleaned:
            parts = cleaned.split(' - ', 1)
            self.artist = parts[0].strip()
            self.title = parts[1].strip()
        else:
            self.title = cleaned

    @property
    def display_name(self) -> str:
        if self.artist and self.title:
            return f'{self.artist} - {self.title}'
        return self.title or self.filename

    @property
    def search_query(self) -> str:
        return self.display_name

    def needs_upgrade(self, target_format: str, min_bitrate: int = 320) -> bool:
        """True when the audio itself is below the target quality."""
        if self.needs_upgrade_audio(target_format, min_bitrate):
            return True
        return not self.has_cover or not self.artist

    def needs_retag(self, target_format: str, min_bitrate: int = 320) -> bool:
        """
        True when the audio is already good but the tags or cover are missing.

        Retagging rewrites metadata in place instead of re-downloading the
        track, so a 320 kbps file without a cover is not downloaded again.
        """
        audio_is_good = not self.needs_upgrade_audio(target_format, min_bitrate)
        return audio_is_good and (not self.has_cover or not self.artist or not self.title)

    def needs_upgrade_audio(self, target_format: str, min_bitrate: int = 320) -> bool:
        """Only the audio quality part of needs_upgrade()."""
        if target_format.lower() == 'flac' and not self.is_lossless:
            return True
        return bool(self.bitrate_kbps and self.bitrate_kbps < (min_bitrate - 15))


def scan_music_directory(directory_path: str, recursive: bool = True) -> List[AudioFileInfo]:
    """
    List audio files under a folder.

    Hidden and underscore-prefixed folders are skipped, which keeps the
    ``_backup_low_quality`` folder out of the next run's scan.
    """
    audio_files: List[AudioFileInfo] = []
    root = Path(directory_path)

    if not root.exists():
        return audio_files

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if not d.startswith(('.', '_'))
        ]
        for filename in filenames:
            if filename.startswith(('.', '_')):
                continue
            if Path(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            audio_files.append(AudioFileInfo(os.path.join(dirpath, filename)))
        if not recursive:
            break

    return audio_files


def _verify_new_file(
    new_path: str, target_format: str, min_bitrate: int
) -> str | None:
    """
    Return a reason when the downloaded file is not actually an upgrade.

    yt-dlp silently skips post-processing when a file with the target name
    already exists, so "the function returned a path" is not proof of anything.
    """
    if not os.path.exists(new_path):
        return 'File was not written to disk'
    if os.path.getsize(new_path) == 0:
        return 'Downloaded file is empty'

    info = AudioFileInfo(new_path)
    # Short tracks (skits, interludes) are legitimately small, so judge them by
    # length and bitrate rather than by raw byte count.
    if info.duration_sec <= 0 and os.path.getsize(new_path) <= 20000:
        return 'Downloaded file is too small and has no readable audio stream'

    if target_format.lower() == 'flac':
        if not info.is_lossless:
            return 'Downloaded file is not lossless'
        return None

    if info.bitrate_kbps is not None and info.bitrate_kbps < min_bitrate - 15:
        return f'Downloaded file is only {info.bitrate_kbps} kbps'
    return None


def _backup_original(file_info: AudioFileInfo, library_root: str, backup_dir: str) -> None:
    """Move the original file (and its .lrc) into the backup folder."""
    source = file_info.filepath
    target = relative_backup_path(source, library_root, backup_dir)
    if os.path.abspath(source) == os.path.abspath(target):
        return

    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.move(source, target)

    lrc_source = os.path.splitext(source)[0] + '.lrc'
    if os.path.exists(lrc_source):
        try:
            shutil.move(lrc_source, os.path.splitext(target)[0] + '.lrc')
        except OSError as exc:
            logger.warning('Could not back up lyrics for %s: %s', source, exc)


def retag_single_track(file_info: AudioFileInfo, target_format: str) -> Tuple[bool, str]:
    """
    Rewrite tags and cover art for a file whose audio is already good.

    Nothing is downloaded: the metadata comes from the search results and is
    written into the existing file.
    """
    results = MusicSearcher().search(file_info.search_query, limit=1)
    if not results:
        return False, 'Not found online'

    meta = results[0]
    if not AudioTagger().tag_file(file_info.filepath, meta, fetch_lyrics=True):
        return False, 'Tagging failed'

    info = AudioFileInfo(file_info.filepath)
    if not info.has_cover:
        return False, 'Cover was not written'
    return True, 'Tags and cover updated'


def upgrade_single_track(
    file_info: AudioFileInfo,
    target_format: str,
    output_dir: str,
    backup_dir: str | None = None,
    smart_folders: bool = False,
    enable_sponsorblock: bool = True,
    min_bitrate: int = 320,
) -> Tuple[bool, str]:
    """
    Replace one low-quality file with a fresh download.

    The download goes into a temporary folder inside the library, is verified,
    and only then replaces the original. A failed download therefore never
    touches the user's file.
    """
    results = MusicSearcher().search(file_info.search_query, limit=1)
    if not results:
        return False, 'Not found online'

    meta = results[0]
    original_path = file_info.filepath
    original_duration = file_info.duration_sec
    library_root = os.path.abspath(output_dir)

    tmp_dir = tempfile.mkdtemp(prefix='.spotidown_tmp_', dir=library_root)
    try:
        downloader = AudioDownloader(
            output_dir=tmp_dir,
            audio_format=target_format,
            enable_sponsorblock=enable_sponsorblock,
            skip_existing=False,
            # Build Artist/Album inside the temp folder, then cut that prefix off.
            smart_folders=smart_folders,
        )
        try:
            new_filepath, _ = downloader.search_and_download(meta)
        except DownloadError as exc:
            logger.warning('Upgrade download failed for %s: %s', file_info.display_name, exc)
            return False, f'Download failed: {exc}'

        if not new_filepath:
            return False, 'Download failed'

        AudioTagger().tag_file(new_filepath, meta, fetch_lyrics=True)

        problem = _verify_new_file(new_filepath, target_format, min_bitrate)
        if problem:
            logger.warning('Rejected download for %s: %s', file_info.display_name, problem)
            return False, problem

        new_info = AudioFileInfo(new_filepath)
        if original_duration > 0 and new_info.duration_sec > 0:
            ratio = abs(new_info.duration_sec - original_duration) / original_duration
            if ratio > 0.25 and abs(new_info.duration_sec - original_duration) > 20:
                logger.warning(
                    'Duration mismatch for %s: %.0fs -> %.0fs',
                    file_info.display_name, original_duration, new_info.duration_sec,
                )

        if backup_dir and os.path.exists(original_path):
            try:
                _backup_original(file_info, library_root, backup_dir)
            except OSError as exc:
                logger.error('Could not back up %s, keeping the original: %s', original_path, exc)
                return False, f'Backup failed: {exc}'

        # Move the verified download into place.
        if smart_folders:
            destination = os.path.join(
                library_root, os.path.relpath(new_filepath, tmp_dir)
            )
            os.makedirs(os.path.dirname(destination), exist_ok=True)
        else:
            destination = original_path
        os.replace(new_filepath, destination)

        lrc_tmp = os.path.splitext(new_filepath)[0] + '.lrc'
        if os.path.exists(lrc_tmp):
            try:
                shutil.move(lrc_tmp, os.path.splitext(destination)[0] + '.lrc')
            except OSError as exc:
                logger.warning('Could not move lyrics for %s: %s', destination, exc)

        logger.info('Upgraded %s -> %s', file_info.display_name, destination)
        return True, 'Upgraded successfully'
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _retag_tracks(files: List[AudioFileInfo], target_format: str, threads: int) -> None:
    """Rewrite tags for files whose audio is already good enough."""
    console.print(f'\n[magenta]🏷️ Updating tags only for {len(files)} tracks...[/magenta]')
    ok = 0
    failed = 0
    with ThreadPoolExecutor(max_workers=threads) as executor:
        future_to_file = {
            executor.submit(retag_single_track, f, target_format): f for f in files
        }
        for future in as_completed(future_to_file):
            file_info = future_to_file[future]
            try:
                success, msg = future.result()
            except Exception as exc:
                logger.exception('Retag crashed on %s', file_info.display_name)
                success, msg = False, str(exc)
            if success:
                ok += 1
            else:
                failed += 1
                console.print(f'[yellow]⚠️ {file_info.display_name}: {msg}[/yellow]')

    message = f'[bold magenta]Tags updated:[/bold magenta] {ok}'
    if failed:
        message += f' | [yellow]failed: {failed}[/yellow]'
    console.print(Panel.fit(message, border_style='magenta'))


def run_library_upgrader(
    directory_path: str,
    target_format: str = 'mp3',
    min_bitrate: int = 320,
    backup: bool = True,
    smart_folders: bool = False,
    threads: int = 3,
    enable_sponsorblock: bool = True,
    retag_only: bool = False,
):
    console.print(f'[bold cyan]🔍 Scanning directory:[/bold cyan] [yellow]{directory_path}[/yellow]...')

    files = scan_music_directory(directory_path)
    if not files:
        console.print('[red]❌ No audio files found in the specified directory.[/red]')
        return

    to_upgrade: List[AudioFileInfo] = []
    to_retag: List[AudioFileInfo] = []
    already_good: List[AudioFileInfo] = []

    for f in files:
        if f.needs_upgrade_audio(target_format, min_bitrate):
            # The audio itself is below target: a real re-download is needed.
            to_upgrade.append(f)
        elif f.needs_retag(target_format, min_bitrate):
            # Audio is fine, only tags or the cover are missing.
            (to_retag if retag_only else to_upgrade).append(f)
        else:
            already_good.append(f)

    table = Table(title=f'📊 Library Quality Diagnostic ({len(files)} files found)', border_style='cyan')
    table.add_column('File / Song', style='bold white')
    table.add_column('Current Quality', style='yellow')
    table.add_column('Cover / Tags', style='magenta')
    table.add_column('Action', style='green')

    for f in files[:15]:
        bitrate_str = f'{f.bitrate_kbps} kbps' if f.bitrate_kbps else 'Unknown'
        lossless_str = ' (Lossless)' if f.is_lossless else ''
        quality_display = f'{f.extension.upper()} • {bitrate_str}{lossless_str}'
        tags_display = '✅ Complete' if (f.has_cover and f.artist) else '⚠️ Low/Missing'

        if f in to_upgrade:
            action_display = f'[bold green]⬆️ Upgrade to {target_format.upper()}[/bold green]'
        elif f in to_retag:
            action_display = '[bold magenta]🏷️ Tags only[/bold magenta]'
        else:
            action_display = '[dim cyan]✔ Already High Quality[/dim cyan]'

        table.add_row(f.display_name[:35], quality_display, tags_display, action_display)

    console.print(table)
    if len(files) > 15:
        console.print(f'[dim]... and {len(files) - 15} more audio files.[/dim]')

    console.print(Panel.fit(
        f'📊 [bold]Summary:[/bold]\n'
        f'• Total tracks: [bold white]{len(files)}[/bold white]\n'
        f'• Tracks needing upgrade: [bold yellow]{len(to_upgrade)}[/bold yellow]\n'
        f'• Already high quality (≥{min_bitrate}kbps): [bold green]{len(already_good)}[/bold green]\n'
        f"• Target format: [bold cyan]{target_format.upper()}[/bold cyan] ({'320 kbps' if target_format=='mp3' else 'Lossless'})",
        border_style='green'
    ))

    if to_retag:
        _retag_tracks(to_retag, target_format, threads)

    if not to_upgrade:
        if not to_retag:
            console.print('[bold green]🎉 All tracks in your library are already in top quality![/bold green]')
        return

    backup_dir = os.path.join(directory_path, '_backup_low_quality') if backup else None

    success_count = 0
    failed_count = 0

    console.print(f'\n[cyan]⚡ Starting library upgrade ({len(to_upgrade)} tracks, {threads} threads)...[/cyan]')

    with Progress(
        SpinnerColumn(),
        TextColumn('[progress.description]{task.description}'),
        BarColumn(bar_width=None, complete_style='bold green', finished_style='bold green'),
        MofNCompleteColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        main_task = progress.add_task('[bold cyan]Upgrading library...', total=len(to_upgrade))

        with ThreadPoolExecutor(max_workers=threads) as executor:
            future_to_file = {
                executor.submit(
                    upgrade_single_track,
                    f,
                    target_format,
                    directory_path,
                    backup_dir,
                    smart_folders,
                    enable_sponsorblock,
                    min_bitrate,
                ): f
                for f in to_upgrade
            }

            for future in as_completed(future_to_file):
                file_info = future_to_file[future]
                try:
                    success, msg = future.result()
                    if success:
                        success_count += 1
                    else:
                        failed_count += 1
                        console.print(f'[yellow]⚠️ {file_info.display_name}: {msg}[/yellow]')
                except Exception as e:
                    failed_count += 1
                    console.print(f'[red]❌ Error on {file_info.display_name}: {e}[/red]')
                finally:
                    progress.advance(main_task)

    res_msg = (
        f'[bold green]Library Upgrade Complete![/bold green]\n'
        f'✅ Upgraded to high quality: [green]{success_count}[/green]\n'
        f'⏩ Already high quality (kept): [cyan]{len(already_good)}[/cyan]'
    )
    if failed_count > 0:
        res_msg += f'\n⚠️ Skipped / Not found: [yellow]{failed_count}[/yellow]'
    if backup and success_count > 0:
        res_msg += f'\n📁 Original low-quality files backed up to: [dim]{backup_dir}[/dim]'

    console.print(Panel.fit(res_msg, border_style='green'))
