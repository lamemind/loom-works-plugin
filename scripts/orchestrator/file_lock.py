"""An exclusive lock on a file, held until it is released or the process ends."""

import time

import orchestrator_common

RETRY_INTERVAL_S = 0.1


class FileLock:
    def __init__(self, lock_path):
        self.lock_handle = open(lock_path, "a+")

    def acquire_now(self):
        """`False` when another process holds the lock."""
        try:
            if orchestrator_common.IS_WINDOWS:
                import msvcrt
                self.lock_handle.seek(0)
                msvcrt.locking(self.lock_handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def acquire_within(self, timeout_seconds):
        """`False` when another process still holds the lock after `timeout_seconds`."""
        deadline = time.monotonic() + timeout_seconds
        while not self.acquire_now():
            if time.monotonic() >= deadline:
                return False
            time.sleep(RETRY_INTERVAL_S)
        return True

    def release_lock(self):
        self.lock_handle.close()
