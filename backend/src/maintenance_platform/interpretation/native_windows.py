"""Windows job ownership and resource monitoring, adapted from the frozen 8-2 runtime."""
import argparse
import collections
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
GIB = 1024 ** 3
HIDDEN = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)


class BasicLimit(ctypes.Structure):
    _fields_ = [("per_process", ctypes.c_int64), ("per_job", ctypes.c_int64),
                ("flags", wintypes.DWORD), ("min_ws", ctypes.c_size_t),
                ("max_ws", ctypes.c_size_t), ("active", wintypes.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
                ("scheduling", wintypes.DWORD)]


class ExtendedLimit(ctypes.Structure):
    _fields_ = [("basic", BasicLimit), ("io", ctypes.c_uint64 * 6),
                ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


class MemoryCounters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                ("peak_ws", ctypes.c_size_t), ("ws", ctypes.c_size_t),
                ("peak_paged", ctypes.c_size_t), ("paged", ctypes.c_size_t),
                ("peak_nonpaged", ctypes.c_size_t), ("nonpaged", ctypes.c_size_t),
                ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t),
                ("private", ctypes.c_size_t)]


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD),
                ("total_phys", ctypes.c_uint64), ("avail_phys", ctypes.c_uint64),
                ("total_page", ctypes.c_uint64), ("avail_page", ctypes.c_uint64),
                ("total_virtual", ctypes.c_uint64), ("avail_virtual", ctypes.c_uint64),
                ("avail_extended", ctypes.c_uint64)]


KERNEL.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
KERNEL.CreateJobObjectW.restype = wintypes.HANDLE
KERNEL.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
KERNEL.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
KERNEL.CloseHandle.argtypes = [wintypes.HANDLE]
KERNEL.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MemoryStatus)]
PSAPI = ctypes.WinDLL("psapi", use_last_error=True)
PSAPI.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]


class KillJob:
    def __init__(self, process):
        self.handle = KERNEL.CreateJobObjectW(None, None)
        limit = ExtendedLimit()
        limit.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if not KERNEL.SetInformationJobObject(self.handle, 9, ctypes.byref(limit), ctypes.sizeof(limit)):
            self.close()
            raise ctypes.WinError(ctypes.get_last_error())
        if not KERNEL.AssignProcessToJobObject(self.handle, wintypes.HANDLE(int(process._handle))):
            self.close()
            process.kill()
            process.wait(timeout=5)
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            KERNEL.CloseHandle(self.handle)
            self.handle = None


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def free_ram():
    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if not KERNEL.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise ctypes.WinError(ctypes.get_last_error())
    return state.avail_phys


def gpu_stats():
    output = subprocess.check_output([
        "nvidia-smi.exe", "--query-gpu=memory.used,memory.free,power.draw",
        "--format=csv,noheader,nounits"], creationflags=HIDDEN, timeout=4, text=True)
    values = output.strip().split(",")
    power = values[2].strip()
    return int(values[0]), int(values[1]), None if "N/A" in power else float(power)


class Monitor:
    def __init__(self, process, baseline):
        self.process = process
        self.baseline = baseline
        self.stop = threading.Event()
        self.metrics = {"gpu_peak_mib": baseline, "runtime_peak_ws_bytes": 0,
                        "runtime_peak_private_bytes": 0, "system_min_available_bytes": free_ram(),
                        "gpu_energy_wh_sampled": 0.0, "power_measurement_available": True, "resource_samples": 0}
        self.failure = None
        self.thread = threading.Thread(target=self.sample, daemon=True)
        self.thread.start()

    def sample(self):
        previous = time.monotonic()
        while not self.stop.is_set() and self.process.poll() is None:
            try:
                used, _, watts = gpu_stats()
                now = time.monotonic()
                if watts is None:
                    self.metrics["power_measurement_available"] = False
                    self.metrics["gpu_energy_wh_sampled"] = None
                elif self.metrics["power_measurement_available"]:
                    self.metrics["gpu_energy_wh_sampled"] += watts * (now - previous) / 3600
                previous = now
                self.metrics["gpu_peak_mib"] = max(used, self.metrics["gpu_peak_mib"])
                ram = free_ram()
                self.metrics["system_min_available_bytes"] = min(ram, self.metrics["system_min_available_bytes"])
                counters = MemoryCounters()
                counters.cb = ctypes.sizeof(counters)
                if not PSAPI.GetProcessMemoryInfo(wintypes.HANDLE(int(self.process._handle)), ctypes.byref(counters), counters.cb):
                    if self.process.poll() is not None:
                        break
                    raise ctypes.WinError(ctypes.get_last_error())
                self.metrics["runtime_peak_ws_bytes"] = max(counters.peak_ws, self.metrics["runtime_peak_ws_bytes"])
                self.metrics["runtime_peak_private_bytes"] = max(counters.private, self.metrics["runtime_peak_private_bytes"])
                self.metrics["resource_samples"] += 1
                if used > 7 * 1024 or used - self.baseline > 5 * 1024 or counters.ws > 10 * GIB or ram < 8 * GIB:
                    self.failure = "resource_limit"
                    self.process.kill()
                    break
            except Exception:
                if self.process.poll() is None:
                    self.failure = "resource_measurement_failed"
                    self.process.kill()
                break
            self.stop.wait(0.5)

    def finish(self):
        self.stop.set()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            self.failure = "resource_monitor_cleanup_failed"
        self.metrics["gpu_delta_peak_mib"] = self.metrics["gpu_peak_mib"] - self.baseline



