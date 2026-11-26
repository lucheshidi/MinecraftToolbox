# -*- coding: utf-8 -*-
"""Registry of every remote API the toolbox talks to (documented in docs/API.md, which is the contract).

All URLs live here; other modules must build requests through these helpers and
never hard-code hosts. Pure functions, no network access.

Docs:
  Mojang launcher meta  https://minecraft.wiki/w/Version_manifest.json
  BMCLAPI               https://bmclapidoc.bangbang93.com/
  Fabric meta           https://meta.fabricmc.net/ (Swagger UI)
  Quilt meta            https://meta.quiltmc.org/
  Maven metadata        https://maven.apache.org/ref/current/maven-repository-metadata/
"""
from enum import Enum
from urllib.parse import quote


class DownloadSource(Enum):
    MOJANG = "mojang"
    BMCLAPI = "bmclapi"


def parse_source(value) -> DownloadSource:
    if isinstance(value, DownloadSource):
        return value
    try:
        return DownloadSource(str(value).lower())
    except ValueError:
        raise ValueError(f"Unknown download source: {value!r}")


BMCLAPI_ROOT = "https://bmclapi2.bangbang93.com"

# ---- hosts (official)
MOJANG_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
MOJANG_ASSETS = "https://resources.download.minecraft.net"
FORGE_MAVEN = "https://maven.minecraftforge.net/net/minecraftforge/forge"
FORGE_PROMOS_URL = "https://files.minecraftforge.net/net/minecraftforge/forge/maven-metadata.json"
NEOFORGE_MAVEN = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
FABRIC_API_MAVEN = "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api"
LITELOADER_VERSIONS_URL = "http://dl.liteloader.com/versions/versions.json"
LITELOADER_FILES = "http://dl.liteloader.com/versions/com/mumfrey/liteloader"
DEFAULT_LIBRARY_REPO = "https://libraries.minecraft.net/"

_FABRIC_META = {DownloadSource.MOJANG: "https://meta.fabricmc.net",
                DownloadSource.BMCLAPI: BMCLAPI_ROOT + "/fabric-meta"}
# BMCLAPI's quilt-meta mirror answers 404 for /v3/versions/loader/{mc}, so Quilt always uses
# the official meta (its libraries still go through convert_url).
_QUILT_META = {DownloadSource.MOJANG: "https://meta.quiltmc.org",
               DownloadSource.BMCLAPI: "https://meta.quiltmc.org"}

# Official host prefix -> BMCLAPI mirror prefix.
MIRROR_RULES = [
    ("https://piston-meta.mojang.com", BMCLAPI_ROOT),
    ("https://piston-data.mojang.com", BMCLAPI_ROOT),
    ("https://launchermeta.mojang.com", BMCLAPI_ROOT),
    ("https://launcher.mojang.com", BMCLAPI_ROOT),
    ("https://resources.download.minecraft.net", BMCLAPI_ROOT + "/assets"),
    ("https://libraries.minecraft.net", BMCLAPI_ROOT + "/maven"),
    ("https://maven.minecraftforge.net", BMCLAPI_ROOT + "/maven"),
    ("https://maven.neoforged.net/releases", BMCLAPI_ROOT + "/maven"),
    ("https://maven.fabricmc.net", BMCLAPI_ROOT + "/maven"),
]

VERSION_MANIFEST_URLS = {
    DownloadSource.MOJANG: MOJANG_MANIFEST,
    DownloadSource.BMCLAPI: BMCLAPI_ROOT + "/mc/game/version_manifest_v2.json",
}
ASSETS_BASE = {
    DownloadSource.MOJANG: MOJANG_ASSETS,
    DownloadSource.BMCLAPI: BMCLAPI_ROOT + "/assets",
}


def convert_url(url: str, source: DownloadSource) -> str:
    """Rewrite an official Mojang/maven URL for the chosen source."""
    if source == DownloadSource.MOJANG:
        return url
    for official, mirror in MIRROR_RULES:
        if url.startswith(official):
            return mirror + url[len(official):]
    return url


# ---- game
def version_manifest_url(source: DownloadSource) -> str:
    return VERSION_MANIFEST_URLS[source]


def asset_url(source: DownloadSource, sha1: str) -> str:
    return f"{ASSETS_BASE[source]}/{sha1[:2]}/{sha1}"


# ---- loader listings
def forge_list_url(source: DownloadSource, mc: str) -> str:
    """BMCLAPI: GET /forge/minecraft/{mc}. Official: promotions maven-metadata.json."""
    return (f"{BMCLAPI_ROOT}/forge/minecraft/{mc}"
            if source == DownloadSource.BMCLAPI else FORGE_PROMOS_URL)


def meta_base(loader: str, source: DownloadSource) -> tuple:
    """(base url, api version) of the Fabric ('fabric', v2) / Quilt ('quilt', v3) meta."""
    if loader == "fabric":
        return _FABRIC_META[source], "v2"
    return _QUILT_META[source], "v3"


def meta_loader_list_url(loader: str, source: DownloadSource, mc: str) -> str:
    base, ver = meta_base(loader, source)
    return f"{base}/{ver}/versions/loader/{mc}"


def meta_profile_url(loader: str, source: DownloadSource, mc: str, loader_version: str) -> str:
    base, ver = meta_base(loader, source)
    return f"{base}/{ver}/versions/loader/{mc}/{loader_version}/profile/json"


def fabric_api_list_url() -> str:
    """Official only (BMCLAPI has no Fabric API listing)."""
    return FABRIC_API_MAVEN + "/maven-metadata.xml"


def neoforge_list_url(source: DownloadSource, mc: str) -> str:
    return (f"{BMCLAPI_ROOT}/neoforge/list/{mc}"
            if source == DownloadSource.BMCLAPI else NEOFORGE_MAVEN + "/maven-metadata.xml")


def liteloader_list_url(source: DownloadSource, mc: str) -> str:
    return (f"{BMCLAPI_ROOT}/liteloader/list?mcversion={mc}"
            if source == DownloadSource.BMCLAPI else LITELOADER_VERSIONS_URL)


# ---- loader artifacts
def forge_installer_url(mc: str, version: str) -> str:
    full = f"{mc}-{version}"
    return f"{FORGE_MAVEN}/{full}/forge-{full}-installer.jar"


def neoforge_installer_url(version: str) -> str:
    return f"{NEOFORGE_MAVEN}/{version}/neoforge-{version}-installer.jar"


def fabric_api_jar_url(version: str) -> str:
    return f"{FABRIC_API_MAVEN}/{version}/fabric-api-{version}.jar"


def optifine_list_url(mc: str) -> str:
    """BMCLAPI only (OptiFine has no public API): GET /optifine/{mc}."""
    return f"{BMCLAPI_ROOT}/optifine/{quote(mc)}"


def optifine_download_url(mc: str, type_: str, patch: str) -> str:
    return f"{BMCLAPI_ROOT}/optifine/{quote(mc)}/{quote(type_)}/{quote(patch)}"


def liteloader_download_url(source: DownloadSource, version: str, mc: str, file: str) -> str:
    if source == DownloadSource.BMCLAPI:
        return f"{BMCLAPI_ROOT}/liteloader/download?version={quote(version)}"
    return f"{LITELOADER_FILES}/{mc}/{file}"
