"""Run file work (decode, encode, per-map patching) off the UI thread.

``run_in_background(fn, *args)`` starts ``fn`` on a QThread and runs a local event loop
until it finishes, so the window keeps repainting (the inline progress panel animates
and the window can be moved) while large saves are read or written. The result is
returned, or the worker's exception is re-raised, on the UI thread.

The work function must not touch widgets.
"""
from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QEventLoop, QThread


class _Worker(QThread):
    def __init__(self, fn: Callable[..., Any], args: tuple, kwargs: dict):
        super().__init__()
        self._fn, self._args, self._kwargs = fn, args, kwargs
        self.result: Any = None
        self.error: BaseException | None = None

    def run(self) -> None:
        try:
            self.result = self._fn(*self._args, **self._kwargs)
        except BaseException as e:  # noqa: BLE001 - re-raised on the UI thread
            self.error = e


def run_in_background(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    worker = _Worker(fn, args, kwargs)
    loop = QEventLoop()
    worker.finished.connect(loop.quit)
    worker.start()
    loop.exec()
    worker.wait()
    worker.deleteLater()
    if worker.error is not None:
        raise worker.error
    return worker.result
