# -*- coding: utf-8 -*-
"""Parsing of Mojang version manifests and version JSON (no network code here)."""
import json
from dataclasses import dataclass
from typing import Callable, List, Optional

from src.api.endpoints import DownloadSource, asset_url, convert_url, version_manifest_url


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class VersionInfo:
    id: str
    type: str
    url: str
    release_time: str = ""


@dataclass(frozen=True)
class DownloadTask:
    url: str
    path: str  # relative to the .minecraft directory
    sha1: Optional[str] = None
    size: Optional[int] = None


def parse_manifest(data) -> List[VersionInfo]:
    if isinstance(data, (bytes, str)):
        try:
            data = json.loads(data)
        except ValueError as e:
            raise ManifestError(f"Invalid manifest JSON: {e}")
    if not isinstance(data, dict) or not isinstance(data.get("versions"), list):
        raise ManifestError("Manifest has no 'versions' list")
    result = []
    for v in data["versions"]:
        try:
            result.append(VersionInfo(v["id"], v["type"], v["url"], v.get("releaseTime", "")))
        except (KeyError, TypeError, AttributeError):
            raise ManifestError(f"Malformed version entry: {v!r}")
    return result


def filter_versions(versions: List[VersionInfo], types=("release",)) -> List[VersionInfo]:
    return [v for v in versions if v.type in types]


def fetch_version_list(fetch: Callable[[str], bytes], source: DownloadSource) -> List[VersionInfo]:
    return parse_manifest(fetch(version_manifest_url(source)))


def current_os() -> str:
    import sys
    return {"win32": "windows", "darwin": "osx"}.get(sys.platform, "linux")


def current_arch() -> str:
    import platform
    return "x86" if platform.machine().lower() in ("x86", "i386", "i686") else "x64"


def rules_allow(rules, os_name: str = "windows", arch: str = "x64", features=None) -> bool:
    """Mojang rule list: the last matching rule wins; no rules means allowed."""
    if not rules:
        return True
    features = features or {}
    allowed = False
    for rule in rules:
        osr = rule.get("os")
        if osr is not None:
            if osr.get("name") not in (None, os_name):
                continue
            if osr.get("arch") not in (None, arch):
                continue
        feats = rule.get("features")
        if feats and any(features.get(k, False) != v for k, v in feats.items()):
            continue
        allowed = rule.get("action") == "allow"
    return allowed


def _library_allowed(lib: dict, os_name: str, arch: str = "x64") -> bool:
    return rules_allow(lib.get("rules"), os_name, arch)


def maven_rel(name: str) -> str:
    """'g:a:v[:classifier][@ext]' -> repository relative path."""
    name, _, ext = name.partition("@")
    parts = name.split(":")
    if len(parts) < 3:
        raise ManifestError(f"Bad maven coordinate: {name}")
    g, a, v = parts[:3]
    cls = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{g.replace('.', '/')}/{a}/{v}/{a}-{v}{cls}.{ext or 'jar'}"


@dataclass(frozen=True)
class Library:
    name: str
    path: str            # relative to <.minecraft>/libraries
    url: str = ""
    sha1: Optional[str] = None
    size: Optional[int] = None
    native: bool = False  # classifier jar whose binaries must be extracted
    exclude: tuple = ()   # extract.exclude prefixes
    classpath: bool = True  # False for old-style natives jars (unpacked, not loaded as classes)


def _lib_key(name: str) -> str:
    parts = name.partition("@")[0].split(":")
    return ":".join(parts[:2] + parts[3:4])


def resolve_libraries(version_json: dict, os_name: str = "windows", arch: str = "x64") -> List[Library]:
    """Libraries allowed on this platform, de-duplicated by group:artifact[:classifier]
    (first occurrence wins, so child versions override their parents)."""
    out, seen = [], set()
    for lib in version_json.get("libraries", []):
        dl = lib.get("downloads") or {}
        name = lib.get("name") or (dl.get("artifact") or {}).get("path", "")
        if not name or not _library_allowed(lib, os_name, arch):
            continue
        entries = []
        natives = lib.get("natives")
        if natives:
            key = natives.get(os_name)
            if key:
                key = key.replace("${arch}", "32" if arch == "x86" else "64")
                art = (dl.get("classifiers") or {}).get(key)
                path = art.get("path") if art else None
                if not path:
                    path = maven_rel(f"{name}:{key}")
                entries.append((f"{name}:{key}", path, art or {}, True, False))
        else:
            art = dl.get("artifact")
            if art is not None:
                path = art.get("path") or maven_rel(name)
            else:
                try:
                    path = maven_rel(name)
                except ManifestError:
                    continue  # nothing downloadable or addressable
                art = {}
                base = lib.get("url")  # Fabric/Quilt/LiteLoader style: name + repo url
                if base:
                    art = {"url": base if base.endswith("/") else base + "/"}
                    art = {"url": art["url"] + path}
                    if lib.get("sha1"):
                        art["sha1"] = lib["sha1"]
                elif "downloads" not in lib:
                    art = {"url": "https://libraries.minecraft.net/" + path}
            entries.append((name, path, art, ":natives-" in name, True))
        for ename, path, art, is_native, on_cp in entries:
            key = _lib_key(ename)
            if key in seen:
                continue
            seen.add(key)
            exclude = tuple((lib.get("extract") or {}).get("exclude", ()))
            out.append(Library(ename, path, art.get("url", ""), art.get("sha1"), art.get("size"),
                               is_native, exclude, on_cp))
    return out


def build_version_tasks(version_json: dict, source: DownloadSource,
                        os_name: str = "windows", arch: str = "x64") -> List[DownloadTask]:
    """Client jar + libraries (incl. natives) for a version, mapped to the chosen source."""
    vid = version_json.get("id")
    if not vid:
        raise ManifestError("Version JSON missing 'id'")
    tasks = []
    client = version_json.get("downloads", {}).get("client")
    if client:
        tasks.append(DownloadTask(convert_url(client["url"], source),
                                  f"versions/{vid}/{vid}.jar", client.get("sha1"), client.get("size")))
    for lib in resolve_libraries(version_json, os_name, arch):
        if lib.url:
            tasks.append(DownloadTask(convert_url(lib.url, source), f"libraries/{lib.path}",
                                      lib.sha1, lib.size))
    return tasks


def build_asset_tasks(asset_index: dict, source: DownloadSource) -> List[DownloadTask]:
    seen, tasks = set(), []
    for obj in asset_index.get("objects", {}).values():
        h = obj["hash"]
        if h in seen:
            continue
        seen.add(h)
        tasks.append(DownloadTask(asset_url(source, h), f"assets/objects/{h[:2]}/{h}", h, obj.get("size")))
    return tasks
