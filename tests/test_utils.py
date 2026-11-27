import os

import pytest

from spotidown.utils import (
    artists_string,
    collection_output_dir,
    relative_backup_path,
    sanitize_filename,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("AC/DC: Back in Black?", "ACDC Back in Black"),
        ("Artist - Song", "Artist - Song"),
        ("Кириллица - Тест", "Кириллица - Тест"),
        ("Song... ", "Song"),
        ("  spaced  out  ", "spaced out"),
    ],
)
def test_sanitize_keeps_safe_names(raw, expected):
    assert sanitize_filename(raw) == expected


def test_sanitize_fallbacks():
    assert sanitize_filename(None) == "Unknown"
    assert sanitize_filename("") == "Unknown"
    assert sanitize_filename("   ") == "Unknown"
    assert sanitize_filename(None, "Singles") == "Singles"


@pytest.mark.parametrize("name", ["con", "NUL", "COM1", "lpt9"])
def test_sanitize_avoids_windows_device_names(name):
    assert sanitize_filename(name) == f"_{name}"


def test_sanitize_caps_length():
    assert len(sanitize_filename("a" * 500)) == 120


def test_artists_string():
    assert artists_string({"artists": ["A", "B"]}) == "A, B"
    assert artists_string({"artists": []}) == "Unknown"
    assert artists_string({}) == "Unknown"


def test_collection_dir_avoids_double_nesting():
    base = "/music/Downloads"
    assert collection_output_dir(base, "Album", smart_folders=False) == os.path.join(base, "Album")
    # With smart folders the downloader already builds Artist/Album.
    assert collection_output_dir(base, "Album", smart_folders=True) == base
    assert collection_output_dir(base, None, smart_folders=False) == base


def test_backup_keeps_relative_path(tmp_path):
    library = tmp_path / "Music"
    source = library / "Rock" / "Album" / "song.mp3"
    source.parent.mkdir(parents=True)
    source.touch()

    backup = str(tmp_path / "backup")
    result = relative_backup_path(str(source), str(library), backup)
    assert result == os.path.join(backup, "Rock", "Album", "song.mp3")


def test_backup_falls_back_for_outside_files(tmp_path):
    outside = tmp_path / "elsewhere.mp3"
    outside.touch()
    library = tmp_path / "Music"
    library.mkdir()

    result = relative_backup_path(str(outside), str(library), str(tmp_path / "backup"))
    assert result.endswith("elsewhere.mp3")
