#!/usr/bin/env python
"""Build and register a local macOS .app wrapper for ytdown."""

from __future__ import annotations

import argparse
import math
import os
import plistlib
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path


APP_NAME = "ytdown"
BUNDLE_ID = "com.blim.ytdown"
ICONSET_FILES = {
    "icon_16x16.png": 16,
    "icon_16x16@2x.png": 32,
    "icon_32x32.png": 32,
    "icon_32x32@2x.png": 64,
    "icon_128x128.png": 128,
    "icon_128x128@2x.png": 256,
    "icon_256x256.png": 256,
    "icon_256x256@2x.png": 512,
    "icon_512x512.png": 512,
    "icon_512x512@2x.png": 1024,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=_default_project_root())
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--install-dir", type=Path, default=Path.home() / "Applications")
    args = parser.parse_args(argv)

    project_root = args.project_root.resolve()
    app_path = build_app(project_root=project_root, python_executable=args.python.resolve())
    installed_path = install_app(app_path, args.install_dir.expanduser())
    sign_app(installed_path)
    register_app(installed_path)
    print(installed_path)
    return 0


def build_app(project_root: Path, python_executable: Path) -> Path:
    app_path = project_root / "dist" / f"{APP_NAME}.app"
    contents = app_path / "Contents"
    macos = contents / "MacOS"
    resources = contents / "Resources"

    if app_path.exists():
        shutil.rmtree(app_path)
    macos.mkdir(parents=True)
    resources.mkdir(parents=True)

    with (contents / "Info.plist").open("wb") as plist_file:
        plistlib.dump(build_info_plist(), plist_file)

    build_launcher_binary(
        output_path=macos / APP_NAME,
        project_root=project_root,
        python_executable=python_executable,
    )

    build_icon(resources / "AppIcon.icns")
    return app_path


def build_info_plist() -> dict[str, object]:
    return {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleVersion": "0.1.0",
        "CFBundleShortVersionString": "0.1.0",
        "CFBundlePackageType": "APPL",
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": "AppIcon",
        "LSApplicationCategoryType": "public.app-category.utilities",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
    }


def build_launcher_binary(output_path: Path, project_root: Path, python_executable: Path) -> None:
    compiler = shutil.which("clang") or shutil.which("cc")
    if compiler is None:
        raise RuntimeError("clang or cc is required to build the macOS app launcher.")
    with tempfile.TemporaryDirectory(prefix="ytdown-launcher-") as tmp:
        source_path = Path(tmp) / "launcher.c"
        source_path.write_text(
            build_launcher_source(project_root, python_executable),
            encoding="utf-8",
        )
        subprocess.run(
            [compiler, str(source_path), "-o", str(output_path)],
            check=True,
        )
    output_path.chmod(output_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def build_launcher_source(project_root: Path, python_executable: Path) -> str:
    project = _c_string(str(project_root))
    python = _c_string(str(python_executable))
    pythonpath = _c_string(f"{project_root}/src")
    return f"""#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {{
    setenv("PATH", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", 1);
    setenv("PYTHONPATH", "{pythonpath}", 1);
    if (chdir("{project}") != 0) {{
        perror("chdir");
        return 1;
    }}
    execl("{python}", "{python}", "-m", "ytdown.gui", (char *)NULL);
    perror("execl");
    return 1;
}}
"""


def _c_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_icon(output_path: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="ytdown-icon-") as tmp:
        iconset = Path(tmp) / "AppIcon.iconset"
        iconset.mkdir()
        for filename, size in ICONSET_FILES.items():
            write_png(iconset / filename, size)
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset), "-o", str(output_path)],
            check=True,
        )


def write_png(path: Path, size: int) -> None:
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            rows.extend(pixel_for(size, x, y))
    raw = bytes(rows)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(raw, 9))
        + _png_chunk(b"IEND", b"")
    )


def pixel_for(size: int, x: int, y: int) -> bytes:
    u = (x + 0.5) / size
    v = (y + 0.5) / size

    bg_alpha = rounded_rect_alpha(u, v, 0.06, 0.06, 0.94, 0.94, 0.22)
    if bg_alpha <= 0:
        return bytes((0, 0, 0, 0))

    top = (60, 184, 255)
    bottom = (0, 92, 210)
    base = tuple(round(top[i] * (1 - v) + bottom[i] * v) for i in range(3))

    # Subtle darker lower lip gives the icon a native utility-app weight.
    if v > 0.74:
        base = tuple(max(0, round(channel * 0.88)) for channel in base)

    color = (*base, round(255 * bg_alpha))
    color = blend(color, (255, 255, 255, round(42 * bg_alpha)), play_triangle_alpha(u, v))
    color = blend(color, (255, 255, 255, round(238 * bg_alpha)), arrow_alpha(u, v))
    color = blend(color, (255, 255, 255, round(210 * bg_alpha)), tray_alpha(u, v))
    return bytes(color)


def rounded_rect_alpha(
    u: float,
    v: float,
    left: float,
    top: float,
    right: float,
    bottom: float,
    radius: float,
) -> float:
    cx = min(max(u, left + radius), right - radius)
    cy = min(max(v, top + radius), bottom - radius)
    distance = math.hypot(u - cx, v - cy)
    edge = radius - distance
    return smoothstep(-0.004, 0.004, edge)


def play_triangle_alpha(u: float, v: float) -> float:
    inside = point_in_triangle(u, v, (0.33, 0.26), (0.33, 0.55), (0.58, 0.405))
    return 0.33 if inside else 0.0


def arrow_alpha(u: float, v: float) -> float:
    shaft = 0.455 <= u <= 0.545 and 0.30 <= v <= 0.58
    head = point_in_triangle(u, v, (0.34, 0.53), (0.66, 0.53), (0.50, 0.72))
    return 1.0 if shaft or head else 0.0


def tray_alpha(u: float, v: float) -> float:
    return 1.0 if 0.30 <= u <= 0.70 and 0.74 <= v <= 0.81 else 0.0


def point_in_triangle(
    px: float,
    py: float,
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
) -> bool:
    denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    w1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / denominator
    w2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / denominator
    w3 = 1 - w1 - w2
    return w1 >= 0 and w2 >= 0 and w3 >= 0


def smoothstep(edge0: float, edge1: float, value: float) -> float:
    if value <= edge0:
        return 0.0
    if value >= edge1:
        return 1.0
    t = (value - edge0) / (edge1 - edge0)
    return t * t * (3 - 2 * t)


def blend(bottom: tuple[int, int, int, int], top: tuple[int, int, int, int], amount: float) -> tuple[int, int, int, int]:
    alpha = (top[3] / 255) * amount
    return tuple(round(top[i] * alpha + bottom[i] * (1 - alpha)) for i in range(4))


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    checksum = zlib.crc32(kind)
    checksum = zlib.crc32(payload, checksum)
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)


def install_app(app_path: Path, install_dir: Path) -> Path:
    install_dir.mkdir(parents=True, exist_ok=True)
    installed_path = install_dir / app_path.name
    if installed_path.exists():
        shutil.rmtree(installed_path)
    shutil.copytree(app_path, installed_path, symlinks=True)
    return installed_path


def register_app(app_path: Path) -> None:
    lsregister = Path(
        "/System/Library/Frameworks/CoreServices.framework/Frameworks/"
        "LaunchServices.framework/Support/lsregister"
    )
    if lsregister.exists():
        subprocess.run([str(lsregister), "-f", str(app_path)], check=True)


def sign_app(app_path: Path) -> None:
    codesign = shutil.which("codesign")
    if codesign is None:
        return
    subprocess.run(
        [codesign, "--force", "--deep", "--sign", "-", str(app_path)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _default_project_root() -> Path:
    return Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    raise SystemExit(main())
