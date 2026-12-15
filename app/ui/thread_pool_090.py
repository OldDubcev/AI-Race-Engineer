"""Single-worker Future-compatible executor for the published Launcher 1.8.1.

The launcher binary cannot import concurrent.futures; dynamically installed
signed 0.9 source therefore uses its trusted builtin queue/threading instead.
Only the subset needed by Replay is provided: submit(), done(), result(timeout)
and shutdown(wait, cancel_futures). There is never more than one live worker.
"""
from queue import Empty, Queue
from threading import Event, Lock, Thread


class CancelledError(RuntimeError):
    pass


class _Task:
    def __init__(self, func, args, kwargs):
        self.func, self.args, self.kwargs = func, args, kwargs
        self._event = Event()
        self._lock = Lock()
        self._state = "pending"
        self._result = None
        self._exception = None

    def cancel(self):
        with self._lock:
            if self._state != "pending":
                return False
            self._state = "cancelled"
            self._event.set()
            return True

    def done(self):
        return self._event.is_set()

    def running(self):
        with self._lock:
            return self._state == "running"

    def result(self, timeout=None):
        if not self._event.wait(timeout):
            raise TimeoutError("Replay background task timed out")
        if self._state == "cancelled":
            raise CancelledError("Replay background task cancelled")
        if self._exception is not None:
            raise self._exception
        return self._result

    def _execute(self):
        with self._lock:
            if self._state == "cancelled":
                return
            self._state = "running"
        try:
            self._result = self.func(*self.args, **self.kwargs)
        except BaseException as exc:
            self._exception = exc
        finally:
            with self._lock:
                self._state = "done"
                self._event.set()


class ThreadPoolExecutor:
    """One serialized, non-daemon worker; never calls Tk from worker threads."""

    def __init__(self, max_workers=1, thread_name_prefix="ARE-Replay"):
        if max_workers != 1:
            raise ValueError("Replay requires exactly one worker per SQLite cursor")
        self._queue = Queue()
        self._lock = Lock()
        self._shutdown = False
        self._thread = None
        self._name = thread_name_prefix + "_0"

    def submit(self, func, *args, **kwargs):
        if not callable(func):
            raise TypeError("Replay task is not callable")
        with self._lock:
            if self._shutdown:
                raise RuntimeError("Replay executor already shut down")
            task = _Task(func, args, kwargs)
            self._queue.put_nowait(task)
            if self._thread is None:
                self._thread = Thread(target=self._run, name=self._name,
                                      daemon=False)
                self._thread.start()
            return task

    def _run(self):
        while True:
            task = self._queue.get()
            try:
                if task is None:
                    return
                task._execute()
            finally:
                self._queue.task_done()

    def shutdown(self, wait=True, cancel_futures=False):
        with self._lock:
            if self._shutdown:
                thread = self._thread
            else:
                self._shutdown = True
                if cancel_futures:
                    while True:
                        try:
                            task = self._queue.get_nowait()
                        except Empty:
                            break
                        try:
                            if task is not None:
                                task.cancel()
                        finally:
                            self._queue.task_done()
                thread = self._thread
                if thread is not None:
                    self._queue.put_nowait(None)
        if wait and thread is not None:
            thread.join()
