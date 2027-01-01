import atexit
import logging
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import close_old_connections

logger = logging.getLogger(__name__)

_executor_lock = threading.Lock()
_executor = None
_pending_futures = set()
_pending_lock = threading.Lock()


def _is_test_process():
    return "test" in sys.argv or "pytest" in sys.modules


def should_run_async():
    """
    Use background worker threads whenever NOTIFICATION_ASYNC_DELIVERY is True.
    During Django's APITestCase runs (which wrap tests in uncommitted database
    transactions invisible to other threads), run inline unless a test explicitly
    opts in via NOTIFICATION_FORCE_ASYNC_IN_TESTS=True.
    """
    if not getattr(settings, "NOTIFICATION_ASYNC_DELIVERY", True):
        return False
    if _is_test_process() and not getattr(
        settings, "NOTIFICATION_FORCE_ASYNC_IN_TESTS", False
    ):
        return False
    return True


def _get_executor():
    global _executor
    with _executor_lock:
        if _executor is None:
            workers = max(
                1,
                int(getattr(settings, "NOTIFICATION_WORKER_THREADS", 4) or 4),
            )
            _executor = ThreadPoolExecutor(
                max_workers=workers,
                thread_name_prefix="sac-notify",
            )
            atexit.register(_shutdown_executor)
        return _executor


def _shutdown_executor():
    global _executor
    with _executor_lock:
        if _executor is not None:
            _executor.shutdown(wait=False, cancel_futures=False)
            _executor = None


def run_with_retries(func, *args, task_name="notification_task", **kwargs):
    """
    Execute a delivery callable with bounded retries and exponential backoff.
    Returns the callable's truthy result or False if all attempts fail.
    """
    max_retries = max(
        0,
        int(getattr(settings, "NOTIFICATION_MAX_RETRIES", 2) or 0),
    )
    base_backoff = float(
        getattr(settings, "NOTIFICATION_RETRY_BACKOFF_SECONDS", 0.5) or 0.0
    )
    if _is_test_process() and not getattr(
        settings, "NOTIFICATION_FORCE_BACKOFF_IN_TESTS", False
    ):
        base_backoff = 0.0

    last_exc = None
    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                delay = base_backoff * (2 ** attempt)
                logger.warning(
                    "Background task '%s' attempt %s/%s failed (%s); retrying in %.2fs.",
                    task_name,
                    attempt + 1,
                    max_retries + 1,
                    exc,
                    delay,
                )
                if delay > 0:
                    time.sleep(delay)
            else:
                logger.error(
                    "Background task '%s' exhausted %s attempts: %s",
                    task_name,
                    max_retries + 1,
                    exc,
                )
    if last_exc is not None:
        return False
    return False


def submit_background_task(task_fn, *args, task_name="background_task", **kwargs):
    """
    Dispatch a task onto the background ThreadPoolExecutor so external network
    calls (Gmail SMTP, Firebase FCM HTTP v1) never block Django HTTP requests.
    """
    if not should_run_async():
        try:
            task_fn(*args, **kwargs)
        except Exception as exc:
            logger.exception("Inline notification task '%s' failed: %s", task_name, exc)
        return None

    def _runner():
        close_old_connections()
        try:
            task_fn(*args, **kwargs)
        except Exception as exc:
            logger.exception(
                "Async notification task '%s' failed: %s",
                task_name,
                exc,
            )
        finally:
            close_old_connections()

    executor = _get_executor()
    future = executor.submit(_runner)
    with _pending_lock:
        _pending_futures.add(future)

    def _cleanup(done_future):
        with _pending_lock:
            _pending_futures.discard(done_future)

    future.add_done_callback(_cleanup)
    return future


def wait_for_pending_tasks(timeout=5.0):
    """Wait for any queued background notification tasks (used in tests/shutdown)."""
    deadline = time.monotonic() + timeout
    while True:
        with _pending_lock:
            snapshot = list(_pending_futures)
        if not snapshot:
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        for fut in snapshot:
            try:
                fut.result(timeout=max(0.05, min(remaining, 0.2)))
            except Exception:
                pass
