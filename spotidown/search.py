import requests
from typing import List, Dict

import yt_dlp

from spotidown.logger import get_logger

logger = get_logger(__name__)

class MusicSearcher:
    ITUNES_URL = "https://itunes.apple.com/search"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })

    def search(self, query: str, limit: int = 7) -> List[Dict]:
        """
        Searches for tracks using iTunes API (rich metadata) and falls back to YouTube search.
        Returns a list of structured track metadata dictionaries.
        """
        results = []

        # 1. Try iTunes Search API
        try:
            params = {
                "term": query,
                "entity": "song",
                "limit": limit
            }
            res = self.session.get(self.ITUNES_URL, params=params, timeout=5)
            if res.status_code == 200:
                data = res.json()
                for item in data.get("results", []):
                    art = item.get("artworkUrl100", "").replace("100x100bb.jpg", "1000x1000bb.jpg")
                    release_date = item.get("releaseDate", "")[:4] if item.get("releaseDate") else None
                    results.append({
                        "name": item.get("trackName"),
                        "artists": [item.get("artistName")],
                        "album": item.get("collectionName"),
                        "duration_ms": item.get("trackTimeMillis"),
                        "release_date": release_date,
                        "cover_url": art,
                        "display_title": f"{item.get('artistName')} - {item.get('trackName')} [dim]({item.get('collectionName')}, {release_date})[/dim]"
                    })
            else:
                logger.warning("iTunes search returned HTTP %s", res.status_code)
        except requests.RequestException as exc:
            logger.warning("iTunes search failed: %s", exc)
        except ValueError as exc:
            logger.warning("iTunes search returned invalid JSON: %s", exc)

        # 2. Fallback to YouTube search if iTunes returned empty
        if not results:
            try:
                ydl_opts = {
                    'extract_flat': True,
                    'quiet': True,
                    'no_warnings': True,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
                    if 'entries' in info:
                        for entry in info['entries']:
                            title = entry.get("title", "")
                            uploader = entry.get("uploader", "Unknown Artist")
                            duration = entry.get("duration", 0)
                            thumbnail = entry.get("thumbnails", [{}])[-1].get("url") if entry.get("thumbnails") else None
                            
                            results.append({
                                "name": title,
                                "artists": [uploader],
                                "album": None,
                                "duration_ms": duration * 1000 if duration else None,
                                "release_date": None,
                                "cover_url": thumbnail,
                                "display_title": f"{uploader} - {title}"
                            })
            except Exception as exc:
                logger.warning("YouTube fallback search failed: %s", exc)

        return results
