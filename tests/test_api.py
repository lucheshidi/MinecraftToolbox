# -*- coding: utf-8 -*-
"""URL builders must match docs/API.md. No network access."""
import unittest

from src.api import endpoints as api
from src.api.endpoints import DownloadSource as S

BM = "https://bmclapi2.bangbang93.com"


class EndpointTests(unittest.TestCase):
    def test_parse_source(self):
        self.assertIs(api.parse_source("BMCLAPI"), S.BMCLAPI)
        self.assertIs(api.parse_source(S.MOJANG), S.MOJANG)
        with self.assertRaises(ValueError):
            api.parse_source("nope")

    def test_game(self):
        self.assertEqual(api.version_manifest_url(S.MOJANG),
                         "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
        self.assertEqual(api.version_manifest_url(S.BMCLAPI), BM + "/mc/game/version_manifest_v2.json")
        self.assertEqual(api.asset_url(S.BMCLAPI, "abcd"), BM + "/assets/ab/abcd")
        self.assertEqual(api.asset_url(S.MOJANG, "abcd"), "https://resources.download.minecraft.net/ab/abcd")

    def test_loader_listings(self):
        self.assertEqual(api.forge_list_url(S.BMCLAPI, "1.20.1"), BM + "/forge/minecraft/1.20.1")
        self.assertTrue(api.forge_list_url(S.MOJANG, "1.20.1").endswith("maven-metadata.json"))
        self.assertEqual(api.meta_loader_list_url("fabric", S.MOJANG, "1.20.1"),
                         "https://meta.fabricmc.net/v2/versions/loader/1.20.1")
        self.assertEqual(api.meta_loader_list_url("quilt", S.BMCLAPI, "1.20.1"),
                         "https://meta.quiltmc.org/v3/versions/loader/1.20.1")
        self.assertEqual(api.neoforge_list_url(S.MOJANG, "1.21.1"),
                         "https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml")
        self.assertEqual(api.neoforge_list_url(S.BMCLAPI, "1.21.1"), BM + "/neoforge/list/1.21.1")
        self.assertEqual(api.liteloader_list_url(S.BMCLAPI, "1.12.2"), BM + "/liteloader/list?mcversion=1.12.2")
        self.assertEqual(api.liteloader_list_url(S.MOJANG, "1.12.2"), "http://dl.liteloader.com/versions/versions.json")

    def test_artifacts(self):
        self.assertEqual(api.meta_profile_url("fabric", S.BMCLAPI, "1.20.1", "0.15.0"),
                         BM + "/fabric-meta/v2/versions/loader/1.20.1/0.15.0/profile/json")
        self.assertEqual(api.forge_installer_url("1.20.1", "47.2.0"),
                         "https://maven.minecraftforge.net/net/minecraftforge/forge/1.20.1-47.2.0/forge-1.20.1-47.2.0-installer.jar")
        self.assertTrue(api.neoforge_installer_url("21.1.1").endswith("/21.1.1/neoforge-21.1.1-installer.jar"))
        self.assertTrue(api.fabric_api_jar_url("0.92.0+1.20.1").endswith("fabric-api-0.92.0+1.20.1.jar"))
        self.assertEqual(api.liteloader_download_url(S.BMCLAPI, "1.12.2-SNAPSHOT", "1.12.2", "f.jar"),
                         BM + "/liteloader/download?version=1.12.2-SNAPSHOT")
        self.assertEqual(api.liteloader_download_url(S.MOJANG, "x", "1.12.2", "f.jar"),
                         "http://dl.liteloader.com/versions/com/mumfrey/liteloader/1.12.2/f.jar")

    def test_convert_url(self):
        self.assertEqual(api.convert_url("https://maven.fabricmc.net/a.jar", S.BMCLAPI), BM + "/maven/a.jar")
        self.assertEqual(api.convert_url("https://maven.fabricmc.net/a.jar", S.MOJANG),
                         "https://maven.fabricmc.net/a.jar")


if __name__ == "__main__":
    unittest.main()
