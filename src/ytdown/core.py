"""Core yt-dlp integration for metadata lookup and downloads."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse
import os
import shutil

import yt_dlp

from ytdown.errors import (
    DownloadCancelledError,
    DownloadFailedError,
    InvalidURLError,
    MetadataFetchError,
    MissingFFmpegError,
    OutputDirectoryError,
    UnsupportedPlaylistError,
)


class DownloadFormat(Enum):
    MP4 = "mp4"
    MP3 = "mp3"
    WAV = "wav"


@dataclass(frozen=True)
class DownloadRequest:
    url: str
    format: DownloadFormat
    output_dir: Path


@dataclass(frozen=True)
class VideoInfo:
    title: str
    duration: int | None
    thumbnail_url: str | None
    webpage_url: str


@dataclass(frozen=True)
class DownloadProgress:
    status: str
    percent: float | None = None
    message: str | None = None


@dataclass(frozen=True)
class DownloadResult:
    path: Path


ProgressCallback = Callable[[DownloadProgress], None]


def validate_single_video_url(url: str) -> str:
    """Validate and normalize a single-video HTTP(S) URL."""
    normalized = url.strip() if isinstance(url, str) else ""
    parsed = urlparse(normalized)

    if not normalized or parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise InvalidURLError("Please enter a valid YouTube video URL.")

    host = parsed.netloc.lower()
    if not (host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")):
        raise InvalidURLError("Please enter a valid YouTube video URL.")

    query = {
        key.lower(): value
        for key, value in parse_qs(parsed.query, keep_blank_values=True).items()
    }
    if "list" in query or "/playlist" in parsed.path.lower():
        raise UnsupportedPlaylistError("Playlists are not supported. Please use a single video URL.")
    if not _looks_like_single_video_url(host, parsed.path, query):
        raise InvalidURLError("Please enter a valid YouTube video URL.")

    return normalized


def require_ffmpeg() -> Path:
    """Return the system ffmpeg path or raise a friendly app error."""
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise MissingFFmpegError("ffmpeg is required for audio downloads but was not found.")
    return Path(ffmpeg_path)


def fetch_video_info(url: str) -> VideoInfo:
    """Fetch metadata for a single YouTube video without downloading it."""
    normalized_url = validate_single_video_url(url)
    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(normalized_url, download=False)
        if not isinstance(info, dict):
            raise TypeError("unexpected metadata returned by yt-dlp")
        return VideoInfo(
            title=str(info.get("title") or "Untitled video"),
            duration=_optional_int(info.get("duration")),
            thumbnail_url=_optional_str(info.get("thumbnail")),
            webpage_url=str(info.get("webpage_url") or normalized_url),
        )
    except Exception as exc:  # yt-dlp raises several exception types.
        raise MetadataFetchError(f"Could not fetch video metadata: {exc}") from exc


def download_video(
    request: DownloadRequest,
    progress_callback: ProgressCallback | None = None,
) -> DownloadResult:
    """Download a single video using yt-dlp and return the resulting file path."""
    normalized_url = validate_single_video_url(request.url)
    output_dir = Path(request.output_dir)
    if not output_dir.exists() or not output_dir.is_dir():
        raise OutputDirectoryError(f"Output directory does not exist: {output_dir}")
    if not os.access(output_dir, os.W_OK):
        raise OutputDirectoryError(f"Output directory is not writable: {output_dir}")

    options = _download_options(request.format, output_dir, progress_callback)
    _emit(progress_callback, DownloadProgress(status="starting", message="Starting download"))

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(normalized_url, download=True)
            result_path = _result_path(info, ydl, request.format)
    except DownloadCancelledError:
        raise
    except Exception as exc:  # yt-dlp raises several exception types.
        raise DownloadFailedError(f"Download failed: {exc}") from exc

    _emit(progress_callback, DownloadProgress(status="finished", percent=100.0))
    return DownloadResult(path=result_path)


def _download_options(
    download_format: DownloadFormat,
    output_dir: Path,
    progress_callback: ProgressCallback | None,
) -> dict[str, Any]:
    outtmpl = str(output_dir / "%(title)s.%(ext)s")
    options: dict[str, Any] = {
        "outtmpl": outtmpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "progress_hooks": [_make_progress_hook(progress_callback)],
    }

    if download_format is DownloadFormat.MP4:
        ffmpeg_path = require_ffmpeg()
        options.update(
            {
                "format": "bestvideo*+bestaudio/best",
                "ffmpeg_location": str(ffmpeg_path),
                "merge_output_format": "mp4",
            }
        )
        return options

    ffmpeg_path = require_ffmpeg()
    options.update(
        {
            "format": "bestaudio/best",
            "ffmpeg_location": str(ffmpeg_path),
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": download_format.value,
                    "preferredquality": "0",
                }
            ],
        }
    )
    return options


def _make_progress_hook(
    progress_callback: ProgressCallback | None,
) -> Callable[[dict[str, Any]], None]:
    def hook(payload: dict[str, Any]) -> None:
        if progress_callback is None:
            return

        status = str(payload.get("status") or "unknown")
        percent = _progress_percent(payload)
        message = _progress_message(payload)
        progress_callback(DownloadProgress(status=status, percent=percent, message=message))

    return hook


def _emit(progress_callback: ProgressCallback | None, progress: DownloadProgress) -> None:
    if progress_callback is not None:
        progress_callback(progress)


def _progress_percent(payload: dict[str, Any]) -> float | None:
    raw_percent = payload.get("_percent")
    if isinstance(raw_percent, str):
        try:
            return float(raw_percent.strip().rstrip("%"))
        except ValueError:
            return None
    if isinstance(raw_percent, (int, float)):
        return float(raw_percent)

    downloaded = payload.get("downloaded_bytes")
    total = payload.get("total_bytes") or payload.get("total_bytes_estimate")
    if isinstance(downloaded, (int, float)) and isinstance(total, (int, float)) and total > 0:
        return min(100.0, max(0.0, downloaded / total * 100))
    return None


def _progress_message(payload: dict[str, Any]) -> str | None:
    for key in ("filename", "tmpfilename"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _result_path(info: dict[str, Any], ydl: Any, download_format: DownloadFormat) -> Path:
    final_filepath = info.get("filepath")
    if final_filepath and Path(final_filepath).suffix.lower() == f".{download_format.value}":
        return Path(final_filepath)

    requested_downloads = info.get("requested_downloads")
    if isinstance(requested_downloads, list) and requested_downloads:
        for requested in requested_downloads:
            filepath = requested.get("filepath")
            if filepath and Path(filepath).suffix.lower() == f".{download_format.value}":
                return Path(filepath)
        filepath = requested_downloads[0].get("filepath")
        if filepath and download_format is DownloadFormat.MP4:
            return Path(filepath)

    filepath = final_filepath or info.get("_filename")
    if filepath:
        path = Path(filepath)
        if download_format is DownloadFormat.MP4:
            return path
        return path.with_suffix(f".{download_format.value}")

    prepared = Path(ydl.prepare_filename(info))
    if download_format is DownloadFormat.MP4:
        return prepared.with_suffix(".mp4")
    return prepared.with_suffix(f".{download_format.value}")


def _looks_like_single_video_url(
    host: str,
    path: str,
    query: dict[str, list[str]],
) -> bool:
    normalized_path = path.rstrip("/")
    if host == "youtu.be":
        return bool(normalized_path.strip("/"))
    if normalized_path == "/watch":
        video_ids = query.get("v") or []
        return any(video_id.strip() for video_id in video_ids)
    if normalized_path.startswith("/shorts/"):
        return bool(normalized_path.removeprefix("/shorts/").strip("/"))
    if normalized_path.startswith("/embed/"):
        return bool(normalized_path.removeprefix("/embed/").strip("/"))
    if normalized_path.startswith("/live/"):
        return bool(normalized_path.removeprefix("/live/").strip("/"))
    return False


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)
