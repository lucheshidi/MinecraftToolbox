# -*- coding: utf-8 -*-
"""Run blocking backend calls off the GUI thread. ``sync=True`` runs inline (tests)."""
import uuid
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from src.download.cancellation import (
    CancellationToken,
    TaskCancelled,
    reset_cancellation_token,
    use_cancellation_token,
)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()


class _Job(QRunnable):
    def __init__(self, fn, signals, token=None):
        super().__init__()
        self.fn, self.signals, self.token = fn, signals, token

    def run(self):
        context_token = use_cancellation_token(self.token) if self.token else None
        try:
            result = self.fn(self.token) if self.token else self.fn()
        except TaskCancelled:
            self.signals.cancelled.emit()
        except Exception as e:
            self.signals.failed.emit(str(e))
        else:
            self.signals.done.emit(result)
        finally:
            if context_token is not None:
                reset_cancellation_token(context_token)


class TaskRunner(QObject):
    task_added = Signal(str, str)
    task_progress = Signal(str, str, int, int)
    task_finished = Signal(str, str, str)
    _task_progress = Signal(str, str, int, int)
    _task_result = Signal(str, str, object)

    def __init__(self, sync: bool = False):
        super().__init__()
        self.sync = sync
        self._live = set()
        self._tasks = {}
        self._task_callbacks = {}
        self._task_progress.connect(self._deliver_task_progress)
        self._task_result.connect(self._deliver_task_result)

    def run(self, fn: Callable, on_done: Callable, on_error: Callable[[str], None]):
        if self.sync:
            try:
                result = fn()
            except Exception as e:
                on_error(str(e))
            else:
                on_done(result)
            return
        sig = _Signals()
        self._live.add(sig)

        def finish(cb):
            def inner(arg):
                self._live.discard(sig)
                cb(arg)
            return inner

        sig.done.connect(finish(on_done))
        sig.failed.connect(finish(on_error))
        QThreadPool.globalInstance().start(_Job(fn, sig))

    def start_task(self, title: str, fn: Callable, on_done: Callable,
                   on_error: Callable[[str], None], on_cancel: Callable[[], None] = None,
                   on_progress: Callable[[str, int, int], None] = None):
        task_id = uuid.uuid4().hex
        token = CancellationToken()
        self._tasks[task_id] = token
        self._task_callbacks[task_id] = (on_done, on_error, on_cancel, on_progress)
        self.task_added.emit(task_id, title)

        def report(text: str, done: int = 0, total: int = 0):
            self._task_progress.emit(task_id, text, done, total)

        signals = _Signals()
        signals.done.connect(
            lambda result: self._task_result.emit(task_id, "done", result)
        )
        signals.failed.connect(
            lambda error: self._task_result.emit(task_id, "failed", error)
        )
        signals.cancelled.connect(
            lambda: self._task_result.emit(task_id, "cancelled", None)
        )

        def execute(task_token):
            return fn(task_token, report)

        if self.sync:
            _Job(execute, signals, token).run()
        else:
            self._live.add(signals)
            signals.done.connect(lambda _result: self._live.discard(signals))
            signals.failed.connect(lambda _error: self._live.discard(signals))
            signals.cancelled.connect(lambda: self._live.discard(signals))
            QThreadPool.globalInstance().start(_Job(execute, signals, token))
        return task_id

    def _deliver_task_progress(self, task_id: str, text: str, done: int, total: int):
        callbacks = self._task_callbacks.get(task_id)
        if callbacks is None:
            return
        self.task_progress.emit(task_id, text, done, total)
        on_progress = callbacks[3]
        if on_progress is not None:
            on_progress(text, done, total)

    def _deliver_task_result(self, task_id: str, status: str, result):
        callbacks = self._task_callbacks.pop(task_id, None)
        self._tasks.pop(task_id, None)
        if callbacks is None:
            return
        on_done, on_error, on_cancel, _on_progress = callbacks
        message = "Completed" if status == "done" else (
            "Cancelled" if status == "cancelled" else str(result)
        )
        self.task_finished.emit(task_id, status, message)
        if status == "done":
            on_done(result)
        elif status == "cancelled":
            (on_cancel or (lambda: on_error("Task cancelled")))()
        else:
            on_error(str(result))

    def cancel_task(self, task_id: str) -> bool:
        token = self._tasks.get(task_id)
        if token is None:
            return False
        token.cancel()
        return True
