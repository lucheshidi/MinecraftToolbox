# -*- coding: utf-8 -*-
"""GUI-independent application controller: glues the download, loader and
.minecraft directory backends together. The GUI only talks to this class."""
import json
import os
import re
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QStandardPaths

from src.app_config import config_directory, save_json, save_last_launch
from src.api.endpoints import DownloadSource, convert_url, parse_source
from src.api.http import http_get
from src.auth import (
    AuthSession,
    AuthenticationError,
    microsoft_login,
    refresh_microsoft_session,
    refresh_yggdrasil_oauth_session,
    yggdrasil_login,
    yggdrasil_oauth_login,
)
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
                 instances_file: Optional[str] = None,
                 config_file: Optional[str] = None):
        self.fetch = fetch
        self.popen = popen
        self.java_finder = java_finder
        self.player_name = "Player"
        self.java_path = ""          # empty -> auto detect
        self.max_memory_mb = 2048
        self.last_version = ""
        self.isolated = False
        self.auth_type = "offline"
        self.microsoft_client_id = ""
        self.yggdrasil_server = ""
        self.yggdrasil_username = ""
        self.yggdrasil_client_id = ""
        self.authlib_injector_path = ""
        self.auth_session: Optional[AuthSession] = None
        self.accounts: List[dict] = []
        self.selected_account_id = ""
        self._account_sessions: Dict[str, AuthSession] = {}
        self.last_launch_save_error = ""
        self._source = parse_source(source)
        self._config_file = config_file or os.path.join(config_directory(), "config.json")
        self._config_directory = os.path.dirname(self._config_file)
        self._load_config()
        self._mc: Optional[MinecraftDir] = None
        self._instances: List[dict] = []
        self._active_instance_id = ""
        self._instances_file = instances_file or os.path.join(
            config_directory(),
            "instances.json",
        )
        if mc_path is None:
            self._load_instances()
        elif mc_path:
            try:
                self.set_mc_dir(mc_path)
            except AppError:
                pass

    def _load_config(self):
        if not os.path.isfile(self._config_file):
            return
        try:
            with open(self._config_file, encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError) as error:
            raise AppError(f"Could not load launcher settings: {error}")
        if not isinstance(data, dict):
            raise AppError("Launcher config must be a JSON object")
        auth_type = data.get("auth_type", self.auth_type)
        if auth_type not in ("offline", "microsoft", "yggdrasil"):
            raise AppError(f"Unknown account type in config: {auth_type}")
        self.player_name = str(data.get("player_name", self.player_name))
        self.java_path = str(data.get("java_path", self.java_path))
        try:
            max_memory_mb = int(data.get("max_memory_mb", self.max_memory_mb))
        except (TypeError, ValueError):
            raise AppError("Maximum memory in config must be an integer")
        if not 512 <= max_memory_mb <= 65536:
            raise AppError("Maximum memory in config must be between 512 and 65536 MB")
        self.max_memory_mb = max_memory_mb
        self.isolated = bool(data.get("isolated", self.isolated))
        self.auth_type = auth_type
        self.microsoft_client_id = str(
            data.get("microsoft_client_id", self.microsoft_client_id)
        )
        self.yggdrasil_server = str(
            data.get("yggdrasil_server", self.yggdrasil_server)
        )
        self.yggdrasil_username = str(
            data.get("yggdrasil_username", self.yggdrasil_username)
        )
        self.yggdrasil_client_id = str(
            data.get("yggdrasil_client_id", self.yggdrasil_client_id)
        )
        self.authlib_injector_path = str(
            data.get("authlib_injector_path", self.authlib_injector_path)
        )
        try:
            self._source = parse_source(data.get("download_source", self._source.value))
        except ValueError as error:
            raise AppError(f"Invalid download source in config: {error}")
        self.last_version = str(data.get("last_version", ""))
        accounts = data.get("accounts", [])
        if not isinstance(accounts, list):
            raise AppError("Accounts in config must be a list")
        self.accounts = [
            {
                "id": item["id"],
                "username": item["username"],
                "auth_type": item["auth_type"],
                "client_id": item.get("client_id", ""),
                "yggdrasil_server": item.get("yggdrasil_server", ""),
                "yggdrasil_username": item.get("yggdrasil_username", ""),
            }
            for item in accounts
            if isinstance(item, dict)
            and item.get("id")
            and item.get("username")
            and item.get("auth_type") in ("offline", "microsoft", "yggdrasil")
        ]
        selected_id = str(data.get("selected_account_id", ""))
        self.selected_account_id = (
            selected_id
            if any(account["id"] == selected_id for account in self.accounts)
            else ""
        )
        selected = self._selected_account()
        if selected:
            self.auth_type = selected["auth_type"]
            self.player_name = selected["username"]
            if selected["auth_type"] == "microsoft":
                self.microsoft_client_id = selected.get(
                    "client_id", self.microsoft_client_id
                )
            elif selected["auth_type"] == "yggdrasil":
                self.yggdrasil_client_id = selected.get(
                    "client_id", self.yggdrasil_client_id
                )

    def save_config(self):
        data = {
            "player_name": self.player_name,
            "java_path": self.java_path,
            "max_memory_mb": self.max_memory_mb,
            "isolated": self.isolated,
            "auth_type": self.auth_type,
            "microsoft_client_id": self.microsoft_client_id,
            "yggdrasil_server": self.yggdrasil_server,
            "yggdrasil_username": self.yggdrasil_username,
            "yggdrasil_client_id": self.yggdrasil_client_id,
            "authlib_injector_path": self.authlib_injector_path,
            "download_source": self._source.value,
            "last_version": self.last_version,
            "accounts": self.accounts,
            "selected_account_id": self.selected_account_id,
        }
        try:
            save_json(self._config_file, data)
        except OSError as error:
            raise AppError(f"Could not save launcher settings: {error}")

    def login_microsoft(self, progress=None, cancellation=None) -> AuthSession:
        try:
            self.auth_session = microsoft_login(
                self.microsoft_client_id, progress, cancellation
            )
        except AuthenticationError as error:
            raise AppError(str(error))
        self._remember_account(self.auth_session)
        return self.auth_session

    def login_yggdrasil(self, password: str, progress=None, cancellation=None) -> AuthSession:
        try:
            self.auth_session = yggdrasil_login(
                self.yggdrasil_server, self.yggdrasil_username, password,
                progress, cancellation,
            )
        except AuthenticationError as error:
            raise AppError(str(error))
        self._remember_account(self.auth_session)
        return self.auth_session

    def login_yggdrasil_oauth(self, progress=None, cancellation=None) -> AuthSession:
        try:
            self.auth_session = yggdrasil_oauth_login(
                self.yggdrasil_server,
                self.yggdrasil_client_id,
                progress,
                cancellation,
            )
        except AuthenticationError as error:
            raise AppError(str(error))
        self._remember_account(self.auth_session)
        return self.auth_session

    def use_offline_account(self, username: str):
        username = username.strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{1,16}", username):
            raise AppError(
                "Offline player name must be 1 to 16 characters using letters, numbers, or underscores"
            )
        account = next(
            (
                item for item in self.accounts
                if item["auth_type"] == "offline"
                and item["username"] == username
            ),
            None,
        )
        if account is None:
            account = {"id": uuid.uuid4().hex}
            self.accounts.append(account)
        account.update({
            "username": username,
            "auth_type": "offline",
            "client_id": "",
            "yggdrasil_server": "",
            "yggdrasil_username": "",
        })
        self.auth_type = "offline"
        self.player_name = username
        self.auth_session = None
        self.selected_account_id = account["id"]
        self.save_config()
        return account

    def _remember_account(self, session: AuthSession):
        self.auth_type = session.auth_type
        self.player_name = session.username
        account = next(
            (
                item for item in self.accounts
                if item["auth_type"] == session.auth_type
                and item["username"] == session.username
                and item.get("yggdrasil_server", "") == session.yggdrasil_server
            ),
            None,
        )
        if account is None:
            account = {"id": uuid.uuid4().hex}
            self.accounts.append(account)
        account.update({
            "username": session.username,
            "auth_type": session.auth_type,
            "client_id": session.client_id,
            "yggdrasil_server": session.yggdrasil_server,
            "yggdrasil_username": (
                self.yggdrasil_username if session.auth_type == "yggdrasil" else ""
            ),
        })
        self.selected_account_id = account["id"]
        self.auth_session = session
        self._account_sessions[account["id"]] = session
        self.save_config()

    def _selected_account(self):
        return next(
            (item for item in self.accounts if item["id"] == self.selected_account_id),
            None,
        )

    def select_account(self, account_id: str):
        if account_id and not any(item["id"] == account_id for item in self.accounts):
            raise AppError("Selected account no longer exists")
        self.selected_account_id = account_id
        account = self._selected_account()
        self.auth_session = self._account_sessions.get(account_id) if account else None
        if account:
            self.auth_type = account["auth_type"]
            self.player_name = account["username"]
            if account["auth_type"] == "microsoft":
                self.microsoft_client_id = account.get(
                    "client_id", self.microsoft_client_id
                )
            elif account["auth_type"] == "yggdrasil":
                self.yggdrasil_client_id = account.get(
                    "client_id", self.yggdrasil_client_id
                )
            self.yggdrasil_server = account.get(
                "yggdrasil_server", self.yggdrasil_server
            )
            self.yggdrasil_username = account.get(
                "yggdrasil_username", self.yggdrasil_username
            )
        else:
            self.auth_type = "offline"
        self.save_config()
        return account

    def remove_account(self, account_id: str):
        account = next(
            (item for item in self.accounts if item["id"] == account_id), None
        )
        if account is None:
            raise AppError("Selected account no longer exists")
        self.accounts.remove(account)
        self._account_sessions.pop(account_id, None)
        if self.selected_account_id == account_id:
            self.selected_account_id = ""
            self.auth_session = None
            self.auth_type = "offline"
        self.save_config()

    def logout(self):
        self.auth_session = None
        self.auth_type = "offline"
        self.selected_account_id = ""
        self.save_config()

    def _load_instances(self):
        source_path = self._instances_file
        migrated = False
        if not os.path.isfile(self._instances_file):
            legacy_path = os.path.join(
                QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.AppConfigLocation
                ),
                "instances.json",
            )
            if os.path.isfile(legacy_path):
                source_path = legacy_path
                migrated = True
        if os.path.isfile(source_path):
            try:
                with open(source_path, encoding="utf-8") as file:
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
            if migrated:
                self._save_instances()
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
        self.save_config()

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
        session = self.auth_session
        return LaunchOptions(
            player_name=session.username if session else self.player_name,
            max_memory_mb=self.max_memory_mb,
            java_path=self.java_path,
            isolated=self.isolated,
            auth_uuid=session.uuid if session else "",
            access_token=session.access_token if session else "",
            user_type=session.user_type if session else "legacy",
            user_properties=session.user_properties if session else "{}",
            client_id=session.client_id if session else "",
            xuid=session.xuid if session else "",
            auth_type=session.auth_type if session else "offline",
            yggdrasil_server=session.yggdrasil_server if session else "",
            authlib_injector_path=self.authlib_injector_path,
        )

    def launch(self, version_id: str, progress: Optional[Progress] = None,
               cancellation=None):
        """Download anything missing, then start the game. Returns the process handle."""
        if not version_id:
            raise AppError("Select a version to launch")
        account = self._selected_account()
        if (
            account
            and account["auth_type"] != "offline"
            and self.auth_session is None
        ):
            raise AppError(
                f"Sign in to the saved {account['auth_type']} account "
                f"'{account['username']}' before launching"
            )
        if cancellation:
            cancellation.check()
        if (
            self.auth_session
            and self.auth_session.auth_type == "microsoft"
            and self.auth_session.expires_at
            and self.auth_session.expires_at <= time.time() + 60
        ):
            try:
                self.auth_session = refresh_microsoft_session(
                    self.auth_session, cancellation
                )
                if self.selected_account_id:
                    self._account_sessions[self.selected_account_id] = self.auth_session
            except AuthenticationError as error:
                raise AppError(str(error))
        elif (
            self.auth_session
            and self.auth_session.auth_type == "yggdrasil"
            and self.auth_session.expires_at
            and self.auth_session.expires_at <= time.time() + 60
        ):
            try:
                self.auth_session = refresh_yggdrasil_oauth_session(
                    self.auth_session
                )
                if self.selected_account_id:
                    self._account_sessions[self.selected_account_id] = (
                        self.auth_session
                    )
            except AuthenticationError as error:
                raise AppError(str(error))
        try:
            launcher = self._launcher()
            proc = launcher.launch(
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
        self.last_launch_save_error = ""
        try:
            self.save_config()
        except AppError as error:
            self.last_launch_save_error = str(error)
        if launcher.last_plan is not None:
            try:
                save_last_launch(
                    launcher.last_plan.command,
                    launcher.last_plan.cwd,
                    self._config_directory,
                )
            except OSError as error:
                command_error = f"Could not save launch command: {error}"
                self.last_launch_save_error = (
                    f"{self.last_launch_save_error}; {command_error}"
                    if self.last_launch_save_error else command_error
                )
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
