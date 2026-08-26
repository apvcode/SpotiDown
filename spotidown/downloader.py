import os
import yt_dlp
from typing import Dict, Optional, Tuple
from imageio_ffmpeg import get_ffmpeg_exe

class AudioDownloader:
    def __init__(
        self,
        output_dir: str = "downloads",
        audio_format: str = "mp3",
        enable_sponsorblock: bool = True,
        skip_existing: bool = True,
        smart_folders: bool = False
    ):
        self.output_dir = output_dir
        self.audio_format = audio_format.lower()
        self.enable_sponsorblock = enable_sponsorblock
        self.skip_existing = skip_existing
        self.smart_folders = smart_folders
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

    def _get_target_filename(self, metadata: Dict) -> str:
        """Returns the sanitized destination filename."""
        artists_str = ", ".join(metadata.get("artists", ["Unknown"]))
        safe_artists = "".join(c for c in artists_str if c.isalnum() or c in " -_().,&").strip()
        safe_name = "".join(c for c in metadata.get("name", "Unknown") if c.isalnum() or c in " -_().,&").strip()
        filename = f"{safe_artists} - {safe_name}.{self.audio_format}"
        
        if self.smart_folders:
            safe_album = "".join(c for c in metadata.get("album", "Singles") if c.isalnum() or c in " -_().,&").strip()
            # If the current output_dir already ends with the album name (from cli.py), don't nest further
            if os.path.basename(self.output_dir) == safe_album:
                target_dir = os.path.join(self.output_dir, safe_artists)
            else:
                target_dir = os.path.join(self.output_dir, safe_artists, safe_album)
                
            os.makedirs(target_dir, exist_ok=True)
            return os.path.join(target_dir, filename)
            
        return os.path.join(self.output_dir, filename)

    def search_and_download(self, metadata: Dict) -> Tuple[Optional[str], bool]:
        """
        Searches for the track on YouTube Music / YouTube using yt-dlp,
        removes SponsorBlock non-music sections, and downloads it in the desired format.
        
        Returns:
            Tuple[Optional[str], bool]: (download_path, is_skipped)
        """
        target_path = self._get_target_filename(metadata)

        # 1. Smart Skip Check
        if self.skip_existing and os.path.exists(target_path) and os.path.getsize(target_path) > 100000:
            return target_path, True

        artists_str = ", ".join(metadata.get("artists", []))
        search_query = f"{artists_str} - {metadata.get('name', '')} Audio"
        query = f"ytsearch1:{search_query}"
        
        output_template = os.path.splitext(target_path)[0] + ".%(ext)s"
        
        # Audio quality setting
        quality = '320' if self.audio_format == 'mp3' else None
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': output_template,
            'ffmpeg_location': get_ffmpeg_exe(),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': self.audio_format,
                'preferredquality': quality,
            }],
            'quiet': True,
            'no_warnings': True,
        }

        if self.enable_sponsorblock:
            ydl_opts['sponsorblock_remove'] = {'music_offtopic', 'intro', 'outro', 'sponsor', 'preview', 'filler'}
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(query, download=True)
                if 'entries' in info and len(info['entries']) > 0:
                    if os.path.exists(target_path):
                        return target_path, False
                    
                    # Fallback lookup in directory
                    base = os.path.splitext(target_path)[0]
                    for ext in [self.audio_format, 'mp3', 'm4a', 'flac', 'opus']:
                        candidate = f"{base}.{ext}"
                        if os.path.exists(candidate):
                            return candidate, False
        except Exception:
            pass

        return None, False
