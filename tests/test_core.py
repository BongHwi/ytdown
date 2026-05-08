from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ytdown.core import (
    DownloadFormat,
    DownloadRequest,
    DownloadProgress,
    fetch_video_info,
    download_video,
    require_ffmpeg,
    validate_single_video_url,
)
from ytdown.errors import (
    DownloadCancelledError,
    DownloadFailedError,
    InvalidURLError,
    MetadataFetchError,
    MissingFFmpegError,
    OutputDirectoryError,
    UnsupportedPlaylistError,
)


def test_validate_single_video_url_accepts_and_strips_video_url():
    assert (
        validate_single_video_url(" https://www.youtube.com/watch?v=dQw4w9WgXcQ ")
        == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/embed/dQw4w9WgXcQ",
        "https://www.youtube.com/live/dQw4w9WgXcQ",
    ],
)
def test_validate_single_video_url_accepts_common_single_video_paths(url):
    assert validate_single_video_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "not a url",
        "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://notyoutube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/@channel",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/watch?v=",
        "https://youtu.be/",
    ],
)
def test_validate_single_video_url_rejects_invalid_urls(url):
    with pytest.raises(InvalidURLError):
        validate_single_video_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL123",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&LIST=PL123",
        "https://www.youtube.com/playlist?list=PL123",
    ],
)
def test_validate_single_video_url_rejects_obvious_playlists(url):
    with pytest.raises(UnsupportedPlaylistError):
        validate_single_video_url(url)


def test_require_ffmpeg_returns_system_ffmpeg_path(monkeypatch):
    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: "/usr/local/bin/ffmpeg")

    assert require_ffmpeg() == Path("/usr/local/bin/ffmpeg")


def test_require_ffmpeg_raises_when_missing(monkeypatch):
    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: None)

    with pytest.raises(MissingFFmpegError):
        require_ffmpeg()


def test_fetch_video_info_uses_yt_dlp_and_maps_metadata(monkeypatch):
    ydl = MagicMock()
    ydl.__enter__.return_value = ydl
    ydl.extract_info.return_value = {
        "title": "Example Video",
        "duration": 123,
        "thumbnail": "https://img.example/thumb.jpg",
        "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    }
    youtube_dl = MagicMock(return_value=ydl)
    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", youtube_dl)

    info = fetch_video_info("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    assert info.title == "Example Video"
    assert info.duration == 123
    assert info.thumbnail_url == "https://img.example/thumb.jpg"
    assert info.webpage_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    youtube_dl.assert_called_once()
    assert youtube_dl.call_args.args[0]["quiet"] is True
    assert youtube_dl.call_args.args[0]["noplaylist"] is True
    ydl.extract_info.assert_called_once_with(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ", download=False
    )


def test_fetch_video_info_converts_yt_dlp_errors(monkeypatch):
    def raise_error(_options):
        raise Exception("network went sideways")

    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", raise_error)

    with pytest.raises(MetadataFetchError, match="Could not fetch video metadata"):
        fetch_video_info("https://www.youtube.com/watch?v=dQw4w9WgXcQ")


def test_fetch_video_info_rejects_unexpected_metadata_shape(monkeypatch):
    ydl = MagicMock()
    ydl.__enter__.return_value = ydl
    ydl.extract_info.return_value = None
    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", lambda options: ydl)

    with pytest.raises(MetadataFetchError, match="unexpected metadata"):
        fetch_video_info("https://www.youtube.com/watch?v=dQw4w9WgXcQ")


def test_download_video_requires_existing_output_directory(tmp_path):
    missing = tmp_path / "missing"
    request = DownloadRequest(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        format=DownloadFormat.MP4,
        output_dir=missing,
    )

    with pytest.raises(OutputDirectoryError):
        download_video(request)


def test_download_video_requires_writable_output_directory(tmp_path, monkeypatch):
    monkeypatch.setattr("ytdown.core.os.access", lambda path, mode: False)

    with pytest.raises(OutputDirectoryError, match="not writable"):
        download_video(
            DownloadRequest(
                url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                format=DownloadFormat.MP4,
                output_dir=tmp_path,
            )
        )


def test_download_video_configures_mp4_best_quality_and_reports_result(tmp_path, monkeypatch):
    ydl = MagicMock()
    ydl.__enter__.return_value = ydl
    ydl.prepare_filename.return_value = str(tmp_path / "Example Video.mp4")
    ydl.extract_info.return_value = {
        "title": "Example Video",
        "requested_downloads": [{"filepath": str(tmp_path / "Example Video.mp4")}],
    }
    youtube_dl = MagicMock(return_value=ydl)
    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", youtube_dl)
    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: "/usr/bin/ffmpeg")
    progress_events = []

    result = download_video(
        DownloadRequest(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            format=DownloadFormat.MP4,
            output_dir=tmp_path,
        ),
        progress_events.append,
    )

    options = youtube_dl.call_args.args[0]
    assert options["format"] == "bestvideo*+bestaudio/best"
    assert options["ffmpeg_location"] == "/usr/bin/ffmpeg"
    assert options["merge_output_format"] == "mp4"
    assert options["noplaylist"] is True
    assert str(tmp_path) in options["outtmpl"]
    assert options["progress_hooks"]
    assert result.path == tmp_path / "Example Video.mp4"
    assert progress_events[0] == DownloadProgress(status="starting", message="Starting download")
    assert progress_events[-1] == DownloadProgress(status="finished", percent=100.0)


def test_download_video_requires_ffmpeg_for_mp4_merge(tmp_path, monkeypatch):
    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: None)

    with pytest.raises(MissingFFmpegError):
        download_video(
            DownloadRequest(
                url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                format=DownloadFormat.MP4,
                output_dir=tmp_path,
            )
        )


def test_download_video_configures_mp3_postprocessor_and_requires_ffmpeg(
    tmp_path, monkeypatch
):
    ydl = MagicMock()
    ydl.__enter__.return_value = ydl
    ydl.extract_info.return_value = {
        "requested_downloads": [{"filepath": str(tmp_path / "song.mp3")}]
    }
    youtube_dl = MagicMock(return_value=ydl)
    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", youtube_dl)
    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: "/usr/bin/ffmpeg")

    result = download_video(
        DownloadRequest(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            format=DownloadFormat.MP3,
            output_dir=tmp_path,
        )
    )

    options = youtube_dl.call_args.args[0]
    assert options["format"] == "bestaudio/best"
    assert options["ffmpeg_location"] == "/usr/bin/ffmpeg"
    assert options["postprocessors"] == [
        {
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "0",
        }
    ]
    assert result.path == tmp_path / "song.mp3"


def test_download_video_prefers_final_audio_path_over_intermediate_path(
    tmp_path, monkeypatch
):
    ydl = MagicMock()
    ydl.__enter__.return_value = ydl
    ydl.extract_info.return_value = {
        "requested_downloads": [{"filepath": str(tmp_path / "song.webm")}],
        "filepath": str(tmp_path / "song.mp3"),
    }
    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", lambda options: ydl)
    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: "/usr/bin/ffmpeg")

    result = download_video(
        DownloadRequest(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            format=DownloadFormat.MP3,
            output_dir=tmp_path,
        )
    )

    assert result.path == tmp_path / "song.mp3"


def test_download_video_converts_progress_hook_payloads(tmp_path, monkeypatch):
    captured_hook = None

    def youtube_dl(options):
        nonlocal captured_hook
        captured_hook = options["progress_hooks"][0]
        ydl = MagicMock()
        ydl.__enter__.return_value = ydl
        ydl.extract_info.return_value = {
            "requested_downloads": [{"filepath": str(tmp_path / "video.mp4")}]
        }
        return ydl

    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", youtube_dl)
    events = []

    download_video(
        DownloadRequest(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            format=DownloadFormat.MP4,
            output_dir=tmp_path,
        ),
        events.append,
    )
    captured_hook({"status": "downloading", "downloaded_bytes": 25, "total_bytes": 100})

    assert events[-1] == DownloadProgress(status="downloading", percent=25.0)


def test_download_video_converts_yt_dlp_errors(tmp_path, monkeypatch):
    ydl = MagicMock()
    ydl.__enter__.return_value = ydl
    ydl.extract_info.side_effect = Exception("download failed")
    monkeypatch.setattr("ytdown.core.yt_dlp.YoutubeDL", lambda options: ydl)

    with pytest.raises(DownloadFailedError, match="Download failed"):
        download_video(
            DownloadRequest(
                url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                format=DownloadFormat.MP4,
                output_dir=tmp_path,
            )
        )


def test_download_video_preserves_cancelled_download_error(tmp_path, monkeypatch):
    def progress(_progress):
        raise DownloadCancelledError("Download cancelled.")

    monkeypatch.setattr("ytdown.core.shutil.which", lambda name: "/usr/bin/ffmpeg")

    with pytest.raises(DownloadCancelledError, match="cancelled"):
        download_video(
            DownloadRequest(
                url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                format=DownloadFormat.MP4,
                output_dir=tmp_path,
            ),
            progress,
        )
