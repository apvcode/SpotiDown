import re
from typing import Dict, Optional

import requests

from spotidown.logger import get_logger

logger = get_logger(__name__)


class LyricsFetcher:
    BASE_URL = "https://lrclib.net/api"

    # Parenthesised or dashed suffixes that only describe a re-release or format.
    _NOISE_SUFFIXES = (
        "remaster", "album version", "single version", "radio edit",
        "explicit", "clean", "deluxe", "bonus track", "from the soundtrack",
        "original mix", "mono", "stereo", "feat.", "ft.",
    )

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "SpotiDown/1.0 (https://github.com/Spotify/SpotiDown)"
        })

    @staticmethod
    def _clean_artist(artist_name: str) -> str:
        """Use the main artist only: LRCLIB does not list featured artists."""
        return (artist_name or "").split(",")[0].strip()

    @classmethod
    def _clean_track(cls, track_name: str) -> str:
        """
        Strip release noise without cutting real hyphens.

        "Song - A Song" keeps its dash; only trailing "(Live at Wembley)",
        "[Bonus Track]", "(feat. X)" or " - Remastered 2011" are removed.
        """
        name = (track_name or "").strip()

        while True:
            before = name
            # A "feat." credit, bare or inside brackets.
            name = re.sub(
                r"\s*(?:[-\u2013]\s*)?[([][^)\]]*(?:feat\.|ft\.)[^)\]]*[)\]]\s*$",
                "", name, flags=re.I,
            ).strip()
            name = re.sub(
                r"\s+(?:[-\u2013]\s*)?(?:feat\.|ft\.)\s+[^()\[\]]+$",
                "", name, flags=re.I,
            ).strip()
            # Any other trailing bracket group: "(Remastered)", "[Bonus]".
            name = re.sub(r"\s*[([][^)\]]*[)\]]\s*$", "", name).strip()
            # A trailing " - Remastered", " - Radio Edit", " - Deluxe".
            if " - " in name:
                head, tail = name.rsplit(" - ", 1)
                if any(noise in tail.lower() for noise in cls._NOISE_SUFFIXES):
                    name = head.strip()
            if name == before or not name:
                break

        return name or (track_name or "").strip()

    def get_lyrics(
        self,
        artist_name: str,
        track_name: str,
        album_name: Optional[str] = None,
        duration_ms: Optional[int] = None,
    ) -> Optional[Dict[str, str]]:
        """
        Fetches synced (LRC) and plain lyrics from LRCLIB.
        """
        clean_artist = self._clean_artist(artist_name)
        clean_track = self._clean_track(track_name)

        params = {
            "artist_name": clean_artist,
            "track_name": clean_track,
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
                    "plain": data.get("plainLyrics"),
                }

            # 2. Fallback to search if the exact match was not found
            search_query = f"{clean_artist} {clean_track}"
            res = self.session.get(
                f"{self.BASE_URL}/search", params={"q": search_query}, timeout=5
            )
            if res.status_code == 200:
                results = res.json()
                if results and isinstance(results, list):
                    # Pick best result with synced lyrics if possible
                    best = next((r for r in results if r.get("syncedLyrics")), results[0])
                    return {
                        "synced": best.get("syncedLyrics"),
                        "plain": best.get("plainLyrics"),
                    }
        except requests.RequestException as exc:
            logger.warning("Lyrics lookup failed: %s", exc)
        except ValueError as exc:
            logger.warning("Lyrics response was not valid JSON: %s", exc)

        return None
