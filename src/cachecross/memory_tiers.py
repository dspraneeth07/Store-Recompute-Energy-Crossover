"""Where results are kept. Each tier holds `slots` fixed-size results and offers read(slot, out) and write(slot, value).

    ram         a NumPy array in this process
    page_cache  a local file read and written through the operating system's page cache (the data stay in memory, every
                access is a system call and a copy); on Windows the file is marked temporary so it is not flushed eagerly
    disk        a local file opened with the page cache bypassed (FILE_FLAG_NO_BUFFERING | WRITE_THROUGH, or O_DIRECT)

GPU memory is never simulated. When no accelerator is used the tier is listed as unavailable, with the reason.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

from ._paths import SCRATCH
from .computation import aligned

TIERS = ("ram", "page_cache", "disk")


def unavailable_tiers() -> dict[str, str]:
    return {"gpu_ram": "not used: the study is CPU only, and simulated GPU memory is not reported as GPU memory"}


class RamTier:
    name = "ram"

    def __init__(self, slots: int, shape: tuple[int, ...]) -> None:
        self.slots, self.shape = slots, shape
        self.store = np.zeros((slots, *shape), np.float32)
        cells, copyto = list(self.store), np.copyto

        def write(slot, value):
            copyto(cells[slot], value)

        def read(slot, out):
            copyto(out, cells[slot])

        self.write, self.read = write, read

    def close(self) -> None:
        self.store = None
        self.read = self.write = None


def _open(path: Path, direct: bool) -> int:
    if sys.platform == "win32":
        import ctypes
        import msvcrt

        create = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
        create.restype = ctypes.c_void_p
        create.argtypes = [ctypes.c_wchar_p] + [ctypes.c_ulong] * 2 + [ctypes.c_void_p] + [ctypes.c_ulong] * 2 + [ctypes.c_void_p]
        flags = 0x04000000 | 0x10000000  # delete on close, random access
        flags |= (0x20000000 | 0x80000000) if direct else 0x00000100  # no buffering + write through, or temporary
        handle = create(str(path), 0xC0000000, 0x7, None, 2, flags, None)
        if handle in (None, ctypes.c_void_p(-1).value):
            raise OSError(ctypes.get_last_error(), f"cannot open {path}")
        return msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY)
    flags = os.O_RDWR | os.O_CREAT | os.O_TRUNC | (getattr(os, "O_DIRECT", 0) if direct else 0)
    fd = os.open(path, flags, 0o600)
    os.unlink(path)
    return fd


class FileTier:
    def __init__(self, slots: int, shape: tuple[int, ...], direct: bool) -> None:
        self.name = "disk" if direct else "page_cache"
        self.slots, self.shape = slots, shape
        size = int(np.prod(shape)) * 4
        if direct and size % 4096:
            raise ValueError("unbuffered I/O needs results that are a multiple of 4096 bytes")
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.path = SCRATCH / f"tier-{self.name}-{os.getpid()}.bin"
        self.file = os.fdopen(_open(self.path, direct), "r+b", buffering=0)
        self.file.truncate(size * slots)
        seek, put, into = self.file.seek, self.file.write, self.file.readinto

        def write(slot, value):
            seek(slot * size)
            if put(value) != size:
                raise OSError("short write")

        def read(slot, out):
            seek(slot * size)
            if into(out) != size:
                raise OSError("short read")

        self.write, self.read = write, read

    def close(self) -> None:
        self.file.close()


def open_tier(name: str, slots: int, shape: tuple[int, ...]):
    if name == "ram":
        return RamTier(slots, shape)
    if name in ("page_cache", "disk"):
        return FileTier(slots, shape, direct=name == "disk")
    raise KeyError(f"{name}: {unavailable_tiers().get(name, 'unknown tier')}")


__all__ = ["TIERS", "RamTier", "FileTier", "open_tier", "unavailable_tiers", "aligned"]
