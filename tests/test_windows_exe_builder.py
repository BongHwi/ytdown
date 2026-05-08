import importlib.util
from pathlib import Path


def load_builder():
    path = Path("scripts/build_windows_exe.py")
    spec = importlib.util.spec_from_file_location("build_windows_exe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pyinstaller_command_builds_onefile_windowed_exe():
    builder = load_builder()

    command = builder.build_pyinstaller_command(
        project_root=Path("C:/project/ytdown"),
        python_executable=Path("C:/Python312/python.exe"),
        launcher_path=Path("C:/project/ytdown/build/windows/ytdown_gui.py"),
        icon_path=Path("C:/project/ytdown/build/windows/ytdown.ico"),
        dist_dir=Path("C:/project/ytdown/dist/windows"),
    )

    assert command[:3] == ["C:/Python312/python.exe", "-m", "PyInstaller"]
    assert "--onefile" in command
    assert "--windowed" in command
    assert "--icon" in command
    assert "C:/project/ytdown/build/windows/ytdown.ico" in command
    assert "--collect-submodules" in command
    assert "yt_dlp" in command
    assert "C:/project/ytdown/dist/windows" in command


def test_launcher_runs_gui_main(tmp_path):
    builder = load_builder()

    launcher = builder.write_launcher(tmp_path / "ytdown_gui.py")

    assert launcher.read_text(encoding="utf-8") == (
        "from ytdown.gui import main\n\n"
        "raise SystemExit(main())\n"
    )


def test_windows_icon_is_valid_ico(tmp_path):
    builder = load_builder()

    icon = builder.build_icon(tmp_path / "ytdown.ico")
    data = icon.read_bytes()

    assert data[:4] == b"\x00\x00\x01\x00"
    assert int.from_bytes(data[4:6], "little") == 7
