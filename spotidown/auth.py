import os
import json
from pathlib import Path
import spotipy
from spotipy.oauth2 import SpotifyOAuth

CREDENTIALS_FILE = Path.home() / ".spotidown" / "credentials.json"

class SpotifyAuthenticator:
    def __init__(self):
        self.creds = self.load_credentials()

    def load_credentials(self):
        if CREDENTIALS_FILE.exists():
            with open(CREDENTIALS_FILE, "r") as f:
                return json.load(f)
        return None
        
    def save_credentials(self, client_id: str, client_secret: str):
        CREDENTIALS_FILE.parent.mkdir(exist_ok=True)
        with open(CREDENTIALS_FILE, "w") as f:
            json.dump({"client_id": client_id, "client_secret": client_secret}, f)
        self.creds = {"client_id": client_id, "client_secret": client_secret}
            
    def logout(self):
        if CREDENTIALS_FILE.exists():
            os.remove(CREDENTIALS_FILE)
        
        # Remove spotipy cache as well
        cache_path = Path(".cache")
        if cache_path.exists():
            os.remove(cache_path)
            
        self.creds = None
            
    def get_client(self):
        if not self.creds:
            return None
            
        try:
            auth_manager = SpotifyOAuth(
                client_id=self.creds["client_id"],
                client_secret=self.creds["client_secret"],
                redirect_uri="http://localhost:8080",
                scope="playlist-read-private playlist-read-collaborative user-library-read"
            )
            return spotipy.Spotify(auth_manager=auth_manager)
        except Exception as e:
            # If invalid credentials or error
            return None
