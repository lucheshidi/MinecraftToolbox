# -*- coding: utf-8 -*-
"""Floating task monitor shown over the main window."""
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)


class TaskPanel(QFrame):
    def __init__(self, runner, parent=None):
        super().__init__(parent)
        self.runner = runner
        self._rows = {}
        self.setObjectName("taskPanel")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "#taskPanel { background: palette(window); border: 1px solid palette(mid); "
            "border-radius: 8px; }"
        )
        self.setFixedWidth(330)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(12, 8, 12, 10)
        self.layout.setSpacing(6)
        self.title = QLabel("Tasks", self)
        self.title.setStyleSheet("font-weight: 600")
        self.layout.addWidget(self.title)
        self.hide()

        runner.task_added.connect(self._add_task)
        runner.task_progress.connect(self._update_task)
        runner.task_finished.connect(self._finish_task)

    def _add_task(self, task_id: str, title: str):
        row = QFrame(self)
        row_layout = QVBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(3)

        heading = QHBoxLayout()
        name = QLabel(title, row)
        name.setWordWrap(True)
        cancel = QPushButton("×", row)
        cancel.setFixedSize(24, 24)
        cancel.setToolTip("Stop task")
        cancel.clicked.connect(lambda _checked=False, key=task_id: self._cancel(key))
        heading.addWidget(name, 1)
        heading.addWidget(cancel)

        status = QLabel("Starting...", row)
        status.setWordWrap(True)
        progress = QProgressBar(row)
        progress.setRange(0, 0)
        progress.setFixedHeight(8)
        row_layout.addLayout(heading)
        row_layout.addWidget(status)
        row_layout.addWidget(progress)
        self.layout.addWidget(row)
        self._rows[task_id] = (row, status, progress, cancel)
        self.adjustSize()
        self.show()
        self.raise_()
        self._position()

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
        self.adjustSize()
        self._position()

    def _finish_task(self, task_id: str, _status: str, _message: str):
        row = self._rows.pop(task_id, None)
        if row is None:
            return
        self.layout.removeWidget(row[0])
        row[0].deleteLater()
        if not self._rows:
            self.hide()
        else:
            self.adjustSize()
            self._position()

    def _cancel(self, task_id: str):
        row = self._rows.get(task_id)
        if row is None:
            return
        row[3].setEnabled(False)
        row[1].setText("Stopping...")
        self.runner.cancel_task(task_id)

    def _position(self):
        if not self.parentWidget():
            return
        margin = 14
        self.move(
            max(margin, self.parentWidget().width() - self.width() - margin),
            48,
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position()
