# -*- coding: utf-8 -*-
from PySide6.QtWidgets import QWidget
from qfluentwidgets import InfoBar, InfoBarPosition, MessageBox


def show_error(parent: QWidget, message: str):
    InfoBar.error("Error", message, duration=5000, position=InfoBarPosition.TOP, parent=parent)


def show_success(parent: QWidget, message: str):
    InfoBar.success("Done", message, duration=3000, position=InfoBarPosition.TOP, parent=parent)


def confirm(parent: QWidget, title: str, text: str) -> bool:
    return bool(MessageBox(title, text, parent.window()).exec())
