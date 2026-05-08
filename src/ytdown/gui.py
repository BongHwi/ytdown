"""PySide6 GUI for ytdown."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import (
    QByteArray,
    QObject,
    QUrl,
    QSettings,
    QSignalBlocker,
    Qt,
    QThread,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QKeySequence,
    QPalette,
    QPixmap,
)
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


APPEARANCE_LABELS = {
    "system": "System",
    "light": "Light",
    "dark": "Dark",
}


LIGHT_STYLE = """
QMainWindow {
    background: #f5f5f7;
}
QWidget#appRoot {
    background: #f5f5f7;
    color: #1d1d1f;
    font-family: ".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", Arial;
    font-size: 13px;
}
QLabel#titleLabel {
    color: #1d1d1f;
    font-size: 28px;
    font-weight: 700;
}
QLabel#captionLabel {
    color: #6e6e73;
    font-size: 12px;
}
QLabel#sectionLabel {
    color: #6e6e73;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0;
}
QFrame#urlPanel,
QFrame#previewCard,
QFrame#formatPanel,
QFrame#outputPanel,
QFrame#footerBar {
    background: #ffffff;
    border: 1px solid #d9d9df;
    border-radius: 14px;
}
QLineEdit#urlEdit {
    background: #f8f8fa;
    border: 1px solid #d1d1d6;
    border-radius: 10px;
    color: #1d1d1f;
    font-size: 14px;
    padding: 10px 12px;
    selection-background-color: #007aff;
}
QLineEdit#urlEdit:focus {
    border: 2px solid #007aff;
    padding: 9px 11px;
}
QLineEdit#outputEdit {
    background: transparent;
    border: none;
    color: #3a3a3c;
    font-size: 13px;
}
QLabel#thumbnailLabel {
    background: #f2f2f7;
    border: 1px solid #e3e3e8;
    border-radius: 12px;
    color: #8e8e93;
}
QLabel#videoTitleLabel {
    color: #1d1d1f;
    font-size: 17px;
    font-weight: 650;
}
QLabel#metaLabel,
QLabel#thumbnailUrlLabel,
QLabel#statusLabel {
    color: #6e6e73;
    font-size: 12px;
}
QPushButton {
    border: 1px solid #c7c7cc;
    border-radius: 9px;
    color: #1d1d1f;
    background: #ffffff;
    padding: 8px 13px;
    min-height: 18px;
}
QPushButton:hover {
    background: #f2f2f7;
}
QPushButton:pressed {
    background: #e5e5ea;
}
QPushButton:disabled {
    color: #a1a1a6;
    background: #f5f5f7;
    border-color: #e5e5ea;
}
QPushButton#primaryButton {
    background: #007aff;
    border-color: #007aff;
    color: #ffffff;
    font-weight: 650;
    padding-left: 18px;
    padding-right: 18px;
}
QPushButton#primaryButton:hover {
    background: #0a84ff;
}
QPushButton#primaryButton:pressed {
    background: #0067d8;
}
QPushButton#primaryButton:disabled {
    background: #b9d7ff;
    border-color: #b9d7ff;
    color: #f6f9ff;
}
QPushButton#secondaryButton {
    background: #f9f9fb;
}
QPushButton#formatButton {
    border: 1px solid #d1d1d6;
    border-radius: 9px;
    background: #ffffff;
    padding: 8px 18px;
    color: #3a3a3c;
}
QPushButton#formatButton:checked {
    background: #e8f1ff;
    border-color: #83b7ff;
    color: #0057c2;
    font-weight: 650;
}
QPushButton#formatButton:hover {
    background: #f6f9ff;
}
QComboBox#appearanceCombo {
    background: #ffffff;
    border: 1px solid #d1d1d6;
    border-radius: 9px;
    color: #1d1d1f;
    padding: 6px 28px 6px 10px;
    min-height: 22px;
}
QComboBox#appearanceCombo:hover {
    background: #f8f8fa;
}
QComboBox#appearanceCombo::drop-down {
    border: none;
    width: 22px;
}
QComboBox#appearanceCombo QAbstractItemView {
    background: #ffffff;
    border: 1px solid #d1d1d6;
    color: #1d1d1f;
    selection-background-color: #e8f1ff;
    selection-color: #0057c2;
}
QProgressBar {
    background: #e5e5ea;
    border: none;
    border-radius: 3px;
    height: 6px;
    max-height: 6px;
    text-align: center;
}
QProgressBar::chunk {
    background: #007aff;
    border-radius: 3px;
}
"""


DARK_STYLE = """
QMainWindow {
    background: #1c1c1e;
}
QWidget#appRoot {
    background: #1c1c1e;
    color: #f5f5f7;
    font-family: ".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", Arial;
    font-size: 13px;
}
QLabel#titleLabel {
    color: #f5f5f7;
    font-size: 28px;
    font-weight: 700;
}
QLabel#captionLabel {
    color: #a1a1a6;
    font-size: 12px;
}
QLabel#sectionLabel {
    color: #a1a1a6;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0;
}
QFrame#urlPanel,
QFrame#previewCard,
QFrame#formatPanel,
QFrame#outputPanel,
QFrame#footerBar {
    background: #2c2c2e;
    border: 1px solid #3a3a3c;
    border-radius: 14px;
}
QLineEdit#urlEdit {
    background: #242426;
    border: 1px solid #48484a;
    border-radius: 10px;
    color: #f5f5f7;
    font-size: 14px;
    padding: 10px 12px;
    selection-background-color: #0a84ff;
}
QLineEdit#urlEdit:focus {
    border: 2px solid #0a84ff;
    padding: 9px 11px;
}
QLineEdit#outputEdit {
    background: transparent;
    border: none;
    color: #d1d1d6;
    font-size: 13px;
}
QLabel#thumbnailLabel {
    background: #242426;
    border: 1px solid #3a3a3c;
    border-radius: 12px;
    color: #8e8e93;
}
QLabel#videoTitleLabel {
    color: #f5f5f7;
    font-size: 17px;
    font-weight: 650;
}
QLabel#metaLabel,
QLabel#thumbnailUrlLabel,
QLabel#statusLabel {
    color: #a1a1a6;
    font-size: 12px;
}
QPushButton {
    border: 1px solid #545458;
    border-radius: 9px;
    color: #f5f5f7;
    background: #3a3a3c;
    padding: 8px 13px;
    min-height: 18px;
}
QPushButton:hover {
    background: #48484a;
}
QPushButton:pressed {
    background: #545458;
}
QPushButton:disabled {
    color: #6e6e73;
    background: #2c2c2e;
    border-color: #3a3a3c;
}
QPushButton#primaryButton {
    background: #0a84ff;
    border-color: #0a84ff;
    color: #ffffff;
    font-weight: 650;
    padding-left: 18px;
    padding-right: 18px;
}
QPushButton#primaryButton:hover {
    background: #2997ff;
}
QPushButton#primaryButton:pressed {
    background: #0071e3;
}
QPushButton#primaryButton:disabled {
    background: #24547f;
    border-color: #24547f;
    color: #9bbfe3;
}
QPushButton#secondaryButton {
    background: #343436;
}
QPushButton#formatButton {
    border: 1px solid #545458;
    border-radius: 9px;
    background: #343436;
    padding: 8px 18px;
    color: #d1d1d6;
}
QPushButton#formatButton:checked {
    background: #0f355f;
    border-color: #0a84ff;
    color: #d6eaff;
    font-weight: 650;
}
QPushButton#formatButton:hover {
    background: #404044;
}
QComboBox#appearanceCombo {
    background: #2c2c2e;
    border: 1px solid #545458;
    border-radius: 9px;
    color: #f5f5f7;
    padding: 6px 28px 6px 10px;
    min-height: 22px;
}
QComboBox#appearanceCombo:hover {
    background: #343436;
}
QComboBox#appearanceCombo::drop-down {
    border: none;
    width: 22px;
}
QComboBox#appearanceCombo QAbstractItemView {
    background: #2c2c2e;
    border: 1px solid #545458;
    color: #f5f5f7;
    selection-background-color: #0f355f;
    selection-color: #d6eaff;
}
QProgressBar {
    background: #3a3a3c;
    border: none;
    border-radius: 3px;
    height: 6px;
    max-height: 6px;
    text-align: center;
}
QProgressBar::chunk {
    background: #0a84ff;
    border-radius: 3px;
}
"""


MACOS_STYLE = LIGHT_STYLE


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
        self.resize(820, 560)
        self.setMinimumSize(760, 560)

        self._settings = QSettings("ytdown", "ytdown")
        self._metadata_thread: Optional[QThread] = None
        self._metadata_worker: Optional[MetadataWorker] = None
        self._download_thread: Optional[QThread] = None
        self._download_worker: Optional[DownloadWorker] = None
        self._thumbnail_manager = QNetworkAccessManager(self)
        self._thumbnail_reply: Optional[QNetworkReply] = None
        self._current_info: Any = None
        self._shortcut_actions: dict[str, QAction] = {}
        self._appearance_mode = "system"

        self._build_ui()
        self._load_settings()
        self._connect_signals()
        self._install_shortcuts()
        self._apply_appearance()

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("appRoot")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        title = QLabel("ytdown")
        title.setObjectName("titleLabel")
        title.setFont(QFont(title.font().family(), 28, QFont.Weight.Bold))
        self.header_status_label = QLabel("Ready")
        self.header_status_label.setObjectName("captionLabel")
        self.header_status_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.appearance_combo = QComboBox()
        self.appearance_combo.setObjectName("appearanceCombo")
        self.appearance_combo.setMinimumWidth(112)
        self.appearance_combo.setToolTip("Appearance")
        for value, label in APPEARANCE_LABELS.items():
            self.appearance_combo.addItem(label, value)
        header_row.addWidget(title)
        header_row.addStretch(1)
        header_row.addWidget(self.header_status_label)
        header_row.addWidget(self.appearance_combo)
        layout.addLayout(header_row)

        url_panel = QFrame()
        url_panel.setObjectName("urlPanel")
        url_layout = QVBoxLayout(url_panel)
        url_layout.setContentsMargins(16, 14, 16, 16)
        url_layout.setSpacing(10)

        url_label = QLabel("URL")
        url_label.setObjectName("sectionLabel")
        url_layout.addWidget(url_label)

        url_row = QHBoxLayout()
        url_row.setSpacing(10)
        self.url_edit = UrlLineEdit()
        self.url_edit.setObjectName("urlEdit")
        self.url_edit.setMinimumHeight(42)
        self.url_edit.setPlaceholderText("YouTube URL")
        self.preview_button = QPushButton("Preview")
        self.preview_button.setObjectName("secondaryButton")
        self.preview_button.setMinimumHeight(40)
        url_row.addWidget(self.url_edit, 1)
        url_row.addWidget(self.preview_button)
        url_layout.addLayout(url_row)
        layout.addWidget(url_panel)

        self.preview_frame = QFrame()
        self.preview_frame.setObjectName("previewCard")
        self.preview_frame.setMinimumHeight(154)
        preview_layout = QHBoxLayout(self.preview_frame)
        preview_layout.setContentsMargins(16, 16, 16, 16)
        preview_layout.setSpacing(16)

        self.thumbnail_label = QLabel("No preview")
        self.thumbnail_label.setObjectName("thumbnailLabel")
        self.thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail_label.setMinimumSize(214, 120)
        self.thumbnail_label.setMaximumSize(214, 120)
        self.thumbnail_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.thumbnail_label.setWordWrap(True)

        preview_text_layout = QVBoxLayout()
        preview_text_layout.setSpacing(6)
        self.title_label = QLabel("Paste a URL, then preview or download.")
        self.title_label.setObjectName("videoTitleLabel")
        self.title_label.setWordWrap(True)
        self.duration_label = QLabel("")
        self.duration_label.setObjectName("metaLabel")
        self.thumbnail_url_label = QLabel("")
        self.thumbnail_url_label.setObjectName("thumbnailUrlLabel")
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

        controls_row = QHBoxLayout()
        controls_row.setSpacing(14)

        format_group = QFrame()
        format_group.setObjectName("formatPanel")
        format_layout = QVBoxLayout(format_group)
        format_layout.setContentsMargins(16, 14, 16, 16)
        format_layout.setSpacing(10)
        format_label = QLabel("FORMAT")
        format_label.setObjectName("sectionLabel")
        format_layout.addWidget(format_label)
        format_row = QHBoxLayout()
        format_row.setSpacing(8)
        self.format_buttons = QButtonGroup(self)
        self.mp4_button = QPushButton("MP4")
        self.mp3_button = QPushButton("MP3")
        self.wav_button = QPushButton("WAV")
        for button, value in (
            (self.mp4_button, "mp4"),
            (self.mp3_button, "mp3"),
            (self.wav_button, "wav"),
        ):
            button.setObjectName("formatButton")
            button.setCheckable(True)
            self.format_buttons.addButton(button)
            button.setProperty("format_value", value)
            format_row.addWidget(button)
        self.mp4_button.setChecked(True)
        format_layout.addLayout(format_row)
        controls_row.addWidget(format_group, 0)

        output_group = QFrame()
        output_group.setObjectName("outputPanel")
        output_layout = QVBoxLayout(output_group)
        output_layout.setContentsMargins(16, 14, 16, 16)
        output_layout.setSpacing(10)
        output_label = QLabel("FOLDER")
        output_label.setObjectName("sectionLabel")
        output_layout.addWidget(output_label)
        output_row = QHBoxLayout()
        output_row.setSpacing(10)
        self.output_edit = QLineEdit()
        self.output_edit.setObjectName("outputEdit")
        self.output_edit.setReadOnly(True)
        self.browse_button = QPushButton("Choose...")
        self.browse_button.setObjectName("secondaryButton")
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(self.browse_button)
        output_layout.addLayout(output_row)
        controls_row.addWidget(output_group, 1)
        layout.addLayout(controls_row)

        layout.addStretch(1)

        footer = QFrame()
        footer.setObjectName("footerBar")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(16, 14, 16, 14)
        footer_layout.setSpacing(10)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(18)
        footer_layout.addWidget(self.progress_bar)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        action_row.addWidget(self.status_label, 1)
        self.quit_button = QPushButton("Quit")
        self.quit_button.setObjectName("secondaryButton")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.setEnabled(False)
        self.download_button = QPushButton("Download")
        self.download_button.setObjectName("primaryButton")
        self.download_button.setDefault(True)
        self.download_button.setMinimumHeight(40)
        action_row.addWidget(self.quit_button)
        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.download_button)
        footer_layout.addLayout(action_row)
        layout.addWidget(footer)

        self.setCentralWidget(root)

    def _connect_signals(self) -> None:
        self.preview_button.clicked.connect(self.fetch_preview)
        self.download_button.clicked.connect(self.start_download)
        self.quit_button.clicked.connect(self.close)
        self.cancel_button.clicked.connect(self.cancel_download)
        self.browse_button.clicked.connect(self.choose_output_folder)
        self.url_edit.returnPressed.connect(self.fetch_preview)
        self.appearance_combo.currentIndexChanged.connect(self._on_appearance_changed)

    def _install_shortcuts(self) -> None:
        actions = {
            "download": ("Download", self.start_download),
            "choose_folder": ("Choose Folder", self.choose_output_folder),
            "focus_url": ("Focus URL", self._focus_url_field),
            "preview": ("Preview", self.fetch_preview),
            "quit": ("Quit", self.close),
            "cancel": ("Cancel", self.cancel_download),
        }
        specs = _shortcut_specs()
        for name, (label, callback) in actions.items():
            action = QAction(label, self)
            action.setObjectName(f"shortcut.{name}")
            action.setShortcut(QKeySequence(specs[name]))
            action.triggered.connect(callback)
            self.addAction(action)
            self._shortcut_actions[name] = action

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
        mode = self._settings.value("appearance_mode", "system")
        self._set_appearance_mode(str(mode), persist=False)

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

        self._set_status("Fetching preview...")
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
        self._set_status("Starting download...")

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
            self._set_status("Cancelling...")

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
        self._set_status("Preview ready")
        self._load_thumbnail(thumbnail_url)

    @Slot(str)
    def _on_metadata_error(self, message: str) -> None:
        self._set_status("Preview failed")
        self._show_error(message)

    @Slot(object)
    def _on_download_progress(self, progress: Any) -> None:
        percent = getattr(progress, "percent", None)
        if isinstance(percent, (int, float)):
            self.progress_bar.setValue(max(0, min(100, int(percent))))
        status = getattr(progress, "status", None)
        message = getattr(progress, "message", None)
        self._set_status(str(message or status or "Downloading..."))

    @Slot(object)
    def _on_download_finished(self, result: Any) -> None:
        self.progress_bar.setValue(100)
        if result:
            self._set_status(f"Done: {_result_path_text(result)}")
        else:
            self._set_status("Download complete")
        QMessageBox.information(self, "Download complete", self.status_label.text())

    @Slot(str)
    def _on_download_error(self, message: str) -> None:
        self._set_status("Download failed")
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
        self.quit_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)
        self.preview_button.setEnabled(not running and self._metadata_thread is None)
        self.url_edit.setEnabled(not running)
        self.browse_button.setEnabled(not running)
        self.appearance_combo.setEnabled(not running)
        for button in self.format_buttons.buttons():
            button.setEnabled(not running)

    @Slot()
    def _on_appearance_changed(self) -> None:
        mode = self.appearance_combo.currentData()
        self._set_appearance_mode(str(mode or "system"))

    def _set_appearance_mode(self, mode: str, *, persist: bool = True) -> None:
        self._appearance_mode = _normalise_appearance_mode(mode)
        index = self.appearance_combo.findData(self._appearance_mode)
        if index >= 0 and self.appearance_combo.currentIndex() != index:
            with QSignalBlocker(self.appearance_combo):
                self.appearance_combo.setCurrentIndex(index)
        if persist:
            self._settings.setValue("appearance_mode", self._appearance_mode)
        self._apply_appearance()

    def _apply_appearance(self) -> None:
        _apply_macos_window_style(self, self._appearance_mode)

    @Slot()
    def _focus_url_field(self) -> None:
        if self.url_edit.isEnabled():
            self.url_edit.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.url_edit.selectAll()

    def _url(self) -> str:
        return self.url_edit.text().strip()

    def _set_status(self, message: str) -> None:
        self.status_label.setText(message)
        self.header_status_label.setText(message)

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


def _shortcut_specs() -> dict[str, str]:
    return {
        "download": "Ctrl+S",
        "choose_folder": "Ctrl+O",
        "focus_url": "Ctrl+L",
        "preview": "Ctrl+R",
        "quit": "Ctrl+Q",
        "cancel": "Esc",
    }


def _appearance_modes() -> tuple[str, str, str]:
    return ("system", "light", "dark")


def _normalise_appearance_mode(mode: str) -> str:
    normalised = mode.lower().strip()
    if normalised in _appearance_modes():
        return normalised
    return "system"


def _resolved_appearance_mode(mode: str) -> str:
    normalised = _normalise_appearance_mode(mode)
    if normalised == "system":
        return "dark" if _system_prefers_dark() else "light"
    return normalised


def _system_prefers_dark() -> bool:
    app = QApplication.instance()
    if app is None:
        return False
    window_colour = app.palette().color(QPalette.ColorRole.Window)
    return window_colour.lightness() < 128


def _apply_macos_window_style(window: QMainWindow, mode: str = "system") -> None:
    style = DARK_STYLE if _resolved_appearance_mode(mode) == "dark" else LIGHT_STYLE
    window.setStyleSheet(style)
    app = QApplication.instance()
    if app is not None:
        font = QFont(".AppleSystemUIFont")
        font.setPointSize(13)
        app.setFont(font)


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
    app.setApplicationName("ytdown")
    app.setApplicationDisplayName("ytdown")
    app.setOrganizationName("ytdown")
    window = MainWindow()
    _present_main_window(window)
    return app.exec()


def _present_main_window(window: MainWindow) -> None:
    window.show()
    window.raise_()
    window.activateWindow()


if __name__ == "__main__":
    raise SystemExit(main())
