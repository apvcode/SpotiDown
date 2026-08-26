import os
import requests
from typing import Dict, Optional

from mutagen.mp3 import MP3
from mutagen.id3 import ID3, TIT2, TPE1, TYER, APIC, TALB, USLT
from mutagen.flac import FLAC, Picture
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus

from spotidown.lyrics import LyricsFetcher

class AudioTagger:
    def __init__(self):
        self.lyrics_fetcher = LyricsFetcher()

    def tag_file(self, file_path: str, metadata: Dict, fetch_lyrics: bool = True):
        """
        Embeds metadata, high-res cover art, and lyrics into MP3, FLAC, M4A, or OPUS files.
        """
        if not os.path.exists(file_path):
            return

        ext = os.path.splitext(file_path)[1].lower()

        # Fetch lyrics
        lyrics_data = None
        lyrics_text = None
        if fetch_lyrics and metadata.get("name") and metadata.get("artists"):
            try:
                artist_name = metadata["artists"][0]
                lyrics_data = self.lyrics_fetcher.get_lyrics(
                    artist_name=artist_name,
                    track_name=metadata["name"],
                    album_name=metadata.get("album"),
                    duration_ms=metadata.get("duration_ms")
                )
                if lyrics_data:
                    lyrics_text = lyrics_data.get("synced") or lyrics_data.get("plain")
                    if lyrics_data.get("synced"):
                        lrc_path = os.path.splitext(file_path)[0] + ".lrc"
                        with open(lrc_path, "w", encoding="utf-8") as lrc_file:
                            lrc_file.write(lyrics_data["synced"])
            except Exception:
                pass

        # Fetch image bytes
        img_bytes = None
        if metadata.get("cover_url"):
            try:
                img_res = requests.get(metadata["cover_url"], timeout=10)
                if img_res.status_code == 200:
                    img_bytes = img_res.content
            except Exception:
                pass

        artists_str = ", ".join(metadata.get("artists", ["Unknown Artist"]))

        # --- MP3 Tagging ---
        if ext == ".mp3":
            try:
                audio = MP3(file_path, ID3=ID3)
            except Exception:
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

        # --- FLAC Tagging ---
        elif ext == ".flac":
            try:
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
            except Exception:
                pass

        # --- M4A / AAC Tagging ---
        elif ext in [".m4a", ".mp4", ".aac"]:
            try:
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
            except Exception:
                pass

        # --- OPUS Tagging ---
        elif ext == ".opus":
            try:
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
            except Exception:
                pass
