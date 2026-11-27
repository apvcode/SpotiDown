import pytest

from spotidown.batch import BatchInputError, describe_plan, read_target_list


def test_reads_one_target_per_line(tmp_path):
    path = tmp_path / "list.txt"
    path.write_text(
        "# comment line\n"
        "https://youtu.be/dQw4w9WgXcQ  # inline comment\n"
        "\n"
        "   \n"
        "Daft Punk Get Lucky\n",
        encoding="utf-8",
    )
    assert read_target_list(str(path)) == [
        "https://youtu.be/dQw4w9WgXcQ",
        "Daft Punk Get Lucky",
    ]


def test_strips_utf8_bom(tmp_path):
    path = tmp_path / "list.txt"
    path.write_bytes("\ufeffDaft Punk\n".encode("utf-8"))
    assert read_target_list(str(path)) == ["Daft Punk"]


def test_empty_file_returns_empty_list(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("# only a comment\n", encoding="utf-8")
    assert read_target_list(str(path)) == []


def test_missing_file_raises(tmp_path):
    with pytest.raises(BatchInputError):
        read_target_list(str(tmp_path / "missing.txt"))


def test_describe_plan_mentions_format_and_folder():
    plain = describe_plan("q", is_youtube=False, is_spotify=False,
                          output_dir="/music", fmt="flac", smart_folders=False)
    assert "FLAC" in plain and "/music" in plain and "search query" in plain

    smart = describe_plan("q", is_youtube=True, is_spotify=False,
                          output_dir="/music", fmt="mp3", smart_folders=True)
    assert "YouTube video" in smart and "Artist/Album" in smart
