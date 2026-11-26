# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from src.game.minecraft_dir import (McDirError, MinecraftDir, ResourceType, detect_loader)

R = ResourceType


def touch(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, ".minecraft")
        os.makedirs(self.root)
        self.mc = MinecraftDir(self.root)

    def make_version(self, vid, data=None, jar=True):
        d = os.path.join(self.root, "versions", vid)
        os.makedirs(d, exist_ok=True)
        if data is not None:
            with open(os.path.join(d, vid + ".json"), "w", encoding="utf-8") as f:
                f.write(data if isinstance(data, str) else json.dumps(data))
        if jar:
            touch(os.path.join(d, vid + ".jar"))
        return d


class PathTests(Base):
    def test_set_path_errors(self):
        for bad in ("", "   "):
            with self.assertRaises(McDirError):
                self.mc.set_path(bad)
        with self.assertRaises(McDirError):
            self.mc.set_path(os.path.join(self.tmp.name, "nope"))
        f = os.path.join(self.tmp.name, "file")
        touch(f)
        with self.assertRaises(McDirError):
            self.mc.set_path(f)
        self.assertEqual(self.mc.path, os.path.abspath(self.root))  # unchanged on failure

    def test_set_path_create_and_switch(self):
        new = os.path.join(self.tmp.name, "a", "b")
        self.mc.set_path(new, create=True)
        self.assertTrue(os.path.isdir(new))
        self.assertEqual(self.mc.path, os.path.abspath(new))

    def test_constructor_invalid(self):
        with self.assertRaises(McDirError):
            MinecraftDir(os.path.join(self.tmp.name, "missing"))


class ScanTests(Base):
    def test_no_versions_dir(self):
        self.assertEqual(self.mc.scan_versions(), [])

    def test_scan(self):
        self.make_version("1.20.1", {"id": "1.20.1", "libraries": []})
        self.make_version("fabric-1.20.1", {"id": "fabric-1.20.1", "inheritsFrom": "1.20.1",
                                            "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotClient"}, jar=False)
        self.make_version("broken", "{not json")
        os.makedirs(os.path.join(self.root, "versions", "empty"))  # ignored
        touch(os.path.join(self.root, "versions", "stray.txt"))    # ignored
        vs = {v.id: v for v in self.mc.scan_versions()}
        self.assertEqual(set(vs), {"1.20.1", "fabric-1.20.1", "broken"})
        self.assertIsNone(vs["1.20.1"].loader)
        self.assertTrue(vs["1.20.1"].has_jar)
        self.assertEqual(vs["fabric-1.20.1"].loader, "fabric")
        self.assertEqual(vs["fabric-1.20.1"].inherits_from, "1.20.1")
        self.assertFalse(vs["fabric-1.20.1"].has_jar)
        self.assertTrue(vs["broken"].has_json)
        self.assertIsNone(vs["broken"].loader)

    def test_isolated_flag(self):
        d = self.make_version("v", {"id": "v"})
        self.assertFalse(self.mc.get_version("v").isolated)
        os.makedirs(os.path.join(d, "mods"))
        self.assertTrue(self.mc.get_version("v").isolated)

    def test_get_version_errors(self):
        with self.assertRaises(McDirError):
            self.mc.get_version("nope")
        with self.assertRaises(McDirError):
            self.mc.get_version("../x")

    def test_detect_loader(self):
        def lib(n):
            return {"libraries": [{"name": n}]}
        self.assertEqual(detect_loader(lib("net.neoforged:neoforge:21.0.5")), "neoforge")
        self.assertEqual(detect_loader(lib("org.quiltmc:quilt-loader:0.26")), "quilt")
        self.assertEqual(detect_loader(lib("net.minecraftforge:forge:1.20.1-47")), "forge")
        self.assertEqual(detect_loader(lib("com.mumfrey:liteloader:1.12")), "liteloader")
        self.assertIsNone(detect_loader({}))


class ResourceTests(Base):
    def test_dir_modes(self):
        self.assertEqual(self.mc.resource_dir(R.MODS), os.path.join(self.root, "mods"))
        self.assertEqual(self.mc.resource_dir(R.MODS, "v", True),
                         os.path.join(self.root, "versions", "v", "mods"))
        with self.assertRaises(McDirError):
            self.mc.resource_dir(R.MODS, None, True)
        with self.assertRaises(McDirError):
            self.mc.resource_dir(R.MODS, "../..", True)

    def test_list_missing_dir(self):
        for t in R:
            self.assertEqual(self.mc.list_resources(t), [])

    def test_list_filters_and_states(self):
        touch(os.path.join(self.root, "mods", "a.jar"), b"123")
        touch(os.path.join(self.root, "mods", "b.jar.disabled"))
        touch(os.path.join(self.root, "mods", "readme.txt"))
        os.makedirs(os.path.join(self.root, "mods", "subdir"))
        es = {e.display_name: e for e in self.mc.list_resources(R.MODS)}
        self.assertEqual(set(es), {"a.jar", "b.jar"})
        self.assertTrue(es["a.jar"].enabled)
        self.assertEqual(es["a.jar"].size, 3)
        self.assertFalse(es["b.jar"].enabled)
        self.assertEqual(es["b.jar"].name, "b.jar.disabled")

    def test_folder_packs(self):
        os.makedirs(os.path.join(self.root, "resourcepacks", "folderpack"))
        os.makedirs(os.path.join(self.root, "schematics", "folder"))
        rp = self.mc.list_resources(R.RESOURCEPACKS)
        self.assertEqual([(e.name, e.is_dir) for e in rp], [("folderpack", True)])
        self.assertEqual(self.mc.list_resources(R.SCHEMATICS), [])

    def test_isolated_vs_global_separate(self):
        self.make_version("v", {"id": "v"})
        touch(os.path.join(self.root, "mods", "g.jar"))
        touch(os.path.join(self.root, "versions", "v", "mods", "i.jar"))
        self.assertEqual([e.name for e in self.mc.list_resources(R.MODS)], ["g.jar"])
        self.assertEqual([e.name for e in self.mc.list_resources(R.MODS, "v", True)], ["i.jar"])

    def test_toggle_roundtrip(self):
        p = os.path.join(self.root, "shaderpacks", "s.zip")
        touch(p)
        self.assertEqual(self.mc.set_enabled(R.SHADERPACKS, "s.zip", False), "s.zip.disabled")
        self.assertFalse(os.path.exists(p))
        self.assertEqual(self.mc.set_enabled(R.SHADERPACKS, "s.zip.disabled", True), "s.zip")
        self.assertTrue(os.path.exists(p))
        self.assertEqual(self.mc.set_enabled(R.SHADERPACKS, "s.zip", True), "s.zip")  # no-op

    def test_toggle_conflict_and_missing(self):
        touch(os.path.join(self.root, "mods", "a.jar"))
        touch(os.path.join(self.root, "mods", "a.jar.disabled"))
        with self.assertRaises(McDirError):
            self.mc.set_enabled(R.MODS, "a.jar", False)
        with self.assertRaises(McDirError):
            self.mc.set_enabled(R.MODS, "zzz.jar", False)

    def test_toggle_folder_pack(self):
        os.makedirs(os.path.join(self.root, "resourcepacks", "fp"))
        self.mc.set_enabled(R.RESOURCEPACKS, "fp", False)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "resourcepacks", "fp.disabled")))

    def test_path_traversal_rejected(self):
        touch(os.path.join(self.tmp.name, "secret.jar"))
        for bad in ("../../secret.jar", "..\\secret.jar", "", "..", "a/b.jar"):
            with self.assertRaises(McDirError):
                self.mc.delete_resource(R.MODS, bad)
            with self.assertRaises(McDirError):
                self.mc.set_enabled(R.MODS, bad, False)
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, "secret.jar")))

    def test_delete(self):
        touch(os.path.join(self.root, "mods", "a.jar"))
        os.makedirs(os.path.join(self.root, "resourcepacks", "fp", "assets"))
        self.mc.delete_resource(R.MODS, "a.jar")
        self.mc.delete_resource(R.RESOURCEPACKS, "fp")
        self.assertEqual(self.mc.list_resources(R.MODS), [])
        self.assertEqual(self.mc.list_resources(R.RESOURCEPACKS), [])
        with self.assertRaises(McDirError):
            self.mc.delete_resource(R.MODS, "a.jar")

    def test_import_file(self):
        src = os.path.join(self.tmp.name, "dl", "m.jar")
        touch(src, b"data")
        self.assertEqual(self.mc.import_resource(R.MODS, src), "m.jar")
        self.assertTrue(os.path.isfile(os.path.join(self.root, "mods", "m.jar")))
        self.assertTrue(os.path.exists(src))  # copy, not move

    def test_import_conflicts(self):
        src = os.path.join(self.tmp.name, "m.jar")
        touch(src, b"new")
        touch(os.path.join(self.root, "mods", "m.jar"), b"old")
        with self.assertRaises(McDirError):
            self.mc.import_resource(R.MODS, src)
        self.mc.import_resource(R.MODS, src, overwrite=True)
        with open(os.path.join(self.root, "mods", "m.jar"), "rb") as f:
            self.assertEqual(f.read(), b"new")

    def test_import_conflict_with_disabled_copy(self):
        src = os.path.join(self.tmp.name, "m.jar")
        touch(src)
        touch(os.path.join(self.root, "mods", "m.jar.disabled"))
        with self.assertRaises(McDirError):
            self.mc.import_resource(R.MODS, src)
        self.mc.import_resource(R.MODS, src, overwrite=True)
        self.assertEqual([e.name for e in self.mc.list_resources(R.MODS)], ["m.jar"])

    def test_import_validation(self):
        txt = os.path.join(self.tmp.name, "a.txt")
        touch(txt)
        with self.assertRaises(McDirError):
            self.mc.import_resource(R.MODS, txt)
        with self.assertRaises(McDirError):
            self.mc.import_resource(R.MODS, os.path.join(self.tmp.name, "missing.jar"))
        folder = os.path.join(self.tmp.name, "pack")
        os.makedirs(folder)
        with self.assertRaises(McDirError):
            self.mc.import_resource(R.MODS, folder)
        self.assertEqual(self.mc.import_resource(R.RESOURCEPACKS, folder), "pack")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "resourcepacks", "pack")))

    def test_import_schematic_case_insensitive(self):
        src = os.path.join(self.tmp.name, "House.LITEMATIC")
        touch(src)
        self.mc.import_resource(R.SCHEMATICS, src)
        self.assertEqual(len(self.mc.list_resources(R.SCHEMATICS)), 1)

    def test_import_isolated(self):
        self.make_version("v", {"id": "v"})
        src = os.path.join(self.tmp.name, "m.jar")
        touch(src)
        self.mc.import_resource(R.MODS, src, "v", True)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "versions", "v", "mods", "m.jar")))
        self.assertEqual(self.mc.list_resources(R.MODS), [])
        with self.assertRaises(McDirError):
            self.mc.import_resource(R.MODS, src, "ghost", True)

    def test_unicode_names(self):
        touch(os.path.join(self.root, "mods", "模组.jar"))
        self.mc.set_enabled(R.MODS, "模组.jar", False)
        self.assertEqual(self.mc.list_resources(R.MODS)[0].display_name, "模组.jar")


if __name__ == "__main__":
    unittest.main()
