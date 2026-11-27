import os

import requests
from typing import Dict, Optional

from spotidown.logger import get_logger

from mutagen.mp3 import MP3
from mutagen.id3 import ID3, TIT2, TPE1, TYER, APIC, TALB, USLT
from mutagen.flac import FLAC, Picture
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus

from spotidown.lyrics import LyricsFetcher

logger = get_logger(__name__)


class AudioTagger:
    def __init__(self):
        self.lyrics_fetcher = LyricsFetcher()

    def tag_file(self, file_path: str, metadata: Dict, fetch_lyrics: bool = True) -> bool:
        """
        Embeds metadata, high-res cover art, and lyrics into MP3, FLAC, M4A, or OPUS files.

        Returns True when the tags were written, False when the file type is
        unsupported or writing failed. Failures are logged, never swallowed.
        """
        if not os.path.exists(file_path):
            logger.warning("Cannot tag missing file: %s", file_path)
            return False

        ext = os.path.splitext(file_path)[1].lower()
        lyrics_text = self._fetch_lyrics(file_path, metadata) if fetch_lyrics else None
        img_bytes = self._fetch_cover(metadata.get("cover_url"))
        artists_str = ", ".join(metadata.get("artists", ["Unknown Artist"]))

        try:
            if ext == ".mp3":
                self._tag_mp3(file_path, metadata, artists_str, img_bytes, lyrics_text)
            elif ext == ".flac":
                self._tag_flac(file_path, metadata, artists_str, img_bytes, lyrics_text)
            elif ext in (".m4a", ".mp4", ".aac"):
                self._tag_mp4(file_path, metadata, artists_str, img_bytes, lyrics_text)
            elif ext == ".opus":
                self._tag_opus(file_path, metadata, artists_str, lyrics_text)
            else:
                logger.warning("No tagger for this file type: %s", file_path)
                return False
        except Exception as exc:
            logger.warning("Tagging failed for %s: %s", file_path, exc)
            return False
        return True

    def _fetch_lyrics(self, file_path: str, metadata: Dict) -> Optional[str]:
        """Return lyric text, writing a .lrc sidecar when synced lyrics exist."""
        if not (metadata.get("name") and metadata.get("artists")):
            return None
        try:
            lyrics_data = self.lyrics_fetcher.get_lyrics(
                artist_name=metadata["artists"][0],
                track_name=metadata["name"],
                album_name=metadata.get("album"),
                duration_ms=metadata.get("duration_ms"),
            )
        except Exception as exc:
            logger.warning("Lyrics lookup failed for %s: %s", metadata.get("name"), exc)
            return None

        if not lyrics_data:
            return None

        synced = lyrics_data.get("synced")
        if synced:
            lrc_path = os.path.splitext(file_path)[0] + ".lrc"
            try:
                with open(lrc_path, "w", encoding="utf-8") as lrc_file:
                    lrc_file.write(synced)
            except OSError as exc:
                logger.warning("Could not write lyrics file for %s: %s", file_path, exc)
        return synced or lyrics_data.get("plain")

    @staticmethod
    def _fetch_cover(cover_url: Optional[str]) -> Optional[bytes]:
        if not cover_url:
            return None
        try:
            response = requests.get(cover_url, timeout=10)
        except requests.RequestException as exc:
            logger.warning("Could not download cover art: %s", exc)
            return None
        if response.status_code != 200:
            logger.warning("Cover download returned HTTP %s", response.status_code)
            return None
        return response.content

    @staticmethod
    def _tag_mp3(file_path, metadata, artists_str, img_bytes, lyrics_text):
        try:
            audio = MP3(file_path, ID3=ID3)
        except Exception as exc:
            logger.debug("No ID3 tag in %s (%s), adding one", file_path, exc)
            audio = MP3(file_path)
            audio.add_tags()

        if metadata.get("name"):
            audio.tags.add(TIT2(encoding=3, text=metadata["name"]))
        if metadata.get("artists"):
            audio.tags.add(TPE1(encoding=3, text=artists_str))
        if metadata.get("album"):
            audio.tags.add(TALB(encoding=3, text=metadata["album"]))
        if metadata.get("release_date"):
            audio.tags.add(TYER(encoding=3, text=str(metadata["release_date"])))
        if img_bytes:
            audio.tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_bytes))
        if lyrics_text:
            audio.tags.add(USLT(encoding=3, lang='eng', desc='Lyrics', text=lyrics_text))
        audio.save()

    @staticmethod
    def _tag_flac(file_path, metadata, artists_str, img_bytes, lyrics_text):
        audio = FLAC(file_path)
        if metadata.get("name"):
            audio["title"] = metadata["name"]
        audio["artist"] = artists_str
        if metadata.get("album"):
            audio["album"] = metadata["album"]
        if metadata.get("release_date"):
            audio["date"] = str(metadata["release_date"])
        if lyrics_text:
            audio["lyrics"] = lyrics_text
        if img_bytes:
            pic = Picture()
            pic.data = img_bytes
            pic.type = 3
            pic.mime = "image/jpeg"
            pic.desc = "Cover"
            audio.add_picture(pic)
        audio.save()

    @staticmethod
    def _tag_mp4(file_path, metadata, artists_str, img_bytes, lyrics_text):
        audio = MP4(file_path)
        if metadata.get("name"):
            audio["\xa9nam"] = metadata["name"]
        audio["\xa9ART"] = artists_str
        if metadata.get("album"):
            audio["\xa9alb"] = metadata["album"]
        if metadata.get("release_date"):
            audio["\xa9day"] = str(metadata["release_date"])
        if lyrics_text:
            audio["\xa9lyr"] = lyrics_text
        if img_bytes:
            audio["covr"] = [MP4Cover(img_bytes, imageformat=MP4Cover.FORMAT_JPEG)]
        audio.save()

    @staticmethod
    def _tag_opus(file_path, metadata, artists_str, lyrics_text):
        audio = OggOpus(file_path)
        if metadata.get("name"):
            audio["title"] = metadata["name"]
        audio["artist"] = artists_str
        if metadata.get("album"):
            audio["album"] = metadata["album"]
        if metadata.get("release_date"):
            audio["date"] = str(metadata["release_date"])
        if lyrics_text:
            audio["lyrics"] = lyrics_text
        audio.save()
