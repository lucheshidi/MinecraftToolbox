# MinecraftToolbox

[English](README.md) | [简体中文](README-cn.md)

一个基于 **PySide6** 和 **Qt Fluent Design** 的小巧 Minecraft 启动器。

随时随地、随处、使用任何方法，都能快速启动 **Minecraft Java 版** 和 **基岩版**。

## 特性

- **小巧快速**：体积小、启动快，几秒钟就能进入游戏
- **双版本支持**：一个启动器同时支持 Minecraft Java 版和基岩版
- **Fluent Design 界面**：基于 Qt Fluent Widgets，简洁现代
- **随处启动**：无论你习惯哪种方式，都能方便地启动游戏

## 快速开始

### 方式一：下载发行版（推荐）

最简单的方式是直接下载预编译的程序：

1. 打开 [GitHub Releases](../../releases) 页面。
2. 下载适用于你平台的压缩包。
3. 解压后运行可执行文件，无需安装 Python。

### 方式二：使用 Nuitka 编译

如果没有适用于你平台的发行版，或者想自己构建，可以使用 [Nuitka](https://nuitka.net/) 编译。

**环境要求：** Python 3.9+、Nuitka 4.4 或更新版本，以及 C 编译器（Windows 上为 MSVC 或 MinGW64，Linux 和 macOS 上为 GCC/Clang）。

```bash
# 1. 克隆仓库
git clone https://github.com/<your-username>/MinecraftToolbox.git
cd MinecraftToolbox

# 2. 安装依赖
pip install PySide6 PySide6-Fluent-Widgets
pip install --upgrade nuitka
python -m nuitka --version

# 3. 编译（在项目根目录运行）
python -m nuitka --standalone --enable-plugin=pyside6 \
    --include-package=src --include-qt-plugins=platforms \
    --windows-console-mode=disable \
    --output-dir=dist src/main.py
```

编译结果位于 `dist` 目录。`--windows-console-mode=disable` 仅适用于 Windows，在其他平台上请去掉。如果想要单个可执行文件，可以加上 `--onefile`。
PySide6 6.12 需搭配 Nuitka 4.4 或更新版本。PySide6 的 Nuitka 插件会自动打包 Qt 平台插件；不要再用 `--include-data-dir` 手动复制 `PySide6/plugins/platforms`。

### 从源码运行

```bash
pip install PySide6 PySide6-Fluent-Widgets
python -m src.main
```


### 开发说明

- 界面布局位于 `src/ui/*.ui`，修改后运行 `python tools/compile_ui.py`（调用 `pyside6-uic`）重新生成代码；请勿手动修改 `src/ui/ui_*.py`。
- 所有网络 API 调用均以 [`docs/API.md`](docs/API.md) 为准，实现位于 `src/api/`。

## 许可证

许可证信息请参见仓库。
