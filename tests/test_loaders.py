# -*- coding: utf-8 -*-
import json
import os
import tempfile
import types
import unittest

from src.download.loaders import (LoaderError, LoaderType, LoaderVersion, fetch_loader_versions,
                                  install_loader, maven_path, neoforge_prefix, parse_fabric_api,
                                  parse_forge, parse_liteloader, parse_meta_loaders, parse_neoforge)
from src.api.endpoints import DownloadSource

MOJ, BM = DownloadSource.MOJANG, DownloadSource.BMCLAPI

MAVEN_XML = """<metadata><versioning><versions>
<version>0.91.0+1.20.1</version><version>0.92.0+1.20.1</version><version>0.100.0+1.20.1</version>
<version>0.93.0+1.20.2</version></versions></versioning></metadata>"""
NEO_XML = """<metadata><versioning><versions>
<version>20.4.1-beta</version><version>20.4.237</version><version>20.4.80-beta</version>
<version>21.0.5</version></versions></versioning></metadata>"""
META_LIST = [{"loader": {"version": "0.15.11", "stable": True}},
             {"loader": {"version": "0.16.0-beta", "stable": False}}]


class FakeNet:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url):
        self.calls.append(url)
        for k, v in self.routes.items():
            if url == k or url.startswith(k):
                return v if isinstance(v, bytes) else v() if callable(v) else json.dumps(v).encode()
        raise OSError("404 " + url)


class ParseTests(unittest.TestCase):
    def test_forge_bmcl_and_official(self):
        bm = parse_forge(json.dumps([{"version": "47.1.0"}, {"version": "47.2.0"}, {"version": "9.0.1"}]), "1.20.1", BM)
        self.assertEqual([v.version for v in bm], ["47.2.0", "47.1.0", "9.0.1"])
        self.assertTrue(bm[0].url.startswith("https://bmclapi2.bangbang93.com/maven/net/minecraftforge/forge/1.20.1-47.2.0/"))
        off = parse_forge({"1.20.1": ["1.20.1-47.1.0"], "1.19": ["1.19-41.0.0"]}, "1.20.1", MOJ)
        self.assertEqual(len(off), 1)
        self.assertTrue(off[0].url.startswith("https://maven.minecraftforge.net/"))
        self.assertEqual(parse_forge({}, "1.7", MOJ), [])
        for bad in ["nope", json.dumps([{"x": 1}]), json.dumps({"1.20.1": ["wrong"]}), "3"]:
            with self.assertRaises(LoaderError):
                parse_forge(bad, "1.20.1", MOJ)

    def test_fabric_quilt(self):
        vs = parse_meta_loaders(META_LIST, LoaderType.FABRIC, "1.20.1")
        self.assertEqual([(v.version, v.stable) for v in vs], [("0.15.11", True), ("0.16.0-beta", False)])
        with self.assertRaises(LoaderError):
            parse_meta_loaders(json.dumps([{"nope": 1}]), LoaderType.QUILT, "1.20.1")
        with self.assertRaises(LoaderError):
            parse_meta_loaders("{}", LoaderType.QUILT, "1.20.1")

    def test_fabric_api(self):
        vs = parse_fabric_api(MAVEN_XML, "1.20.1", BM)
        self.assertEqual([v.version for v in vs], ["0.100.0+1.20.1", "0.92.0+1.20.1", "0.91.0+1.20.1"])
        self.assertTrue(vs[0].url.startswith("https://maven.fabricmc.net/"))  # mirror has no Fabric API
        self.assertEqual(parse_fabric_api(MAVEN_XML.encode(), "1.99", MOJ), [])
        with self.assertRaises(LoaderError):
            parse_fabric_api("<broken", "1.20.1", MOJ)

    def test_neoforge(self):
        self.assertEqual(neoforge_prefix("1.20.4"), "20.4.")
        self.assertEqual(neoforge_prefix("1.21"), "21.0.")
        with self.assertRaises(LoaderError):
            neoforge_prefix("24w01a")
        vs = parse_neoforge(NEO_XML, "1.20.4", MOJ)
        self.assertEqual([v.version for v in vs], ["20.4.237", "20.4.80-beta", "20.4.1-beta"])
        self.assertEqual([v.stable for v in vs], [True, False, False])
        bm = parse_neoforge(json.dumps([{"version": "20.4.237", "rawVersion": "neoforge-20.4.237"}]), "1.20.4", BM)
        self.assertEqual(bm[0].version, "20.4.237")
        self.assertIn("bmclapi2", bm[0].url)
        with self.assertRaises(LoaderError):
            parse_neoforge(json.dumps([{}]), "1.20.4", BM)

    def test_liteloader(self):
        bm = parse_liteloader(json.dumps([{"version": "1.12.2-SNAPSHOT", "build": {
            "tweakClass": "T", "file": "liteloader-1.12.2-SNAPSHOT.jar", "libraries": [{"name": "a:b:1"}]}}]),
            "1.12.2", BM)
        self.assertEqual(bm[0].extra["tweakClass"], "T")
        self.assertIn("/liteloader/download?version=1.12.2-SNAPSHOT", bm[0].url)
        official = {"versions": {"1.12.2": {"artefacts": {"com.mumfrey:liteloader": {
            "latest": {"file": "liteloader-1.12.2-SNAPSHOT.jar", "version": "1.12.2-SNAPSHOT"}}}}}}
        off = parse_liteloader(official, "1.12.2", MOJ)
        self.assertEqual(off[0].version, "1.12.2-SNAPSHOT")
        self.assertEqual(parse_liteloader(official, "1.8", MOJ), [])
        with self.assertRaises(LoaderError):
            parse_liteloader(json.dumps([{"version": "x"}]), "1.12.2", BM)

    def test_maven_path(self):
        self.assertEqual(maven_path("net.fabricmc:fabric-loader:0.15.11"),
                         "net/fabricmc/fabric-loader/0.15.11/fabric-loader-0.15.11.jar")
        self.assertTrue(maven_path("a.b:c:1:nat").endswith("c-1-nat.jar"))
        with self.assertRaises(LoaderError):
            maven_path("bad")


class FetchDispatchTests(unittest.TestCase):
    def test_urls_per_source(self):
        cases = {
            LoaderType.FORGE: ("/forge/minecraft/1.20.1", [{"version": "1"}], {"1.20.1": ["1.20.1-1"]}),
            LoaderType.FABRIC: ("fabric-meta/v2/versions/loader/1.20.1", META_LIST, META_LIST),
            LoaderType.QUILT: ("meta.quiltmc.org/v3/versions/loader/1.20.1", META_LIST, META_LIST),
            LoaderType.NEOFORGE: ("/neoforge/list/1.20.4", [{"version": "20.4.1"}], NEO_XML.encode()),
            LoaderType.LITELOADER: ("/liteloader/list?mcversion=1.12.2", [], {"versions": {}}),
        }
        for loader, (frag, bm_data, off_data) in cases.items():
            mc = {"neoforge": "1.20.4", "liteloader": "1.12.2"}.get(loader.value, "1.20.1")
            net = FakeNet({"": json.dumps(bm_data).encode()})
            fetch_loader_versions(net, loader, mc, BM)
            self.assertIn(frag, net.calls[0], loader)
            net = FakeNet({"": off_data if isinstance(off_data, bytes) else json.dumps(off_data).encode()})
            fetch_loader_versions(net, loader, mc, MOJ)
            self.assertNotIn("bmclapi2", net.calls[0], loader)
        net = FakeNet({"": MAVEN_XML.encode()})
        self.assertEqual(len(fetch_loader_versions(net, LoaderType.FABRIC_API, "1.20.1", MOJ)), 3)

    def test_network_error_propagates(self):
        with self.assertRaises(OSError):
            fetch_loader_versions(FakeNet({}), LoaderType.FABRIC, "1.20.1", MOJ)


class InstallTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = t.name

    def test_fabric_install_writes_profile_and_libs(self):
        profile = {"id": "fabric-loader-0.15.11-1.20.1", "inheritsFrom": "1.20.1", "libraries": [
            {"name": "net.fabricmc:fabric-loader:0.15.11", "url": "https://maven.fabricmc.net/"},
            {"name": "org.ow2.asm:asm:9.6", "url": "https://maven.fabricmc.net/"}]}
        net = FakeNet({"https://bmclapi2.bangbang93.com/fabric-meta/v2/versions/loader/1.20.1/0.15.11/profile/json": profile,
                       "https://bmclapi2.bangbang93.com/maven/": b"jar"})
        lv = LoaderVersion(LoaderType.FABRIC, "1.20.1", "0.15.11")
        vid = install_loader(self.root, lv, BM, net)
        self.assertEqual(vid, "fabric-loader-0.15.11-1.20.1")
        self.assertTrue(os.path.isfile(os.path.join(self.root, "libraries/net/fabricmc/fabric-loader/0.15.11/fabric-loader-0.15.11.jar")))
        with open(os.path.join(self.root, "versions", vid, vid + ".json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["inheritsFrom"], "1.20.1")

    def test_quilt_uses_v3_and_failure_raises(self):
        lv = LoaderVersion(LoaderType.QUILT, "1.20.1", "0.26.0")
        profile = {"id": "quilt-loader-0.26.0-1.20.1", "libraries": [{"name": "a:b:1", "url": "https://x.org/"}]}
        net = FakeNet({"https://meta.quiltmc.org/v3/versions/loader/1.20.1/0.26.0/profile/json": profile})
        with self.assertRaises(LoaderError):  # library download 404s
            install_loader(self.root, lv, MOJ, net)
        self.assertFalse(os.path.exists(os.path.join(self.root, "versions")))
        with self.assertRaises(LoaderError):
            install_loader(self.root, lv, MOJ, FakeNet({"": b"{}"}))

    def test_forge_installer_runs(self):
        lv = parse_forge([{"version": "47.2.0"}], "1.20.1", BM)[0]
        cmds = []
        runner = lambda c: cmds.append(c) or types.SimpleNamespace(returncode=0, stderr=b"")
        vid = install_loader(self.root, lv, BM, FakeNet({"https://bmclapi2": b"installer"}), runner=runner)
        self.assertEqual(vid, "1.20.1-forge-47.2.0")
        self.assertEqual(cmds[0][:3], ["java", "-jar", os.path.join(self.root, "installers/forge-1.20.1-47.2.0-installer.jar")])
        self.assertIn("--installClient", cmds[0])
        self.assertTrue(os.path.isfile(os.path.join(self.root, "launcher_profiles.json")))

    def test_installer_failure(self):
        lv = parse_neoforge(NEO_XML, "1.20.4", MOJ)[0]
        bad = lambda c: types.SimpleNamespace(returncode=1, stderr=b"boom")
        with self.assertRaises(LoaderError) as cm:
            install_loader(self.root, lv, MOJ, FakeNet({"https://maven.neoforged.net": b"x"}), runner=bad)
        self.assertIn("boom", str(cm.exception))
        with self.assertRaises(LoaderError):
            install_loader(self.root, LoaderVersion(LoaderType.FORGE, "1", "2"), MOJ, FakeNet({}))

    def test_liteloader_install(self):
        lv = parse_liteloader(json.dumps([{"version": "1.12.2-SNAPSHOT", "build": {"tweakClass": "T"}}]), "1.12.2", BM)[0]
        with self.assertRaises(LoaderError):  # vanilla parent must exist first
            install_loader(self.root, lv, BM, FakeNet({"https://bmclapi2": b"jar"}))
        pj = os.path.join(self.root, "versions", "1.12.2", "1.12.2.json")
        os.makedirs(os.path.dirname(pj))
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({"id": "1.12.2", "minecraftArguments": "--username ${auth_player_name}"}, f)
        vid = install_loader(self.root, lv, BM, FakeNet({"https://bmclapi2": b"jar"}))
        with open(os.path.join(self.root, "versions", vid, vid + ".json"), encoding="utf-8") as f:
            j = json.load(f)
        self.assertEqual(j["inheritsFrom"], "1.12.2")
        self.assertEqual(j["minecraftArguments"], "--username ${auth_player_name} --tweakClass T")
        self.assertTrue(os.path.isfile(os.path.join(
            self.root, "libraries/com/mumfrey/liteloader/1.12.2-SNAPSHOT/liteloader-1.12.2-SNAPSHOT.jar")))

    def test_fabric_api_install_to_mods(self):
        lv = parse_fabric_api(MAVEN_XML, "1.20.1", MOJ)[0]
        mods = os.path.join(self.root, "mods")
        p = install_loader(mods, lv, MOJ, FakeNet({"https://maven.fabricmc.net": b"jar"}))
        self.assertEqual(os.path.basename(p), "fabric-api-0.100.0+1.20.1.jar")
        self.assertTrue(os.path.isfile(p))


if __name__ == "__main__":
    unittest.main()
