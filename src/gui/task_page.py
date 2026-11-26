# -*- coding: utf-8 -*-
"""Sidebar page for monitoring and cancelling active background tasks."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QProgressBar, QPushButton, QVBoxLayout

from qfluentwidgets import BodyLabel

from src.ui.ui_task_manager import Ui_TaskManager


class TaskManagerPage(QFrame, Ui_TaskManager):
    def __init__(self, runner, parent=None):
        super().__init__(parent)
        self.setObjectName("taskManager")
        self.runner = runner
        self._rows = {}
        self.setupUi(self)
        self.task_list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        runner.task_added.connect(self._add_task)
        runner.task_progress.connect(self._update_task)
        runner.task_finished.connect(self._finish_task)

    def _add_task(self, task_id: str, title: str):
        row = QFrame(self.task_list_container)
        row.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(row)
        heading = QHBoxLayout()
        name = BodyLabel(title, row)
        name.setWordWrap(True)
        cancel = QPushButton("Cancel", row)
        cancel.setToolTip("Stop task")
        cancel.clicked.connect(lambda _checked=False, key=task_id: self._cancel(key))
        heading.addWidget(name, 1)
        heading.addWidget(cancel)

        status = BodyLabel("Starting...", row)
        status.setWordWrap(True)
        progress = QProgressBar(row)
        progress.setFixedHeight(8)
        progress.setRange(0, 0)
        layout.addLayout(heading)
        layout.addWidget(status)
        layout.addWidget(progress)
        self.task_list_layout.addWidget(row)
        self._rows[task_id] = (row, status, progress, cancel)
        self.no_tasks_label.hide()

    def _update_task(self, task_id: str, text: str, done: int, total: int):
        row = self._rows.get(task_id)
        if row is None:
            return
        _, status, progress, _ = row
        status.setText(f"{text} ({done}/{total})" if total else text)
        if total > 0:
            progress.setRange(0, total)
            progress.setValue(done)
        else:
            progress.setRange(0, 0)

    def _finish_task(self, task_id: str, _status: str, _message: str):
        row = self._rows.pop(task_id, None)
        if row is None:
            return
        self.task_list_layout.removeWidget(row[0])
        row[0].deleteLater()
        self.no_tasks_label.setVisible(not self._rows)

    def _cancel(self, task_id: str):
        row = self._rows.get(task_id)
        if row is None:
            return
        row[3].setEnabled(False)
        row[1].setText("Stopping...")
        self.runner.cancel_task(task_id)
