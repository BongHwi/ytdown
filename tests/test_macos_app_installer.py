import importlib.util
from pathlib import Path


def load_installer():
    path = Path("scripts/install_macos_app.py")
    spec = importlib.util.spec_from_file_location("install_macos_app", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_info_plist_contains_searchable_app_identity():
    installer = load_installer()

    plist = installer.build_info_plist()

    assert plist["CFBundleName"] == "ytdown"
    assert plist["CFBundleDisplayName"] == "ytdown"
    assert plist["CFBundleIdentifier"] == "com.blim.ytdown"
    assert plist["CFBundlePackageType"] == "APPL"
    assert plist["CFBundleExecutable"] == "ytdown"
    assert plist["CFBundleIconFile"] == "AppIcon"


def test_launcher_source_uses_project_src_and_python():
    installer = load_installer()

    source = installer.build_launcher_source(
        project_root=Path("/project/ytdown"),
        python_executable=Path("/pyenv/bin/python"),
    )

    assert "setenv(\"PYTHONPATH\"" in source
    assert "/project/ytdown/src" in source
    assert 'execl("/pyenv/bin/python"' in source
    assert "-m" in source
    assert "ytdown.gui" in source


def test_iconset_sizes_cover_macos_required_icons():
    installer = load_installer()

    assert installer.ICONSET_FILES["icon_16x16.png"] == 16
    assert installer.ICONSET_FILES["icon_512x512@2x.png"] == 1024
