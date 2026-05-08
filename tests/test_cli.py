from pathlib import Path
from types import SimpleNamespace

import pytest

from ytdown import cli
from ytdown.core import DownloadProgress, DownloadResult, VideoInfo


class DummyYtDownError(Exception):
    pass


class DummyFormat:
    def __init__(self, value):
        self.value = value


class DummyDownloadFormat:
    MP4 = DummyFormat("mp4")
    MP3 = DummyFormat("mp3")
    WAV = DummyFormat("wav")


class DummyDownloadRequest:
    def __init__(self, url, format, output_dir):
        self.url = url
        self.format = format
        self.output_dir = output_dir


@pytest.fixture(autouse=True)
def core_doubles(monkeypatch):
    monkeypatch.setattr(cli, "DownloadFormat", DummyDownloadFormat)
    monkeypatch.setattr(cli, "DownloadRequest", DummyDownloadRequest)
    monkeypatch.setattr(cli, "YtDownError", DummyYtDownError)


def test_info_prints_metadata_without_downloading(monkeypatch, capsys):
    downloaded = False

    def fake_download(*_args, **_kwargs):
        nonlocal downloaded
        downloaded = True

    monkeypatch.setattr(
        cli,
        "fetch_video_info",
        lambda url: SimpleNamespace(
            title="A test video",
            duration="03:21",
            url=url,
            thumbnail="https://example.test/thumb.jpg",
        ),
    )
    monkeypatch.setattr(cli, "download_video", fake_download)

    status = cli.main(["https://example.test/watch?v=1", "--info"])

    assert status == 0
    assert downloaded is False
    assert capsys.readouterr().out.splitlines() == [
        "Title: A test video",
        "Duration: 03:21",
        "URL: https://example.test/watch?v=1",
        "Thumbnail: https://example.test/thumb.jpg",
    ]


def test_download_defaults_to_mp4_and_current_directory(monkeypatch, tmp_path, capsys):
    request_seen = None
    callbacks_seen = []
    monkeypatch.chdir(tmp_path)

    def fake_download(request, progress_callback=None):
        nonlocal request_seen
        request_seen = request
        progress_callback("starting")
        progress_callback({"status": "downloading", "percent": 50})
        callbacks_seen.append(progress_callback)
        return tmp_path / "video.mp4"

    monkeypatch.setattr(cli, "download_video", fake_download)

    status = cli.main(["https://example.test/watch?v=2"])

    assert status == 0
    assert request_seen.url == "https://example.test/watch?v=2"
    assert request_seen.format is DummyDownloadFormat.MP4
    assert request_seen.output_dir == tmp_path
    assert callbacks_seen
    assert capsys.readouterr().out.splitlines() == [
        "starting",
        "downloading: 50%",
        f"Saved to: {tmp_path / 'video.mp4'}",
    ]


def test_download_uses_requested_format_and_output_directory(monkeypatch, tmp_path):
    request_seen = None

    def fake_download(request, progress_callback=None):
        nonlocal request_seen
        request_seen = request
        return request.output_dir / "audio.mp3"

    monkeypatch.setattr(cli, "download_video", fake_download)

    status = cli.main(
        [
            "https://example.test/watch?v=3",
            "--format",
            "mp3",
            "--output",
            str(tmp_path),
        ]
    )

    assert status == 0
    assert request_seen.format is DummyDownloadFormat.MP3
    assert request_seen.output_dir == tmp_path


def test_friendly_errors_go_to_stderr(monkeypatch, capsys):
    def fake_download(*_args, **_kwargs):
        raise DummyYtDownError("video unavailable")

    monkeypatch.setattr(cli, "download_video", fake_download)

    status = cli.main(["https://example.test/watch?v=4"])

    captured = capsys.readouterr()
    assert status == 1
    assert captured.out == ""
    assert captured.err == "Error: video unavailable\n"


def test_verbose_errors_include_traceback(monkeypatch, capsys):
    def fake_download(*_args, **_kwargs):
        raise DummyYtDownError("video unavailable")

    monkeypatch.setattr(cli, "download_video", fake_download)

    status = cli.main(["https://example.test/watch?v=4", "--verbose"])

    captured = capsys.readouterr()
    assert status == 1
    assert "Traceback (most recent call last):" in captured.err
    assert "DummyYtDownError: video unavailable" in captured.err


def test_main_module_delegates_to_cli_main():
    source = Path("src/ytdown/__main__.py").read_text()

    assert "from .cli import main" in source
    assert "raise SystemExit(main())" in source


def test_info_prints_core_video_info_fields(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "fetch_video_info",
        lambda url: VideoInfo(
            title="Core Video",
            duration=95,
            thumbnail_url="https://example.test/core.jpg",
            webpage_url="https://www.youtube.com/watch?v=core",
        ),
    )

    status = cli.main(["https://youtu.be/core", "--info"])

    assert status == 0
    assert capsys.readouterr().out.splitlines() == [
        "Title: Core Video",
        "Duration: 95",
        "URL: https://www.youtube.com/watch?v=core",
        "Thumbnail: https://example.test/core.jpg",
    ]


def test_download_prints_core_progress_and_result_path(monkeypatch, tmp_path, capsys):
    def fake_download(_request, progress_callback=None):
        progress_callback(DownloadProgress(status="downloading", percent=42.5))
        progress_callback(DownloadProgress(status="finished", message="postprocessing"))
        return DownloadResult(path=tmp_path / "done.mp4")

    monkeypatch.setattr(cli, "download_video", fake_download)

    status = cli.main(["https://youtu.be/core"])

    assert status == 0
    assert capsys.readouterr().out.splitlines() == [
        "downloading: 42.5%",
        "finished: postprocessing",
        f"Saved to: {tmp_path / 'done.mp4'}",
    ]
