"""Small helpers shared by the downloader, the CLI and the upgrader."""

import os
import re
from typing import Dict, List, Optional

# Characters allowed inside a generated file/folder name.
_ALLOWED = re.compile(r"[^\w\s\-_().,&]", re.UNICODE)
_MAX_NAME_LENGTH = 120

# Windows refuses these names even with an extension, on every drive.
_RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_filename(value: Optional[str], default: str = "Unknown") -> str:
    """
    Turn arbitrary metadata text into something safe for any filesystem.

    Removes reserved characters, collapses whitespace, trims trailing dots and
    spaces, avoids Windows device names, and caps the length so the final path
    stays below the usual 255-character limit.
    """
    if value is None:
        return default

    # Characters are dropped, not replaced: this keeps filenames identical to
    # the ones earlier versions produced, so "already downloaded" still matches.
    cleaned = _ALLOWED.sub("", str(value))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    cleaned = cleaned[:_MAX_NAME_LENGTH].strip(" .")

    if not cleaned:
        return default
    if cleaned.upper() in _RESERVED_WINDOWS_NAMES:
        return f"_{cleaned}"
    return cleaned


def artists_string(metadata: Dict) -> str:
    """Join the artist list into one display string."""
    artists: List[str] = metadata.get("artists") or []
    return ", ".join(a for a in artists if a) or "Unknown"


def collection_output_dir(
    base_dir: str, collection_name: Optional[str], smart_folders: bool
) -> str:
    """
    Return the folder a downloaded album/playlist should go to.

    With smart folders the downloader builds Artist/Album itself, so adding a
    collection folder here would nest it twice (Album/Artist/Album).
    """
    if smart_folders or not collection_name:
        return base_dir
    return os.path.join(base_dir, sanitize_filename(collection_name, "Collection"))


def relative_backup_path(source_file: str, library_root: str, backup_root: str) -> str:
    """Mirror the file's path inside the library into the backup folder."""
    source_abs = os.path.abspath(source_file)
    try:
        rel = os.path.relpath(source_abs, os.path.abspath(library_root))
    except ValueError:
        # Different drives on Windows: relpath raises, fall back to the name.
        rel = os.path.basename(source_file)
    if rel.startswith(".."):
        rel = os.path.basename(source_file)
    return os.path.join(backup_root, rel)