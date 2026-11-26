# -*- coding: utf-8 -*-
"""Cooperative cancellation shared by background installation and download work."""
from contextvars import ContextVar
from threading import Event


class TaskCancelled(Exception):
    """Raised when a cancellable background task has been stopped."""


class CancellationToken:
    def __init__(self):
        self._event = Event()

    def cancel(self):
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self):
        if self.cancelled:
            raise TaskCancelled("Task cancelled")


_current_token = ContextVar("minecraft_toolbox_cancellation_token", default=None)


def current_cancellation_token():
    return _current_token.get()


def use_cancellation_token(token):
    return _current_token.set(token)


def reset_cancellation_token(context_token):
    _current_token.reset(context_token)
