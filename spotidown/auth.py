import json
import os
from pathlib import Path

import spotipy
from spotipy.oauth2 import SpotifyOAuth

from spotidown.logger import APP_DIR, get_logger

logger = get_logger(__name__)

CREDENTIALS_FILE = APP_DIR / "credentials.json"
TOKEN_CACHE = APP_DIR / "token.cache"
REDIRECT_URI = "http://localhost:8080"
SCOPES = "playlist-read-private playlist-read-collaborative user-library-read"


class SpotifyAuthenticator:
    def __init__(self):
        self.creds = self.load_credentials()

    def load_credentials(self):
        """Read saved credentials; a corrupt file is ignored, not fatal."""
        if not CREDENTIALS_FILE.exists():
            return None
        try:
            with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as exc:
            logger.warning("Could not read %s: %s", CREDENTIALS_FILE, exc)
            return None
        if not isinstance(data, dict) or not data.get("client_id"):
            logger.warning("Credentials file %s is incomplete, ignoring it", CREDENTIALS_FILE)
            return None
        return data

    def save_credentials(self, client_id: str, client_secret: str):
        CREDENTIALS_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {"client_id": client_id, "client_secret": client_secret}
        with open(CREDENTIALS_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        # The secret is stored in the user's home directory: keep it private.
        try:
            os.chmod(CREDENTIALS_FILE, 0o600)
        except OSError as exc:
            logger.warning("Could not restrict permissions on %s: %s", CREDENTIALS_FILE, exc)
        self.creds = payload

    def logout(self):
        """Remove saved credentials and the cached OAuth token."""
        for path in (CREDENTIALS_FILE, TOKEN_CACHE, Path(".cache")):
            try:
                if path.exists():
                    path.unlink()
            except OSError as exc:
                logger.warning("Could not remove %s: %s", path, exc)
        self.creds = None

    def get_client(self):
        if not self.creds:
            return None

        try:
            auth_manager = SpotifyOAuth(
                client_id=self.creds["client_id"],
                client_secret=self.creds["client_secret"],
                redirect_uri=REDIRECT_URI,
                scope=SCOPES,
                cache_path=str(TOKEN_CACHE),
                open_browser=True,
            )
            return spotipy.Spotify(auth_manager=auth_manager)
        except Exception as exc:
            logger.warning("Could not create the Spotify client: %s", exc)
            return None