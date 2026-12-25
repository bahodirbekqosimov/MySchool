"""Tests for media file name parsing and signed links."""
from app.media_links import sign_media_path
from importers.loose_audio import kids_track_number
from importers.media_names import is_junk, parse_track, parse_video


def test_parse_track_variants():
    assert parse_track("x/Headway5e_Elem_SB_1.13.mp3") == (1, 13)
    assert parse_track("Headway5e_Elem_SB_2.2..mp3") == (2, 2)
    assert parse_track("Headway_5e_Intermediate_SB_3_4_mp3.mp3") == (3, 4)
    assert parse_track("Headway_5e_Intermediate_SB_10_2.mp3") == (10, 2)
    assert parse_track("Headway_5e_Upper_Intermediate_SB_Track1.10.mp3") == (1, 10)
    assert parse_track("Headway-5E-Advanced-WB-12.3.mp3") == (12, 3)
    assert parse_track("Headway 5E_Elementary WB_2.4.mp3") == (2, 4)
    assert parse_track("readme.mp3") is None


def test_parse_video_variants():
    assert parse_video("HW5e_Elem_-_Unit_01_-_London.mp4") == (1, "main", "London")
    assert parse_video("Headway_Openers_-_Elementary_-_Unit_9.mp4")[:2] == (9, "opener")
    assert parse_video("HW5E_INT_U06___Heligan_Mixed.mp4") == (6, "main", "Heligan")
    assert parse_video("Headway_Openers___Intermediate___Unit_9_Final.mp4")[:2] == (9, "opener")
    assert parse_video("HDW5E_Beg_unit_3_opener_video.mp4")[:2] == (3, "opener")
    assert parse_video("Unit_4_FINAL.mp4")[:2] == (4, "opener")
    assert parse_video("HWNe_PI_Unit_7_Twins_Mixed.mp4".replace("N", "5")) == (7, "main", "Twins")
    assert parse_video("HW5e_UI_Unit_2_Age_is_just_a_number_mixed.mp4") == (2, "main", "Age is just a number")


def test_kids_4_file_names():
    """Kids 4 tracks have two name styles; the number at the end is the track number."""
    assert kids_track_number("kids-4-cb", "03 Track 3.mp3") == 3
    assert kids_track_number("kids-4-cb", "Family 4 - 117.mp3") == 117
    assert kids_track_number("kids-4-cb", "Track003.mp3") is None


def test_kids_2_numbers_go_on_through_the_cds():
    """Every CD starts at "Track 01", but the book numbers the tracks 1-168."""
    assert kids_track_number("kids-2-cb", "Track 69.mp3") == 69
    assert kids_track_number("kids-2-cb", "Track 01 (1).mp3") == 70
    assert kids_track_number("kids-2-cb", "Track 64 (1).mp3") == 133
    assert kids_track_number("kids-2-cb", "Track 01 (2).mp3") == 134
    assert kids_track_number("kids-2-cb", "Track 35 (2).mp3") == 168
    assert kids_track_number("kids-2-cb", "Track001.mp3") is None


def test_is_junk():
    assert is_junk("__MACOSX/a/._x.mp3") and is_junk("folder/") and not is_junk("a/x.mp3")


def test_signed_link_shape():
    url = sign_media_path("audio/elementary-sb/1.13.mp3", now=1000)
    assert url.startswith("/media/audio/elementary-sb/1.13.mp3?md5=")
    assert url.endswith("&expires=10800")  # end of the first hour (3600) + 2 hours


def test_signed_links_stay_the_same_within_an_hour():
    first = sign_media_path("audio/elementary-sb/1.13.mp3", now=7300)
    later = sign_media_path("audio/elementary-sb/1.13.mp3", now=10700)
    next_hour = sign_media_path("audio/elementary-sb/1.13.mp3", now=10900)
    assert first == later  # same hour -> same URL, so the browser can use its cache
    assert first != next_hour
    expires = int(first.rsplit("=", 1)[1])
    assert expires - 10700 >= 2 * 3600  # still valid for at least 2 hours


def test_cd_numbered_tracks_map_to_book_codes():
    from importers.media import cd_to_book_codes
    codes = {"a_2.01.mp3": (2, 1), "a_1.02.mp3": (1, 2), "a_1.01.mp3": (1, 1)}
    # Book has 2 tracks in unit 1 and 1 in unit 2; CD 2 track 1 is unit 2 track 1.
    assert cd_to_book_codes(codes, [2, 1]) == {"a_1.01.mp3": (1, 1), "a_1.02.mp3": (1, 2), "a_2.01.mp3": (2, 1)}


def test_signed_link_with_base_url(monkeypatch):
    from app.config import Settings
    monkeypatch.setattr("app.media_links.get_settings", lambda: Settings(media_base_url="https://api.example.uz/"))
    url = sign_media_path("audio/elementary-sb/1.13.mp3", now=1000)
    assert url.startswith("https://api.example.uz/media/audio/elementary-sb/1.13.mp3?md5=")
    # Same signature as a relative link: nginx signs only the path.
    monkeypatch.setattr("app.media_links.get_settings", lambda: Settings())
    assert url.endswith(sign_media_path("audio/elementary-sb/1.13.mp3", now=1000).split("?")[1])
