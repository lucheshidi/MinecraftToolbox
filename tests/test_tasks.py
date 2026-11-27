# -*- coding: utf-8 -*-
import threading
import time
import unittest

from PySide6.QtWidgets import QApplication, QWidget

from src.gui.task_page import TaskManagerPage
from src.gui.workers import TaskRunner


app = QApplication.instance() or QApplication([])


class TaskManagerTests(unittest.TestCase):
    def test_every_progress_update_is_delivered_on_the_ui_thread(self):
        runner = TaskRunner()
        updates = []
        finished = threading.Event()

        def task(_token, report):
            for done in range(1, 1001):
                report("Downloading", done, 1000)

        runner.start_task("Fast task", task, lambda _result: finished.set(),
                          lambda _error: self.fail(_error), on_progress=(
                              lambda text, done, total: updates.append(
                                  (text, done, total, threading.get_ident())
                              )
                          ))

        deadline = time.monotonic() + 2
        while not finished.is_set() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.001)
        app.processEvents()
        self.assertTrue(finished.is_set())
        self.assertEqual(len(updates), 1000)
        self.assertEqual(updates[-1][:3], ("Downloading", 1000, 1000))
        self.assertTrue(all(update[3] == threading.get_ident() for update in updates))

    def test_task_page_shows_empty_state(self):
        runner = TaskRunner()
        page = TaskManagerPage(runner)
        self.assertEqual(page.no_tasks_label.text(), "No tasks running")
        self.assertFalse(page.no_tasks_label.isHidden())
        page.close()

    def test_hidden_task_page_defers_widget_updates_until_shown(self):
        page = TaskManagerPage(TaskRunner())
        page._add_task("task", "Background work")
        page._update_task("task", "Downloading", 5, 10)
        progress = page._rows["task"][2]

        self.assertEqual(progress.maximum(), 0)
        page.show()
        app.processEvents()
        self.assertEqual((progress.maximum(), progress.value()), (10, 5))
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
