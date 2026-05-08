#!/usr/bin/env python
"""Build a portable Windows ytdown.exe with PyInstaller."""

from __future__ import annotations

import argparse
import struct
import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


APP_NAME = "ytdown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=_default_project_root())
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--dist-dir", type=Path)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the PyInstaller command without building anything.",
    )
    args = parser.parse_args(argv)

    project_root = args.project_root.resolve()
    dist_dir = (args.dist_dir or project_root / "dist" / "windows").resolve()
    build_dir = project_root / "build" / "windows"
    icon_path = build_icon(build_dir / f"{APP_NAME}.ico")
    launcher_path = write_launcher(build_dir / "ytdown_gui.py")
    command = build_pyinstaller_command(
        project_root=project_root,
        python_executable=args.python.resolve(),
        launcher_path=launcher_path,
        icon_path=icon_path,
        dist_dir=dist_dir,
    )

    if args.dry_run:
        print(" ".join(map(str, command)))
        return 0

    subprocess.run(command, check=True)
    exe_path = dist_dir / f"{APP_NAME}.exe"
    if not exe_path.exists():
        raise RuntimeError(f"Expected executable was not created: {exe_path}")
    print(exe_path)
    return 0


def build_pyinstaller_command(
    project_root: Path,
    python_executable: Path,
    launcher_path: Path,
    icon_path: Path,
    dist_dir: Path,
) -> list[str]:
    build_dir = project_root / "build" / "windows" / "pyinstaller"
    spec_dir = project_root / "build" / "windows"
    return [
        str(python_executable),
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        "--name",
        APP_NAME,
        "--icon",
        str(icon_path),
        "--paths",
        str(project_root / "src"),
        "--collect-submodules",
        "yt_dlp",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(build_dir),
        "--specpath",
        str(spec_dir),
        str(launcher_path),
    ]


def write_launcher(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "from ytdown.gui import main\n\n"
        "raise SystemExit(main())\n",
        encoding="utf-8",
    )
    return path


def build_icon(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    png_images = [_build_png(size) for size in (16, 24, 32, 48, 64, 128, 256)]
    directory = bytearray()
    images = bytearray()
    offset = 6 + 16 * len(png_images)
    directory.extend(struct.pack("<HHH", 0, 1, len(png_images)))
    for size, payload in png_images:
        width = 0 if size == 256 else size
        height = 0 if size == 256 else size
        directory.extend(
            struct.pack(
                "<BBBBHHII",
                width,
                height,
                0,
                0,
                1,
                32,
                len(payload),
                offset,
            )
        )
        images.extend(payload)
        offset += len(payload)
    path.write_bytes(bytes(directory + images))
    return path


def _build_png(size: int) -> tuple[int, bytes]:
    icon_renderer = _load_icon_renderer()
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            rows.extend(icon_renderer.pixel_for(size, x, y))
    raw = bytes(rows)
    payload = (
        b"\x89PNG\r\n\x1a\n"
        + icon_renderer._png_chunk(
            b"IHDR",
            struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0),
        )
        + icon_renderer._png_chunk(b"IDAT", icon_renderer.zlib.compress(raw, 9))
        + icon_renderer._png_chunk(b"IEND", b"")
    )
    return size, payload


def _load_icon_renderer() -> object:
    macos_installer_path = Path(__file__).with_name("install_macos_app.py")
    spec = spec_from_file_location("install_macos_app", macos_installer_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load shared icon renderer.")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _default_project_root() -> Path:
    return Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    raise SystemExit(main())
