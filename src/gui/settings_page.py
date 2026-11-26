# -*- coding: utf-8 -*-
"""Settings page (container layout lives in src/ui/settings.ui; the generic setting cards
are generated from the config in src/render_settings_page.py). The launch cards below are
bound directly to the controller."""
from PySide6.QtWidgets import QFileDialog, QWidget
from qfluentwidgets import FluentIcon, LineEdit, PushButton, SettingCard, SpinBox

from src.controller import AppController
from src.render_settings_page import render_settings_options
from src.ui.ui_settings import Ui_Settings


class SettingsPage(QWidget, Ui_Settings):
    def __init__(self, controller: AppController = None, parent=None):
        super().__init__(parent)
        self.setObjectName("settings")
        self.setMinimumWidth(600)
        self.controller = controller
        self.setupUi(self)
        render_settings_options(self, self)
        if controller is not None:
            self._add_launch_cards()

    def _add_launch_cards(self):
        c = self.controller
        layout = self.verticalLayout_2
        pos = max(0, layout.count() - 1)  # keep the trailing spacer last

        card = SettingCard(FluentIcon.PEOPLE, "Player name",
                           "Offline player name used when launching (Microsoft login is not supported yet).", self)
        self.name_edit = LineEdit(card)
        self.name_edit.setFixedWidth(200)
        self.name_edit.setText(c.player_name)
        self.name_edit.textChanged.connect(lambda t: setattr(c, "player_name", t.strip() or "Player"))
        card.hBoxLayout.addWidget(self.name_edit)
        card.hBoxLayout.addSpacing(16)
        layout.insertWidget(pos, card)

        card = SettingCard(FluentIcon.SPEED_HIGH, "Maximum memory (MB)",
                           "Passed to Java as -Xmx.", self)
        self.memory_spin = SpinBox(card)
        self.memory_spin.setRange(512, 65536)
        self.memory_spin.setSingleStep(256)
        self.memory_spin.setValue(c.max_memory_mb)
        self.memory_spin.valueChanged.connect(lambda v: setattr(c, "max_memory_mb", v))
        card.hBoxLayout.addWidget(self.memory_spin)
        card.hBoxLayout.addSpacing(16)
        layout.insertWidget(pos + 1, card)

        card = SettingCard(FluentIcon.CODE, "Java executable",
                           "Leave empty to pick a matching Java automatically for each version.", self)
        self.java_edit = LineEdit(card)
        self.java_edit.setFixedWidth(240)
        self.java_edit.setPlaceholderText("Auto detect")
        self.java_edit.setText(c.java_path)
        self.java_edit.textChanged.connect(lambda t: setattr(c, "java_path", t.strip()))
        browse = PushButton("Browse...", card)
        browse.clicked.connect(self._browse_java)
        card.hBoxLayout.addWidget(self.java_edit)
        card.hBoxLayout.addSpacing(8)
        card.hBoxLayout.addWidget(browse)
        card.hBoxLayout.addSpacing(16)
        layout.insertWidget(pos + 2, card)

    def _browse_java(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Java executable", self.controller.java_path,
                                              "Java (java.exe java);;All files (*)")
        if path:
            self.java_edit.setText(path)
