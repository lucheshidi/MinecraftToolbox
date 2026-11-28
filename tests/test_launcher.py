# -*- coding: utf-8 -*-
"""Launch pipeline tests: no network, no Java, no game is ever started."""
import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from src.api.endpoints import DownloadSource
from src.download.loaders import (LoaderError, LoaderType, LoaderVersion, install_loader,
                                  loader_incompatibility, parse_optifine)
from src.download.versions import resolve_libraries, rules_allow
from src.game.launcher import (GameLauncher, JavaInfo, LaunchError, LaunchOptions, build_command,
                               build_asset_tasks_checked, choose_java, ensure_files, extract_natives, offline_uuid,
                               parse_java_major, resolve_version, LAUNCHER_VERSION)
from src.project_config import launcher_version

BM = DownloadSource.BMCLAPI
J8, J17, J21 = JavaInfo("j8", 8), JavaInfo("j17", 17), JavaInfo("j21", 21)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f)


def zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return buf.getvalue()


def sha1(b):
    return hashlib.sha1(b).hexdigest()


class JavaTests(unittest.TestCase):
    def test_major(self):
        self.assertEqual([parse_java_major(x) for x in ("1.8.0_392", "17.0.9", "21", "25.0.4.1", "")],
                         [8, 17, 21, 25, 0])

    def test_choose(self):
        self.assertEqual(choose_java([J21, J17], 17), J17)       # smallest sufficient
        self.assertEqual(choose_java([J8, J21], 21), J21)
        self.assertEqual(choose_java([J8, J17], 8), J8)
        with self.assertRaises(LaunchError):
            choose_java([J17, J21], 8)                           # Java 8 games need exactly 8
        with self.assertRaises(LaunchError):
            choose_java([J8], 17)


class RuleTests(unittest.TestCase):
    def test_rules(self):
        self.assertTrue(rules_allow(None))
        rules = [{"action": "allow"}, {"action": "disallow", "os": {"name": "osx"}}]
        self.assertTrue(rules_allow(rules, "windows"))
        self.assertFalse(rules_allow(rules, "osx"))
        arch = [{"action": "allow", "os": {"name": "windows", "arch": "x86"}}]
        self.assertFalse(rules_allow(arch, "windows", "x64"))
        feat = [{"action": "allow", "features": {"is_demo_user": True}}]
        self.assertFalse(rules_allow(feat, features={}))
        self.assertTrue(rules_allow(feat, features={"is_demo_user": True}))

    def test_resolve_libraries_natives_and_dedupe(self):
        vj = {"libraries": [
            {"name": "org.lwjgl.lwjgl:lwjgl-platform:2.9.4", "natives": {"windows": "natives-windows", "linux": "natives-linux"},
             "extract": {"exclude": ["META-INF/"]},
             "downloads": {"classifiers": {"natives-windows": {"path": "p/n-win.jar", "url": "https://libraries.minecraft.net/p/n-win.jar", "sha1": "s"}}}},
            {"name": "org.lwjgl:lwjgl:3.3.1:natives-windows",
             "downloads": {"artifact": {"path": "org/lwjgl/lwjgl/3.3.1/lwjgl-3.3.1-natives-windows.jar", "url": "https://x/y.jar"}},
             "rules": [{"action": "allow", "os": {"name": "windows"}}]},
            {"name": "org.lwjgl:lwjgl:3.3.1:natives-linux",
             "downloads": {"artifact": {"path": "l.jar", "url": "https://x/l.jar"}},
             "rules": [{"action": "allow", "os": {"name": "linux"}}]},
            {"name": "a:b:2", "downloads": {"artifact": {"path": "a/b/2/b-2.jar", "url": "u"}}},
            {"name": "a:b:1", "downloads": {"artifact": {"path": "a/b/1/b-1.jar", "url": "u"}}},
            {"name": "net.fabricmc:intermediary:1.20", "url": "https://maven.fabricmc.net/"},
        ]}
        libs = resolve_libraries(vj, "windows", "x64")
        self.assertEqual([l.path for l in libs], [
            "p/n-win.jar", "org/lwjgl/lwjgl/3.3.1/lwjgl-3.3.1-natives-windows.jar", "a/b/2/b-2.jar",
            "net/fabricmc/intermediary/1.20/intermediary-1.20.jar"])
        self.assertFalse(libs[0].classpath)   # old-style natives are unpacked, never on the classpath
        self.assertTrue(libs[0].native and libs[0].exclude == ("META-INF/",))
        self.assertTrue(libs[1].classpath and libs[1].native)
        self.assertEqual(libs[3].url, "https://maven.fabricmc.net/net/fabricmc/intermediary/1.20/intermediary-1.20.jar")


class VersionJsonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def vanilla(self, vid="1.20.1", **extra):
        j = {"id": vid, "type": "release", "mainClass": "net.minecraft.client.main.Main",
             "assets": "12", "assetIndex": {"id": "12", "url": "https://piston-meta.mojang.com/ai/12.json"},
             "javaVersion": {"majorVersion": 17},
             "downloads": {"client": {"url": "https://piston-data.mojang.com/c.jar"}},
             "libraries": [{"name": "a:vanilla:1", "downloads": {"artifact": {"path": "a/vanilla/1/vanilla-1.jar", "url": "https://libraries.minecraft.net/a/vanilla/1/vanilla-1.jar"}}}],
             "arguments": {"game": ["--username", "${auth_player_name}", "--version", "${version_name}",
                                    "--gameDir", "${game_directory}", "--assetsDir", "${assets_root}",
                                    "--assetIndex", "${assets_index_name}", "--uuid", "${auth_uuid}",
                                    "--accessToken", "${auth_access_token}",
                                    {"rules": [{"action": "allow", "features": {"is_demo_user": True}}], "value": "--demo"}],
                           "jvm": [{"rules": [{"action": "allow", "os": {"name": "osx"}}], "value": "-XstartOnFirstThread"},
                                   "-Djava.library.path=${natives_directory}", "-cp", "${classpath}"]}}
        j.update(extra)
        write_json(os.path.join(self.root, "versions", vid, vid + ".json"), j)
        return j

    def test_inheritance_merges_and_overrides(self):
        self.vanilla()
        write_json(os.path.join(self.root, "versions", "fab", "fab.json"), {
            "id": "fab", "inheritsFrom": "1.20.1", "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotClient",
            "libraries": [{"name": "net.fabricmc:fabric-loader:0.15", "url": "https://maven.fabricmc.net/"}],
            "arguments": {"game": [], "jvm": ["-DFabricMcEmulation="]}})
        v = resolve_version(self.root, "fab")
        self.assertEqual(v["id"], "fab")
        self.assertEqual(v["mainClass"], "net.fabricmc.loader.impl.launch.knot.KnotClient")
        self.assertEqual(v["_clientJar"], "1.20.1")
        self.assertEqual([l["name"] for l in v["libraries"]], ["net.fabricmc:fabric-loader:0.15", "a:vanilla:1"])
        self.assertIn("-DFabricMcEmulation=", v["arguments"]["jvm"])
        self.assertIn("--username", v["arguments"]["game"])
        self.assertEqual(v["assetIndex"]["id"], "12")

    def test_cycle_and_missing(self):
        write_json(os.path.join(self.root, "versions", "a", "a.json"), {"id": "a", "inheritsFrom": "b"})
        write_json(os.path.join(self.root, "versions", "b", "b.json"), {"id": "b", "inheritsFrom": "a"})
        with self.assertRaises(LaunchError):
            resolve_version(self.root, "a")
        with self.assertRaises(LaunchError):
            resolve_version(self.root, "nope")

    def test_build_command_modern(self):
        self.vanilla()
        v = resolve_version(self.root, "1.20.1")
        plan = build_command(self.root, v, LaunchOptions("Steve", 3000), J17,
                             {"index": "12", "root": os.path.join(self.root, "assets"), "game_assets": "ga"},
                             "windows", "x64")
        c = plan.command
        self.assertEqual(c[0], "j17")
        self.assertIn("-Xmx3000m", c)
        self.assertIn("-Dminecraft.launcher.brand=MinecraftToolbox", c)
        self.assertIn(
            f"-Dminecraft.launcher.version={LAUNCHER_VERSION}", c
        )
        self.assertEqual(
            launcher_version("0c85fbc123456789"), "0.1-g0c85fbc"
        )
        self.assertNotIn("-XstartOnFirstThread", c)       # osx-only rule
        self.assertNotIn("--demo", c)                      # feature rule off
        i = c.index("-cp")
        cp = c[i + 1].split(";")
        self.assertTrue(cp[0].endswith(os.path.join("libraries", "a", "vanilla", "1", "vanilla-1.jar")))
        self.assertTrue(cp[-1].endswith(os.path.join("versions", "1.20.1", "1.20.1.jar")))
        self.assertEqual(c[c.index("net.minecraft.client.main.Main") + 1:][:2], ["--username", "Steve"])
        self.assertEqual(c[c.index("--uuid") + 1], offline_uuid("Steve"))
        self.assertTrue(any(a.startswith("-Djava.library.path=") and a.endswith("natives") for a in c))
        self.assertFalse(any("${" in a for a in c))        # every placeholder resolved
        self.assertEqual(plan.cwd, self.root)
        iso = build_command(self.root, v, LaunchOptions(isolated=True), J17,
                            {"index": "12", "root": "r", "game_assets": "r"}, "windows", "x64")
        self.assertEqual(iso.cwd, os.path.join(self.root, "versions", "1.20.1"))

    def test_build_command_legacy_adds_missing_jvm_args(self):
        j = self.vanilla("1.8.9", minecraftArguments="--username ${auth_player_name} --gameDir ${game_directory} --assetsDir ${assets_root}")
        j.pop("arguments"); write_json(os.path.join(self.root, "versions", "1.8.9", "1.8.9.json"), j)
        v = resolve_version(self.root, "1.8.9")
        c = build_command(self.root, v, LaunchOptions("Alex"), J8, {"index": "12", "root": "R", "game_assets": "R"},
                          "windows", "x64").command
        self.assertIn("-cp", c)
        self.assertTrue(any(a.startswith("-Djava.library.path=") for a in c))
        self.assertEqual(c[-6:-4], ["--username", "Alex"])

    def test_offline_uuid_is_stable_v3(self):
        self.assertEqual(offline_uuid("Steve"), offline_uuid("Steve"))
        self.assertNotEqual(offline_uuid("Steve"), offline_uuid("Alex"))
        self.assertEqual(offline_uuid("Steve")[12], "3")


class FilesAndLaunchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.client = b"client-jar"
        self.lib = b"lib-jar"
        self.native = zip_bytes({"lwjgl.dll": b"DLL", "META-INF/x.sf": b"sig", "../evil.dll": b"no"})
        self.obj = b"sound"
        h = sha1(self.obj)
        self.index = {"objects": {"minecraft/sounds/a.ogg": {"hash": h, "size": 5}}}
        self.index_bytes = json.dumps(self.index).encode()
        self.urls = {"https://bmclapi2.bangbang93.com/c.jar": self.client,
                     "https://bmclapi2.bangbang93.com/maven/a/lib/1/lib-1.jar": self.lib,
                     "https://bmclapi2.bangbang93.com/maven/a/lib/1/lib-1-natives-windows.jar": self.native,
                     "https://bmclapi2.bangbang93.com/ai/12.json": self.index_bytes,
                     f"https://bmclapi2.bangbang93.com/assets/{h[:2]}/{h}": self.obj}
        self.calls = []
        write_json(os.path.join(self.root, "versions", "g", "g.json"), {
            "id": "g", "type": "release", "mainClass": "M", "assets": "12",
            "assetIndex": {"id": "12", "url": "https://piston-meta.mojang.com/ai/12.json", "sha1": sha1(self.index_bytes)},
            "downloads": {"client": {"url": "https://piston-data.mojang.com/c.jar", "sha1": sha1(self.client)}},
            "javaVersion": {"majorVersion": 17},
            "libraries": [
                {"name": "a:lib:1", "downloads": {"artifact": {"path": "a/lib/1/lib-1.jar", "sha1": sha1(self.lib),
                                                                "url": "https://libraries.minecraft.net/a/lib/1/lib-1.jar"}}},
                {"name": "a:lib:1:natives-windows", "downloads": {"artifact": {
                    "path": "a/lib/1/lib-1-natives-windows.jar", "sha1": sha1(self.native),
                    "url": "https://libraries.minecraft.net/a/lib/1/lib-1-natives-windows.jar"}}}],
            "arguments": {"game": ["--username", "${auth_player_name}"], "jvm": ["-cp", "${classpath}"]}})

    def tearDown(self):
        self.tmp.cleanup()

    def fetch(self, url):
        self.calls.append(url)
        if url not in self.urls:
            raise OSError("404 " + url)
        return self.urls[url]

    def test_ensure_files_downloads_then_skips(self):
        v = resolve_version(self.root, "g")
        info = ensure_files(self.root, v, BM, self.fetch, os_name="windows", arch="x64")
        self.assertEqual(info["index"], "12")
        for rel in ("versions/g/g.jar", "libraries/a/lib/1/lib-1.jar", "assets/indexes/12.json"):
            self.assertTrue(os.path.isfile(os.path.join(self.root, rel)), rel)
        h = sha1(self.obj)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "assets", "objects", h[:2], h)))
        n = len(self.calls)
        ensure_files(self.root, v, BM, self.fetch, os_name="windows", arch="x64")
        self.assertEqual(self.calls[n:], [])  # everything valid on disk -> nothing re-downloaded

    def test_asset_check_scans_each_hash_directory_once(self):
        first = "aa" + "1" * 38
        second = "aa" + "2" * 38
        directory = os.path.join(self.root, "assets", "objects", "aa")
        os.makedirs(directory)
        with open(os.path.join(directory, first), "wb") as file:
            file.write(b"present")
        index = {"objects": {
            "present": {"hash": first},
            "missing": {"hash": second},
        }}

        with patch("src.game.launcher.os.scandir", wraps=os.scandir) as scan:
            tasks = build_asset_tasks_checked(self.root, index, BM)

        self.assertEqual([task.path for task in tasks], [
            f"assets/objects/aa/{second}",
        ])
        scan.assert_called_once_with(os.path.normpath(directory))

    def test_ensure_files_reports_failure(self):
        v = resolve_version(self.root, "g")
        del self.urls["https://bmclapi2.bangbang93.com/c.jar"]
        with self.assertRaises(LaunchError):
            ensure_files(self.root, v, BM, self.fetch, os_name="windows", arch="x64")

    def test_extract_natives_blocks_traversal_and_meta_inf(self):
        v = resolve_version(self.root, "g")
        ensure_files(self.root, v, BM, self.fetch, os_name="windows", arch="x64")
        dest = os.path.join(self.root, "versions", "g", "natives")
        n = extract_natives(self.root, resolve_libraries(v, "windows", "x64"), dest)
        self.assertEqual(sorted(os.listdir(dest)), ["evil.dll", "lwjgl.dll"])  # basename only, inside dest
        self.assertFalse(os.path.exists(os.path.join(self.root, "versions", "g", "evil.dll")))
        self.assertEqual(n, 2)

    def test_launch_uses_injected_popen_and_java(self):
        started = []

        class Proc:
            pid = 4242

        def popen(cmd, **kw):
            started.append((cmd, kw))
            return Proc()

        stages = []
        gl = GameLauncher(self.root, BM, self.fetch, popen, lambda: [J8, J21])
        proc = gl.launch("g", LaunchOptions("Steve", 1024), lambda s, d, t: stages.append(s))
        self.assertEqual(proc.pid, 4242)
        cmd, kw = started[0]
        self.assertEqual(cmd[0], "j21")                      # Java 17 required -> smallest sufficient (21)
        self.assertEqual(kw["cwd"], self.root)
        self.assertIn("M", cmd)
        self.assertIn("Checking game files", stages)

    def test_launch_without_suitable_java_fails_before_download(self):
        gl = GameLauncher(self.root, BM, self.fetch, lambda *a, **k: None, lambda: [J8])
        with self.assertRaises(LaunchError):
            gl.launch("g", LaunchOptions())
        self.assertEqual(self.calls, [])


class OptifineAndCompatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_compat_rules(self):
        self.assertIn("1.14", loader_incompatibility(LoaderType.FABRIC, "1.12.2"))
        self.assertEqual(loader_incompatibility(LoaderType.FABRIC, "1.20.1"), "")
        self.assertIn("1.12.2", loader_incompatibility(LoaderType.LITELOADER, "1.20.1"))
        self.assertEqual(loader_incompatibility(LoaderType.LITELOADER, "1.12.2"), "")
        self.assertIn("1.20.1", loader_incompatibility(LoaderType.NEOFORGE, "1.19.4"))
        self.assertEqual(loader_incompatibility(LoaderType.FABRIC, "24w10a"), "")  # snapshots: listing decides
        self.assertEqual(loader_incompatibility(LoaderType.FORGE, "1.7.10"), "")

    def test_parse_optifine_sorted(self):
        data = [{"type": "HD_U", "patch": "H9", "filename": "a"}, {"type": "HD_U", "patch": "I6", "filename": "b", "forge": "Forge 47.1.0"},
                {"type": "HD_U", "patch": "I10", "filename": "c"}]
        vs = parse_optifine(json.dumps(data), "1.20.1")
        self.assertEqual([v.version for v in vs], ["HD_U_I10", "HD_U_I6", "HD_U_H9"])
        self.assertTrue(all("/optifine/1.20.1/HD_U/" in v.url for v in vs))
        self.assertEqual(vs[1].extra["forge"], "Forge 47.1.0")
        with self.assertRaises(LoaderError):
            parse_optifine("{}", "1.20.1")

    def test_optifine_install_writes_inheriting_version(self):
        write_json(os.path.join(self.root, "versions", "1.12.2", "1.12.2.json"),
                   {"id": "1.12.2", "minecraftArguments": "--username ${auth_player_name}"})
        of = zip_bytes({"launchwrapper-of-2.3.jar": b"LW", "optifine/OptiFineTweaker.class": b"x"})
        lv = parse_optifine(json.dumps([{"type": "HD_U", "patch": "G5"}]), "1.12.2")[0]
        vid = install_loader(self.root, lv, BM, lambda url: of)
        self.assertEqual(vid, "1.12.2-OptiFine_HD_U_G5")
        with open(os.path.join(self.root, "versions", vid, vid + ".json"), encoding="utf-8") as f:
            j = json.load(f)
        self.assertEqual(j["inheritsFrom"], "1.12.2")
        self.assertEqual(j["mainClass"], "net.minecraft.launchwrapper.Launch")
        self.assertEqual(j["minecraftArguments"], "--username ${auth_player_name} --tweakClass optifine.OptiFineTweaker")
        self.assertEqual([l["name"] for l in j["libraries"]],
                         ["optifine:launchwrapper-of:2.3", "optifine:OptiFine:1.12.2_HD_U_G5"])
        self.assertTrue(os.path.isfile(os.path.join(
            self.root, "libraries/optifine/OptiFine/1.12.2_HD_U_G5/OptiFine-1.12.2_HD_U_G5.jar")))
        self.assertTrue(os.path.isfile(os.path.join(
            self.root, "libraries/optifine/launchwrapper-of/2.3/launchwrapper-of-2.3.jar")))
        # the merged version keeps the vanilla arguments and the tweaker
        v = resolve_version(self.root, vid)
        self.assertIn("--tweakClass optifine.OptiFineTweaker", v["minecraftArguments"])

    def test_optifine_requires_vanilla_and_valid_jar(self):
        lv = parse_optifine(json.dumps([{"type": "HD_U", "patch": "G5"}]), "1.12.2")[0]
        with self.assertRaises(LoaderError):
            install_loader(self.root, lv, BM, lambda url: zip_bytes({"launchwrapper-of-2.3.jar": b"x"}))
        with self.assertRaises(LoaderError):
            install_loader(self.root, lv, BM, lambda url: b"not a zip")

    def test_installer_loader_reports_real_version_id(self):
        import types
        lv = LoaderVersion(LoaderType.NEOFORGE, "1.21.1", "21.1.5", True,
                           "https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.5/neoforge-21.1.5-installer.jar")

        def runner(cmd):  # the real installer creates versions/neoforge-21.1.5
            write_json(os.path.join(self.root, "versions", "neoforge-21.1.5", "neoforge-21.1.5.json"), {"id": "neoforge-21.1.5"})
            return types.SimpleNamespace(returncode=0, stderr=b"")

        vid = install_loader(self.root, lv, BM, lambda u: b"jar", runner=runner)
        self.assertEqual(vid, "neoforge-21.1.5")


if __name__ == "__main__":
    unittest.main()
