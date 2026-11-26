# -*- coding: utf-8 -*-
"""Backend for a .minecraft directory: local version scanning and resource management.

Pure filesystem logic, no GUI imports.
"""
import json
import os
import shutil
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

DISABLED_SUFFIX = ".disabled"


class McDirError(Exception):
    pass


class ResourceType(Enum):
    MODS = ("mods", (".jar", ".zip", ".litemod"), False)
    RESOURCEPACKS = ("resourcepacks", (".zip",), True)
    SHADERPACKS = ("shaderpacks", (".zip",), True)
    SCHEMATICS = ("schematics", (".litematic", ".schematic", ".schem", ".nbt", ".bp"), False)

    def __init__(self, dirname, extensions, allow_dirs):
        self.dirname = dirname
        self.extensions = extensions
        self.allow_dirs = allow_dirs  # folder packs are valid entries


@dataclass(frozen=True)
class LocalVersion:
    id: str
    path: str
    has_jar: bool
    has_json: bool
    loader: Optional[str] = None
    inherits_from: Optional[str] = None
    isolated: bool = False  # version folder already contains game resource dirs


@dataclass(frozen=True)
class ResourceEntry:
    name: str          # real file name on disk (may end with .disabled)
    display_name: str  # name without .disabled
    path: str
    enabled: bool
    is_dir: bool
    size: int


def _check_name(name: str, what: str = "name") -> str:
    if (not name or name in (".", "..") or "/" in name or "\\" in name
            or os.path.basename(name) != name or ":" in name):
        raise McDirError(f"Invalid {what}: {name!r}")
    return name


def detect_loader(version_json: dict) -> Optional[str]:
    text = " ".join([str(version_json.get("mainClass", ""))] +
                    [str(l.get("name", "")) for l in version_json.get("libraries", []) if isinstance(l, dict)]
                    ).lower()
    if "net.neoforged" in text:
        return "neoforge"
    if "quilt" in text:
        return "quilt"
    if "fabricmc" in text:
        return "fabric"
    if "minecraftforge" in text or "cpw.mods" in text:
        return "forge"
    if "liteloader" in text:
        return "liteloader"
    return None


class MinecraftDir:
    def __init__(self, path: str):
        self._path = ""
        self.set_path(path)

    @property
    def path(self) -> str:
        return self._path

    def set_path(self, path: str, create: bool = False) -> None:
        if not path or not str(path).strip():
            raise McDirError("Path is empty")
        path = os.path.abspath(os.path.expanduser(str(path)))
        if os.path.exists(path) and not os.path.isdir(path):
            raise McDirError(f"Not a directory: {path}")
        if not os.path.isdir(path):
            if not create:
                raise McDirError(f"Directory does not exist: {path}")
            try:
                os.makedirs(path, exist_ok=True)
            except OSError as e:
                raise McDirError(f"Cannot create directory: {e}")
        self._path = path

    @property
    def versions_dir(self) -> str:
        return os.path.join(self._path, "versions")

    def scan_versions(self) -> List[LocalVersion]:
        vdir = self.versions_dir
        if not os.path.isdir(vdir):
            return []
        result = []
        for name in sorted(os.listdir(vdir), key=str.lower):
            p = os.path.join(vdir, name)
            if not os.path.isdir(p):
                continue
            jpath = os.path.join(p, name + ".json")
            has_json = os.path.isfile(jpath)
            has_jar = os.path.isfile(os.path.join(p, name + ".jar"))
            if not has_json and not has_jar:
                continue
            loader = inherits = None
            if has_json:
                try:
                    with open(jpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict):
                        loader = detect_loader(data)
                        inherits = data.get("inheritsFrom")
                except (OSError, ValueError):
                    pass  # corrupt json: still list the version
            isolated = any(os.path.isdir(os.path.join(p, t.dirname)) for t in ResourceType)
            result.append(LocalVersion(name, p, has_jar, has_json, loader, inherits, isolated))
        return result

    def get_version(self, version_id: str) -> LocalVersion:
        _check_name(version_id, "version id")
        for v in self.scan_versions():
            if v.id == version_id:
                return v
        raise McDirError(f"Version not found: {version_id}")

    def resource_dir(self, rtype: ResourceType, version_id: Optional[str] = None,
                     isolated: bool = False) -> str:
        """Isolated mode -> versions/<id>/<type>; otherwise <.minecraft>/<type>."""
        if isolated:
            if not version_id:
                raise McDirError("Version id required in isolated mode")
            _check_name(version_id, "version id")
            return os.path.join(self.versions_dir, version_id, rtype.dirname)
        return os.path.join(self._path, rtype.dirname)

    def list_resources(self, rtype: ResourceType, version_id: Optional[str] = None,
                       isolated: bool = False) -> List[ResourceEntry]:
        d = self.resource_dir(rtype, version_id, isolated)
        if not os.path.isdir(d):
            return []
        entries = []
        for name in sorted(os.listdir(d), key=str.lower):
            p = os.path.join(d, name)
            is_dir = os.path.isdir(p)
            enabled = not name.lower().endswith(DISABLED_SUFFIX)
            display = name if enabled else name[:-len(DISABLED_SUFFIX)]
            if is_dir:
                if not rtype.allow_dirs:
                    continue
                size = 0
            else:
                if not display.lower().endswith(rtype.extensions):
                    continue
                size = os.path.getsize(p)
            entries.append(ResourceEntry(name, display, p, enabled, is_dir, size))
        return entries

    def _entry_path(self, rtype, name, version_id, isolated) -> str:
        _check_name(name, "resource name")
        p = os.path.join(self.resource_dir(rtype, version_id, isolated), name)
        if not os.path.lexists(p):
            raise McDirError(f"Resource not found: {name}")
        return p

    def set_enabled(self, rtype: ResourceType, name: str, enabled: bool,
                    version_id: Optional[str] = None, isolated: bool = False) -> str:
        """Enable/disable by adding/removing '.disabled'. Returns the new file name."""
        p = self._entry_path(rtype, name, version_id, isolated)
        currently = not name.lower().endswith(DISABLED_SUFFIX)
        if currently == enabled:
            return name
        new_name = name[:-len(DISABLED_SUFFIX)] if enabled else name + DISABLED_SUFFIX
        new_p = os.path.join(os.path.dirname(p), new_name)
        if os.path.lexists(new_p):
            raise McDirError(f"Target already exists: {new_name}")
        try:
            os.rename(p, new_p)
        except OSError as e:
            raise McDirError(f"Cannot rename {name}: {e}")
        return new_name

    def delete_resource(self, rtype: ResourceType, name: str,
                        version_id: Optional[str] = None, isolated: bool = False) -> None:
        p = self._entry_path(rtype, name, version_id, isolated)
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        except OSError as e:
            raise McDirError(f"Cannot delete {name}: {e}")

    def import_resource(self, rtype: ResourceType, src: str, version_id: Optional[str] = None,
                        isolated: bool = False, overwrite: bool = False) -> str:
        """Copy a file (or folder pack) into the resource directory. Returns the file name."""
        if not os.path.exists(src):
            raise McDirError(f"Source does not exist: {src}")
        src = os.path.abspath(src)
        name = os.path.basename(src.rstrip("\\/"))
        is_dir = os.path.isdir(src)
        if is_dir:
            if not rtype.allow_dirs:
                raise McDirError(f"Folders are not supported for {rtype.dirname}")
        elif not name.lower().endswith(rtype.extensions):
            raise McDirError(f"Unsupported file type for {rtype.dirname}: {name}")
        if isolated and version_id:
            self.get_version(version_id)  # isolated target version must exist
        dest_dir = self.resource_dir(rtype, version_id, isolated)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, name)
        for existing in (dest, dest + DISABLED_SUFFIX):
            if os.path.lexists(existing):
                if not overwrite:
                    raise McDirError(f"Already exists: {os.path.basename(existing)}")
                if os.path.isdir(existing):
                    shutil.rmtree(existing)
                else:
                    os.remove(existing)
        try:
            if is_dir:
                shutil.copytree(src, dest)
            else:
                shutil.copy2(src, dest)
        except (OSError, shutil.Error) as e:
            raise McDirError(f"Import failed: {e}")
        return name
