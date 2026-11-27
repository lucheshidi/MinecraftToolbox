# -*- coding: utf-8 -*-
"""Multi-threaded file downloader with SHA1 verification. GUI independent."""
import hashlib
import os
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Callable, List, Optional

from src.api.http import http_download, http_get
from src.download.cancellation import (
    TaskCancelled,
    current_cancellation_token,
)
from src.download.versions import DownloadTask


class DownloadError(Exception):
    pass


def sha1_of_file(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class TaskResult:
    task: DownloadTask
    ok: bool
    skipped: bool = False
    error: Optional[str] = None


class Downloader:
    def __init__(self, root: str, fetch: Callable[[str], bytes] = http_get,
                 threads: int = 4, retries: int = 3, cancellation=None):
        self.root = root
        self.fetch = fetch
        self.threads = max(1, threads)
        self.retries = max(1, retries)
        self.cancellation = cancellation or current_cancellation_token()

    def _check_cancelled(self):
        if self.cancellation is not None:
            self.cancellation.check()

    def _target(self, task: DownloadTask) -> str:
        root = os.path.abspath(self.root)
        target = os.path.abspath(os.path.join(root, task.path))
        if os.path.commonpath([root, target]) != root:
            raise DownloadError(f"Path escapes root: {task.path}")
        return target

    def download_one(self, task: DownloadTask) -> TaskResult:
        self._check_cancelled()
        try:
            target = self._target(task)
        except (DownloadError, ValueError) as e:
            return TaskResult(task, False, error=str(e))
        if task.sha1 and os.path.isfile(target) and sha1_of_file(target) == task.sha1.lower():
            return TaskResult(task, True, skipped=True)
        last = "unknown error"
        for _ in range(self.retries):
            self._check_cancelled()
            tmp = target + f".{uuid.uuid4().hex}.part"
            try:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                if self.fetch is http_get:
                    digest = http_download(
                        task.url,
                        tmp,
                        cancellation=self.cancellation,
                        progress=lambda _received: self._check_cancelled(),
                    )
                else:
                    data = self.fetch(task.url)
                    self._check_cancelled()
                    digest = hashlib.sha1(data).hexdigest()
                    with open(tmp, "wb") as file:
                        file.write(data)
                if task.sha1 and digest != task.sha1.lower():
                    last = f"SHA1 mismatch for {task.url}"
                    continue
                self._check_cancelled()
                os.replace(tmp, target)
                return TaskResult(task, True)
            except TaskCancelled:
                raise
            except Exception as e:  # network or IO errors; retry
                last = f"{type(e).__name__}: {e}"
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
        return TaskResult(task, False, error=last)

    def download_all(self, tasks: List[DownloadTask],
                     progress: Optional[Callable[[int, int], None]] = None) -> List[TaskResult]:
        results, done, total = [], 0, len(tasks)
        task_iter = iter(tasks)
        with ThreadPoolExecutor(max_workers=self.threads) as ex:
            pending = set()
            for _ in range(min(total, self.threads * 2)):
                pending.add(ex.submit(self.download_one, next(task_iter)))
            while pending:
                self._check_cancelled()
                completed, pending = wait(pending, return_when=FIRST_COMPLETED)
                for future in completed:
                    results.append(future.result())
                    done += 1
                    if progress:
                        progress(done, total)
                    try:
                        task = next(task_iter)
                    except StopIteration:
                        continue
                    pending.add(ex.submit(self.download_one, task))
        self._check_cancelled()
        return results
