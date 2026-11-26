# Network API reference

This document is the contract for every remote call the toolbox makes. The code
in `src/api/` implements it; nothing else in the project may hard-code a host or
open a connection.

| Module | Responsibility |
| --- | --- |
| `src/api/endpoints.py` | `DownloadSource`, `parse_source`, every URL builder, `convert_url` (official → mirror). Pure functions, **no network access**. |
| `src/api/http.py` | `http_get(url, timeout)` – the only function that performs HTTP; `Fetch` type alias. |

Everything else (`src/download/*`, `src/controller.py`) receives an injectable
`fetch: Callable[[str], bytes]` (default `http_get`) and builds URLs through
`src.api.endpoints`. Tests inject a fake `fetch`, so no test touches the network.

HTTP details: `GET` only, header `User-Agent: MinecraftToolbox/0.1`, 15 s timeout,
no authentication. Failures raise `urllib` exceptions; callers wrap them in
`ManifestError` / `LoaderError` / `AppError`.

## Download sources

`DownloadSource.MOJANG` (`"mojang"`, official hosts) and `DownloadSource.BMCLAPI`
(`"bmclapi"`, mirror at `https://bmclapi2.bangbang93.com`, docs
<https://bmclapidoc.bangbang93.com/>). `parse_source()` accepts either the enum or
its (case-insensitive) string value and raises `ValueError` otherwise.

### Official → mirror rewriting (`convert_url`)

Version JSON and Maven artifact URLs always come in official form and are rewritten
by prefix for BMCLAPI. Unknown hosts are returned unchanged.

| Official prefix | BMCLAPI prefix |
| --- | --- |
| `https://piston-meta.mojang.com` | `https://bmclapi2.bangbang93.com` |
| `https://piston-data.mojang.com` | `https://bmclapi2.bangbang93.com` |
| `https://launchermeta.mojang.com` | `https://bmclapi2.bangbang93.com` |
| `https://launcher.mojang.com` | `https://bmclapi2.bangbang93.com` |
| `https://resources.download.minecraft.net` | `https://bmclapi2.bangbang93.com/assets` |
| `https://libraries.minecraft.net` | `https://bmclapi2.bangbang93.com/maven` |
| `https://maven.minecraftforge.net` | `https://bmclapi2.bangbang93.com/maven` |
| `https://maven.neoforged.net/releases` | `https://bmclapi2.bangbang93.com/maven` |
| `https://maven.fabricmc.net` | `https://bmclapi2.bangbang93.com/maven` |

## Game

| Function | Mojang | BMCLAPI | Response |
| --- | --- | --- | --- |
| `version_manifest_url(source)` | `https://piston-meta.mojang.com/mc/game/version_manifest_v2.json` | `{BMCLAPI}/mc/game/version_manifest_v2.json` | JSON `{"versions": [{id, type, url, releaseTime}]}` ([wiki](https://minecraft.wiki/w/Version_manifest.json)) |
| *(version JSON)* | `VersionInfo.url` from the manifest | same, passed through `convert_url` | Version JSON (`downloads.client`, `libraries`, `assetIndex`) |
| `asset_url(source, sha1)` | `https://resources.download.minecraft.net/{sha1[:2]}/{sha1}` | `{BMCLAPI}/assets/{sha1[:2]}/{sha1}` | Raw asset object |

Client jar and library URLs are taken from the version JSON and passed through
`convert_url`.

## Mod loaders

`mc` is the Minecraft version, e.g. `1.20.1`.

### Listings

| Loader | Function | Mojang / official | BMCLAPI | Format |
| --- | --- | --- | --- | --- |
| Forge | `forge_list_url(source, mc)` | `https://files.minecraftforge.net/net/minecraftforge/forge/maven-metadata.json` | `{BMCLAPI}/forge/minecraft/{mc}` | official: `{"1.20.1": ["1.20.1-47.2.0", …]}`; BMCLAPI: `[{"version": "47.2.0", …}]` |
| Fabric | `meta_loader_list_url("fabric", source, mc)` | `https://meta.fabricmc.net/v2/versions/loader/{mc}` | `{BMCLAPI}/fabric-meta/v2/versions/loader/{mc}` | `[{"loader": {"version", "stable"}}]` ([meta](https://meta.fabricmc.net/)) |
| Quilt | `meta_loader_list_url("quilt", source, mc)` | `https://meta.quiltmc.org/v3/versions/loader/{mc}` | *(same, official only: the BMCLAPI mirror returns 404 for this route)* | same schema as Fabric ([meta](https://meta.quiltmc.org/)) |
| Fabric API | `fabric_api_list_url()` | `https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/maven-metadata.xml` | *(same, official only)* | Maven metadata XML; versions look like `0.92.0+1.20.1` |
| NeoForge | `neoforge_list_url(source, mc)` | `https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml` | `{BMCLAPI}/neoforge/list/{mc}` | official: Maven XML filtered by prefix (`1.21.1` → `21.1.`); BMCLAPI: JSON list with `version` / `rawVersion` |
| LiteLoader | `liteloader_list_url(source, mc)` | `http://dl.liteloader.com/versions/versions.json` | `{BMCLAPI}/liteloader/list?mcversion={mc}` | official: `versions.json` (`versions[mc].artefacts`); BMCLAPI: JSON list with `build` |

| OptiFine | `optifine_list_url(mc)` | *(none: always BMCLAPI)* | `{BMCLAPI}/optifine/{mc}` | `[{"type": "HD_U", "patch": "I6", "filename", "forge"?}]` |

Fabric API is **not** a loader: `LoaderType.FABRIC_API` is only used by the Fabric/Quilt
"also install Fabric API" option and is not listed on the install page.

### Install-time requests

| Purpose | Function | URL |
| --- | --- | --- |
| Fabric / Quilt launcher profile | `meta_profile_url(loader, source, mc, loader_version)` | `{meta base}/{v2\|v3}/versions/loader/{mc}/{loader_version}/profile/json` |
| Forge installer | `forge_installer_url(mc, version)` | `https://maven.minecraftforge.net/net/minecraftforge/forge/{mc}-{version}/forge-{mc}-{version}-installer.jar` |
| NeoForge installer | `neoforge_installer_url(version)` | `https://maven.neoforged.net/releases/net/neoforged/neoforge/{version}/neoforge-{version}-installer.jar` |
| Fabric API jar | `fabric_api_jar_url(version)` | `https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/{version}/fabric-api-{version}.jar` |
| LiteLoader jar | `liteloader_download_url(source, version, mc, file)` | official: `http://dl.liteloader.com/versions/com/mumfrey/liteloader/{mc}/{file}`; BMCLAPI: `{BMCLAPI}/liteloader/download?version={version}` |
| OptiFine jar | `optifine_download_url(mc, type, patch)` | *(always BMCLAPI)* | `{BMCLAPI}/optifine/{mc}/{type}/{patch}` |
| Profile libraries | `DEFAULT_LIBRARY_REPO` | `https://libraries.minecraft.net/` (used when a profile library has no `url`) |

Installer / jar URLs are built in official form and then rewritten with
`convert_url(url, source)` by the caller; the LiteLoader builder is already
source-aware.

## Rules for contributors

1. Add or change a URL **here first**, then in `src/api/endpoints.py`.
2. Never write a host name or call `urllib` outside `src/api/`.
3. Keep `endpoints.py` free of I/O; keep `http.py` free of URL knowledge.
4. Consumers take `fetch` as a parameter so tests can stub it.
