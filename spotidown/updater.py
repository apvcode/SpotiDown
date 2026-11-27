import webbrowser
from typing import Tuple, Optional

import requests
from packaging import version

from spotidown.logger import get_logger

logger = get_logger(__name__)

GITHUB_REPO = "apvcode/SpotiDown"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"

def check_for_updates(current_version: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Checks GitHub releases for a newer version.
    Returns (has_update, latest_version, release_url)
    """
    try:
        response = requests.get(
            API_URL,
            headers={"User-Agent": "SpotiDown-CLI-Updater"},
            timeout=3
        )
        if response.status_code == 200:
            data = response.json()
            tag_name = data.get("tag_name", "").lstrip("v")
            html_url = data.get("html_url", RELEASES_URL)
            
            if tag_name and version.parse(tag_name) > version.parse(current_version):
                return True, tag_name, html_url
    except Exception as exc:
        logger.warning("Update check failed: %s", exc)
    return False, None, None

def open_release_page():
    """Opens the latest release page in user default browser."""
    webbrowser.open(RELEASES_URL)
