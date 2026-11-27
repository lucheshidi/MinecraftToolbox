# -*- coding: utf-8 -*-
"""Controller + headless GUI tests (QT_QPA_PLATFORM=offscreen, never calls app.exec())."""
import json
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.controller import AppController, AppError
from src.download.loaders import LoaderType
from src.api.endpoints import DownloadSource
from src.game.launcher import JavaInfo
from src.game.minecraft_dir import ResourceType
from src.gui.main_window import MainWindow
from src.gui.workers import TaskRunner

app = QApplication.instance() or QApplication([])

MANIFEST = {"versions": [
    {"id": "1.20.1", "type": "release", "url": "https://piston-meta.mojang.com/v/1.20.1.json"},
    {"id": "24w01a", "type": "snapshot", "url": "https://piston-meta.mojang.com/v/s.json"},
    {"id": "1.19.4", "type": "release", "url": "https://piston-meta.mojang.com/v/1.19.4.json"}]}
FABRIC = [{"loader": {"version": "0.15.0", "stable": True}},
          {"loader": {"version": "0.14.0", "stable": False}}]
OPTIFINE = [{"type": "HD_U", "patch": "I6", "filename": "OptiFine_1.20.1_HD_U_I6.jar"}]
FABRIC_API_XML = ("<metadata><versioning><versions><version>0.92.0+1.20.1</version>"
                  "</versions></versioning></metadata>")
VJSON = {"id": "1.20.1", "type": "release", "mainClass": "M", "assets": "12", "javaVersion": {"majorVersion": 17},
         "assetIndex": {"id": "12", "url": "https://piston-meta.mojang.com/ai.json"},
         "downloads": {"client": {"url": "https://piston-data.mojang.com/c.jar"}},
         "libraries": [], "arguments": {"game": ["--username", "${auth_player_name}"], "jvm": ["-cp", "${classpath}"]}}
FABRIC_PROFILE = {"id": "fabric-loader-0.15.0-1.20.1", "inheritsFrom": "1.20.1",
                  "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotClient", "libraries": []}


def make_fetch(log):
    def fetch(url):
        log.append(url)
        if "version_manifest" in url:
            return json.dumps(MANIFEST).encode()
        if url.endswith("/v/1.20.1.json"):
            return json.dumps(VJSON).encode()
        if url.endswith("/ai.json"):
            return b'{"objects": {}}'
        if url.endswith("/c.jar"):
            return b"jar"
        if "versions/loader/1.20.1/0.15.0/profile/json" in url:
            return json.dumps(FABRIC_PROFILE).encode()
        if "versions/loader/1.20.1" in url:
            return json.dumps(FABRIC).encode()
        if "/optifine/1.20.1" in url:
            return json.dumps(OPTIFINE).encode()
        if "fabric-api/maven-metadata.xml" in url:
            return FABRIC_API_XML.encode()
        if "fabric-api-0.92.0" in url:
            return b"apijar"
        raise OSError("network down")
    return fetch


def touch(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.log = []

    def tearDown(self):
        self.tmp.cleanup()

    def test_source_switch_changes_manifest_url(self):
        c = AppController(
            self.root, DownloadSource.MOJANG, make_fetch(self.log),
            config_file=os.path.join(self.root, "config.json"),
        )
        c.game_versions()
        c.set_source("bmclapi")
        c.game_versions()
        self.assertIn("piston-meta.mojang.com", self.log[0])
        self.assertIn("bmclapi2", self.log[1])
        with self.assertRaises(AppError):
            c.set_source("nope")

    def test_game_versions_filters_releases(self):
        c = AppController(self.root, fetch=make_fetch(self.log))
        self.assertEqual([v.id for v in c.game_versions()], ["1.20.1", "1.19.4"])

    def test_fetch_failure_becomes_app_error(self):
        c = AppController(self.root, fetch=make_fetch(self.log))
        with self.assertRaises(AppError):
            c.loader_versions(LoaderType.FABRIC, "9.9")
        with self.assertRaises(AppError):
            c.loader_versions(LoaderType.FABRIC, "")

    def test_no_directory_selected(self):
        c = AppController("")
        with self.assertRaises(AppError):
            c.local_versions()
        with self.assertRaises(AppError):
            c.set_mc_dir(os.path.join(self.root, "missing"))
        c.set_mc_dir(os.path.join(self.root, "new"), create=True)
        self.assertTrue(os.path.isdir(c.mc_path))

    def test_named_instance_directories_persist_and_switch(self):
        config_path = os.path.join(self.root, "launcher", "instances.json")
        first = os.path.join(self.root, "first")
        second = os.path.join(self.root, "second")
        os.makedirs(first)
        os.makedirs(second)
        c = AppController(first, instances_file=config_path)

        first_id = c.add_instance("Main", first)
        second_id = c.add_instance("Portable", second)
        self.assertEqual(c.mc_path, os.path.abspath(second))
        self.assertEqual(len(c.instances), 2)

        c.select_instance(first_id)
        self.assertEqual(c.mc_path, os.path.abspath(first))
        c.rename_instance(second_id, "Modded")

        restored = AppController(None, instances_file=config_path)
        self.assertEqual(restored.mc_path, os.path.abspath(first))
        self.assertEqual(
            next(item["name"] for item in restored.instances if item["id"] == second_id),
            "Modded",
        )
        restored.remove_instance(first_id)
        self.assertEqual(restored.mc_path, os.path.abspath(second))

    def test_resource_roundtrip_isolated_and_shared(self):
        touch(os.path.join(self.root, "versions", "v1", "v1.json"), b"{}")
        c = AppController(self.root)
        src = os.path.join(self.root, "src", "a.jar")
        touch(src)
        for iso in (False, True):
            c.isolated = iso
            c.import_resource(ResourceType.MODS, src, "v1", overwrite=True)
            self.assertEqual([e.name for e in c.list_resources(ResourceType.MODS, "v1")], ["a.jar"])
            self.assertEqual(c.set_resource_enabled(ResourceType.MODS, "a.jar", False, "v1"),
                             "a.jar.disabled")
            c.delete_resource(ResourceType.MODS, "a.jar.disabled", "v1")
            self.assertEqual(c.list_resources(ResourceType.MODS, "v1"), [])
        with self.assertRaises(AppError):
            c.import_resource(ResourceType.MODS, os.path.join(self.root, "nofile.jar"), "v1")


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.log = []
        self.controller = AppController(
            self.root, DownloadSource.BMCLAPI, make_fetch(self.log),
            instances_file=os.path.join(self.root, "launcher", "instances.json"),
            config_file=os.path.join(self.root, "launcher", "config.json"),
        )
        self.win = MainWindow(self.controller, TaskRunner(sync=True))
        self.win.show()
        app.processEvents()

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()
        app.processEvents()
        self.tmp.cleanup()

    def show_download(self):
        self.win.switchTo(self.win.download_page)
        app.processEvents()
        return self.win.download_page

    def loader_rows(self, p):
        return {p.loader_list.item(i).text().split()[0]: p.loader_list.item(i)
                for i in range(p.loader_list.count())}

    def test_window_renders_pages(self):
        self.assertTrue(self.win.isVisible())
        self.assertFalse(self.win.home_page.launch_progress.isUseAni())
        self.assertFalse(self.win.download_page.progress.isUseAni())
        for page in (self.win.download_page, self.win.instances_page, self.win.edit_page):
            self.assertIsNotNone(page)
        self.assertFalse(hasattr(self.win.instances_page, "isolation_switch"))
        self.assertIsNotNone(self.win.settings_page.isolation_card)
        self.assertEqual(self.win.home_page.auth_tabs.count(), 3)
        self.assertEqual(self.win.home_page.account_combo.count(), 1)
        self.assertFalse(hasattr(self.win.settings_page, "auth_type_combo"))
        self.assertEqual(self.win.download_page.source_combo.count(), 2)
        self.assertEqual(self.win.edit_page.type_combo.count(), 4)
        self.assertEqual(self.win.instances_page.path_edit.text(), self.controller.mc_path)

    def test_home_is_first_navigation_item(self):
        items = self.win.navigationInterface.panel.items
        keys = list(items.keys())
        self.assertEqual(keys[0], "home")
        self.assertEqual(keys[-1], "settings")
        self.assertIs(self.win.stackedWidget.currentWidget(), self.win.home_page)
        widgets = {k: v.widget for k, v in items.items()}
        ys = {k: w.mapTo(self.win, w.rect().topLeft()).y() for k, w in widgets.items()}
        top_keys = [k for k in keys if k != "settings"]
        self.assertEqual(sorted(top_keys, key=ys.get), top_keys)  # Home is the top-most entry
        self.assertEqual(top_keys[0], "home")
        self.assertGreater(ys["settings"], ys[top_keys[-1]])

    def test_home_auth_frame_uses_designer_size_policy(self):
        page = self.win.home_page
        self.assertEqual(
            page.auth_frame.sizePolicy().verticalPolicy().name,
            "Maximum",
        )
        self.assertEqual(
            page.auth_tabs.sizePolicy().verticalPolicy().name,
            "Maximum",
        )

    def test_home_can_select_offline_account(self):
        page = self.win.home_page
        page.auth_tabs.setCurrentIndex(2)
        page.offline_username_edit.setText("OfflinePlayer")
        page.offline_login_button.click()
        self.assertEqual(self.controller.auth_type, "offline")
        self.assertEqual(self.controller.player_name, "OfflinePlayer")
        self.assertEqual(page.account_combo.currentText(), "OfflinePlayer (Offline)")

    def test_yggdrasil_template_fills_server_and_custom_url_is_preserved(self):
        page = self.win.home_page
        index = page.yggdrasil_template_combo.findText("LittleSkin")
        self.assertGreaterEqual(index, 0)
        page.yggdrasil_template_combo.setCurrentIndex(index)
        self.assertEqual(
            page.yggdrasil_server_edit.text(),
            "https://littleskin.cn/api/yggdrasil",
        )
        self.assertEqual(
            self.controller.yggdrasil_server,
            "https://littleskin.cn/api/yggdrasil",
        )

        page.yggdrasil_server_edit.setText("https://auth.example/api/yggdrasil")
        self.assertEqual(page.yggdrasil_template_combo.currentText(), "Custom")
        self.assertEqual(
            self.controller.yggdrasil_server,
            "https://auth.example/api/yggdrasil",
        )

    def test_versions_and_loaders_fetch_automatically(self):
        self.assertFalse(any("version_manifest" in u for u in self.log))  # not before the page is opened
        p = self.show_download()
        self.assertIn("bmclapi2", self.log[0])
        self.assertEqual(p.version_combo.count(), 2)               # releases only
        self.assertTrue(any("versions/loader/" in u for u in self.log))  # loaders fetched with no button
        p.snapshot_check.setChecked(True)
        self.assertEqual(p.version_combo.count(), 3)

    def test_source_switch_refetches(self):
        p = self.show_download()
        p.source_combo.setCurrentIndex(1)
        self.assertEqual(self.controller.source, DownloadSource.MOJANG)
        self.assertIn("piston-meta.mojang.com", [u for u in self.log if "manifest" in u][-1])

    def test_loader_list_marks_incompatible(self):
        p = self.show_download()
        rows = self.loader_rows(p)
        self.assertEqual(set(rows), {"Vanilla", "Forge", "NeoForge", "Fabric", "Quilt", "LiteLoader", "OptiFine"})
        self.assertTrue(rows["Fabric"].flags() & Qt.ItemFlag.ItemIsEnabled)
        self.assertTrue(rows["OptiFine"].flags() & Qt.ItemFlag.ItemIsEnabled)
        self.assertFalse(rows["LiteLoader"].flags() & Qt.ItemFlag.ItemIsEnabled)   # 1.12.2 and older only
        self.assertIn("1.12.2", rows["LiteLoader"].toolTip())
        self.assertFalse(rows["Forge"].flags() & Qt.ItemFlag.ItemIsEnabled)        # fetch failed in the fake net
        self.assertFalse(rows["NeoForge"].flags() & Qt.ItemFlag.ItemIsEnabled)

    def test_fabric_page_offers_fabric_api(self):
        p = self.show_download()
        self.assertTrue(p.fabric_api_check.isHidden())
        p.select_loader(LoaderType.FABRIC)
        self.assertFalse(p.fabric_api_check.isHidden())
        self.assertTrue(p.fabric_api_check.isChecked())
        self.assertEqual([p.loader_version_combo.itemText(i) for i in range(2)], ["0.15.0", "0.14.0  (unstable)"])
        p.select_loader(LoaderType.OPTIFINE)
        self.assertTrue(p.fabric_api_check.isHidden())
        self.assertEqual(p.loader_version_combo.itemText(0), "HD_U_I6")
        p.select_loader(None)
        self.assertTrue(p.loader_version_combo.isHidden())

    def test_single_install_button_installs_game_loader_and_api_then_goes_home(self):
        p = self.show_download()
        p.select_loader(LoaderType.FABRIC)
        p.install_button.click()
        self.assertEqual(p.last_error, "")
        vdir = os.path.join(self.root, "versions")
        self.assertTrue(os.path.isfile(os.path.join(vdir, "1.20.1", "1.20.1.jar")))
        self.assertTrue(os.path.isfile(os.path.join(vdir, "1.20.1", "1.20.1.json")))
        self.assertTrue(os.path.isfile(os.path.join(vdir, "fabric-loader-0.15.0-1.20.1", "fabric-loader-0.15.0-1.20.1.json")))
        self.assertTrue(os.path.isfile(os.path.join(self.root, "mods", "fabric-api-0.92.0+1.20.1.jar")))
        self.assertTrue(os.path.isfile(os.path.join(self.root, "assets", "indexes", "12.json")))
        # back on the home page with a refreshed list and the new version selected
        self.assertIs(self.win.stackedWidget.currentWidget(), self.win.home_page)
        hp = self.win.home_page
        self.assertEqual([hp.select_version.itemText(i) for i in range(hp.select_version.count())],
                         ["1.20.1", "fabric-loader-0.15.0-1.20.1"])
        self.assertEqual(hp.select_version.currentText(), "fabric-loader-0.15.0-1.20.1")
        self.assertEqual(self.win.instances_page.version_list.count(), 2)
        self.assertFalse(p.busy)

    def test_install_without_fabric_api_when_unchecked(self):
        p = self.show_download()
        p.select_loader(LoaderType.FABRIC)
        p.fabric_api_check.setChecked(False)
        p.install_button.click()
        self.assertFalse(os.path.exists(os.path.join(self.root, "mods")))

    def test_vanilla_install(self):
        p = self.show_download()
        p.install_button.click()
        self.assertEqual(os.listdir(os.path.join(self.root, "versions")), ["1.20.1"])
        self.assertEqual(self.win.home_page.select_version.currentText(), "1.20.1")

    def test_install_failure_is_reported_and_page_recovers(self):
        p = self.show_download()
        self.controller.fetch = lambda u: (_ for _ in ()).throw(OSError("down"))
        p.install_button.click()
        self.assertIn("Install failed", p.last_error)
        self.assertFalse(p.busy)
        self.assertTrue(p.install_button.isEnabled())

    def test_network_error_on_version_refresh(self):
        c = AppController(self.root, fetch=lambda u: (_ for _ in ()).throw(OSError("down")))
        win = MainWindow(c, TaskRunner(sync=True))
        win.download_page.refresh_versions()
        self.assertIn("Failed to fetch version list", win.download_page.last_error)
        win.close()

    def test_home_launch_uses_injected_popen(self):
        started = []

        class Proc:
            pid = 7

        self.controller.popen = lambda cmd, **kw: started.append((cmd, kw)) or Proc()
        self.controller.java_finder = lambda: [JavaInfo("j17", 17)]
        self.controller.player_name = "Steve"
        p = self.show_download()
        p.install_button.click()
        hp = self.win.home_page
        hp.launch_button.click()
        self.assertEqual(hp.last_error, "")
        cmd, kw = started[0]
        self.assertEqual(cmd[0], "j17")
        self.assertEqual(cmd[cmd.index("M") + 1:], ["--username", "Steve"])
        self.assertIn("pid 7", hp.launch_status.text())
        self.assertEqual(self.controller.last_version, "1.20.1")

    def test_home_launch_errors(self):
        hp = self.win.home_page
        hp.launch_button.click()  # nothing installed
        self.assertIn("No installed version", hp.last_error)
        touch(os.path.join(self.root, "versions", "x", "x.json"), b"{broken")
        hp.refresh()
        hp.launch_button.click()
        self.assertIn("Corrupt version JSON", hp.last_error)
        self.assertTrue(hp.launch_button.isEnabled())

    def test_directory_selection_and_scan(self):
        touch(os.path.join(self.root, "versions", "1.20.1", "1.20.1.json"), b"{}")
        touch(os.path.join(self.root, "versions", "1.20.1", "1.20.1.jar"))
        ip = self.win.instances_page
        ip.set_directory(self.root)
        self.assertEqual(ip.version_list.count(), 1)
        ip.set_directory(os.path.join(self.root, "does-not-exist"))
        self.assertIn("does not exist", ip.last_error)
        self.assertEqual(self.controller.mc_path, os.path.abspath(self.root))

    def test_instance_picker_switches_active_directory(self):
        second = os.path.join(self.root, "portable")
        os.makedirs(second)
        second_id = self.controller.add_instance("Portable", second)
        page = self.win.instances_page
        page.refresh()
        self.assertEqual(page.instance_combo.currentData(), second_id)
        first_id = next(
            item["id"] for item in self.controller.instances
            if item["path"] == os.path.abspath(self.root)
        )
        first_index = next(
            i for i in range(page.instance_combo.count())
            if page.instance_combo.itemData(i) == first_id
        )
        page.instance_combo.setCurrentIndex(first_index)
        self.assertEqual(self.controller.mc_path, os.path.abspath(self.root))
        second_index = next(
            i for i in range(page.instance_combo.count())
            if page.instance_combo.itemData(i) == second_id
        )
        page.instance_combo.setCurrentIndex(second_index)
        self.assertEqual(self.controller.mc_path, os.path.abspath(second))

    def test_edit_button_without_selection_errors(self):
        ip = self.win.instances_page
        ip.edit_button.click()
        self.assertIn("Select a version", ip.last_error)

    def test_version_edit_flow(self):
        touch(os.path.join(self.root, "versions", "v1", "v1.json"), b"{}")
        src = os.path.join(self.root, "incoming", "cool.jar")
        touch(src)
        ip, ep = self.win.instances_page, self.win.edit_page
        ip.refresh()
        ip.version_list.setCurrentRow(0)
        ip.edit_button.click()
        self.assertEqual(ep.version_id, "v1")
        self.assertIs(self.win.stackedWidget.currentWidget(), ep)

        ep.import_paths([src])
        self.assertEqual(ep.list.count(), 1)
        ep.import_paths([src])  # duplicate -> error
        self.assertIn("Already exists", ep.last_error)
        ep.import_paths([os.path.join(self.root, "incoming", "bad.txt")])
        self.assertNotEqual(ep.last_error, "")

        ep.list.setCurrentRow(0)
        ep.toggle_button.click()
        self.assertTrue(ep.list.item(0).text().startswith("[disabled]"))
        ep.toggle_button.click()
        self.assertFalse(ep.list.item(0).text().startswith("[disabled]"))

        ep.confirm = lambda t, m: False
        ep.delete_button.click()
        self.assertEqual(ep.list.count(), 1)
        ep.confirm = lambda t, m: True
        ep.delete_button.click()
        self.assertEqual(ep.list.count(), 0)

        ep.delete_button.click()  # nothing selected
        self.assertIn("Select an item", ep.last_error)

    def test_isolation_switch_and_type_switch(self):
        touch(os.path.join(self.root, "versions", "v1", "v1.json"), b"{}")
        touch(os.path.join(self.root, "versions", "v1", "shaderpacks", "s.zip"))
        ip, ep = self.win.instances_page, self.win.edit_page
        ep.set_version("v1")
        ep.type_combo.setCurrentIndex(2)  # shader packs
        self.assertEqual(ep.list.count(), 0)  # shared dir empty
        self.win.settings_page.isolation_card.switchButton.setChecked(True)
        self.assertTrue(self.controller.isolated)
        ep.refresh()
        self.assertEqual(ep.list.count(), 1)


if __name__ == "__main__":
    unittest.main()
