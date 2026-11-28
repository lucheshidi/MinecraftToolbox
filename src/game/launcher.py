# -*- coding: utf-8 -*-
"""Launching Minecraft: version-JSON inheritance, Java discovery, missing-file repair,
natives extraction, launch-command assembly and process start. GUI independent.

Every side effect that touches the outside world is injectable (``fetch``, ``popen``,
``java_finder``) so the whole pipeline is testable without network, Java or a game.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from src.api.endpoints import DownloadSource, convert_url
from src.api.http import http_get
from src.download.downloader import Downloader
from src.download.versions import (DownloadTask, Library, build_asset_tasks, current_arch,
                                   current_os, resolve_libraries, rules_allow)
from src.project_config import launcher_version

LAUNCHER_NAME = "MinecraftToolbox"
LAUNCHER_VERSION = launcher_version()


class LaunchError(Exception):
    pass


# ---------------------------------------------------------------- Java discovery
@dataclass(frozen=True)
class JavaInfo:
    path: str
    major: int


def parse_java_major(text: str) -> int:
    """'1.8.0_392' -> 8, '17.0.9' -> 17, '21' -> 21; 0 when unparsable."""
    m = re.search(r"(\d+)(?:\.(\d+))?", text or "")
    if not m:
        return 0
    major = int(m.group(1))
    return int(m.group(2) or 0) if major == 1 else major


def probe_java(exe: str) -> Optional[JavaInfo]:
    """Read the major version from the JDK/JRE ``release`` file, else ask ``java -version``."""
    exe = os.path.abspath(exe)
    if not os.path.isfile(exe):
        return None
    release = os.path.join(os.path.dirname(os.path.dirname(exe)), "release")
    try:
        with open(release, encoding="utf-8", errors="replace") as f:
            m = re.search(r'JAVA_VERSION="?([^"\r\n]+)', f.read())
        if m and parse_java_major(m.group(1)):
            return JavaInfo(exe, parse_java_major(m.group(1)))
    except OSError:
        pass
    try:
        res = subprocess.run([exe, "-version"], capture_output=True, timeout=15,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        m = re.search(r'version "([^"]+)"', (res.stderr + res.stdout).decode("utf-8", "replace"))
        if m and parse_java_major(m.group(1)):
            return JavaInfo(exe, parse_java_major(m.group(1)))
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _java_exe_names():
    return ("java.exe",) if os.name == "nt" else ("java",)


def _candidate_executables() -> List[str]:
    cands = []
    exe = _java_exe_names()[0]
    home = os.environ.get("JAVA_HOME")
    if home:
        cands.append(os.path.join(home, "bin", exe))
    which = shutil.which("java")
    if which:
        cands.append(which)
    roots = []
    if os.name == "nt":
        for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if not base:
                continue
            for vendor in ("Java", "Eclipse Adoptium", "Zulu", "Microsoft", "BellSoft", "Amazon Corretto",
                           "Semeru", "Eclipse Foundation", "AdoptOpenJDK", "Programs\\Eclipse Adoptium"):
                roots.append(os.path.join(base, vendor))
        roots.append(os.path.join(os.path.expanduser("~"), ".jdks"))
        roots.append(os.path.join(os.environ.get("APPDATA", ""), ".minecraft", "runtime"))
    else:
        roots += ["/usr/lib/jvm", "/Library/Java/JavaVirtualMachines", os.path.expanduser("~/.sdkman/candidates/java"),
                  os.path.expanduser("~/.jdks")]
    for r in roots:
        if r and os.path.isdir(r):
            for name in sorted(os.listdir(r)):
                for sub in ("bin", os.path.join("Contents", "Home", "bin")):
                    cands.append(os.path.join(r, name, sub, exe))
    return cands


def find_javas() -> List[JavaInfo]:
    found, seen = [], set()
    for c in _candidate_executables():
        real = os.path.normcase(os.path.realpath(c))
        if real in seen or not os.path.isfile(c):
            continue
        seen.add(real)
        info = probe_java(c)
        if info:
            found.append(info)
    return found


def choose_java(javas: List[JavaInfo], required: int) -> JavaInfo:
    """Java 8 games (<=1.16 / LaunchWrapper) break on newer runtimes, so they need exactly 8;
    anything newer accepts the smallest installed runtime that is at least ``required``."""
    required = required or 8
    if required <= 8:
        ok = [j for j in javas if j.major == 8]
    else:
        ok = sorted((j for j in javas if j.major >= required), key=lambda j: j.major)
    if not ok:
        raise LaunchError(f"Java {required}{'' if required <= 8 else '+'} is required but was not found. "
                          f"Install it or set the Java path in Settings.")
    return ok[0]


# ---------------------------------------------------------------- version JSON
def _read_version(mc_path: str, vid: str) -> dict:
    p = os.path.join(mc_path, "versions", vid, vid + ".json")
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        raise LaunchError(f"Version JSON not found: {vid}")
    except ValueError as e:
        raise LaunchError(f"Corrupt version JSON for {vid}: {e}")
    if not isinstance(data, dict):
        raise LaunchError(f"Corrupt version JSON for {vid}")
    return data


def resolve_version(mc_path: str, vid: str, _seen=None) -> dict:
    """Flatten ``inheritsFrom``: child values win, libraries/arguments are concatenated
    (child first). Adds ``_clientJar`` = id whose jar must be on the classpath."""
    seen = _seen or []
    if vid in seen:
        raise LaunchError(f"Circular inheritsFrom: {' -> '.join(seen + [vid])}")
    child = _read_version(mc_path, vid)
    parent_id = child.get("inheritsFrom")
    if not parent_id:
        child = dict(child)
        child["_clientJar"] = child.get("jar") or vid
        return child
    parent = resolve_version(mc_path, parent_id, seen + [vid])
    merged = dict(parent)
    for k, v in child.items():
        if k not in ("libraries", "arguments", "inheritsFrom"):
            merged[k] = v
    merged["libraries"] = list(child.get("libraries", [])) + list(parent.get("libraries", []))
    if "arguments" in parent or "arguments" in child:
        pa, ca = parent.get("arguments") or {}, child.get("arguments") or {}
        merged["arguments"] = {"game": list(pa.get("game", [])) + list(ca.get("game", [])),
                               "jvm": list(pa.get("jvm", [])) + list(ca.get("jvm", []))}
    merged["id"] = vid
    merged["_clientJar"] = child.get("jar") or parent["_clientJar"]
    return merged


def required_java_major(vjson: dict) -> int:
    jv = vjson.get("javaVersion") or {}
    return int(jv.get("majorVersion") or 8)


# ---------------------------------------------------------------- files
def offline_uuid(name: str) -> str:
    return uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + name).encode("utf-8")).digest(), version=3).hex


def _asset_index_task(vjson: dict, source: DownloadSource) -> Optional[DownloadTask]:
    ai = vjson.get("assetIndex")
    if not ai or not ai.get("url"):
        return None
    return DownloadTask(convert_url(ai["url"], source), f"assets/indexes/{ai['id']}.json",
                        ai.get("sha1"), ai.get("size"))


def missing_file_tasks(mc_path: str, vjson: dict, source: DownloadSource,
                       os_name: str, arch: str) -> List[DownloadTask]:
    """Client jar and libraries that are absent from disk (the index/assets are handled apart)."""
    tasks = []
    cid = vjson["_clientJar"]
    jar = os.path.join(mc_path, "versions", cid, cid + ".jar")
    client = (vjson.get("downloads") or {}).get("client")
    if not os.path.isfile(jar):
        if client:
            tasks.append(DownloadTask(convert_url(client["url"], source), f"versions/{cid}/{cid}.jar",
                                      client.get("sha1"), client.get("size")))
        else:
            raise LaunchError(f"Client jar missing: versions/{cid}/{cid}.jar")
    for lib in resolve_libraries(vjson, os_name, arch):
        if lib.url and not os.path.isfile(os.path.join(mc_path, "libraries", lib.path)):
            tasks.append(DownloadTask(convert_url(lib.url, source), f"libraries/{lib.path}", lib.sha1, lib.size))
    return tasks


def ensure_files(mc_path: str, vjson: dict, source: DownloadSource, fetch: Callable[[str], bytes] = http_get,
                 progress: Optional[Callable[[int, int], None]] = None,
                 os_name: Optional[str] = None, arch: Optional[str] = None,
                 cancellation=None) -> Dict[str, str]:
    """Download whatever is missing (jar, libraries, asset index, assets). Returns asset info
    (``index`` name, ``root`` and the ``game_assets`` directory for legacy layouts)."""
    os_name, arch = os_name or current_os(), arch or current_arch()
    dl = Downloader(mc_path, fetch, cancellation=cancellation)
    if cancellation:
        cancellation.check()
    tasks = missing_file_tasks(mc_path, vjson, source, os_name, arch)
    idx_task = _asset_index_task(vjson, source)
    index, idx_name = {}, vjson.get("assets") or (vjson.get("assetIndex") or {}).get("id") or "legacy"
    if idx_task:
        res = dl.download_one(idx_task)
        if not res.ok:
            raise LaunchError(f"Asset index download failed: {res.error}")
        with open(os.path.join(mc_path, idx_task.path), encoding="utf-8") as f:
            index = json.load(f)
        tasks += build_asset_tasks_checked(mc_path, index, source)
    for r in dl.download_all(tasks, progress):
        if not r.ok:
            raise LaunchError(f"Download failed: {r.task.url}: {r.error}")
    assets_root = os.path.join(mc_path, "assets")
    game_assets = assets_root
    if index.get("virtual") or index.get("map_to_resources"):
        target = (os.path.join(assets_root, "virtual", "legacy") if index.get("virtual")
                  else None)
        if target:
            _copy_virtual_assets(mc_path, index, target)
            game_assets = target
    return {"index": idx_name, "root": assets_root, "game_assets": game_assets}


def build_asset_tasks_checked(mc_path: str, index: dict, source: DownloadSource) -> List[DownloadTask]:
    """Asset tasks for objects that are not already on disk."""
    tasks = build_asset_tasks(index, source)
    expected = {}
    for task in tasks:
        prefix, name = os.path.split(task.path)
        expected.setdefault(prefix, set()).add(name)

    present = {}
    for prefix, names in expected.items():
        directory = os.path.normpath(os.path.join(mc_path, prefix))
        try:
            with os.scandir(directory) as entries:
                present[prefix] = {
                    entry.name for entry in entries
                    if entry.name in names and entry.is_file()
                }
        except FileNotFoundError:
            present[prefix] = set()

    return [
        task for task in tasks
        if os.path.basename(task.path) not in present[os.path.dirname(task.path)]
    ]


def _copy_virtual_assets(mc_path: str, index: dict, target: str) -> None:
    for name, obj in index.get("objects", {}).items():
        h = obj["hash"]
        src = os.path.join(mc_path, "assets", "objects", h[:2], h)
        dst = os.path.abspath(os.path.join(target, *name.split("/")))
        if os.path.commonpath([os.path.abspath(target), dst]) != os.path.abspath(target):
            continue  # path traversal guard
        if os.path.isfile(src) and not os.path.isfile(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)


def extract_natives(mc_path: str, libs: List[Library], dest: str) -> int:
    """Unpack native binaries of every ``native`` library into ``dest``."""
    os.makedirs(dest, exist_ok=True)
    count = 0
    base = os.path.abspath(dest)
    for lib in libs:
        if not lib.native:
            continue
        jar = os.path.join(mc_path, "libraries", lib.path)
        if not os.path.isfile(jar):
            continue
        try:
            with zipfile.ZipFile(jar) as z:
                for info in z.infolist():
                    n = info.filename
                    if info.is_dir() or n.startswith("META-INF/") or any(n.startswith(x) for x in lib.exclude):
                        continue
                    if not n.lower().endswith((".dll", ".so", ".dylib", ".jnilib")):
                        continue
                    out = os.path.abspath(os.path.join(dest, os.path.basename(n)))
                    if os.path.commonpath([base, out]) != base:
                        continue
                    try:
                        with z.open(info) as src, open(out, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                        count += 1
                    except OSError:
                        pass  # e.g. DLL still locked by a running game: the old copy is fine
        except zipfile.BadZipFile:
            raise LaunchError(f"Corrupt native library: {lib.path}")
    return count


# ---------------------------------------------------------------- command
@dataclass
class LaunchOptions:
    player_name: str = "Player"
    max_memory_mb: int = 2048
    java_path: str = ""              # empty -> auto detect
    isolated: bool = False           # game dir = versions/<id> instead of .minecraft
    extra_jvm_args: List[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    fullscreen: bool = False
    auth_uuid: str = ""
    access_token: str = ""
    user_type: str = "legacy"
    user_properties: str = "{}"
    client_id: str = ""
    xuid: str = ""
    auth_type: str = "offline"
    yggdrasil_server: str = ""
    authlib_injector_path: str = ""


@dataclass
class LaunchPlan:
    command: List[str]
    cwd: str
    java: JavaInfo
    natives_dir: str


def _substitute(arg: str, ctx: Dict[str, str]) -> str:
    return re.sub(r"\$\{([^}]+)\}", lambda m: ctx.get(m.group(1), m.group(0)), arg)


def _expand(items, ctx, os_name, arch, features) -> List[str]:
    out = []
    for it in items or []:
        if isinstance(it, str):
            out.append(_substitute(it, ctx))
        elif isinstance(it, dict) and rules_allow(it.get("rules"), os_name, arch, features):
            val = it.get("value", [])
            out += [_substitute(v, ctx) for v in ([val] if isinstance(val, str) else val)]
    return out


def legacy_game_args(text: str) -> List[str]:
    return text.split()


def build_command(mc_path: str, vjson: dict, opts: LaunchOptions, java: JavaInfo, assets: Dict[str, str],
                  os_name: Optional[str] = None, arch: Optional[str] = None) -> LaunchPlan:
    os_name, arch = os_name or current_os(), arch or current_arch()
    vid = vjson["id"]
    libs = resolve_libraries(vjson, os_name, arch)
    cid = vjson["_clientJar"]
    sep = ";" if os_name == "windows" else ":"
    cp = [os.path.normpath(os.path.join(mc_path, "libraries", l.path)) for l in libs if l.classpath]
    cp.append(os.path.join(mc_path, "versions", cid, cid + ".jar"))
    game_dir = os.path.join(mc_path, "versions", vid) if opts.isolated else mc_path
    os.makedirs(game_dir, exist_ok=True)
    natives_dir = os.path.join(mc_path, "versions", vid, "natives")
    name = opts.player_name or "Player"
    ctx = {
        "auth_player_name": name, "version_name": vid, "game_directory": game_dir,
        "assets_root": assets["root"], "assets_index_name": assets["index"],
        "auth_uuid": opts.auth_uuid or offline_uuid(name),
        "auth_access_token": opts.access_token or "0", "auth_session": "0",
        "clientid": opts.client_id, "auth_xuid": opts.xuid,
        "user_type": opts.user_type, "user_properties": opts.user_properties,
        "version_type": vjson.get("type", "release"), "game_assets": assets["game_assets"],
        "natives_directory": natives_dir, "launcher_name": LAUNCHER_NAME,
        "launcher_version": LAUNCHER_VERSION, "classpath": sep.join(cp),
        "classpath_separator": sep, "library_directory": os.path.join(mc_path, "libraries"),
        "resolution_width": str(opts.width), "resolution_height": str(opts.height),
    }
    features = {"has_custom_resolution": bool(opts.width and opts.height), "is_demo_user": False}
    args = vjson.get("arguments")
    if args:
        jvm = _expand(args.get("jvm"), ctx, os_name, arch, features)
        game = _expand(args.get("game"), ctx, os_name, arch, features)
    else:
        jvm = []
        game = _expand(legacy_game_args(vjson.get("minecraftArguments", "")), ctx, os_name, arch, features)
    if not any(a.startswith("-Djava.library.path") for a in jvm):
        jvm.append(f"-Djava.library.path={natives_dir}")
    if "-cp" not in jvm and "-classpath" not in jvm:
        jvm += ["-cp", ctx["classpath"]]
    if opts.fullscreen and "--fullscreen" not in game:
        game.append("--fullscreen")
    main = vjson.get("mainClass")
    if not main:
        raise LaunchError("Version JSON has no mainClass")
    user_jvm = [
        f"-Xmx{max(256, int(opts.max_memory_mb))}m",
        "-Dfile.encoding=UTF-8",
        "-Dminecraft.launcher.brand=MinecraftToolbox",
        f"-Dminecraft.launcher.version={LAUNCHER_VERSION}",
        *opts.extra_jvm_args,
    ]
    if opts.auth_type == "yggdrasil":
        if not opts.authlib_injector_path or not os.path.isfile(opts.authlib_injector_path):
            raise LaunchError(
                "Choose a valid authlib-injector JAR in the Home page's Yggdrasil tab"
            )
        if not opts.yggdrasil_server:
            raise LaunchError("Yggdrasil server URL is missing")
        user_jvm.append(
            f"-javaagent:{opts.authlib_injector_path}={opts.yggdrasil_server}"
        )
    cmd = [java.path, *user_jvm, *jvm, main, *game]
    return LaunchPlan(cmd, game_dir, java, natives_dir)


# ---------------------------------------------------------------- service
class GameLauncher:
    def __init__(self, mc_path: str, source: DownloadSource, fetch: Callable[[str], bytes] = http_get,
                 popen: Callable = subprocess.Popen, java_finder: Callable[[], List[JavaInfo]] = find_javas):
        self.mc_path, self.source, self.fetch = mc_path, source, fetch
        self.popen, self.java_finder = popen, java_finder
        self.last_plan: Optional[LaunchPlan] = None

    def pick_java(self, vjson: dict, java_path: str = "") -> JavaInfo:
        if java_path:
            info = probe_java(java_path)
            if not info:
                raise LaunchError(f"Not a working Java executable: {java_path}")
            return info
        return choose_java(self.java_finder(), required_java_major(vjson))

    def prepare(self, vid: str, opts: LaunchOptions,
                progress: Optional[Callable[[str, int, int], None]] = None,
                cancellation=None) -> LaunchPlan:
        report = progress or (lambda *_: None)
        if cancellation:
            cancellation.check()
        report("Reading version", 0, 0)
        vjson = resolve_version(self.mc_path, vid)
        java = self.pick_java(vjson, opts.java_path)
        os_name, arch = current_os(), current_arch()
        assets = ensure_files(self.mc_path, vjson, self.source, self.fetch,
                              lambda d, t: report("Checking game files", d, t), os_name, arch,
                              cancellation)
        if cancellation:
            cancellation.check()
        report("Extracting natives", 0, 0)
        plan = build_command(self.mc_path, vjson, opts, java, assets, os_name, arch)
        extract_natives(self.mc_path, resolve_libraries(vjson, os_name, arch), plan.natives_dir)
        if cancellation:
            cancellation.check()
        return plan

    def launch(self, vid: str, opts: LaunchOptions, progress=None, cancellation=None):
        """Prepare and start the game; returns the process handle (never waits for it)."""
        plan = self.prepare(vid, opts, progress, cancellation)
        self.last_plan = plan
        kwargs = {"cwd": plan.cwd}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = self.popen(plan.command, **kwargs)
        except OSError as e:
            raise LaunchError(f"Cannot start Java: {e}")
        return proc
