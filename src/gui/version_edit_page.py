# -*- coding: utf-8 -*-
"""Version edit page: manage mods, resource packs, shader packs and schematics."""
from PySide6.QtWidgets import QFileDialog, QWidget

from src.controller import AppController, AppError
from src.game.minecraft_dir import ResourceType
from src.gui import notify
from src.ui.ui_version_edit import Ui_VersionEditPage

TYPE_LABELS = [("Mods", ResourceType.MODS), ("Resource packs", ResourceType.RESOURCEPACKS),
               ("Shader packs", ResourceType.SHADERPACKS), ("Schematics", ResourceType.SCHEMATICS)]


class VersionEditPage(QWidget, Ui_VersionEditPage):
    def __init__(self, controller: AppController, parent=None, confirm=None):
        super().__init__(parent)
        self.setObjectName("version_edit")
        self.controller = controller
        self.confirm = confirm or (lambda title, text: notify.confirm(self, title, text))
        self.version_id = ""
        self.entries = []
        self.last_error = ""

        self.setupUi(self)
        for text, rt in TYPE_LABELS:
            self.type_combo.addItem(text, userData=rt)

        self.type_combo.currentIndexChanged.connect(lambda _i: self.refresh())
        self.toggle_button.clicked.connect(self.toggle_selected)
        self.delete_button.clicked.connect(self.delete_selected)
        self.import_button.clicked.connect(self.choose_import)

    @property
    def rtype(self) -> ResourceType:
        return self.type_combo.currentData()

    def _error(self, msg: str):
        self.last_error = msg
        notify.show_error(self, msg)

    def set_version(self, version_id: str):
        self.version_id = version_id
        self.title_label.setText(f"Editing: {version_id}"
                                 + (" (isolated)" if self.controller.isolated else ""))
        self.refresh()

    def refresh(self, keep_row: int = -1):
        self.list.clear()
        self.entries = []
        if not self.version_id:
            return
        try:
            self.entries = self.controller.list_resources(self.rtype, self.version_id)
        except AppError as e:
            return self._error(str(e))
        for e in self.entries:
            self.list.addItem(("" if e.enabled else "[disabled] ") + e.display_name)
        if 0 <= keep_row < len(self.entries):
            self.list.setCurrentRow(keep_row)

    def _selected(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.entries):
            return self.entries[row]
        self._error("Select an item first")
        return None

    def toggle_selected(self):
        e = self._selected()
        if e is None:
            return
        try:
            self.controller.set_resource_enabled(self.rtype, e.name, not e.enabled, self.version_id)
        except AppError as err:
            return self._error(str(err))
        self.last_error = ""
        self.refresh(keep_row=self.list.currentRow())

    def delete_selected(self):
        e = self._selected()
        if e is None:
            return
        if not self.confirm("Delete", f"Delete {e.display_name}?"):
            return
        try:
            self.controller.delete_resource(self.rtype, e.name, self.version_id)
        except AppError as err:
            return self._error(str(err))
        self.last_error = ""
        self.refresh()

    def choose_import(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Import files")
        if paths:
            self.import_paths(paths)

    def import_paths(self, paths):
        if not self.version_id:
            return self._error("Select a version first")
        errors = []
        for p in paths:
            try:
                self.controller.import_resource(self.rtype, p, self.version_id)
            except AppError as err:
                errors.append(str(err))
        self.refresh()
        self.last_error = "; ".join(errors)
        if errors:
            self._error(self.last_error)
