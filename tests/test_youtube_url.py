import pytest

from spotidown.downloader import get_youtube_video_id, is_youtube_video_url


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtube.com/watch?v=dQw4w9WgXcQ&list=PL123", "dQw4w9WgXcQ"),
        ("https://m.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?t=42", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/live/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("  https://youtu.be/dQw4w9WgXcQ  ", "dQw4w9WgXcQ"),
    ],
)
def test_valid_video_urls(url, expected):
    assert get_youtube_video_id(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not a url",
        "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/playlist?list=PL123",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch?v=dQw4w9WgXc",     # 10 chars
        "https://www.youtube.com/watch?v=dQw4w9WgXcQQ",    # 12 chars
        "https://www.youtube.com/@channel",
        "https://vimeo.com/123456",
        "https://youtu.be/",
    ],
)
def test_invalid_video_urls(url):
    assert get_youtube_video_id(url) is None
    assert is_youtube_video_url(url) is False


def test_is_youtube_video_url_accepts_short_links():
    assert is_youtube_video_url("https://youtu.be/dQw4w9WgXcQ") is True
