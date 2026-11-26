# -*- coding: utf-8 -*-
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QFileDialog, QFrame, QWidget
from qfluentwidgets import (
    ComboBox,
    EditableComboBox,
    FluentIcon,
    LineEdit,
    PushButton,
    SettingCard,
    SwitchSettingCard,
    isDarkTheme,
)
from src.ui.ui_settings import Ui_Settings

# 所有设置共用此配置字典：
# input: title/caption/value/options/placeholder
# select: title/caption/options/value
# file、folder: title/caption/value/button_text；file 还可指定 filter
setting_config = {
    "switch": {
        0: {
            "icon": FluentIcon.FOLDER,
            "title": "Instance file isolation",
            "caption": "Creates a version folder for each instance and store their world, mod, shaders and resource packs in that folder so the config won't mix."
        },
        1: {
            "icon": FluentIcon.FULL_SCREEN,
            "title": "Fullscreen on instance launch",
            "caption": "Enables fullscreen automatically after the instance launches."
        },
        2: {
            "icon": FluentIcon.SETTING,
            "title": "Show console on launch",
            "caption": "Shows a window that shows the Minecraft log when a instance launches. Useful for modpack makers."
        },
    },
    "input": [],
    "select": [
        {
            "icon": FluentIcon.DOWNLOAD,
            "title": "Mirror source policy",
            "caption": "Choose when to try downloading again with another downloading source.",
            "options": [
                "Mirror first, if failed try official source",
                "Official first, if failed try mirror",
                "Use official only",
                "Use mirror only"
            ],
            "value": "Mirror first, if failed try official source.",
        }
    ],
    "file": [],
    "folder": [],
}

# None means render every configured switch; an integer overrides that count.
_loop_count_override: int | None = None


def _prepare_settings_layout(ui_settings: Ui_Settings):
    ui_settings.scrollarea_contents.setMinimumWidth(550)
    ui_settings.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
    palette = ui_settings.scrollarea_contents.palette()
    palette.setColor(
        QPalette.ColorRole.Window,
        QColor(32, 32, 32) if isDarkTheme() else QColor(243, 243, 243)
    )
    ui_settings.scrollarea_contents.setPalette(palette)
    ui_settings.scrollarea_contents.setAutoFillBackground(True)

    layout = ui_settings.verticalLayout_2
    if layout.indexOf(ui_settings.spacer1) >= 0:
        layout.removeItem(ui_settings.spacer1)
    return layout


def _finish_settings_layout(ui_settings: Ui_Settings):
    ui_settings.verticalLayout_2.addItem(ui_settings.spacer1)


def _create_setting_card(config: dict, parent_widget: QWidget) -> SettingCard:
    return SettingCard(
        icon=config.get("icon", FluentIcon.SETTING),
        title=config["title"],
        content=config.get("caption", ""),
        parent=parent_widget,
    )


def _render_switch_cards(layout, parent_widget: QWidget, count: int):
    for i in range(count):
        config = setting_config["switch"].get(i, {
            "icon": FluentIcon.SETTING,
            "title": f"开关设置 {i + 1}",
            "caption": f"这是第 {i + 1} 个动态生成的开关设置卡片"
        })
        card = SwitchSettingCard(
            icon=config["icon"],
            title=config["title"],
            content=config["caption"],
            parent=parent_widget
        )
        layout.addWidget(card)


def _render_input_settings(layout, parent_widget: QWidget):
    for config in setting_config["input"]:
        card = _create_setting_card(config, parent_widget)
        input_box = EditableComboBox(card)
        input_box.setFixedWidth(240)
        input_box.setPlaceholderText(config.get("placeholder", ""))
        input_box.addItems(config.get("options", []))
        input_box.setText(str(config.get("value", "")))
        input_box.textChanged.connect(
            lambda value, item=config: item.__setitem__("value", value)
        )
        card.hBoxLayout.addWidget(input_box)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)


def _render_select_settings(layout, parent_widget: QWidget):
    for config in setting_config["select"]:
        card = _create_setting_card(config, parent_widget)
        combo_box = ComboBox(card)
        combo_box.setFixedWidth(200)
        options = config.get("options", [])
        combo_box.addItems(options)
        if config.get("value") in options:
            combo_box.setCurrentText(config["value"])
        elif not options:
            combo_box.setPlaceholderText(config.get("placeholder", ""))
        config["value"] = combo_box.currentText()
        combo_box.currentTextChanged.connect(
            lambda value, item=config: item.__setitem__("value", value)
        )
        card.hBoxLayout.addWidget(combo_box)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)


def _create_path_field(config: dict, parent_widget: QWidget):
    card = _create_setting_card(config, parent_widget)
    path_field = LineEdit(card)
    path_field.setReadOnly(True)
    path_field.setFixedWidth(240)
    path_field.setText(str(config.get("value", "")))
    path_field.setToolTip(path_field.text())
    return card, path_field


def _render_file_settings(layout, parent_widget: QWidget):
    for config in setting_config["file"]:
        card, path_field = _create_path_field(config, parent_widget)
        browse_button = PushButton(config.get("button_text", "Browse..."), card)
        browse_button.clicked.connect(
            lambda checked=False, item=config, field=path_field, owner=card:
                _choose_file(item, field, owner)
        )
        card.hBoxLayout.addWidget(path_field)
        card.hBoxLayout.addSpacing(8)
        card.hBoxLayout.addWidget(browse_button)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)


def _choose_file(config: dict, path_field: LineEdit, parent_widget: QWidget):
    path, _ = QFileDialog.getOpenFileName(
        parent_widget,
        config.get("dialog_title", "Select file"),
        config.get("value", ""),
        config.get("filter", "All files (*)"),
    )
    if path:
        config["value"] = path
        path_field.setText(path)
        path_field.setToolTip(path)


def _render_folder_settings(layout, parent_widget: QWidget):
    for config in setting_config["folder"]:
        card, path_field = _create_path_field(config, parent_widget)
        browse_button = PushButton(config.get("button_text", "Browse..."), card)
        browse_button.clicked.connect(
            lambda checked=False, item=config, field=path_field, owner=card:
                _choose_folder(item, field, owner)
        )
        card.hBoxLayout.addWidget(path_field)
        card.hBoxLayout.addSpacing(8)
        card.hBoxLayout.addWidget(browse_button)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)


def render_settings_options(ui_settings: Ui_Settings, parent_widget: QWidget):
    """Render every configured settings card in one call."""
    layout = _prepare_settings_layout(ui_settings)
    switch_keys = [
        key for key in setting_config["switch"]
        if isinstance(key, int) and key >= 0
    ]
    configured_count = max(switch_keys, default=-1) + 1
    count = (
        configured_count
        if _loop_count_override is None
        else _loop_count_override
    )
    _render_switch_cards(layout, parent_widget, count)
    _render_input_settings(layout, parent_widget)
    _render_select_settings(layout, parent_widget)
    _render_file_settings(layout, parent_widget)
    _render_folder_settings(layout, parent_widget)
    _finish_settings_layout(ui_settings)


def _choose_folder(config: dict, path_field: LineEdit, parent_widget: QWidget):
    path = QFileDialog.getExistingDirectory(
        parent_widget,
        config.get("dialog_title", "Select folder"),
        config.get("value", ""),
    )
    if path:
        config["value"] = path
        path_field.setText(path)
        path_field.setToolTip(path)


def update_loop_count(new_count: int | None):
    """设置开关卡片数量；None 表示根据 switch 配置自动计算。"""
    if new_count is not None and (
        not isinstance(new_count, int)
        or isinstance(new_count, bool)
        or new_count < 0
    ):
        raise ValueError("new_count must be a non-negative integer or None")

    global _loop_count_override
    _loop_count_override = new_count


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    settings_widget = QWidget()
    ui_settings = Ui_Settings()
    ui_settings.setupUi(settings_widget)

    render_settings_options(ui_settings, settings_widget)

    settings_widget.show()
    sys.exit(app.exec())
