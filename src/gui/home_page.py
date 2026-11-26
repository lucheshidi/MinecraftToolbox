# -*- coding: utf-8 -*-
"""Home page: pick an installed version and launch it (layout lives in src/ui/home.ui)."""
from PySide6.QtWidgets import QWidget
from qfluentwidgets import FluentIcon

from src.controller import AppController, AppError
from src.gui import notify
from src.gui.workers import ProgressBridge, TaskRunner
from src.ui.ui_home import Ui_Home


class HomePage(QWidget, Ui_Home):
    def __init__(self, controller: AppController, runner: TaskRunner = None, parent=None):
        super().__init__(parent)
        self.setObjectName("home")
        self.controller = controller
        self.runner = runner or TaskRunner()
        self.last_error = ""
        self.launching = False
        self._ids = []
        self.setupUi(self)
        self.launch_button.setIcon(FluentIcon.PLAY)
        self._bridge = ProgressBridge(self)
        self._bridge.changed.connect(self._on_progress)
        self.launch_button.clicked.connect(self.launch_game)
        self.refresh()

    def refresh(self, select: str = ""):
        """Reload the installed-version list; ``select`` (or the last launched one) is preselected."""
        want = select or self.select_version.currentText() or self.controller.last_version
        self._ids = []
        self.select_version.clear()
        if self.controller.mc_path:
            try:
                self._ids = [v.id for v in self.controller.local_versions() if v.has_json]
            except AppError as e:
                self.last_error = str(e)
        self.select_version.addItems(self._ids)
        if want in self._ids:
            self.select_version.setCurrentIndex(self._ids.index(want))
        elif self._ids:
            self.select_version.setCurrentIndex(0)

    def _on_progress(self, text: str, done: int, total: int):
        self.launch_status.setText(f"{text} ({done}/{total})" if total else text)
        self.launch_progress.setRange(0, total or 0)
        if total:
            self.launch_progress.setValue(done)

    def _fail(self, msg: str):
        self.launching = False
        self.launch_button.setEnabled(True)
        self.launch_progress.setVisible(False)
        self.last_error = msg
        self.launch_status.setText(msg)
        notify.show_error(self, msg)

    def _cancelled(self):
        self.launching = False
        self.launch_button.setEnabled(True)
        self.launch_progress.setVisible(False)
        self.launch_status.setText("Launch cancelled")

    def launch_game(self):
        if self.launching:
            return
        idx = self.select_version.currentIndex()
        if not self._ids or idx < 0:
            return self._fail("No installed version: install one on the Download page first")
        vid = self._ids[idx]
        self.launching = True
        self.last_error = ""
        self.launch_button.setEnabled(False)
        self.launch_progress.setVisible(True)
        self.launch_progress.setRange(0, 0)
        self.launch_status.setText(f"Preparing {vid}...")
        bridge = self._bridge
        self.runner.start_task(
            f"Launch {vid}",
            lambda token, report: self.controller.launch(
                vid,
                lambda text, done, total: (
                    report(text, done, total),
                    bridge.changed.emit(text, done, total),
                ),
                cancellation=token,
            ),
            lambda proc: self._started(vid, proc),
            self._fail,
            self._cancelled,
        )

    def _started(self, vid: str, proc):
        self.launching = False
        self.launch_button.setEnabled(True)
        self.launch_progress.setVisible(False)
        text = f"Started {vid} (pid {getattr(proc, 'pid', '?')})"
        self.launch_status.setText(text)
        notify.show_success(self, text)
