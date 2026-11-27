# -*- coding: utf-8 -*-
"""Download page: pick a Minecraft version and (optionally) a mod loader, then press the single
Install button. Versions and loader builds are fetched automatically; loaders that cannot work
with the chosen Minecraft version are greyed out with the reason as tooltip."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QListWidgetItem, QWidget

from src.api.endpoints import DownloadSource
from src.controller import AppController, LoaderOption
from src.download.loaders import SELECTABLE_LOADERS, LoaderType, version_incompatibility
from src.gui import notify
from src.gui.workers import TaskRunner
from src.ui.ui_download import Ui_DownloadPage

SOURCE_LABELS = [("BMCLAPI mirror", DownloadSource.BMCLAPI),
                 ("Mojang official", DownloadSource.MOJANG)]
LOADER_NAMES = {LoaderType.FORGE: "Forge", LoaderType.NEOFORGE: "NeoForge", LoaderType.FABRIC: "Fabric",
                LoaderType.QUILT: "Quilt", LoaderType.LITELOADER: "LiteLoader",
                LoaderType.OPTIFINE: "OptiFine"}
VANILLA_TEXT = "Vanilla (no mod loader)"


class DownloadPage(QWidget, Ui_DownloadPage):
    installed = Signal(str)  # id of the freshly installed version

    def __init__(self, controller: AppController, runner: TaskRunner = None, parent=None):
        super().__init__(parent)
        self.setObjectName("download")
        self.controller = controller
        self.runner = runner or TaskRunner()
        self.mc_versions = []          # List[VersionInfo] shown in version_combo
        self.overview = {}             # LoaderType -> LoaderOption for the selected version
        self.last_error = ""
        self.busy = False
        self._loaded_once = False
        self._progress_state = None
        self._token = 0                # discards loader results of a superseded selection

        self.setupUi(self)
        self.progress.setUseAni(False)
        for text, src in SOURCE_LABELS:
            self.source_combo.addItem(text, userData=src)
        self.source_combo.setCurrentIndex([s for _, s in SOURCE_LABELS].index(controller.source))
        self._reset_loader_list()
        self._show_loader_details(None)

        self.source_combo.currentIndexChanged.connect(self._on_source_changed)
        self.snapshot_check.stateChanged.connect(lambda _s: self.refresh_versions())
        self.version_combo.currentIndexChanged.connect(self._on_version_changed)
        self.loader_list.currentRowChanged.connect(lambda _r: self._on_loader_selected())
        self.loader_version_combo.currentIndexChanged.connect(lambda _i: self._update_note())
        self.install_button.clicked.connect(self.install)

    # ---- helpers
    def showEvent(self, event):
        super().showEvent(event)
        if self._progress_state is not None:
            self._apply_progress(*self._progress_state)
        if not self._loaded_once:  # fetch lazily the first time the page is opened
            self._loaded_once = True
            self.refresh_versions()

    def _error(self, msg: str):
        self._set_busy(False)
        self.progress.setVisible(False)
        self.last_error = msg
        self.status_label.setText(msg)
        notify.show_error(self, msg)

    def _cancelled(self):
        self._set_busy(False)
        self.progress.setVisible(False)
        self.status_label.setText("Installation cancelled")

    def _soft_error(self, msg: str):
        """Background lookups: report in the status line without blocking the page."""
        self.last_error = msg
        self.status_label.setText(msg)

    def _set_busy(self, busy: bool):
        self.busy = busy
        for w in (self.install_button, self.source_combo, self.version_combo, self.snapshot_check,
                  self.loader_list, self.loader_version_combo, self.fabric_api_check):
            w.setEnabled(not busy)

    # ---- version list (automatic)
    def _on_source_changed(self, _=None):
        self.controller.set_source(self.source_combo.currentData())
        self.refresh_versions()

    def refresh_versions(self):
        types = ("release", "snapshot") if self.snapshot_check.isChecked() else ("release",)
        self.status_label.setText("Fetching Minecraft versions...")
        self.last_error = ""
        self.runner.run(lambda: self.controller.game_versions(types), self._versions_loaded,
                        self._soft_error)

    def _versions_loaded(self, versions):
        previous = self.version_combo.currentText()
        self.mc_versions = versions
        self.version_combo.blockSignals(True)
        self.version_combo.clear()
        self.version_combo.addItems([v.id for v in versions])
        ids = [v.id for v in versions]
        self.version_combo.setCurrentIndex(ids.index(previous) if previous in ids else (0 if ids else -1))
        self.version_combo.blockSignals(False)
        self.status_label.setText(f"{len(versions)} Minecraft versions")
        self._on_version_changed()

    # ---- loader list (automatic, per Minecraft version)
    def _reset_loader_list(self, checking: bool = False):
        self.loader_list.blockSignals(True)
        self.loader_list.clear()
        self.overview = {}
        self.loader_list.addItem(self._item(VANILLA_TEXT, None))
        for lt in SELECTABLE_LOADERS:
            self.loader_list.addItem(self._item(LOADER_NAMES[lt] + ("  (checking...)" if checking else ""),
                                                lt, enabled=not checking))
        self.loader_list.setCurrentRow(0)
        self.loader_list.blockSignals(False)

    @staticmethod
    def _item(text, loader, enabled=True, tip="") -> QListWidgetItem:
        it = QListWidgetItem(text)
        it.setData(Qt.ItemDataRole.UserRole, loader)
        if tip:
            it.setToolTip(tip)
        if not enabled:
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEnabled & ~Qt.ItemFlag.ItemIsSelectable)
        return it

    def _on_version_changed(self, _=None):
        mc = self.version_combo.currentText()
        self._token += 1
        self._reset_loader_list(checking=bool(mc))
        self._show_loader_details(None)
        if not mc:
            return
        token = self._token
        self.runner.run(lambda: self.controller.loader_overview(mc),
                        lambda ov: self._overview_loaded(token, ov), self._soft_error)

    def _overview_loaded(self, token, overview):
        if token != self._token:
            return  # the user already picked another Minecraft version
        self.overview = overview
        wanted = self._selected_loader()
        self.loader_list.blockSignals(True)
        self.loader_list.clear()
        self.loader_list.addItem(self._item(VANILLA_TEXT, None))
        for lt in SELECTABLE_LOADERS:
            opt = overview.get(lt)
            ok = bool(opt and opt.available)
            name = LOADER_NAMES[lt]
            if ok:
                self.loader_list.addItem(self._item(f"{name}   ({len(opt.versions)})", lt))
            else:
                self.loader_list.addItem(self._item(f"{name} - unavailable", lt, False,
                                                    opt.reason if opt else "unknown"))
        self.loader_list.setCurrentRow(0)
        self.loader_list.blockSignals(False)
        if wanted is not None and overview.get(wanted) and overview[wanted].available:
            self.select_loader(wanted)
        else:
            self._on_loader_selected()

    def _selected_loader(self):
        it = self.loader_list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def select_loader(self, loader):
        for row in range(self.loader_list.count()):
            if self.loader_list.item(row).data(Qt.ItemDataRole.UserRole) == loader:
                self.loader_list.setCurrentRow(row)
                return

    def _on_loader_selected(self):
        loader = self._selected_loader()
        self._show_loader_details(self.overview.get(loader) if loader else None)

    def _show_loader_details(self, opt):
        self.loader_version_combo.blockSignals(True)
        self.loader_version_combo.clear()
        if opt is not None and opt.available:
            for v in opt.versions:
                self.loader_version_combo.addItem(v.version + ("" if v.stable else "  (unstable)"))
            self.loader_version_combo.setCurrentIndex(0)
        self.loader_version_combo.blockSignals(False)
        self.loader_version_combo.setVisible(opt is not None and opt.available)
        is_fabric_like = opt is not None and opt.loader in (LoaderType.FABRIC, LoaderType.QUILT)
        self.fabric_api_check.setVisible(is_fabric_like)
        self.fabric_api_note.setVisible(is_fabric_like)
        self._update_note()

    def _update_note(self):
        loader = self._selected_loader()
        opt = self.overview.get(loader) if loader else None
        if loader is None:
            note = "Installs plain Minecraft with no mods."
        elif opt is None:
            note = ""
        else:
            lv = self.selected_loader_version()
            note = (version_incompatibility(lv) if lv else opt.reason)
            if lv and not lv.stable:
                note = (note + "  " if note else "") + "This build is marked unstable."
            if loader == LoaderType.OPTIFINE:
                note = (note + "  " if note else "") + \
                       "OptiFine builds are always fetched from the BMCLAPI mirror."
        self.loader_note.setText(note)

    def selected_loader_version(self):
        loader = self._selected_loader()
        opt = self.overview.get(loader) if loader else None
        idx = self.loader_version_combo.currentIndex()
        if opt is None or not opt.available or not 0 <= idx < len(opt.versions):
            return None
        return opt.versions[idx]

    # ---- install
    def _on_progress(self, text: str, done: int, total: int):
        self._progress_state = (text, done, total)
        if self.isVisible():
            self._apply_progress(text, done, total)

    def _apply_progress(self, text: str, done: int, total: int):
        status = f"{text} ({done}/{total})" if total else text
        if self.status_label.text() != status:
            self.status_label.setText(status)
        maximum = total or 0
        if self.progress.maximum() != maximum:
            self.progress.setRange(0, maximum)
        if total and self.progress.value() != done:
            self.progress.setValue(done)

    def install(self):
        if self.busy:
            return
        idx = self.version_combo.currentIndex()
        if idx < 0 or idx >= len(self.mc_versions):
            return self._error("Select a Minecraft version first")
        info = self.mc_versions[idx]
        loader = self._selected_loader()
        lv = None
        if loader is not None:
            lv = self.selected_loader_version()
            if lv is None:
                reason = self.overview[loader].reason if loader in self.overview else ""
                return self._error(reason or "Select a loader version first")
        api_too = bool(lv and lv.loader in (LoaderType.FABRIC, LoaderType.QUILT)
                       and self.fabric_api_check.isChecked())
        self._set_busy(True)
        self.last_error = ""
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.status_label.setText(f"Installing Minecraft {info.id}...")
        self.runner.start_task(
            f"Install Minecraft {info.id}",
            lambda token, report: self.controller.install(
                info, lv, api_too, report, cancellation=token
            ),
            self._installed,
            self._error,
            self._cancelled,
            self._on_progress,
        )

    def _installed(self, result):
        self._set_busy(False)
        self.progress.setVisible(False)
        text = f"Installed {result.version_id}" + ("  " + "; ".join(result.notes) if result.notes else "")
        self.status_label.setText(text)
        notify.show_success(self, text)
        self.installed.emit(result.version_id)
