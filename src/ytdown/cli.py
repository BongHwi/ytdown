"""Command line interface for ytdown."""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path
from typing import Any

try:
    from ytdown.core import DownloadFormat, DownloadRequest, download_video, fetch_video_info
    from ytdown.errors import YtDownError
except ImportError:  # pragma: no cover - only used while optional workers are incomplete.
    DownloadFormat = None
    DownloadRequest = None
    download_video = None
    fetch_video_info = None
    YtDownError = Exception


def main(argv: list[str] | None = None) -> int:
    """Run the ytdown CLI."""

    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
        if args.info:
            return _print_info(args.url, args.verbose)
        return _download(args.url, args.format, args.output, args.verbose)
    except SystemExit as exc:
        return int(exc.code or 0)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ytdown")
    parser.add_argument("url", metavar="URL")
    parser.add_argument(
        "-f",
        "--format",
        choices=("mp4", "mp3", "wav"),
        default="mp4",
        help="download format",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path.cwd(),
        metavar="DIR",
        help="output directory",
    )
    parser.add_argument("--info", action="store_true", help="show video info without downloading")
    parser.add_argument("--verbose", action="store_true", help="include traceback for errors")
    return parser


def _print_info(url: str, verbose: bool) -> int:
    try:
        info = _require(fetch_video_info, "fetch_video_info")(url)
    except YtDownError as exc:
        return _print_error(exc, verbose)

    print(f"Title: {_field(info, 'title')}")
    duration = _field(info, "duration")
    if duration:
        print(f"Duration: {duration}")
    print(f"URL: {_field(info, 'webpage_url', _field(info, 'url', url))}")
    thumbnail = _field(info, "thumbnail_url", _field(info, "thumbnail"))
    if thumbnail:
        print(f"Thumbnail: {thumbnail}")
    return 0


def _download(url: str, format_name: str, output_dir: Path, verbose: bool) -> int:
    try:
        request = _require(DownloadRequest, "DownloadRequest")(
            url=url,
            format=_format_for(format_name),
            output_dir=output_dir,
        )
        saved_path = _require(download_video, "download_video")(
            request,
            progress_callback=_print_progress,
        )
    except YtDownError as exc:
        return _print_error(exc, verbose)

    print(f"Saved to: {_saved_path(saved_path)}")
    return 0


def _format_for(format_name: str) -> Any:
    return getattr(_require(DownloadFormat, "DownloadFormat"), format_name.upper())


def _print_progress(progress: Any) -> None:
    if isinstance(progress, str):
        print(progress)
        return
    if isinstance(progress, dict):
        print(_format_progress_dict(progress))
        return
    status = getattr(progress, "status", None)
    percent = getattr(progress, "percent", None)
    message = getattr(progress, "message", None)
    if status and percent is not None:
        print(f"{status}: {_format_percent(percent)}")
        return
    if status and message:
        print(f"{status}: {message}")
        return
    if message:
        print(str(message))
        return
    if status:
        print(str(status))
        return
    print(str(progress))


def _format_progress_dict(progress: dict[str, Any]) -> str:
    status = progress.get("status")
    percent = progress.get("percent") or progress.get("percentage")
    if percent is not None and status:
        return f"{status}: {_format_percent(percent)}"
    if percent is not None:
        return _format_percent(percent)
    if status:
        return str(status)
    return str(progress)


def _format_percent(percent: Any) -> str:
    if isinstance(percent, float) and percent.is_integer():
        percent = int(percent)
    return f"{percent}%"


def _saved_path(result: Any) -> Any:
    if isinstance(result, dict):
        return result.get("saved_path") or result.get("path") or result.get("filepath") or result
    path = getattr(result, "path", None)
    if path is not None:
        return path
    return result


def _field(info: Any, name: str, default: Any = None) -> Any:
    if isinstance(info, dict):
        return info.get(name, default)
    return getattr(info, name, default)


def _require(value: Any, name: str) -> Any:
    if value is None:
        raise RuntimeError(f"Core API is unavailable: {name}")
    return value


def _print_error(exc: BaseException, verbose: bool) -> int:
    if verbose:
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=sys.stderr)
    else:
        print(f"Error: {exc}", file=sys.stderr)
    return 1
