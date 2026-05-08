"""Application-level exceptions for ytdown."""


class YtDownError(Exception):
    """Base class for expected ytdown errors."""


class InvalidURLError(YtDownError):
    """Raised when a URL is missing or not supported."""


class UnsupportedPlaylistError(YtDownError):
    """Raised when a playlist URL is supplied."""


class MissingFFmpegError(YtDownError):
    """Raised when ffmpeg is required but cannot be found."""


class OutputDirectoryError(YtDownError):
    """Raised when the output directory cannot be used."""


class MetadataFetchError(YtDownError):
    """Raised when video metadata cannot be fetched."""


class DownloadFailedError(YtDownError):
    """Raised when a download fails."""


class DownloadCancelledError(YtDownError):
    """Raised when the user cancels an active download."""
