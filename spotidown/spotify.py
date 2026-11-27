import json
import re
from typing import Dict, Optional

import requests

from spotidown.auth import SpotifyAuthenticator
from spotidown.logger import get_logger

logger = get_logger(__name__)

REQUEST_TIMEOUT = 10


class SpotifyScrapeError(RuntimeError):
    """The public Spotify page could not be parsed."""


class SpotifyClient:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.auth = SpotifyAuthenticator()
        self.api = self.auth.get_client()

    def get_metadata(self, url: str) -> Dict:
        """
        Fetches metadata for a track, album, playlist, or artist.
        Returns a dict with 'type' and the relevant data.
        """
        match = re.search(r'(track|album|playlist|artist)/([a-zA-Z0-9]+)', url)
        if not match:
            raise ValueError("Invalid Spotify URL. Must be a track, album, playlist, or artist.")

        item_type = match.group(1)
        item_id = match.group(2)

        if self.api:
            try:
                return self._get_metadata_via_api(item_type, item_id, url)
            except Exception as exc:
                # Tokens expired or rate limited: fall back to the public embed page.
                logger.warning("Spotify API failed for %s, falling back to scraper: %s", item_id, exc)

        return self._get_metadata_via_scraper(item_type, item_id, url)

    # ---- shared helpers -------------------------------------------------

    @staticmethod
    def _first_cover(**objects) -> Optional[str]:
        """Return the first image URL found in any of the given Spotify objects."""
        for obj in objects:
            if not obj:
                continue
            images = obj.get("images") or []
            if images and images[0].get("url"):
                return images[0]["url"]
        return None

    @staticmethod
    def _track_to_meta(
        track: Dict,
        *,
        fallback_cover: Optional[str] = None,
        fallback_album: Optional[str] = None,
        fallback_release_date: Optional[str] = None,
    ) -> Optional[Dict]:
        """Normalize one Spotify track object into our metadata shape."""
        if not track or not track.get("id"):
            return None
        album = track.get("album") or {}
        images = album.get("images") or []
        cover_url = images[0]["url"] if images else fallback_cover
        release_date = album.get("release_date", "")[:4] or fallback_release_date
        return {
            "id": track["id"],
            "name": track.get("name"),
            "artists": [a["name"] for a in track.get("artists", [])],
            "duration_ms": track.get("duration_ms"),
            "release_date": release_date,
            "cover_url": cover_url,
            "album": album.get("name") or fallback_album,
        }

    def _paginate(self, first_page: Dict):
        """Yield items from a paged Spotify response, following 'next'."""
        page = first_page
        while page:
            yield from page.get("items", [])
            next_page = page.get("next")
            if not next_page:
                return
            page = self.api.next(page)

    def _get_metadata_via_api(self, item_type: str, item_id: str, url: str) -> Dict:
        if item_type == "track":
            track = self.api.track(item_id)
            meta = self._track_to_meta(track)
            if meta is None:
                raise ValueError("Spotify returned an incomplete track object")
            meta["type"] = "track"
            return meta

        if item_type == "album":
            album = self.api.album(item_id)
            release_date = (album.get("release_date") or "")[:4]
            cover_url = self._first_cover(album)
            tracks = [
                meta
                for item in self._paginate(self.api.album_tracks(item_id))
                if (meta := self._track_to_meta(
                    item, fallback_cover=cover_url, fallback_release_date=release_date
                ))
            ]
            return {
                "type": "album",
                "id": item_id,
                "name": album["name"],
                "cover_url": cover_url,
                "tracks": tracks,
            }

        if item_type == "playlist":
            playlist = self.api.playlist(item_id)
            cover_url = self._first_cover(playlist)
            tracks = [
                meta
                for item in self._paginate(self.api.playlist_items(item_id))
                if (meta := self._track_to_meta(item.get("track"), fallback_cover=cover_url))
            ]
            return {
                "type": "playlist",
                "id": item_id,
                "name": playlist["name"],
                "cover_url": cover_url,
                "tracks": tracks,
            }

        if item_type == "artist":
            artist = self.api.artist(item_id)
            cover_url = self._first_cover(artist)
            top = self.api.artist_top_tracks(item_id).get("tracks", [])
            tracks = [
                meta
                for track in top
                if (meta := self._track_to_meta(track, fallback_cover=cover_url))
            ]
            return {
                "type": "artist",
                "id": item_id,
                "name": artist["name"],
                "cover_url": cover_url,
                "tracks": tracks,
            }

        raise ValueError(f"Unsupported Spotify item type: {item_type}")

    def _get_metadata_via_scraper(self, item_type: str, item_id: str, url: str) -> Dict:
        embed_url = f"https://open.spotify.com/embed/{item_type}/{item_id}"
        response = self.session.get(embed_url, timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            raise SpotifyScrapeError(f"Spotify embed page returned HTTP {response.status_code}")

        json_match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', response.text)
        if not json_match:
            raise SpotifyScrapeError("Could not find metadata in the Spotify page")

        try:
            data = json.loads(json_match.group(1))
        except ValueError as exc:
            raise SpotifyScrapeError(f"Spotify page contained invalid JSON: {exc}") from exc

        try:
            entity = data["props"]["pageProps"]["state"]["data"]["entity"]

            # Extract cover art url
            cover_url = None
            if "visuals" in entity and "avatarImage" in entity["visuals"] and entity["visuals"]["avatarImage"]:
                 sources = entity["visuals"]["avatarImage"].get("sources", [])
                 if sources:
                     cover_url = sources[0]["url"]
            elif "coverArt" in entity and entity["coverArt"] and "sources" in entity["coverArt"]:
                 sources = entity["coverArt"]["sources"]
                 if sources:
                     cover_url = sources[0]["url"]

            if not cover_url:
                # Fallback to fetching oembed data
                oembed_url = f"https://open.spotify.com/oembed?url={url}"
                oembed_res = self.session.get(oembed_url, timeout=REQUEST_TIMEOUT)
                if oembed_res.status_code == 200:
                    cover_url = oembed_res.json().get("thumbnail_url")

            release_date = entity.get("releaseDate", {}).get("isoString", "")[:4] if entity.get("releaseDate") else None

            if item_type == "track":
                return {
                    "type": "track",
                    "id": item_id,
                    "name": entity.get("name"),
                    "artists": [a["name"] for a in entity.get("artists", [])] if entity.get("artists") else [entity.get("subtitle", "Unknown")],
                    "duration_ms": entity.get("duration"),
                    "release_date": release_date,
                    "cover_url": cover_url
                }
            else:
                tracks = []
                for t in entity.get("trackList", []):
                    # uri looks like spotify:track:4r9PmSmbAOOWqaGWLf6M9Q
                    t_id = t.get("uri", "").split(":")[-1]
                    tracks.append({
                        "id": t_id,
                        "name": t.get("title"),
                        "artists": [t.get("subtitle", "Unknown")],
                        "duration_ms": t.get("duration"),
                        "release_date": release_date,
                        "cover_url": cover_url,
                        "album": entity.get("name") if item_type == "album" else None
                    })
                return {
                    "type": item_type,
                    "id": item_id,
                    "name": entity.get("name"),
                    "cover_url": cover_url,
                    "tracks": tracks
                }
        except KeyError as exc:
            raise SpotifyScrapeError(f"Unexpected Spotify page structure: {exc}") from exc

    @staticmethod
    def _scraper_cover_url(entity: Dict) -> Optional[str]:
        """Pick the cover from the embed payload (artist avatars or album art)."""
        visuals = entity.get("visuals") or {}
        avatar = (visuals.get("avatarImage") or {}).get("sources") or []
        if avatar:
            return avatar[0].get("url")
        cover_art = (entity.get("coverArt") or {}).get("sources") or []
        if cover_art:
            return cover_art[0].get("url")
        return None

    def _oembed_cover_url(self, url: str) -> Optional[str]:
        oembed_url = f"https://open.spotify.com/oembed?url={url}"
        try:
            response = self.session.get(oembed_url, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            logger.warning("oEmbed lookup failed: %s", exc)
            return None
        if response.status_code != 200:
            return None
        try:
            return response.json().get("thumbnail_url")
        except ValueError:
            return None

if __name__ == "__main__":
    client = SpotifyClient()
    print(client.get_metadata("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"))
