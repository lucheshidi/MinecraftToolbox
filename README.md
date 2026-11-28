# MinecraftToolbox

[![Build Windows](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-windows.yml/badge.svg)](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-windows.yml)
[![Build macOS](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-macos.yml/badge.svg)](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-macos.yml)
[![Build Linux](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-linux.yml/badge.svg)](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-linux.yml)


[English](README.md) | [简体中文](README-cn.md)

A tiny Minecraft launcher built with **PySide6** and **Qt Fluent Design**.

Launch **Minecraft Java Edition** and **Bedrock Edition** quickly — anytime, anywhere, by any means.

## Features

- **Tiny and fast** — a small footprint and quick startup, so you're in the game in seconds
- **Both editions** — one launcher for Minecraft Java Edition and Bedrock Edition
- **Fluent Design UI** — a clean, modern interface powered by Qt Fluent Widgets
- **Launch from anywhere** — designed to be started with whatever method suits you

## Getting Started

### Option 1: Download a release (recommended)

The easiest way is to grab a prebuilt binary:

1. Open the [GitHub Releases](../../releases) page.
2. Download the package for your platform.
3. Extract it and run the executable. No Python installation required.

### Option 2: Build with Nuitka

If there is no build for your platform, or you want to build it yourself, compile it with [Nuitka](https://nuitka.net/).

GitHub Actions builds amd64 and arm64 artifacts for Windows, Linux, and macOS. Windows and Linux builds are onefile executables; macOS builds are `.app` bundles as required by Nuitka's PySide6 integration. Each platform workflow runs on pushes, pull requests, or manual dispatch and uploads its build as a workflow artifact.

**Requirements:** Python 3.9+, Nuitka 4.4 or newer, and a C compiler (MSVC or MinGW64 on Windows, GCC/Clang on Linux and macOS).

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/MinecraftToolbox.git
cd MinecraftToolbox

# 2. Install dependencies
pip install PySide6 PySide6-Fluent-Widgets
pip install --upgrade nuitka
python -m nuitka --version

# 3. Compile (run from the project root)
python -m nuitka --standalone --enable-plugin=pyside6 \
    --include-package=src --include-qt-plugins=platforms \
    --windows-console-mode=disable \
    --output-dir=dist src/main.py
```

The result is in the `dist` folder. `--windows-console-mode=disable` only applies on Windows, so drop it on other platforms. Add `--onefile` if you want a single executable.
Use Nuitka 4.4 or newer with PySide6 6.12. The PySide6 Nuitka plugin bundles the Qt platform plugins; do not copy `PySide6/plugins/platforms` manually with `--include-data-dir`.

### Run from source

```bash
pip install PySide6 PySide6-Fluent-Widgets
python -m src.main
```

### Development notes

- UI layouts live in `src/ui/*.ui`. After editing one, regenerate the Python code with `python tools/compile_ui.py` (runs `pyside6-uic`); never edit `src/ui/ui_*.py` by hand.
- The launcher version is configured in `src/project_config.py` as `CURRENT_VERSION`. Update it manually before a release or push. GitHub Actions appends the current 7-character commit hash during the build (for example, `1.0-g0c85fbc`); this only changes the build workspace and is not committed back to the repository.
- All network calls are specified in [`docs/API.md`](docs/API.md) and implemented in `src/api/`.

## License

See the repository for license information.
