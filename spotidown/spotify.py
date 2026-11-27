import json
import re
from typing import Dict, Optional

import requests

from spotidown.auth import SpotifyAuthenticator
from spotidown.logger import get_logger

logger = get_logger(__name__)

REQUEST_TIMEOUT = 10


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

    def _get_metadata_via_api(self, item_type: str, item_id: str, url: str) -> Dict:
        if item_type == "track":
            track = self.api.track(item_id)
            album = track.get("album", {})
            images = album.get("images", [])
            cover_url = images[0]["url"] if images else None
            release_date = album.get("release_date", "")[:4]
            return {
                "type": "track",
                "id": item_id,
                "name": track["name"],
                "artists": [a["name"] for a in track.get("artists", [])],
                "duration_ms": track["duration_ms"],
                "release_date": release_date,
                "cover_url": cover_url
            }
        elif item_type == "album":
            album = self.api.album(item_id)
            images = album.get("images", [])
            cover_url = images[0]["url"] if images else None
            release_date = album.get("release_date", "")[:4]
            tracks = []
            
            results = self.api.album_tracks(item_id)
            while results:
                for item in results['items']:
                    tracks.append({
                        "id": item["id"],
                        "name": item["name"],
                        "artists": [a["name"] for a in item.get("artists", [])],
                        "duration_ms": item["duration_ms"],
                        "release_date": release_date,
                        "cover_url": cover_url,
                        "album": album["name"]
                    })
                if results['next']:
                    results = self.api.next(results)
                else:
                    break
                    
            return {
                "type": "album",
                "id": item_id,
                "name": album["name"],
                "cover_url": cover_url,
                "tracks": tracks
            }
        elif item_type == "playlist":
            playlist = self.api.playlist(item_id)
            images = playlist.get("images", [])
            cover_url = images[0]["url"] if images else None
            tracks = []
            
            results = self.api.playlist_items(item_id)
            while results:
                for item in results['items']:
                    track = item.get("track")
                    if not track: continue
                    t_album = track.get("album", {})
                    t_images = t_album.get("images", [])
                    t_cover_url = t_images[0]["url"] if t_images else cover_url
                    t_release_date = t_album.get("release_date", "")[:4]
                    tracks.append({
                        "id": track["id"],
                        "name": track["name"],
                        "artists": [a["name"] for a in track.get("artists", [])],
                        "duration_ms": track["duration_ms"],
                        "release_date": t_release_date,
                        "cover_url": t_cover_url,
                        "album": t_album.get("name")
                    })
                if results['next']:
                    results = self.api.next(results)
                else:
                    break
                    
            return {
                "type": "playlist",
                "id": item_id,
                "name": playlist["name"],
                "cover_url": cover_url,
                "tracks": tracks
            }
        elif item_type == "artist":
            artist = self.api.artist(item_id)
            images = artist.get("images", [])
            cover_url = images[0]["url"] if images else None
            tracks = []
            
            # Fetch top tracks for artist
            results = self.api.artist_top_tracks(item_id)
            for track in results['tracks']:
                t_album = track.get("album", {})
                t_images = t_album.get("images", [])
                t_cover_url = t_images[0]["url"] if t_images else cover_url
                t_release_date = t_album.get("release_date", "")[:4]
                tracks.append({
                    "id": track["id"],
                    "name": track["name"],
                    "artists": [a["name"] for a in track.get("artists", [])],
                    "duration_ms": track["duration_ms"],
                    "release_date": t_release_date,
                    "cover_url": t_cover_url,
                    "album": t_album.get("name")
                })
            
            return {
                "type": "artist",
                "id": item_id,
                "name": artist["name"],
                "cover_url": cover_url,
                "tracks": tracks
            }
            
    def _get_metadata_via_scraper(self, item_type: str, item_id: str, url: str) -> Dict:
        embed_url = f"https://open.spotify.com/embed/{item_type}/{item_id}"
        response = self.session.get(embed_url, timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            raise Exception(f"Failed to fetch data. Status code: {response.status_code}")
            
        json_match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', response.text)
        if not json_match:
            raise Exception("Could not find metadata in the page.")
            
        data = json.loads(json_match.group(1))
        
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
        except KeyError as e:
            raise Exception(f"Failed to parse metadata structure: {e}")

if __name__ == "__main__":
    client = SpotifyClient()
    print(client.get_metadata("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"))
