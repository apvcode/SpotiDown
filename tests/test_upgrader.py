import os

from spotidown.upgrader import (
    AudioFileInfo,
    _verify_new_file,
    scan_music_directory,
)


def test_scanner_skips_backup_and_hidden_folders(tmp_path):
    (tmp_path / "Artist").mkdir()
    (tmp_path / "_backup_low_quality").mkdir()
    (tmp_path / ".hidden").mkdir()

    for rel in ["top.mp3", "Artist/song.flac", "_backup_low_quality/old.mp3",
                ".hidden/x.mp3", "_skip.mp3", "cover.jpg"]:
        (tmp_path / rel).touch()

    found = sorted(os.path.basename(f.filepath) for f in scan_music_directory(str(tmp_path)))
    assert found == ["song.flac", "top.mp3"]


def test_scanner_non_recursive(tmp_path):
    (tmp_path / "Artist").mkdir()
    (tmp_path / "top.mp3").touch()
    (tmp_path / "Artist" / "deep.mp3").touch()

    found = [os.path.basename(f.filepath) for f in scan_music_directory(str(tmp_path), recursive=False)]
    assert found == ["top.mp3"]


def test_scanner_missing_directory(tmp_path):
    assert scan_music_directory(str(tmp_path / "nope")) == []


def test_low_bitrate_needs_upgrade(tmp_audio):
    path = tmp_audio("low.mp3", bitrate="128k", seconds=10)
    info = AudioFileInfo(path)
    assert info.bitrate_kbps is not None and info.bitrate_kbps < 200
    assert info.needs_upgrade("mp3", 320) is True


def test_high_bitrate_with_tags_does_not_need_upgrade(tmp_audio):
    from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1

    path = tmp_audio("good.mp3", bitrate="320k", seconds=10)
    tags = ID3()
    tags.add(TIT2(encoding=3, text="Song"))
    tags.add(TPE1(encoding=3, text="Artist"))
    tags.add(TALB(encoding=3, text="Album"))
    tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=b"\xff\xd8\xff" + b"0" * 100))
    tags.save(path)

    info = AudioFileInfo(path)
    assert info.has_cover is True
    assert info.needs_upgrade("mp3", 320) is False


def test_flac_cover_is_detected(tmp_audio):
    from mutagen.flac import FLAC, Picture

    path = tmp_audio("song.flac", codec="flac", seconds=5)
    assert AudioFileInfo(path).has_cover is False

    audio = FLAC(path)
    pic = Picture()
    pic.type = 3
    pic.mime = "image/jpeg"
    pic.desc = "Cover"
    pic.data = b"\xff\xd8\xff" + b"0" * 100
    audio.add_picture(pic)
    audio.save()

    assert AudioFileInfo(path).has_cover is True


def test_flac_target_requires_lossless(tmp_audio):
    path = tmp_audio("lossy.mp3", bitrate="320k", seconds=5)
    assert AudioFileInfo(path).needs_upgrade("flac", 320) is True


def test_filename_fallback_parsing(tmp_audio):
    path = tmp_audio("02 - Some Artist - Some Title.mp3", bitrate="128k", seconds=5)
    info = AudioFileInfo(path)
    assert info.artist == "Some Artist"
    assert info.title == "Some Title"


class TestVerifyNewFile:
    def test_accepts_good_mp3(self, tmp_audio):
        path = tmp_audio("ok.mp3", bitrate="320k", seconds=8)
        assert _verify_new_file(path, "mp3", 320) is None

    def test_rejects_low_bitrate(self, tmp_audio):
        path = tmp_audio("bad.mp3", bitrate="64k", seconds=8)
        reason = _verify_new_file(path, "mp3", 320)
        assert reason is not None and "kbps" in reason

    def test_accepts_short_track(self, tmp_audio):
        # A short skit is small in bytes but must not be rejected.
        path = tmp_audio("skit.mp3", bitrate="320k", seconds=3)
        assert _verify_new_file(path, "mp3", 320) is None

    def test_rejects_missing_file(self, tmp_path):
        assert "not written" in _verify_new_file(str(tmp_path / "nope.mp3"), "mp3", 320)

    def test_rejects_empty_file(self, tmp_path):
        path = tmp_path / "empty.mp3"
        path.touch()
        assert "empty" in _verify_new_file(str(path), "mp3", 320)

    def test_rejects_lossy_file_for_flac_target(self, tmp_audio):
        path = tmp_audio("lossy.mp3", bitrate="320k", seconds=8)
        assert _verify_new_file(path, "flac", 320) == "Downloaded file is not lossless"

    def test_accepts_flac(self, tmp_audio):
        path = tmp_audio("ok.flac", codec="flac", seconds=8)
        assert _verify_new_file(path, "flac", 320) is None


class TestRetagOnly:
    """Audio that is already good must be retagged, not downloaded again."""

    def _tagged(self, path, cover: bool):
        from mutagen.id3 import APIC, ID3, TIT2, TPE1

        tags = ID3()
        tags.add(TIT2(encoding=3, text="Song"))
        tags.add(TPE1(encoding=3, text="Artist"))
        if cover:
            tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover",
                          data=b"\xff\xd8\xff" + b"0" * 100))
        tags.save(path)
        return path

    def test_good_audio_without_cover_needs_retag_only(self, tmp_audio):
        path = self._tagged(tmp_audio("good.mp3", bitrate="320k", seconds=8), cover=False)
        info = AudioFileInfo(path)
        assert info.needs_upgrade_audio("mp3", 320) is False
        assert info.needs_retag("mp3", 320) is True

    def test_good_audio_with_cover_is_untouched(self, tmp_audio):
        path = self._tagged(tmp_audio("full.mp3", bitrate="320k", seconds=8), cover=True)
        info = AudioFileInfo(path)
        assert info.needs_upgrade("mp3", 320) is False
        assert info.needs_retag("mp3", 320) is False

    def test_low_audio_is_not_retag_only(self, tmp_audio):
        path = self._tagged(tmp_audio("low.mp3", bitrate="128k", seconds=8), cover=False)
        info = AudioFileInfo(path)
        assert info.needs_upgrade_audio("mp3", 320) is True
        # A real upgrade is needed, so retag must not claim it can fix it.
        assert info.needs_retag("mp3", 320) is False
