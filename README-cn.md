# MinecraftToolbox

[![Build Windows](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-windows.yml/badge.svg)](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-windows.yml)
[![Build macOS](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-macos.yml/badge.svg)](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-macos.yml)
[![Build Linux](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-linux.yml/badge.svg)](https://github.com/lucheshidi/MinecraftToolbox/actions/workflows/build-linux.yml)

[English](README.md) | [简体中文](README-cn.md)

一个基于 **PySide6** 和 **Qt Fluent Design** 的小巧 Minecraft 启动器。

随时随地、随处、使用任何方法，都能快速启动 **Minecraft Java 版** 和 **基岩版**。

## 特性

- **小巧快速**：体积小、启动快，几秒钟就能进入游戏
- **双版本支持**：一个启动器同时支持 Minecraft Java 版和基岩版
- **Fluent Design 界面**：基于 Qt Fluent Widgets，简洁现代
- **随处启动**：无论你习惯哪种方式，都能方便地启动游戏
- **多种账户**：支持离线、Microsoft Java 版账户和 Yggdrasil 认证服务器

### 账户与配置

- 在主页通过 Microsoft、Yggdrasil 或 Offline 标签添加账号，并从账号列表选择账号后启动游戏。Microsoft 使用 OAuth 授权码 + PKCE：启动器打开浏览器，登录并同意后会自动跳回启动器。需要在 Microsoft Entra 注册支持个人 Microsoft 账户的应用，添加“移动和桌面应用”平台及 `http://localhost` 重定向 URI，然后填写应用程序（客户端）ID。
- Yggdrasil 使用 OAuth 设备代码流程。LittleSkin 用户需在 LittleSkin 的 OAuth 应用管理中创建应用，将回调 URL 设为 `https://open.littleskin.cn/oauth/callback`，申请 `openid`、`offline_access`、`Yggdrasil.PlayerProfiles.Select` 和 `Yggdrasil.MinecraftToken.Create` 权限，并联系 LittleSkin 申请设备代码流白名单，再填写分配的客户端 ID。登录时会打开浏览器完成授权。
- Yggdrasil 登录提供 LittleSkin 服务器模板，也可填写支持 OAuth 发现的自定义 Yggdrasil API 根地址；需要选择本地 `authlib-injector` JAR，远程服务必须使用 HTTPS。
- 启动器会在程序目录创建 `.MCTB/config.json` 保存设置和账号资料，在同一目录下保存实例目录和上次启动命令。认证访问令牌和密码不会写入配置；关闭程序后需要重新登录。
- 上次启动命令会写入 `last_launch.bat`（Windows）或 `last_launch.sh`（macOS/Linux）。为避免泄露登录令牌，在线账户命令中的访问令牌会替换为环境变量占位符。

## 快速开始

### 方式一：下载发行版（推荐）

最简单的方式是直接下载预编译的程序：

1. 打开 [GitHub Releases](../../releases) 页面。
2. 下载适用于你平台的压缩包。
3. 解压后运行可执行文件，无需安装 Python。

### 方式二：使用 Nuitka 编译

如果没有适用于你平台的发行版，或者想自己构建，可以使用 [Nuitka](https://nuitka.net/) 编译。

GitHub Actions 会为 Windows、Linux 和 macOS 的 amd64、arm64 构建产物。Windows 和 Linux 构建为 onefile 可执行文件；由于 Nuitka 的 PySide6 集成要求，macOS 构建为 `.app` 应用包。每个平台的工作流会在推送、拉取请求或手动触发时运行，并将构建产物上传为工作流 artifact。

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
- 启动器版本在 `src/project_config.py` 的 `CURRENT_VERSION` 中；发布或推送前请手动更新该值。GitHub Actions 构建时会在版本后追加当前提交的 7 位哈希（例如 `1.0-g0c85fbc`）；此修改只发生在构建工作区，不会提交回仓库。
- 所有网络 API 调用均以 [`docs/API.md`](docs/API.md) 为准，实现位于 `src/api/`。

## 许可证

许可证信息请参见仓库。
