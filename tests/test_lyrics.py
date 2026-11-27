import pytest

from spotidown.lyrics import LyricsFetcher


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Song", "Song"),
        ("Song - A Song", "Song - A Song"),          # a real hyphen must survive
        ("Intro - Outro", "Intro - Outro"),
        ("Song (Remastered 2011)", "Song"),
        ("Song - Remastered 2011", "Song"),
        ("Song - Radio Edit", "Song"),
        ("Song [Bonus Track]", "Song"),
        ("Song (feat. Guest)", "Song"),
        ("Song - feat. Someone", "Song"),
        ("Song (feat. Guest) - Remastered", "Song"),
        ("Song (Live) (Remastered)", "Song"),
        ("Intro - Outro (Live at Wembley)", "Intro - Outro"),
        ("Song (feat. X) [Bonus]", "Song"),
        ("(Intro)", "(Intro)"),                      # nothing left after stripping
    ],
)
def test_clean_track(raw, expected):
    assert LyricsFetcher._clean_track(raw) == expected


def test_clean_track_handles_empty():
    assert LyricsFetcher._clean_track("") == ""
    assert LyricsFetcher._clean_track(None) == ""


def test_clean_artist_uses_main_artist():
    assert LyricsFetcher._clean_artist("Main, Featured") == "Main"
    assert LyricsFetcher._clean_artist("Solo") == "Solo"
