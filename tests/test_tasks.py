# -*- coding: utf-8 -*-
import threading
import time
import unittest

from PySide6.QtWidgets import QApplication, QWidget

from src.gui.task_page import TaskManagerPage
from src.gui.workers import TaskRunner


app = QApplication.instance() or QApplication([])


class TaskManagerTests(unittest.TestCase):
    def test_task_page_shows_empty_state(self):
        runner = TaskRunner()
        page = TaskManagerPage(runner)
        self.assertEqual(page.no_tasks_label.text(), "No tasks running")
        self.assertFalse(page.no_tasks_label.isHidden())
        page.close()

    def test_task_page_cancels_running_task_and_restores_empty_state(self):
        runner = TaskRunner()
        parent = QWidget()
        page = TaskManagerPage(runner, parent)
        parent.show()
        started = threading.Event()
        cancelled = threading.Event()

        def task(token, report):
            started.set()
            report("Downloading", 1, 2)
            while not token.cancelled:
                time.sleep(0.005)
            token.check()

        runner.start_task("Test download", task, lambda _result: None,
                          lambda _error: self.fail(_error), cancelled.set)
        self.assertTrue(started.wait(1))

        deadline = time.monotonic() + 1
        while not page._rows and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.005)
        self.assertEqual(len(page._rows), 1)
        self.assertTrue(page.no_tasks_label.isHidden())
        task_id, row = next(iter(page._rows.items()))
        row[3].click()

        deadline = time.monotonic() + 2
        while not cancelled.is_set() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.005)
        app.processEvents()
        self.assertTrue(cancelled.is_set())
        self.assertFalse(page.no_tasks_label.isHidden())
        parent.close()


if __name__ == "__main__":
    unittest.main()
