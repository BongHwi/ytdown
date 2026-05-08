"""PySide6 GUI for ytdown."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import (
    QByteArray,
    QObject,
    QUrl,
    QSettings,
    Qt,
    QThread,
    Signal,
    Slot,
)
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QRadioButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class UrlLineEdit(QLineEdit):
    """Line edit that accepts pasted text plus dropped URLs or plain text."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setPlaceholderText("Paste a video URL")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasUrls() or mime.hasText():
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasUrls():
            self.setText(mime.urls()[0].toString())
            event.acceptProposedAction()
            return
        if mime.hasText():
            self.setText(mime.text().strip())
            event.acceptProposedAction()
            return
        super().dropEvent(event)


class MetadataWorker(QObject):
    """Fetch video metadata off the GUI thread."""

    finished = Signal(object)
    error = Signal(str)

    def __init__(self, url: str) -> None:
        super().__init__()
        self._url = url

    @Slot()
    def run(self) -> None:
        try:
            fetch_video_info = _load_core_symbol("fetch_video_info")
            self.finished.emit(fetch_video_info(self._url))
        except Exception as exc:  # noqa: BLE001 - displayed as friendly GUI text.
            self.error.emit(_friendly_error(exc))


class DownloadWorker(QObject):
    """Download one video off the GUI thread."""

    progress = Signal(object)
    finished = Signal(object)
    error = Signal(str)

    def __init__(self, url: str, format_value: str, output_dir: Path) -> None:
        super().__init__()
        self._url = url
        self._format_value = format_value
        self._output_dir = output_dir
        self._cancel_requested = False

    def cancel(self) -> None:
        self._cancel_requested = True

    @Slot()
    def run(self) -> None:
        try:
            DownloadRequest = _load_core_symbol("DownloadRequest")
            download_video = _load_core_symbol("download_video")
            request = DownloadRequest(
                url=self._url,
                format=_download_format_from_value(self._format_value),
                output_dir=self._output_dir,
            )
            result = download_video(request, progress_callback=self._progress_callback)
            self.finished.emit(result)
        except Exception as exc:  # noqa: BLE001 - displayed as friendly GUI text.
            self.error.emit(_friendly_error(exc))

    def _progress_callback(self, progress: Any) -> None:
        if self._cancel_requested:
            raise _download_cancelled_error()("Download cancelled.")
        self.progress.emit(progress)


class MainWindow(QMainWindow):
    """Focused single-video downloader window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ytdown")
        self.resize(760, 520)

        self._settings = QSettings("ytdown", "ytdown")
        self._metadata_thread: Optional[QThread] = None
        self._metadata_worker: Optional[MetadataWorker] = None
        self._download_thread: Optional[QThread] = None
        self._download_worker: Optional[DownloadWorker] = None
        self._thumbnail_manager = QNetworkAccessManager(self)
        self._thumbnail_reply: Optional[QNetworkReply] = None
        self._current_info: Any = None

        self._build_ui()
        self._load_settings()
        self._connect_signals()

    def _build_ui(self) -> None:
        root = QWidget(self)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        url_row = QHBoxLayout()
        self.url_edit = UrlLineEdit()
        self.preview_button = QPushButton("Preview")
        url_row.addWidget(self.url_edit, 1)
        url_row.addWidget(self.preview_button)
        layout.addLayout(url_row)

        self.preview_frame = QFrame()
        self.preview_frame.setFrameShape(QFrame.Shape.StyledPanel)
        preview_layout = QHBoxLayout(self.preview_frame)
        preview_layout.setSpacing(14)

        self.thumbnail_label = QLabel("No preview")
        self.thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail_label.setMinimumSize(180, 104)
        self.thumbnail_label.setMaximumSize(220, 140)
        self.thumbnail_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.thumbnail_label.setWordWrap(True)

        preview_text_layout = QVBoxLayout()
        self.title_label = QLabel("Paste a URL, then preview or download.")
        self.title_label.setWordWrap(True)
        self.duration_label = QLabel("")
        self.thumbnail_url_label = QLabel("")
        self.thumbnail_url_label.setWordWrap(True)
        self.thumbnail_url_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        preview_text_layout.addWidget(self.title_label)
        preview_text_layout.addWidget(self.duration_label)
        preview_text_layout.addWidget(self.thumbnail_url_label)
        preview_text_layout.addStretch(1)

        preview_layout.addWidget(self.thumbnail_label)
        preview_layout.addLayout(preview_text_layout, 1)
        layout.addWidget(self.preview_frame)

        format_group = QGroupBox("Format")
        format_row = QHBoxLayout(format_group)
        self.format_buttons = QButtonGroup(self)
        self.mp4_button = QRadioButton("MP4")
        self.mp3_button = QRadioButton("MP3")
        self.wav_button = QRadioButton("WAV")
        for button, value in (
            (self.mp4_button, "mp4"),
            (self.mp3_button, "mp3"),
            (self.wav_button, "wav"),
        ):
            self.format_buttons.addButton(button)
            button.setProperty("format_value", value)
            format_row.addWidget(button)
        format_row.addStretch(1)
        self.mp4_button.setChecked(True)
        layout.addWidget(format_group)

        output_group = QGroupBox("Output")
        output_layout = QFormLayout(output_group)
        output_row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setReadOnly(True)
        self.browse_button = QPushButton("Choose...")
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(self.browse_button)
        output_layout.addRow("Folder", output_row)
        layout.addWidget(output_group)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label = QLabel("Ready")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status_label)

        action_row = QHBoxLayout()
        action_row.addStretch(1)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.download_button = QPushButton("Download")
        self.download_button.setDefault(True)
        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.download_button)
        layout.addLayout(action_row)

        self.setCentralWidget(root)

    def _connect_signals(self) -> None:
        self.preview_button.clicked.connect(self.fetch_preview)
        self.download_button.clicked.connect(self.start_download)
        self.cancel_button.clicked.connect(self.cancel_download)
        self.browse_button.clicked.connect(self.choose_output_folder)
        self.url_edit.returnPressed.connect(self.fetch_preview)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if _has_running_workers(self):
            QMessageBox.information(
                self,
                "Download in progress",
                "Please wait for the current operation to finish before closing.",
            )
            event.ignore()
            return
        event.accept()

    def _load_settings(self) -> None:
        folder = self._settings.value("output_dir", str(Path.home() / "Downloads"))
        self.output_edit.setText(str(folder))

    @Slot()
    def choose_output_folder(self) -> None:
        current = self.output_edit.text() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Choose output folder", current)
        if not folder:
            return
        self.output_edit.setText(folder)
        self._settings.setValue("output_dir", folder)

    @Slot()
    def fetch_preview(self) -> None:
        url = self._url()
        if not url:
            self._show_error("Paste a video URL first.")
            return
        if self._metadata_thread is not None:
            return

        self.status_label.setText("Fetching preview...")
        self.preview_button.setEnabled(False)
        self._metadata_thread = QThread(self)
        self._metadata_worker = MetadataWorker(url)
        self._metadata_worker.moveToThread(self._metadata_thread)
        self._metadata_thread.started.connect(self._metadata_worker.run)
        self._metadata_worker.finished.connect(self._on_metadata_finished)
        self._metadata_worker.error.connect(self._on_metadata_error)
        self._metadata_worker.finished.connect(self._cleanup_metadata_worker)
        self._metadata_worker.error.connect(self._cleanup_metadata_worker)
        self._metadata_thread.start()

    @Slot()
    def start_download(self) -> None:
        url = self._url()
        if not url:
            self._show_error("Paste a video URL first.")
            return
        if self._download_thread is not None:
            return

        output_dir = Path(self.output_edit.text()).expanduser()
        if not output_dir.exists() or not output_dir.is_dir():
            self._show_error("Choose an existing output folder.")
            return

        self._settings.setValue("output_dir", str(output_dir))
        self._set_running(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Starting download...")

        self._download_thread = QThread(self)
        self._download_worker = DownloadWorker(url, self._selected_format(), output_dir)
        self._download_worker.moveToThread(self._download_thread)
        self._download_thread.started.connect(self._download_worker.run)
        self._download_worker.progress.connect(self._on_download_progress)
        self._download_worker.finished.connect(self._on_download_finished)
        self._download_worker.error.connect(self._on_download_error)
        self._download_worker.finished.connect(self._cleanup_download_worker)
        self._download_worker.error.connect(self._cleanup_download_worker)
        self._download_thread.start()

    @Slot()
    def cancel_download(self) -> None:
        if self._download_worker is not None:
            self._download_worker.cancel()
            self.status_label.setText("Cancelling...")

    @Slot(object)
    def _on_metadata_finished(self, info: Any) -> None:
        self._current_info = info
        title = getattr(info, "title", None) or "Untitled video"
        duration = _format_duration(getattr(info, "duration", None))
        thumbnail_url = getattr(info, "thumbnail_url", None) or ""
        webpage_url = getattr(info, "webpage_url", None) or self._url()

        self.title_label.setText(title)
        self.duration_label.setText(f"Duration: {duration}" if duration else "")
        self.thumbnail_url_label.setText(thumbnail_url or webpage_url)
        self.status_label.setText("Preview ready")
        self._load_thumbnail(thumbnail_url)

    @Slot(str)
    def _on_metadata_error(self, message: str) -> None:
        self.status_label.setText("Preview failed")
        self._show_error(message)

    @Slot(object)
    def _on_download_progress(self, progress: Any) -> None:
        percent = getattr(progress, "percent", None)
        if isinstance(percent, (int, float)):
            self.progress_bar.setValue(max(0, min(100, int(percent))))
        status = getattr(progress, "status", None)
        message = getattr(progress, "message", None)
        self.status_label.setText(str(message or status or "Downloading..."))

    @Slot(object)
    def _on_download_finished(self, result: Any) -> None:
        self.progress_bar.setValue(100)
        if result:
            self.status_label.setText(f"Done: {_result_path_text(result)}")
        else:
            self.status_label.setText("Download complete")
        QMessageBox.information(self, "Download complete", self.status_label.text())

    @Slot(str)
    def _on_download_error(self, message: str) -> None:
        self.status_label.setText("Download failed")
        self._show_error(message)

    @Slot()
    def _cleanup_metadata_worker(self) -> None:
        if self._metadata_thread is not None:
            self._metadata_thread.quit()
            self._metadata_thread.wait()
            self._metadata_thread.deleteLater()
        if self._metadata_worker is not None:
            self._metadata_worker.deleteLater()
        self._metadata_thread = None
        self._metadata_worker = None
        self.preview_button.setEnabled(True)

    @Slot()
    def _cleanup_download_worker(self) -> None:
        if self._download_thread is not None:
            self._download_thread.quit()
            self._download_thread.wait()
            self._download_thread.deleteLater()
        if self._download_worker is not None:
            self._download_worker.deleteLater()
        self._download_thread = None
        self._download_worker = None
        self._set_running(False)

    def _load_thumbnail(self, thumbnail_url: str) -> None:
        if self._thumbnail_reply is not None:
            self._thumbnail_reply.abort()
            self._thumbnail_reply.deleteLater()
            self._thumbnail_reply = None
        if not thumbnail_url:
            self.thumbnail_label.setText("No thumbnail")
            self.thumbnail_label.setPixmap(QPixmap())
            return

        self.thumbnail_label.setText("Loading thumbnail...")
        request = QNetworkRequest(QUrl(thumbnail_url))
        self._thumbnail_reply = self._thumbnail_manager.get(request)
        self._thumbnail_reply.finished.connect(self._on_thumbnail_finished)

    @Slot()
    def _on_thumbnail_finished(self) -> None:
        reply = self._thumbnail_reply
        self._thumbnail_reply = None
        if reply is None:
            return
        data = reply.readAll()
        reply.deleteLater()

        pixmap = QPixmap()
        if _reply_ok(reply) and pixmap.loadFromData(QByteArray(data)):
            scaled = pixmap.scaled(
                self.thumbnail_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.thumbnail_label.setPixmap(scaled)
            self.thumbnail_label.setText("")
            return
        self.thumbnail_label.setPixmap(QPixmap())
        self.thumbnail_label.setText("Thumbnail unavailable")

    def _selected_format(self) -> str:
        button = self.format_buttons.checkedButton()
        return str(button.property("format_value") if button is not None else "mp4")

    def _set_running(self, running: bool) -> None:
        self.download_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)
        self.preview_button.setEnabled(not running and self._metadata_thread is None)
        self.url_edit.setEnabled(not running)
        self.browse_button.setEnabled(not running)
        for button in self.format_buttons.buttons():
            button.setEnabled(not running)

    def _url(self) -> str:
        return self.url_edit.text().strip()

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "ytdown", message)


def _load_core_symbol(name: str) -> Any:
    try:
        module = __import__("ytdown.core", fromlist=[name])
        return getattr(module, name)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "The downloader core is not available yet. Please try again after the "
            "application finishes installing or updating."
        ) from exc


def _download_format_from_value(value: str) -> Any:
    DownloadFormat = _load_core_symbol("DownloadFormat")
    try:
        return DownloadFormat(value)
    except Exception:
        return getattr(DownloadFormat, value.upper())


def _download_cancelled_error() -> Any:
    return _load_core_symbol("DownloadCancelledError")


def _friendly_error(exc: Exception) -> str:
    message = str(exc).strip()
    if message:
        return message
    return exc.__class__.__name__


def _has_running_workers(window: Any) -> bool:
    return bool(
        getattr(window, "_metadata_thread", None) is not None
        or getattr(window, "_download_thread", None) is not None
    )


def _result_path_text(result: Any) -> str:
    path = getattr(result, "path", None)
    if path is not None:
        return str(path)
    if isinstance(result, dict):
        for key in ("path", "saved_path", "filepath"):
            value = result.get(key)
            if value:
                return str(value)
    return str(result)


def _format_duration(duration: Any) -> str:
    if duration is None:
        return ""
    try:
        total_seconds = int(duration)
    except (TypeError, ValueError):
        return str(duration)

    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def _reply_ok(reply: QNetworkReply) -> bool:
    return reply.error() == QNetworkReply.NetworkError.NoError


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
