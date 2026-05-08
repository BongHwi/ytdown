import importlib.util
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("PySide6") is None,
    reason="PySide6 is not installed",
)


def test_gui_module_imports_and_exposes_key_classes():
    gui = pytest.importorskip("ytdown.gui")

    assert gui.MainWindow is not None
    assert gui.MetadataWorker is not None
    assert gui.DownloadWorker is not None
    assert callable(gui.main)
    assert isinstance(gui.MACOS_STYLE, str)
    assert "QMainWindow" in gui.MACOS_STYLE
    assert isinstance(gui.LIGHT_STYLE, str)
    assert isinstance(gui.DARK_STYLE, str)
    assert callable(gui._apply_macos_window_style)
    assert callable(gui._appearance_modes)
    assert callable(gui._normalise_appearance_mode)
    assert callable(gui._resolved_appearance_mode)
    assert callable(gui._present_main_window)
    assert callable(gui._shortcut_specs)


def test_gui_formats_download_result_path(tmp_path):
    gui = pytest.importorskip("ytdown.gui")

    assert gui._result_path_text(SimpleNamespace(path=tmp_path / "video.mp4")) == str(
        tmp_path / "video.mp4"
    )


def test_gui_detects_running_workers():
    gui = pytest.importorskip("ytdown.gui")

    assert gui._has_running_workers(
        SimpleNamespace(_metadata_thread=object(), _download_thread=None)
    )
    assert not gui._has_running_workers(
        SimpleNamespace(_metadata_thread=None, _download_thread=None)
    )


def test_download_worker_progress_callback_raises_when_cancelled():
    gui = pytest.importorskip("ytdown.gui")

    worker = gui.DownloadWorker("https://youtu.be/core", "mp4", SimpleNamespace())
    worker.cancel()

    with pytest.raises(Exception, match="cancelled"):
        worker._progress_callback(SimpleNamespace(status="downloading"))


def test_shortcut_specs_cover_basic_macos_actions():
    gui = pytest.importorskip("ytdown.gui")

    specs = gui._shortcut_specs()

    assert specs["download"] == "Ctrl+S"
    assert specs["choose_folder"] == "Ctrl+O"
    assert specs["focus_url"] == "Ctrl+L"
    assert specs["preview"] == "Ctrl+R"
    assert specs["quit"] == "Ctrl+Q"
    assert specs["cancel"] == "Esc"


def test_main_window_has_quit_button_and_shortcut_actions(qt_app):
    gui = pytest.importorskip("ytdown.gui")

    window = gui.MainWindow()

    assert window.quit_button.text() == "Quit"
    shortcuts = {
        action.objectName(): action.shortcut().toString()
        for action in window.actions()
    }
    assert shortcuts["shortcut.download"] == "Ctrl+S"
    assert shortcuts["shortcut.quit"] == "Ctrl+Q"
    window.close()


def test_appearance_helpers_normalise_and_resolve(monkeypatch):
    gui = pytest.importorskip("ytdown.gui")

    assert gui._appearance_modes() == ("system", "light", "dark")
    assert gui._normalise_appearance_mode("dark") == "dark"
    assert gui._normalise_appearance_mode("nonsense") == "system"

    monkeypatch.setattr(gui, "_system_prefers_dark", lambda: True)
    assert gui._resolved_appearance_mode("system") == "dark"
    monkeypatch.setattr(gui, "_system_prefers_dark", lambda: False)
    assert gui._resolved_appearance_mode("system") == "light"
    assert gui._resolved_appearance_mode("dark") == "dark"


def test_main_window_has_persisted_appearance_selector(qt_app, monkeypatch):
    gui = pytest.importorskip("ytdown.gui")

    monkeypatch.setattr(gui, "_system_prefers_dark", lambda: False)
    window = gui.MainWindow()
    previous_mode = window._settings.value("appearance_mode", None)

    try:
        labels = [
            window.appearance_combo.itemText(index)
            for index in range(window.appearance_combo.count())
        ]
        assert labels == ["System", "Light", "Dark"]

        window._set_appearance_mode("dark")

        assert window._appearance_mode == "dark"
        assert window.appearance_combo.currentText() == "Dark"
        assert window._settings.value("appearance_mode") == "dark"
        assert window.styleSheet() == gui.DARK_STYLE
    finally:
        if previous_mode is None:
            window._settings.remove("appearance_mode")
        else:
            window._settings.setValue("appearance_mode", previous_mode)
        window.close()


@pytest.fixture
def qt_app():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    return app
