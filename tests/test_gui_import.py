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
