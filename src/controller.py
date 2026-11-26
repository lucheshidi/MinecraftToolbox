# -*- coding: utf-8 -*-
"""GUI-independent application controller: glues the download, loader and
.minecraft directory backends together. The GUI only talks to this class."""
import json
import os
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QStandardPaths

from src.api.endpoints import DownloadSource, convert_url, parse_source
from src.api.http import http_get
from src.download.downloader import Downloader
from src.download.cancellation import TaskCancelled
from src.download.loaders import (SELECTABLE_LOADERS, LoaderType, LoaderVersion,
                                  fetch_loader_versions, install_loader, loader_incompatibility)
from src.download.versions import VersionInfo, fetch_version_list, filter_versions
from src.game.launcher import (GameLauncher, JavaInfo, LaunchError, LaunchOptions, ensure_files,
                               find_javas, resolve_version)
from src.game.minecraft_dir import (LocalVersion, McDirError, MinecraftDir, ResourceEntry,
                                    ResourceType)


class AppError(Exception):
    """User-presentable error."""


def default_minecraft_path() -> str:
    appdata = os.environ.get("APPDATA")
    if appdata and os.path.isdir(os.path.join(appdata, ".minecraft")):
        return os.path.join(appdata, ".minecraft")
    home = os.path.join(os.path.expanduser("~"), ".minecraft")
    return home if os.path.isdir(home) else ""


@dataclass
class LoaderOption:
    """What the install page knows about one loader for the selected Minecraft version."""
    loader: LoaderType
    versions: List[LoaderVersion] = field(default_factory=list)
    reason: str = ""  # non-empty -> unavailable / incompatible, shown to the user

    @property
    def available(self) -> bool:
        return not self.reason


@dataclass
class InstallResult:
    version_id: str
    notes: List[str] = field(default_factory=list)


Progress = Callable[[str, int, int], None]  # (stage text, done, total); total 0 = indeterminate


class AppController:
    def __init__(self, mc_path: Optional[str] = None, source=DownloadSource.BMCLAPI,
                 fetch: Callable[[str], bytes] = http_get, popen: Callable = subprocess.Popen,
                 java_finder: Callable[[], List[JavaInfo]] = find_javas,
                 instances_file: Optional[str] = None):
        self.fetch = fetch
        self.popen = popen
        self.java_finder = java_finder
        self.player_name = "Player"
        self.java_path = ""          # empty -> auto detect
        self.max_memory_mb = 2048
        self.last_version = ""
        self._source = parse_source(source)
        self._mc: Optional[MinecraftDir] = None
        self._instances: List[dict] = []
        self._active_instance_id = ""
        self._instances_file = instances_file or os.path.join(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation),
            "instances.json",
        )
        self.isolated = False
        if mc_path is None:
            self._load_instances()
        elif mc_path:
            try:
                self.set_mc_dir(mc_path)
            except AppError:
                pass

    def _load_instances(self):
        if os.path.isfile(self._instances_file):
            try:
                with open(self._instances_file, encoding="utf-8") as file:
                    saved = json.load(file)
            except (OSError, json.JSONDecodeError) as error:
                raise AppError(f"Could not load instance directories: {error}")
            self._instances = [
                {"id": item["id"], "name": item["name"], "path": item["path"]}
                for item in saved.get("instances", [])
                if all(key in item for key in ("id", "name", "path"))
            ]
            active_id = saved.get("active_id", "")
            active = next(
                (item for item in self._instances if item["id"] == active_id),
                None,
            )
            if active:
                try:
                    self._set_active_path(active["path"])
                    self._active_instance_id = active_id
                except McDirError:
                    self._mc = None
        else:
            path = default_minecraft_path()
            if path:
                self._set_active_path(path)

    def _save_instances(self):
        directory = os.path.dirname(self._instances_file)
        try:
            os.makedirs(directory, exist_ok=True)
            with open(self._instances_file, "w", encoding="utf-8") as file:
                json.dump(
                    {"active_id": self._active_instance_id, "instances": self._instances},
                    file,
                    ensure_ascii=False,
                    indent=2,
                )
        except OSError as error:
            raise AppError(f"Could not save instance directories: {error}")

    def _set_active_path(self, path: str):
        mc = MinecraftDir(".")
        mc.set_path(path)
        self._mc = mc

    @property
    def instances(self) -> List[dict]:
        """Registered directories plus the current unregistered default, if any."""
        profiles = [dict(item) for item in self._instances]
        if self.mc_path and not any(
            os.path.normcase(os.path.abspath(item["path"])) ==
            os.path.normcase(os.path.abspath(self.mc_path))
            for item in profiles
        ):
            profiles.insert(0, {
                "id": self._active_instance_id or "current",
                "name": os.path.basename(os.path.normpath(self.mc_path)) or "Default",
                "path": self.mc_path,
            })
        return profiles

    @property
    def active_instance_id(self) -> str:
        if self._mc is None:
            return self._active_instance_id
        return self._active_instance_id or (
            self.instances[0]["id"] if self.instances else ""
        )

    def is_registered_instance(self, instance_id: str) -> bool:
        return any(item["id"] == instance_id for item in self._instances)

    def add_instance(self, name: str, path: str) -> str:
        name = name.strip()
        if not name:
            raise AppError("Instance name cannot be empty")
        try:
            candidate = MinecraftDir(".")
            candidate.set_path(path)
        except McDirError as error:
            raise AppError(str(error))

        normalized_path = os.path.normcase(os.path.abspath(candidate.path))
        existing = next(
            (
                item for item in self._instances
                if os.path.normcase(os.path.abspath(item["path"])) == normalized_path
            ),
            None,
        )
        if existing:
            self.select_instance(existing["id"])
            return existing["id"]

        if self.mc_path and (
            os.path.normcase(os.path.abspath(self.mc_path)) == normalized_path
        ):
            instance_id = uuid.uuid4().hex
            self._instances.append({
                "id": instance_id,
                "name": name,
                "path": candidate.path,
            })
            self._active_instance_id = instance_id
            self._mc = candidate
            self._save_instances()
            return instance_id

        # Promote the current default directory into the saved list when the
        # user starts managing multiple instances.
        if self.mc_path and not self._instances:
            current_path = os.path.normcase(os.path.abspath(self.mc_path))
            if current_path != normalized_path:
                self._instances.append({
                    "id": uuid.uuid4().hex,
                    "name": os.path.basename(os.path.normpath(self.mc_path)) or "Default",
                    "path": self.mc_path,
                })

        instance_id = uuid.uuid4().hex
        self._instances.append({
            "id": instance_id,
            "name": name,
            "path": candidate.path,
        })
        self._active_instance_id = instance_id
        self._mc = candidate
        self._save_instances()
        return instance_id

    def select_instance(self, instance_id: str):
        instance = next(
            (item for item in self.instances if item["id"] == instance_id),
            None,
        )
        if instance is None:
            raise AppError("Instance directory was not found")
        try:
            self._set_active_path(instance["path"])
        except McDirError as error:
            self._mc = None
            raise AppError(str(error))
        self._active_instance_id = instance_id
        if any(item["id"] == instance_id for item in self._instances):
            self._save_instances()

    def rename_instance(self, instance_id: str, name: str):
        name = name.strip()
        if not name:
            raise AppError("Instance name cannot be empty")
        instance = next(
            (item for item in self._instances if item["id"] == instance_id),
            None,
        )
        if instance is None:
            raise AppError("Instance directory was not found")
        instance["name"] = name
        self._save_instances()

    def remove_instance(self, instance_id: str):
        previous_active = self._active_instance_id
        self._instances = [
            item for item in self._instances if item["id"] != instance_id
        ]
        if len(self._instances) == 0 and previous_active == instance_id:
            self._active_instance_id = ""
            self._mc = None
        elif previous_active == instance_id:
            self._active_instance_id = self._instances[0]["id"]
            self._set_active_path(self._instances[0]["path"])
        self._save_instances()

    # ---- configuration
    @property
    def source(self) -> DownloadSource:
        return self._source

    def set_source(self, value) -> None:
        try:
            self._source = parse_source(value)
        except ValueError as e:
            raise AppError(str(e))

    @property
    def mc_path(self) -> str:
        return self._mc.path if self._mc else ""

    def set_mc_dir(self, path: str, create: bool = False) -> None:
        try:
            if self._mc is None:
                mc = MinecraftDir(".")
                mc.set_path(path, create)
                self._mc = mc
            else:
                self._mc.set_path(path, create)
        except McDirError as e:
            raise AppError(str(e))
        active = next(
            (item for item in self._instances if item["id"] == self._active_instance_id),
            None,
        )
        if active:
            active["path"] = self._mc.path
            self._save_instances()

    def _need_mc(self) -> MinecraftDir:
        if self._mc is None:
            raise AppError("No .minecraft directory selected")
        return self._mc

    # ---- download
    def game_versions(self, types=("release",)) -> List[VersionInfo]:
        try:
            return filter_versions(fetch_version_list(self.fetch, self._source), types)
        except Exception as e:
            raise AppError(f"Failed to fetch version list: {e}")

    def loader_versions(self, loader, mc_version: str) -> List[LoaderVersion]:
        if not mc_version:
            raise AppError("Select a Minecraft version first")
        try:
            return fetch_loader_versions(self.fetch, LoaderType(loader), mc_version, self._source)
        except Exception as e:
            raise AppError(f"Failed to fetch loader versions: {e}")

    def loader_overview(self, mc_version: str) -> Dict[LoaderType, LoaderOption]:
        """Query every loader for ``mc_version`` in parallel. Loaders that cannot work with it
        (static rules) or have no build for it come back with a ``reason``."""
        def one(loader: LoaderType) -> LoaderOption:
            why = loader_incompatibility(loader, mc_version)
            if why:
                return LoaderOption(loader, [], why)
            try:
                versions = fetch_loader_versions(self.fetch, loader, mc_version, self._source)
            except Exception as e:
                return LoaderOption(loader, [], f"Could not fetch versions: {e}")
            if not versions:
                return LoaderOption(loader, [], f"No {loader.value} build for Minecraft {mc_version}")
            return LoaderOption(loader, versions)

        with ThreadPoolExecutor(max_workers=len(SELECTABLE_LOADERS)) as ex:
            return dict(zip(SELECTABLE_LOADERS, ex.map(one, SELECTABLE_LOADERS)))

    def install_game(self, info: VersionInfo, progress: Optional[Callable[[int, int], None]] = None,
                     cancellation=None) -> str:
        """Version JSON, client jar, libraries (+natives), asset index and assets."""
        mc = self._need_mc()
        try:
            if cancellation:
                cancellation.check()
            vjson = json.loads(self.fetch(convert_url(info.url, self._source)))
            if cancellation:
                cancellation.check()
            vdir = os.path.join(mc.versions_dir, info.id)
            os.makedirs(vdir, exist_ok=True)
            with open(os.path.join(vdir, info.id + ".json"), "w", encoding="utf-8") as f:
                json.dump(vjson, f)
            ensure_files(
                mc.path,
                resolve_version(mc.path, info.id),
                self._source,
                self.fetch,
                progress,
                cancellation=cancellation,
            )
        except TaskCancelled:
            raise
        except Exception as e:
            raise AppError(f"Install failed: {e}")
        return info.id

    def _installer_java(self, mc_version: str) -> str:
        """Java used to run Forge/NeoForge installers: the one the game needs, else the newest."""
        launcher = self._launcher()
        try:
            return launcher.pick_java(resolve_version(self.mc_path, mc_version), self.java_path).path
        except LaunchError:
            javas = sorted(self.java_finder(), key=lambda j: j.major, reverse=True)
            if not javas:
                raise AppError("No Java found; install Java or set its path in Settings")
            return javas[0].path

    def install_loader(self, lv: LoaderVersion, target_version: Optional[str] = None,
                       cancellation=None) -> str:
        mc = self._need_mc()
        try:
            if lv.loader == LoaderType.FABRIC_API:
                root = mc.resource_dir(ResourceType.MODS, target_version, self.isolated)
                return str(install_loader(
                    root, lv, self._source, self.fetch, cancellation=cancellation
                ))
            kw = {}
            if lv.loader in (LoaderType.FORGE, LoaderType.NEOFORGE):
                kw["java"] = self._installer_java(lv.mc_version)
            if cancellation:
                kw["cancellation"] = cancellation
            return str(install_loader(mc.path, lv, self._source, self.fetch, **kw))
        except TaskCancelled:
            raise
        except AppError:
            raise
        except Exception as e:
            raise AppError(f"Loader install failed: {e}")

    def install(self, info: VersionInfo, loader_version: Optional[LoaderVersion] = None,
                with_fabric_api: bool = False, progress: Optional[Progress] = None,
                cancellation=None) -> InstallResult:
        """The one-click flow: Minecraft core -> Mod loader installer -> (Fabric API).
        Returns the id of the version to launch."""
        report = progress or (lambda *_: None)
        if cancellation:
            cancellation.check()
        report(f"Downloading Minecraft {info.id}", 0, 0)
        vid = self.install_game(
            info,
            lambda d, t: report(f"Downloading Minecraft {info.id}", d, t),
            cancellation,
        )
        result = InstallResult(vid)
        if loader_version is None:
            return result
        if cancellation:
            cancellation.check()
        lv = loader_version
        report(f"Installing {lv.loader.value} {lv.version}", 0, 0)
        result.version_id = self.install_loader(lv, cancellation=cancellation)
        if with_fabric_api and lv.loader in (LoaderType.FABRIC, LoaderType.QUILT):
            report("Installing Fabric API", 0, 0)
            try:
                apis = fetch_loader_versions(self.fetch, LoaderType.FABRIC_API, info.id, self._source)
            except Exception as e:
                result.notes.append(f"Fabric API list unavailable ({e}); install it manually")
            else:
                if apis:
                    self.install_loader(
                        apis[0], result.version_id, cancellation=cancellation
                    )
                    result.notes.append(f"Installed Fabric API {apis[0].version}")
                else:
                    result.notes.append(f"No Fabric API release for Minecraft {info.id}")
        return result

    # ---- launching
    def _launcher(self) -> GameLauncher:
        return GameLauncher(self._need_mc().path, self._source, self.fetch, self.popen, self.java_finder)

    def launch_options(self) -> LaunchOptions:
        return LaunchOptions(self.player_name, self.max_memory_mb, self.java_path, self.isolated)

    def launch(self, version_id: str, progress: Optional[Progress] = None,
               cancellation=None):
        """Download anything missing, then start the game. Returns the process handle."""
        if not version_id:
            raise AppError("Select a version to launch")
        if cancellation:
            cancellation.check()
        try:
            proc = self._launcher().launch(
                version_id, self.launch_options(), progress, cancellation
            )
        except TaskCancelled:
            raise
        except LaunchError as e:
            raise AppError(str(e))
        except AppError:
            raise
        except Exception as e:
            raise AppError(f"Launch failed: {e}")
        self.last_version = version_id
        return proc

    # ---- local versions & resources
    def local_versions(self) -> List[LocalVersion]:
        return self._need_mc().scan_versions()

    def list_resources(self, rtype: ResourceType, version_id=None) -> List[ResourceEntry]:
        return self._guard(lambda mc: mc.list_resources(rtype, version_id, self.isolated))

    def set_resource_enabled(self, rtype, name, enabled, version_id=None) -> str:
        return self._guard(lambda mc: mc.set_enabled(rtype, name, enabled, version_id, self.isolated))

    def delete_resource(self, rtype, name, version_id=None) -> None:
        self._guard(lambda mc: mc.delete_resource(rtype, name, version_id, self.isolated))

    def import_resource(self, rtype, src, version_id=None, overwrite=False) -> str:
        return self._guard(lambda mc: mc.import_resource(rtype, src, version_id, self.isolated, overwrite))

    def _guard(self, fn):
        mc = self._need_mc()
        try:
            return fn(mc)
        except McDirError as e:
            raise AppError(str(e))
