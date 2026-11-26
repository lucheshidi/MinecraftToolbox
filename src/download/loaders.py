# -*- coding: utf-8 -*-
"""Mod loader metadata parsing and install logic (Forge, Fabric, Fabric API, Quilt,
NeoForge, LiteLoader). Supports Mojang/official and BMCLAPI sources. GUI independent;
all network access goes through an injectable ``fetch`` callable."""
import json
import os
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, List, Optional

from src.api import endpoints as api
from src.api.endpoints import DownloadSource, convert_url
from src.api.http import Fetch
from src.download.downloader import Downloader
from src.download.versions import DownloadTask


class LoaderType(Enum):
    FORGE = "forge"
    FABRIC = "fabric"
    FABRIC_API = "fabric-api"
    QUILT = "quilt"
    NEOFORGE = "neoforge"
    LITELOADER = "liteloader"
    OPTIFINE = "optifine"


# Loaders shown on the install page. Fabric API is a mod, not a loader: it is offered
# as an option of Fabric / Quilt instead (see install_fabric_api).
SELECTABLE_LOADERS = (LoaderType.FORGE, LoaderType.NEOFORGE, LoaderType.FABRIC,
                      LoaderType.QUILT, LoaderType.LITELOADER, LoaderType.OPTIFINE)


class LoaderError(Exception):
    pass


@dataclass(frozen=True)
class LoaderVersion:
    loader: LoaderType
    mc_version: str
    version: str
    stable: bool = True
    url: str = ""  # installer / jar url (already mapped for the source when known)
    sha1: Optional[str] = None
    extra: dict = field(default_factory=dict, hash=False, compare=False)


def _load_json(data, what: str):
    if isinstance(data, (bytes, str)):
        try:
            return json.loads(data)
        except ValueError as e:
            raise LoaderError(f"Invalid {what} JSON: {e}")
    return data


def _version_key(v: str):
    return [int(p) if p.isdigit() else 0 for p in re.split(r"[.\-+]", v)]


def _maven_versions(data) -> List[str]:
    if isinstance(data, bytes):
        data = data.decode("utf-8", "replace")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise LoaderError(f"Invalid maven-metadata XML: {e}")
    return [e.text.strip() for e in root.iter("version") if e.text]


# ---------------------------------------------------------------- Forge
def parse_forge(data, mc_version: str, source: DownloadSource) -> List[LoaderVersion]:
    """Mirror: BMCLAPI ``/forge/minecraft/{mc}`` list. Official: maven-metadata.json dict."""
    data = _load_json(data, "Forge")
    out = []
    if isinstance(data, list):  # BMCLAPI
        for e in data:
            try:
                out.append(_forge_version(mc_version, e["version"], source))
            except (KeyError, TypeError):
                raise LoaderError(f"Malformed Forge entry: {e!r}")
    elif isinstance(data, dict):  # official: {"1.20.1": ["1.20.1-47.2.0", ...]}
        for full in data.get(mc_version, []):
            prefix = mc_version + "-"
            if not isinstance(full, str) or not full.startswith(prefix):
                raise LoaderError(f"Malformed Forge entry: {full!r}")
            out.append(_forge_version(mc_version, full[len(prefix):], source))
    else:
        raise LoaderError("Unexpected Forge metadata format")
    out.sort(key=lambda v: _version_key(v.version), reverse=True)
    return out


def _forge_version(mc: str, ver: str, source: DownloadSource) -> LoaderVersion:
    url = api.forge_installer_url(mc, ver)
    return LoaderVersion(LoaderType.FORGE, mc, ver, True, convert_url(url, source))


# ---------------------------------------------------------------- Fabric / Quilt
def parse_meta_loaders(data, loader: LoaderType, mc_version: str) -> List[LoaderVersion]:
    """``/versions/loader/{mc}`` from Fabric/Quilt meta (same schema)."""
    data = _load_json(data, loader.value)
    if not isinstance(data, list):
        raise LoaderError(f"Unexpected {loader.value} metadata format")
    out = []
    for e in data:
        try:
            l = e["loader"]
            out.append(LoaderVersion(loader, mc_version, l["version"], bool(l.get("stable", True))))
        except (KeyError, TypeError):
            raise LoaderError(f"Malformed {loader.value} entry: {e!r}")
    return out


# ---------------------------------------------------------------- Fabric API
def parse_fabric_api(data, mc_version: str, source: DownloadSource) -> List[LoaderVersion]:
    """Fabric API versions look like ``0.92.0+1.20.1``; filter by MC suffix."""
    out = []
    for v in _maven_versions(data):
        if v.endswith("+" + mc_version):
            url = api.fabric_api_jar_url(v)
            out.append(LoaderVersion(LoaderType.FABRIC_API, mc_version, v, True, url))  # mirror lacks it
    out.sort(key=lambda x: _version_key(x.version), reverse=True)
    return out


# ---------------------------------------------------------------- NeoForge
def neoforge_prefix(mc_version: str) -> str:
    """1.21.1 -> '21.1.', 1.21 -> '21.0.' (modern NeoForge numbering)."""
    m = re.fullmatch(r"1\.(\d+)(?:\.(\d+))?", mc_version)
    if not m:
        raise LoaderError(f"Unsupported Minecraft version for NeoForge: {mc_version}")
    return f"{m.group(1)}.{m.group(2) or 0}."


def parse_neoforge(data, mc_version: str, source: DownloadSource) -> List[LoaderVersion]:
    """BMCLAPI: ``/neoforge/list/{mc}`` JSON list. Official: maven-metadata.xml."""
    out = []
    if isinstance(data, (bytes, str)):
        text = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
        if text.lstrip().startswith("<"):
            prefix = neoforge_prefix(mc_version)
            for v in _maven_versions(text):
                if v.startswith(prefix):
                    url = api.neoforge_installer_url(v)
                    out.append(LoaderVersion(LoaderType.NEOFORGE, mc_version, v,
                                             "beta" not in v, convert_url(url, source)))
            out.sort(key=lambda x: _version_key(x.version), reverse=True)
            return out
    data = _load_json(data, "NeoForge")
    if not isinstance(data, list):
        raise LoaderError("Unexpected NeoForge metadata format")
    for e in data:
        try:
            v = e["version"] if "version" in e else e["rawVersion"]
            url = api.neoforge_installer_url(v)
            out.append(LoaderVersion(LoaderType.NEOFORGE, mc_version, v, "beta" not in v,
                                     convert_url(url, source)))
        except (KeyError, TypeError):
            raise LoaderError(f"Malformed NeoForge entry: {e!r}")
    out.sort(key=lambda x: _version_key(x.version), reverse=True)
    return out


# ---------------------------------------------------------------- LiteLoader
def parse_liteloader(data, mc_version: str, source: DownloadSource) -> List[LoaderVersion]:
    """BMCLAPI: ``/liteloader/list?mcversion=`` list. Official: versions.json."""
    data = _load_json(data, "LiteLoader")
    out = []
    if isinstance(data, list):
        for e in data:
            try:
                b = e["build"]
                out.append(LoaderVersion(
                    LoaderType.LITELOADER, mc_version, e["version"], True,
                    api.liteloader_download_url(DownloadSource.BMCLAPI, e["version"], mc_version, ""),
                    None, {"tweakClass": b.get("tweakClass", "com.mumfrey.liteloader.launch.LiteLoaderTweaker"),
                           "file": b.get("file", ""), "md5": b.get("md5"),
                           "libraries": b.get("libraries", [])}))
            except (KeyError, TypeError, AttributeError):
                raise LoaderError(f"Malformed LiteLoader entry: {e!r}")
        return out
    try:
        entry = data["versions"].get(mc_version)
        if not entry:
            return []
        for art in entry.get("artefacts", {}).values():
            for key, e in art.items():
                if not isinstance(e, dict) or "file" not in e:
                    continue
                ver = e.get("version", key)
                url = api.liteloader_download_url(DownloadSource.MOJANG, ver, mc_version, e["file"])
                out.append(LoaderVersion(
                    LoaderType.LITELOADER, mc_version, ver, key == "latest", url, None,
                    {"tweakClass": e.get("tweakClass", "com.mumfrey.liteloader.launch.LiteLoaderTweaker"),
                     "file": e["file"], "md5": e.get("md5"), "libraries": e.get("libraries", [])}))
    except (KeyError, TypeError, AttributeError):
        raise LoaderError("Unexpected LiteLoader metadata format")
    return out


# ---------------------------------------------------------------- OptiFine
def _natural_key(text: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", text)]


def parse_optifine(data, mc_version: str) -> List[LoaderVersion]:
    """BMCLAPI ``/optifine/{mc}``: [{mcversion, type, patch, filename, forge?}]."""
    data = _load_json(data, "OptiFine")
    if not isinstance(data, list):
        raise LoaderError("Unexpected OptiFine metadata format")
    out = []
    for e in data:
        try:
            typ, patch = e["type"], e["patch"]
        except (KeyError, TypeError):
            raise LoaderError(f"Malformed OptiFine entry: {e!r}")
        out.append(LoaderVersion(
            LoaderType.OPTIFINE, mc_version, f"{typ}_{patch}", "pre" not in patch.lower(),
            api.optifine_download_url(mc_version, typ, patch), None,
            {"type": typ, "patch": patch, "filename": e.get("filename", ""),
             "forge": e.get("forge") or ""}))
    out.sort(key=lambda v: _natural_key(v.version), reverse=True)
    return out


# ---------------------------------------------------------------- compatibility
def parse_mc_version(mc: str) -> Optional[tuple]:
    """'1.20.4' -> (20, 4); snapshots / unknown formats -> None."""
    m = re.fullmatch(r"1\.(\d+)(?:\.(\d+))?", mc)
    return (int(m.group(1)), int(m.group(2) or 0)) if m else None


def loader_incompatibility(loader: LoaderType, mc: str) -> str:
    """Reason why ``loader`` cannot work with Minecraft ``mc``, or '' when it may.
    Unknown (snapshot) versions are not rejected here; the remote listing decides."""
    v = parse_mc_version(mc)
    if v is None:
        return ""
    if loader in (LoaderType.FABRIC, LoaderType.QUILT) and v < (14, 0):
        return f"{loader.value.capitalize()} requires Minecraft 1.14 or newer"
    if loader == LoaderType.NEOFORGE and v < (20, 1):
        return "NeoForge requires Minecraft 1.20.1 or newer"
    if loader == LoaderType.LITELOADER and v > (12, 2):
        return "LiteLoader only supports Minecraft 1.12.2 and older"
    if loader == LoaderType.OPTIFINE and v < (7, 0):
        return "OptiFine requires Minecraft 1.7 or newer"
    return ""


def version_incompatibility(lv: LoaderVersion) -> str:
    """Per-version hint (e.g. an OptiFine build that needs a specific Forge)."""
    if lv.loader == LoaderType.OPTIFINE and lv.extra.get("forge"):
        return f"works with {lv.extra['forge']} only when combined with Forge"
    return ""


# ---------------------------------------------------------------- listing
def _list_url(loader: LoaderType, mc: str, source: DownloadSource) -> str:
    if loader == LoaderType.FORGE:
        return api.forge_list_url(source, mc)
    if loader in (LoaderType.FABRIC, LoaderType.QUILT):
        return api.meta_loader_list_url(loader.value, source, mc)
    if loader == LoaderType.FABRIC_API:
        return api.fabric_api_list_url()
    if loader == LoaderType.NEOFORGE:
        return api.neoforge_list_url(source, mc)
    if loader == LoaderType.LITELOADER:
        return api.liteloader_list_url(source, mc)
    if loader == LoaderType.OPTIFINE:
        return api.optifine_list_url(mc)
    raise LoaderError(f"Unknown loader: {loader}")


def fetch_loader_versions(fetch: Fetch, loader: LoaderType, mc_version: str,
                          source: DownloadSource) -> List[LoaderVersion]:
    loader = LoaderType(loader)
    data = fetch(_list_url(loader, mc_version, source))
    if loader == LoaderType.FORGE:
        return parse_forge(data, mc_version, source)
    if loader in (LoaderType.FABRIC, LoaderType.QUILT):
        return parse_meta_loaders(data, loader, mc_version)
    if loader == LoaderType.FABRIC_API:
        return parse_fabric_api(data, mc_version, source)
    if loader == LoaderType.NEOFORGE:
        return parse_neoforge(data, mc_version, source)
    if loader == LoaderType.OPTIFINE:
        return parse_optifine(data, mc_version)
    return parse_liteloader(data, mc_version, source)


# ---------------------------------------------------------------- install
def maven_path(name: str) -> str:
    """'group:artifact:version[:classifier]' -> repository relative path."""
    parts = name.split(":")
    if len(parts) < 3:
        raise LoaderError(f"Bad maven coordinate: {name}")
    g, a, v = parts[:3]
    cls = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{g.replace('.', '/')}/{a}/{v}/{a}-{v}{cls}.jar"


def profile_tasks(profile: dict, source: DownloadSource) -> List[DownloadTask]:
    """Library download tasks for a Fabric/Quilt style profile JSON (name + base url)."""
    tasks = []
    for lib in profile.get("libraries", []):
        name = lib.get("name")
        if not name:
            continue
        path = maven_path(name)
        base = lib.get("url", api.DEFAULT_LIBRARY_REPO)
        if not base.endswith("/"):
            base += "/"
        tasks.append(DownloadTask(convert_url(base + path, source), f"libraries/{path}",
                                  lib.get("sha1"), lib.get("size")))
    return tasks


def _write_json(path: str, obj: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _ensure_launcher_profiles(root: str):
    p = os.path.join(root, "launcher_profiles.json")
    if not os.path.exists(p):
        _write_json(p, {"profiles": {}, "selectedProfile": "", "version": 3})


def _run_downloader(dl: Downloader, tasks: List[DownloadTask]):
    for r in dl.download_all(tasks):
        if not r.ok:
            raise LoaderError(f"Download failed: {r.task.url}: {r.error}")


def default_runner(cmd: List[str], timeout: float = 900):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # no console flash on Windows
    return subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=flags)


def _version_ids(root: str) -> set:
    d = os.path.join(root, "versions")
    if not os.path.isdir(d):
        return set()
    return {n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n, n + ".json"))}


def install_profile_loader(root: str, lv: LoaderVersion, source: DownloadSource, fetch: Fetch,
                           downloader: Optional[Downloader] = None) -> str:
    """Fabric / Quilt: fetch profile JSON, download libraries, write the version JSON."""
    url = api.meta_profile_url(lv.loader.value, source, lv.mc_version, lv.version)
    profile = _load_json(fetch(url), "profile")
    if not isinstance(profile, dict) or not profile.get("id"):
        raise LoaderError("Profile JSON missing 'id'")
    dl = downloader or Downloader(root, fetch)
    _run_downloader(dl, profile_tasks(profile, source))
    vid = profile["id"]
    _write_json(os.path.join(root, "versions", vid, f"{vid}.json"), profile)
    return vid


def install_installer_loader(root: str, lv: LoaderVersion, source: DownloadSource, fetch: Fetch,
                             downloader: Optional[Downloader] = None, java: str = "java",
                             runner: Callable = default_runner, cancellation=None) -> str:
    """Forge / NeoForge: download the installer and run ``--installClient``.
    The vanilla version must already be installed."""
    if not lv.url:
        raise LoaderError("Installer URL missing")
    dl = downloader or Downloader(root, fetch)
    rel = f"installers/{lv.loader.value}-{lv.mc_version}-{lv.version}-installer.jar"
    _run_downloader(dl, [DownloadTask(lv.url, rel)])
    if cancellation:
        cancellation.check()
    _ensure_launcher_profiles(root)
    before = _version_ids(root)
    command = [java, "-jar", os.path.join(root, rel), "--installClient", root]
    if cancellation and runner is default_runner:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
            proc = subprocess.Popen(
                command,
                stdout=stdout_file,
                stderr=stderr_file,
                creationflags=flags,
            )
            try:
                while proc.poll() is None:
                    if cancellation.cancelled:
                        proc.terminate()
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
                        cancellation.check()
                    time.sleep(0.1)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            stdout_file.seek(0)
            stderr_file.seek(0)
            res = subprocess.CompletedProcess(
                command, proc.returncode, stdout_file.read(), stderr_file.read()
            )
    else:
        res = runner(command)
    if getattr(res, "returncode", 0) != 0:
        err = getattr(res, "stderr", b"") or b""
        raise LoaderError(f"Installer exited with {res.returncode}: "
                          f"{err.decode('utf-8', 'replace')[-300:]}")
    predicted = f"{lv.mc_version}-{lv.loader.value}-{lv.version}"
    after = _version_ids(root)
    # The installer decides the real id (Forge: 1.20.1-forge-47.2.0, NeoForge: neoforge-21.1.1).
    for pool in (after - before, {n for n in after if lv.version in n and lv.loader.value in n.lower()}):
        if pool:
            return sorted(pool, key=len)[0]
    return predicted


def tweak_args(root: str, mc_version: str, tweak_class: str) -> dict:
    """Version-JSON fragment adding ``--tweakClass`` on top of the parent's arguments.
    Legacy parents carry a full ``minecraftArguments`` string that a child would replace,
    so it is copied and extended; modern parents merge ``arguments.game`` lists."""
    p = os.path.join(root, "versions", mc_version, mc_version + ".json")
    try:
        with open(p, encoding="utf-8") as f:
            parent = json.load(f)
    except (OSError, ValueError):
        raise LoaderError(f"Minecraft {mc_version} must be installed first")
    if "minecraftArguments" in parent:
        return {"minecraftArguments": f"{parent['minecraftArguments']} --tweakClass {tweak_class}"}
    return {"arguments": {"game": ["--tweakClass", tweak_class]}}


_LAUNCHWRAPPER_URL = "https://libraries.minecraft.net/net/minecraft/launchwrapper/1.12/launchwrapper-1.12.jar"
_LAUNCHWRAPPER_SHA1 = "111e7bea9c968cdb3d06ef4632bf7ff0608288e9"


def install_optifine(root: str, lv: LoaderVersion, source: DownloadSource, fetch: Fetch,
                     downloader: Optional[Downloader] = None) -> str:
    """OptiFine on vanilla: the jar becomes a library behind LaunchWrapper's OptiFine tweaker
    (the approach used by HMCL/PCL). The vanilla version must already be installed."""
    import zipfile
    mc = lv.mc_version
    of_name = f"optifine:OptiFine:{mc}_{lv.version}"
    of_rel = f"libraries/{maven_path(of_name)}"
    dl = downloader or Downloader(root, fetch)
    _run_downloader(dl, [DownloadTask(lv.url, of_rel)])
    wrapper = None
    try:
        with zipfile.ZipFile(os.path.join(root, of_rel)) as z:
            for n in z.namelist():
                m = re.fullmatch(r"launchwrapper-of-([\d.]+)\.jar", n)
                if m:
                    wrapper = (m.group(1), z.read(n))
    except zipfile.BadZipFile:
        raise LoaderError("Downloaded OptiFine file is not a valid jar")
    if wrapper:
        wname = f"optifine:launchwrapper-of:{wrapper[0]}"
        wpath = os.path.join(root, "libraries", maven_path(wname))
        os.makedirs(os.path.dirname(wpath), exist_ok=True)
        with open(wpath, "wb") as f:
            f.write(wrapper[1])
        libs = [{"name": wname}]
    else:
        rel = "net/minecraft/launchwrapper/1.12/launchwrapper-1.12.jar"
        _run_downloader(dl, [DownloadTask(convert_url(_LAUNCHWRAPPER_URL, source),
                                          "libraries/" + rel, _LAUNCHWRAPPER_SHA1)])
        libs = [{"name": "net.minecraft:launchwrapper:1.12", "downloads": {"artifact": {
            "path": rel, "url": _LAUNCHWRAPPER_URL, "sha1": _LAUNCHWRAPPER_SHA1}}}]
    libs.append({"name": of_name})
    vid = f"{mc}-OptiFine_{lv.version}"
    data = {"id": vid, "inheritsFrom": mc, "type": "release",
            "mainClass": "net.minecraft.launchwrapper.Launch", "libraries": libs,
            **tweak_args(root, mc, "optifine.OptiFineTweaker")}
    _write_json(os.path.join(root, "versions", vid, f"{vid}.json"), data)
    return vid


def install_liteloader(root: str, lv: LoaderVersion, source: DownloadSource, fetch: Fetch,
                       downloader: Optional[Downloader] = None) -> str:
    """Download the LiteLoader jar and write an ``inheritsFrom`` version JSON."""
    file = lv.extra.get("file") or f"liteloader-{lv.version}.jar"
    lib_name = f"com.mumfrey:liteloader:{lv.version}"
    rel = f"libraries/{maven_path(lib_name)}"
    dl = downloader or Downloader(root, fetch)
    _run_downloader(dl, [DownloadTask(lv.url, rel, None)])
    vid = f"{lv.mc_version}-LiteLoader{lv.version}"
    libs = [{"name": lib_name}] + [x for x in lv.extra.get("libraries", []) if isinstance(x, dict) and "name" in x]
    _write_json(os.path.join(root, "versions", vid, f"{vid}.json"), {
        "id": vid, "inheritsFrom": lv.mc_version, "type": "release",
        "mainClass": "net.minecraft.launchwrapper.Launch",
        **tweak_args(root, lv.mc_version, lv.extra.get("tweakClass")),
        "libraries": libs})
    return vid


def install_fabric_api(mods_dir: str, lv: LoaderVersion, fetch: Fetch,
                       downloader: Optional[Downloader] = None) -> str:
    """Download the Fabric API jar into ``mods_dir``; returns the jar path."""
    name = f"fabric-api-{lv.version}.jar"
    dl = downloader or Downloader(mods_dir, fetch)
    _run_downloader(dl, [DownloadTask(lv.url, name)])
    return os.path.join(mods_dir, name)


def install_loader(root: str, lv: LoaderVersion, source: DownloadSource, fetch: Fetch,
                   downloader: Optional[Downloader] = None, **kw) -> str:
    """Dispatch by loader type. For FABRIC_API ``root`` is the mods directory."""
    if lv.loader in (LoaderType.FABRIC, LoaderType.QUILT):
        return install_profile_loader(root, lv, source, fetch, downloader)
    if lv.loader in (LoaderType.FORGE, LoaderType.NEOFORGE):
        return install_installer_loader(root, lv, source, fetch, downloader, **kw)
    if lv.loader == LoaderType.LITELOADER:
        return install_liteloader(root, lv, source, fetch, downloader)
    if lv.loader == LoaderType.OPTIFINE:
        return install_optifine(root, lv, source, fetch, downloader)
    if lv.loader == LoaderType.FABRIC_API:
        return install_fabric_api(root, lv, fetch, downloader)
    raise LoaderError(f"Unknown loader: {lv.loader}")
