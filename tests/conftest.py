"""Shared fixtures: tests run offline and never touch the real home directory."""

import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """
    Block every outbound socket call.

    Tests that need HTTP must patch the call themselves, so a missing mock
    fails loudly instead of hitting iTunes or YouTube.
    """
    import socket

    def guard(*args, **kwargs):
        raise AssertionError("Network access is not allowed in tests")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Point every ~/.spotidown lookup at a throwaway directory."""
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr("pathlib.Path.home", lambda: fake_home)
    return fake_home


@pytest.fixture
def tmp_audio(tmp_path):
    """Return a helper that builds real audio files with ffmpeg."""
    import subprocess

    from imageio_ffmpeg import get_ffmpeg_exe

    ffmpeg = get_ffmpeg_exe()

    def build(name, bitrate="128k", seconds=8, codec="mp3"):
        path = tmp_path / name
        args = [ffmpeg, "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
        if codec == "flac":
            args += ["-c:a", "flac"]
        else:
            args += ["-b:a", bitrate]
        args += [str(path), "-y"]
        subprocess.run(args, capture_output=True, check=True)
        return str(path)

    return build
