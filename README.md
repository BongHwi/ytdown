# ytdown

Local YouTube downloader with a robust command-line interface and a focused PySide6 GUI.

## What it does

- Downloads a single YouTube video URL.
- Saves as `mp4`, `mp3`, or `wav`.
- Uses `yt-dlp`; no YouTube API key is required.
- Uses the system `ffmpeg` for MP4 merging and audio conversion.
- Provides both a CLI and a PySide6 GUI.
- Can install a local macOS `.app` wrapper so Spotlight can launch it.
- Can build a portable Windows `ytdown.exe`.

## Requirements

- Python 3.10 or newer.
- `ffmpeg` available on `PATH`.

On macOS with Homebrew:

```bash
brew install ffmpeg
```

## Install for development

CLI only:

```bash
python -m pip install -e .
```

CLI plus GUI and tests:

```bash
python -m pip install -e ".[dev]"
```

GUI only extra:

```bash
python -m pip install -e ".[gui]"
```

Windows one-file executable build extra:

```bash
python -m pip install -e ".[windows]"
```

## CLI usage

Show help:

```bash
ytdown --help
```

Preview metadata without downloading:

```bash
ytdown "https://www.youtube.com/watch?v=VIDEO_ID" --info
```

Download MP4 to a folder:

```bash
ytdown "https://www.youtube.com/watch?v=VIDEO_ID" --format mp4 --output ~/Downloads
```

Download audio:

```bash
ytdown "https://www.youtube.com/watch?v=VIDEO_ID" -f mp3 -o ~/Downloads
ytdown "https://www.youtube.com/watch?v=VIDEO_ID" -f wav -o ~/Downloads
```

If a command fails, add `--verbose` to include the Python traceback:

```bash
ytdown "https://www.youtube.com/watch?v=VIDEO_ID" --info --verbose
```

## GUI usage

Run the GUI directly:

```bash
ytdown-gui
```

or:

```bash
python -m ytdown.gui
```

The GUI supports:

- Pasting or dragging a YouTube URL into the URL field.
- Previewing title, duration, and thumbnail.
- Choosing `MP4`, `MP3`, or `WAV`.
- Switching appearance between system, light, and dark modes.
- Remembering the last output folder.
- Cancelling an active download.
- Keyboard shortcuts:
  - `Cmd+S`: download
  - `Cmd+O`: choose output folder
  - `Cmd+L`: focus the URL field
  - `Cmd+R`: preview
  - `Cmd+Q`: quit
  - `Esc`: cancel

## macOS app registration

To create and register `~/Applications/ytdown.app` with a local icon:

```bash
python scripts/install_macos_app.py
```

Then launch it from Spotlight or with:

```bash
open -a ytdown
```

This wrapper is intended for local use. It embeds the current project path and Python interpreter path, so reinstall it after moving the repo or changing Python environments.

## Windows portable exe

On Windows, install the build extra and run:

```powershell
py -3.12 -m pip install -e ".[windows]"
py -3.12 scripts\build_windows_exe.py
```

The output is:

```text
dist\windows\ytdown.exe
```

This is a portable GUI executable, not an installer. Move or run that single `.exe` directly. `ffmpeg` still needs to be installed separately and available on `PATH`.

## Limitations

- v1 intentionally supports single video URLs only.
- Playlist and channel downloads are rejected.
- Login-required, age-restricted, private, or members-only videos may fail unless future cookie support is added.
- YouTube extraction can break when YouTube changes; update `yt-dlp` when that happens.
- Use this tool only for content you have the right to download and store.

## Tests

```bash
python -m pytest
```
