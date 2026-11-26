# -*- coding: utf-8 -*-
from qfluentwidgets import FluentIcon, FluentWindow, NavigationItemPosition

from src.controller import AppController
from src.gui.download_page import DownloadPage
from src.gui.home_page import HomePage
from src.gui.instances_page import InstancesPage
from src.gui.settings_page import SettingsPage
from src.gui.task_panel import TaskPanel
from src.gui.version_edit_page import VersionEditPage
from src.gui.workers import TaskRunner


class MainWindow(FluentWindow):
    def __init__(self, controller: AppController = None, runner=None):
        super().__init__()
        self.controller = controller or AppController()
        self.task_runner = runner or TaskRunner()
        self.resize(900, 640)
        self.setWindowTitle("Minecraft Toolbox")
        self.home_page = HomePage(self.controller, self.task_runner, self)
        self.download_page = DownloadPage(self.controller, self.task_runner, self)
        self.instances_page = InstancesPage(self.controller, self)
        self.edit_page = VersionEditPage(self.controller, self)
        self.settings_page = SettingsPage(self.controller, self)
        self.task_panel = TaskPanel(self.task_runner, self)
        # Navigation order: Home is always the first (top) entry.
        self.addSubInterface(self.home_page, FluentIcon.HOME, "Home")
        self.addSubInterface(self.download_page, FluentIcon.DOWNLOAD, "Download")
        self.addSubInterface(self.instances_page, FluentIcon.FOLDER, "Instances")
        self.addSubInterface(self.edit_page, FluentIcon.EDIT, "Version edit")
        self.addSubInterface(self.settings_page, FluentIcon.SETTING, "Settings",
                             position=NavigationItemPosition.BOTTOM)
        self.instances_page.version_activated.connect(self.open_editor)
        self.instances_page.instance_changed.connect(self.home_page.refresh)
        self.download_page.installed.connect(self.on_installed)

    def on_installed(self, version_id: str):
        """After an install: refresh version lists and go back to the home page."""
        self.home_page.refresh(version_id)
        self.instances_page.refresh()
        self.switchTo(self.home_page)

    def open_editor(self, version_id: str):
        self.edit_page.set_version(version_id)
        self.switchTo(self.edit_page)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.task_panel._position()
