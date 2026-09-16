import os
import re
import yt_dlp
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse
from imageio_ffmpeg import get_ffmpeg_exe
from mutagen import File as open_audio_file, MutagenError
from spotidown.matcher import SmartAudioMatcher


def get_youtube_video_id(url: str) -> Optional[str]:
    """Return the ID from a single YouTube video URL, if valid."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return None
    host = (parsed.hostname or "").lower()
    video_id = None
    if host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        else:
            match = re.fullmatch(r"/(?:shorts|live)/([A-Za-z0-9_-]{11})/?", parsed.path)
            if match:
                video_id = match.group(1)
    elif host in ("youtu.be", "www.youtu.be"):
        match = re.fullmatch(r"/([A-Za-z0-9_-]{11})/?", parsed.path)
        if match:
            video_id = match.group(1)
    return video_id if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) else None


def is_youtube_video_url(url: str) -> bool:
    """Accept a single YouTube video URL, including short and Shorts links."""
    return get_youtube_video_id(url) is not None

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
        self.matcher = SmartAudioMatcher()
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
            if os.path.basename(self.output_dir) == safe_album:
                target_dir = os.path.join(self.output_dir, safe_artists)
            else:
                target_dir = os.path.join(self.output_dir, safe_artists, safe_album)
                
            os.makedirs(target_dir, exist_ok=True)
            return os.path.join(target_dir, filename)
            
        return os.path.join(self.output_dir, filename)

    def _find_existing_youtube_video(self, video_id: str) -> Optional[str]:
        """Find a previously downloaded video by its embedded source URL."""
        folder = Path(self.output_dir)
        candidates = folder.rglob(f"*.{self.audio_format}") if self.smart_folders else folder.glob(f"*.{self.audio_format}")
        for path in candidates:
            try:
                if path.stat().st_size <= 100000:
                    continue
                audio = open_audio_file(path)
                if not audio or not audio.tags:
                    continue
                for key, frame in audio.tags.items():
                    if 'purl' not in str(key).lower():
                        continue
                    values = getattr(frame, 'text', frame)
                    if not isinstance(values, (list, tuple)):
                        values = [values]
                    if any(get_youtube_video_id(str(value)) == video_id for value in values):
                        return str(path)
            except (OSError, ValueError, TypeError, MutagenError):
                continue
        return None

    def download_youtube_url(self, url: str) -> Tuple[Optional[str], bool]:
        """Download audio from the exact YouTube video supplied by the user."""
        video_id = get_youtube_video_id(url)
        if not video_id:
            raise ValueError("Invalid YouTube video URL.")

        if self.skip_existing:
            existing = self._find_existing_youtube_video(video_id)
            if existing:
                return existing, True

        quality = '320' if self.audio_format == 'mp3' else None
        ydl_opts = {
            'format': 'bestaudio/best',
            'noplaylist': True,
            'ffmpeg_location': get_ffmpeg_exe(),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': self.audio_format,
                'preferredquality': quality,
            }, {'key': 'FFmpegMetadata'}],
            'quiet': True,
            'no_warnings': True,
            'no_color': True,
        }
        if self.enable_sponsorblock:
            ydl_opts['sponsorblock_remove'] = {'music_offtopic', 'intro', 'outro', 'sponsor', 'preview', 'filler'}

        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'no_color': True, 'noplaylist': True}) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info or info.get('_type') == 'playlist':
                raise ValueError("The URL does not point to a single YouTube video.")
            metadata = {
                'name': info.get('title') or info.get('id') or 'Unknown',
                'artists': [info.get('uploader') or info.get('channel') or 'YouTube'],
            }
            target_path = self._get_target_filename(metadata)
            if self.skip_existing and os.path.exists(target_path) and os.path.getsize(target_path) > 100000:
                return target_path, True

        ydl_opts['outtmpl'] = os.path.splitext(target_path)[0] + '.%(ext)s'
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(url, download=True)

        if os.path.exists(target_path):
            return target_path, False
        raise RuntimeError("YouTube audio was downloaded but the output file was not found.")

    def search_and_download(self, metadata: Dict) -> Tuple[Optional[str], bool]:
        """
        Uses SmartAudioMatcher to pinpoint the official studio version,
        removes SponsorBlock non-music sections, and downloads it in the desired format.
        
        Returns:
            Tuple[Optional[str], bool]: (download_path, is_skipped)
        """
        target_path = self._get_target_filename(metadata)

        # 1. Smart Skip Check
        if self.skip_existing and os.path.exists(target_path) and os.path.getsize(target_path) > 100000:
            return target_path, True

        # 2. Pinpoint best YouTube Music / Studio audio candidate
        target_url = self.matcher.find_best_youtube_url(metadata)
        
        output_template = os.path.splitext(target_path)[0] + ".%(ext)s"
        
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
                ydl.extract_info(target_url, download=True)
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
