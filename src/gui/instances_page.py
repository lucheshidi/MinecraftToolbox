# -*- coding: utf-8 -*-
"""Instances page: choose the .minecraft directory and list local versions."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QInputDialog, QWidget
from qfluentwidgets import ComboBox, PushButton

from src.controller import AppController, AppError
from src.gui import notify
from src.ui.ui_instances import Ui_InstancesPage


class InstancesPage(QWidget, Ui_InstancesPage):
    version_activated = Signal(str)  # request to edit a version
    instance_changed = Signal()

    def __init__(self, controller: AppController, parent=None):
        super().__init__(parent)
        self.setObjectName("instances")
        self.controller = controller
        self.last_error = ""
        self._ids = []
        self.setupUi(self)
        self.isolation_switch.setChecked(controller.isolated)

        self.instance_row = QHBoxLayout()
        self.instance_combo = ComboBox(self)
        self.instance_combo.setPlaceholderText("No instance directory")
        self.add_instance_button = PushButton("Add directory...", self)
        self.rename_instance_button = PushButton("Rename", self)
        self.remove_instance_button = PushButton("Remove", self)
        self.instance_row.addWidget(self.instance_combo, 1)
        self.instance_row.addWidget(self.add_instance_button)
        self.instance_row.addWidget(self.rename_instance_button)
        self.instance_row.addWidget(self.remove_instance_button)
        self.verticalLayout.insertLayout(0, self.instance_row)

        self.browse_button.setText("Change active directory...")
        self.instance_combo.currentIndexChanged.connect(self._on_instance_selected)
        self.add_instance_button.clicked.connect(self.choose_directory)
        self.rename_instance_button.clicked.connect(self.rename_instance)
        self.remove_instance_button.clicked.connect(self.remove_instance)
        self.browse_button.clicked.connect(self.change_active_directory)
        self.refresh_button.clicked.connect(self.refresh)
        self.edit_button.clicked.connect(self.edit_selected)
        self.version_list.itemDoubleClicked.connect(lambda _i: self.edit_selected())
        self.isolation_switch.checkedChanged.connect(self._on_isolation)
        self.refresh()

    def _error(self, msg: str):
        self.last_error = msg
        notify.show_error(self, msg)

    def choose_directory(self):
        path = QFileDialog.getExistingDirectory(self, "Select .minecraft directory",
                                                self.controller.mc_path)
        if path:
            default_name = path.rstrip("/\\").replace("\\", "/").split("/")[-1]
            name, accepted = QInputDialog.getText(
                self, "Add instance directory", "Instance name:",
                text=default_name or "Minecraft",
            )
            if accepted:
                try:
                    self.controller.add_instance(name, path)
                except AppError as e:
                    return self._error(str(e))
                self.last_error = ""
                self._refresh_instances()
                self.refresh()
                self.instance_changed.emit()

    def set_directory(self, path: str):
        try:
            self.controller.set_mc_dir(path)
        except AppError as e:
            return self._error(str(e))
        self.last_error = ""
        self._refresh_instances()
        self.refresh()
        self.instance_changed.emit()

    def change_active_directory(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select .minecraft directory", self.controller.mc_path
        )
        if path:
            self.set_directory(path)

    def _refresh_instances(self):
        active_id = self.controller.active_instance_id
        self.instance_combo.blockSignals(True)
        self.instance_combo.clear()
        selected_index = -1
        for instance in self.controller.instances:
            self.instance_combo.addItem(instance["name"], userData=instance["id"])
            if instance["id"] == active_id:
                selected_index = self.instance_combo.count() - 1
        if selected_index >= 0:
            self.instance_combo.setCurrentIndex(selected_index)
        self.instance_combo.blockSignals(False)
        self.rename_instance_button.setEnabled(
            selected_index >= 0 and self.controller.is_registered_instance(active_id)
        )
        self.remove_instance_button.setEnabled(
            selected_index >= 0 and self.controller.is_registered_instance(active_id)
        )

    def _on_instance_selected(self, index: int):
        if index < 0:
            return
        instance_id = self.instance_combo.itemData(index)
        try:
            self.controller.select_instance(instance_id)
        except AppError as error:
            self._error(str(error))
            return
        self.refresh()
        self.instance_changed.emit()

    def rename_instance(self):
        instance_id = self.instance_combo.currentData()
        instance = next(
            (item for item in self.controller.instances if item["id"] == instance_id),
            None,
        )
        if instance is None:
            return
        name, accepted = QInputDialog.getText(
            self, "Rename instance directory", "Instance name:",
            text=instance["name"],
        )
        if not accepted:
            return
        try:
            self.controller.rename_instance(instance_id, name)
        except AppError as error:
            return self._error(str(error))
        self._refresh_instances()

    def remove_instance(self):
        instance_id = self.instance_combo.currentData()
        instance = next(
            (item for item in self.controller.instances if item["id"] == instance_id),
            None,
        )
        if instance is None:
            return
        if not notify.confirm(
            self, "Remove instance directory",
            f"Remove '{instance['name']}' from the launcher? Its files will not be deleted.",
        ):
            return
        try:
            self.controller.remove_instance(instance_id)
        except AppError as error:
            return self._error(str(error))
        self._refresh_instances()
        self.refresh()
        self.instance_changed.emit()

    def _on_isolation(self, checked: bool):
        self.controller.isolated = checked

    def refresh(self):
        self._refresh_instances()
        self.path_edit.setText(self.controller.mc_path)
        self.version_list.clear()
        self._ids = []
        if not self.controller.mc_path:
            return
        try:
            versions = self.controller.local_versions()
        except AppError as e:
            return self._error(str(e))
        for v in versions:
            tags = [t for t in (v.loader, "isolated" if v.isolated else None) if t]
            self.version_list.addItem(v.id + (f"  [{', '.join(tags)}]" if tags else ""))
        self._ids = [v.id for v in versions]

    def selected_version(self) -> str:
        row = self.version_list.currentRow()
        return self._ids[row] if 0 <= row < len(self._ids) else ""

    def edit_selected(self):
        vid = self.selected_version()
        if not vid:
            return self._error("Select a version first")
        self.version_activated.emit(vid)
