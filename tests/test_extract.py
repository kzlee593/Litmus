"""URL handling -- the security boundary: raw user input never reaches an API."""
import pytest

from extract import canonical_watch_url, parse_video_id, thumbnail_urls

VID = "klhX42PAzsk"


@pytest.mark.parametrize("url", [
    f"https://www.youtube.com/shorts/{VID}",
    f"https://www.youtube.com/shorts/{VID}?feature=share",
    f"https://www.youtube.com/watch?v={VID}",
    f"https://www.youtube.com/watch?list=abc&v={VID}",
    f"https://youtu.be/{VID}",
    f"https://www.youtube.com/embed/{VID}",
    VID,
])
def test_parse_video_id_accepts_common_forms(url):
    assert parse_video_id(url) == VID


@pytest.mark.parametrize("bad", ["", "   ", "https://example.com/foo", "not a url", None])
def test_parse_video_id_rejects_garbage(bad):
    with pytest.raises(ValueError):
        parse_video_id(bad)


def test_canonical_url_is_rebuilt_from_id():
    assert canonical_watch_url(VID) == f"https://www.youtube.com/watch?v={VID}"


def test_canonical_url_refuses_invalid_id():
    with pytest.raises(ValueError):
        canonical_watch_url("../../evil")


def test_thumbnail_urls():
    assert thumbnail_urls(VID) == [f"https://i.ytimg.com/vi/{VID}/hq{i}.jpg" for i in (1, 2, 3)]
