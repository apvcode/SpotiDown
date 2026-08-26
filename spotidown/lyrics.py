import requests
from typing import Dict, Optional

class LyricsFetcher:
    BASE_URL = "https://lrclib.net/api"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "SpotiDown/1.0 (https://github.com/SpotiDown)"
        })

    def get_lyrics(self, artist_name: str, track_name: str, album_name: Optional[str] = None, duration_ms: Optional[int] = None) -> Optional[Dict[str, str]]:
        """
        Fetches synced (LRC) and plain lyrics from LRCLIB.
        """
        # Clean artist and track names for better matching
        clean_artist = artist_name.split(",")[0].strip()
        clean_track = track_name.split("-")[0].split("(")[0].strip()

        params = {
            "artist_name": clean_artist,
            "track_name": clean_track
        }
        if album_name:
            params["album_name"] = album_name
        if duration_ms:
            params["duration"] = int(duration_ms / 1000)

        try:
            # 1. Try exact get
            res = self.session.get(f"{self.BASE_URL}/get", params=params, timeout=5)
            if res.status_code == 200:
                data = res.json()
                return {
                    "synced": data.get("syncedLyrics"),
                    "plain": data.get("plainLyrics")
                }

            # 2. Fallback to search if exact match wasn't found
            search_query = f"{clean_artist} {clean_track}"
            res = self.session.get(f"{self.BASE_URL}/search", params={"q": search_query}, timeout=5)
            if res.status_code == 200:
                results = res.json()
                if results and isinstance(results, list):
                    # Pick best result with synced lyrics if possible
                    best = next((r for r in results if r.get("syncedLyrics")), results[0])
                    return {
                        "synced": best.get("syncedLyrics"),
                        "plain": best.get("plainLyrics")
                    }
        except Exception:
            pass

        return None
