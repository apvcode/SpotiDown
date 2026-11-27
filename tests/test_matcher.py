from spotidown.matcher import SmartAudioMatcher

MATCHER = SmartAudioMatcher()

TRACK = {
    "name": "Song Name",
    "artists": ["Artist"],
    "duration_ms": 200_000,  # 3:20
}


def candidate(**kwargs):
    base = {"title": "Artist - Song Name", "uploader": "Artist", "channel": "Artist", "duration": 200}
    base.update(kwargs)
    return base


def test_topic_channel_of_the_same_artist_wins():
    topic = candidate(uploader="Artist - Topic", channel="Artist - Topic")
    plain = candidate(uploader="Random Uploader", channel="Random Uploader")
    assert MATCHER.score_candidate(topic, TRACK) > MATCHER.score_candidate(plain, TRACK)


def test_duration_mismatch_is_penalized_hard():
    close = candidate(duration=201)
    loop = candidate(title="Artist - Song Name 1 hour loop", duration=3600)
    assert MATCHER.score_candidate(close, TRACK) > MATCHER.score_candidate(loop, TRACK)


def test_bad_keywords_are_penalized():
    clean = candidate()
    live = candidate(title="Artist - Song Name (Live at Wembley)")
    assert MATCHER.score_candidate(clean, TRACK) > MATCHER.score_candidate(live, TRACK)


def test_keyword_in_spotify_title_is_not_penalized():
    # The track really is a live version, so "live" must not count against it.
    metadata = {"name": "Song Name - Live", "artists": ["Artist"], "duration_ms": 200_000}
    live = candidate(title="Artist - Song Name - Live")
    plain = candidate(title="Artist - Song Name")
    assert MATCHER.score_candidate(live, metadata) >= MATCHER.score_candidate(plain, metadata)


def test_keyword_outside_spotify_title_still_penalized():
    metadata = {"name": "Song Name", "artists": ["Artist"], "duration_ms": 200_000}
    live = candidate(title="Artist - Song Name - Live")
    plain = candidate(title="Artist - Song Name")
    assert MATCHER.score_candidate(plain, metadata) > MATCHER.score_candidate(live, metadata)


def test_missing_artist_is_penalized():
    with_artist = candidate()
    wrong_artist = candidate(title="Song Name", uploader="Someone", channel="Someone")
    assert MATCHER.score_candidate(with_artist, TRACK) > MATCHER.score_candidate(wrong_artist, TRACK)


def test_no_duration_in_metadata_still_scores():
    metadata = {"name": "Song Name", "artists": ["Artist"]}
    assert isinstance(MATCHER.score_candidate(candidate(), metadata), int)


def test_fallback_query_when_search_returns_nothing(monkeypatch):
    class FakeYDL:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, *args, **kwargs):
            return {"entries": []}

    monkeypatch.setattr("yt_dlp.YoutubeDL", FakeYDL)
    url = MATCHER.find_best_youtube_url(TRACK)
    assert url.startswith("ytsearch1:")


def test_best_candidate_is_returned_as_watch_url(monkeypatch):
    entries = [
        {"id": "badbadbad00", "title": "Cover", "uploader": "Nobody", "channel": "Nobody", "duration": 200},
        {"id": "goodgoodgoo", "title": "Artist - Song Name (Official Audio)",
         "uploader": "Artist - Topic", "channel": "Artist - Topic", "duration": 200},
    ]

    class FakeYDL:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, *args, **kwargs):
            return {"entries": entries}

    monkeypatch.setattr("yt_dlp.YoutubeDL", FakeYDL)
    assert MATCHER.find_best_youtube_url(TRACK) == "https://www.youtube.com/watch?v=goodgoodgoo"
