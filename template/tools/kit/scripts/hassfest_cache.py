"""Where hassfest's Home Assistant checkout and environment are (kit.py's "hassfest"): one folder
per version in the user's cache folder, used by every component on this machine.

Any number of runs use a version at the same time. Making or deleting one waits until nobody does,
and a run that is stopped leaves no lock behind. Only the standard library.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time

KEEP_DAYS = 14
VERSION = re.compile(r"20\d\d\.\d+\.\d+(b\d+)?")


def folder() -> Path:
    """KIT_HASSFEST_CACHE, or the user's cache folder. One per system and processor: a home folder
    can be shared too, and an environment only runs on the system that made it."""
    if own := os.environ.get("KIT_HASSFEST_CACHE"):
        return Path(own)
    home = Path.home()
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = home / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache")
    system = f"{sys.platform}-{platform.machine().lower()}"
    return base / "ha-integration-kit" / "hassfest" / system


@contextmanager
def locked(path: Path, *, shared: bool = False, wait: bool = True) -> Iterator[bool]:
    """Holds the lock file; gives False when it is taken and `wait` is not set. The system lets go
    of it when the process ends, however it ends. Windows has no shared locks: runs take turns."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as file:
        if sys.platform == "win32":
            import msvcrt

            while True:
                try:
                    file.seek(0)
                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if not wait:
                        yield False
                        return
                    time.sleep(0.5)
            try:
                yield True
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            how = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
            try:
                fcntl.flock(file, how if wait else how | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            yield True


@contextmanager
def version(
    name: str, ready: Callable[[Path], bool], make: Callable[[Path], None]
) -> Iterator[Path]:
    """The folder of a Home Assistant version, made first when it is not `ready`, and not deleted
    while the caller uses it."""
    cache = folder()
    lock, home = cache / f"{name}.lock", cache / name
    while True:
        with locked(lock, shared=True):
            if ready(home):
                os.utime(lock)  # used now
                yield home
                return
        with locked(lock):
            if not ready(home):  # nobody else made it while this waited
                home.mkdir(exist_ok=True)
                make(home)


def delete_unused(keep: str) -> list[str]:
    """Deletes the versions no run used for KEEP_DAYS, never `keep` or one in use. The lock files
    stay: a run may be waiting for one."""
    deleted = []
    for home in sorted(folder().glob("20*")):
        if not home.is_dir() or home.name == keep or not VERSION.fullmatch(home.name):
            continue
        lock = home.with_name(f"{home.name}.lock")
        with locked(lock, wait=False) as mine:
            if mine and time.time() - lock.stat().st_mtime > KEEP_DAYS * 86400:
                shutil.rmtree(home, ignore_errors=True)
                deleted.append(home.name)
    return deleted
