import os
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

import mutagen
from mutagen.id3 import ID3
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TaskProgressColumn,
    TimeRemainingColumn,
    MofNCompleteColumn,
)

from spotidown.search import MusicSearcher
from spotidown.downloader import AudioDownloader
from spotidown.tagger import AudioTagger

console = Console()

SUPPORTED_EXTENSIONS = {'.mp3', '.m4a', '.flac', '.opus', '.ogg', '.wav', '.wma', '.aac'}

class AudioFileInfo:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.filename = os.path.basename(filepath)
        self.extension = os.path.splitext(filepath)[1].lower()
        self.bitrate_kbps: Optional[int] = None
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
            
        except Exception:
            self._fallback_filename_parse()

    def _extract_tags(self, audio):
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
        elif isinstance(tags, dict) or hasattr(tags, '__getitem__'):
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

                if 'covr' in tags or 'pictures' in getattr(audio, 'pictures', []):
                    self.has_cover = True
            except Exception:
                pass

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
        if target_format.lower() == 'flac' and not self.is_lossless:
            return True
        
        if self.bitrate_kbps and self.bitrate_kbps < (min_bitrate - 15):
            return True

        if not self.has_cover or not self.artist:
            return True

        return False


def scan_music_directory(directory_path: str, recursive: bool = True) -> List[AudioFileInfo]:
    audio_files: List[AudioFileInfo] = []
    path = Path(directory_path)
    
    if not path.exists():
        return audio_files

    generator = path.rglob('*') if recursive else path.glob('*')
    for file in generator:
        if file.is_file() and file.suffix.lower() in SUPPORTED_EXTENSIONS:
            if file.name.startswith(('.', '_')):
                continue
            info = AudioFileInfo(str(file))
            audio_files.append(info)

    return audio_files


def upgrade_single_track(
    file_info: AudioFileInfo,
    target_format: str,
    output_dir: str,
    backup_dir: Optional[str] = None,
    smart_folders: bool = False,
    enable_sponsorblock: bool = True
) -> Tuple[bool, str]:
    searcher = MusicSearcher()
    results = searcher.search(file_info.search_query, limit=1)
    if not results:
        return False, 'Not found online'

    meta = results[0]
    downloader = AudioDownloader(
        output_dir=output_dir,
        audio_format=target_format,
        enable_sponsorblock=enable_sponsorblock,
        skip_existing=False,
        smart_folders=smart_folders
    )
    tagger = AudioTagger()

    new_filepath, is_skipped = downloader.search_and_download(meta)
    if new_filepath and os.path.exists(new_filepath):
        tagger.tag_file(new_filepath, meta, fetch_lyrics=True)

        if backup_dir and os.path.exists(file_info.filepath):
            try:
                os.makedirs(backup_dir, exist_ok=True)
                backup_target = os.path.join(backup_dir, file_info.filename)
                if os.path.abspath(file_info.filepath) != os.path.abspath(backup_target):
                    shutil.move(file_info.filepath, backup_target)
            except Exception:
                pass
        elif output_dir == os.path.dirname(file_info.filepath) and os.path.abspath(file_info.filepath) != os.path.abspath(new_filepath):
            try:
                os.remove(file_info.filepath)
            except Exception:
                pass

        return True, 'Upgraded successfully'

    return False, 'Download failed'


def run_library_upgrader(
    directory_path: str,
    target_format: str = 'mp3',
    min_bitrate: int = 320,
    backup: bool = True,
    smart_folders: bool = False,
    threads: int = 3,
    enable_sponsorblock: bool = True
):
    console.print(f'[bold cyan]🔍 Scanning directory:[/bold cyan] [yellow]{directory_path}[/yellow]...')
    
    files = scan_music_directory(directory_path)
    if not files:
        console.print('[red]❌ No audio files found in the specified directory.[/red]')
        return

    to_upgrade: List[AudioFileInfo] = []
    already_good: List[AudioFileInfo] = []

    for f in files:
        if f.needs_upgrade(target_format, min_bitrate):
            to_upgrade.append(f)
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
        else:
            action_display = '[dim cyan]✔ Already High Quality[/dim cyan]'
            
        table.add_row(f.display_name[:35], quality_display, tags_display, action_display)

    console.print(table)
    if len(files) > 15:
        console.print(f'[dim]... and {len(files) - 15} more audio files.[/dim]')

    console.print(Panel.fit(
        f'📊 [bold]Summary:[/bold]\n'
        f'• Total tracks: [bold white]{len(files)}[/bold white]\n'
        f'• Tracks needing upgrade / tags: [bold yellow]{len(to_upgrade)}[/bold yellow]\n'
        f'• Already high quality (≥{min_bitrate}kbps): [bold green]{len(already_good)}[/bold green]\n'
        f"• Target format: [bold cyan]{target_format.upper()}[/bold cyan] ({'320 kbps' if target_format=='mp3' else 'Lossless'})",
        border_style='green'
    ))

    if not to_upgrade:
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
                    enable_sponsorblock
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
