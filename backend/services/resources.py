"""Conservative process budgets from CPU affinity, quotas, and available RAM."""

import ctypes
import json
import math
import os
from pathlib import Path

# - Keep existing database worker bounds.
MAX_PROCESSES = 32
MIB = 1024 * 1024


# === Method: read_number ===
# Reads an optional kernel counter without inventing a measured value.
# Input path: Kernel pseudo-file from caller.
def read_number(path):
    try:
        value = Path(path).read_text().strip()
        return int(value) if value != "max" else None
    except (OSError, ValueError):
        return None


# === Method: cgroup_paths ===
# Finds the current cgroup and its parents inside the mounted hierarchy.
# Inputs root/controller: Hierarchy root and optional v1 controller name.
def cgroup_paths(root, controller=None):
    root = Path(root)
    current = root
    try:
        for line in Path("/proc/self/cgroup").read_text().splitlines():
            _, names, relative = line.split(":", 2)
            if controller is None and not names or controller in names.split(","):
                candidate = root / relative.lstrip("/")
                if ".." not in candidate.parts and candidate.is_dir():
                    current = candidate
                break
    except (OSError, ValueError):
        pass
    # - Parent limits cannot be exceeded.
    while True:
        yield current
        if current == root:
            break
        current = current.parent


# === Method: cpu_capacity ===
# Counts usable CPUs while respecting affinity and Linux container quotas.
# Inputs: Read-only operating-system resource information.
def cpu_capacity():
    capacity = os.cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        try:
            capacity = min(capacity, len(os.sched_getaffinity(0)))
        except OSError:
            pass
    elif os.name == "nt":
        process, system = ctypes.c_size_t(), ctypes.c_size_t()
        if ctypes.windll.kernel32.GetProcessAffinityMask(
            ctypes.c_void_p(-1), ctypes.byref(process), ctypes.byref(system)
        ):
            capacity = min(capacity, process.value.bit_count())
    for path in cgroup_paths("/sys/fs/cgroup"):
        try:
            quota, period = (path / "cpu.max").read_text().split()
            if quota != "max" and int(period) > 0:
                capacity = min(capacity, math.ceil(int(quota) / int(period)))
        except (OSError, ValueError):
            pass
    for root in ("/sys/fs/cgroup/cpu", "/sys/fs/cgroup/cpu,cpuacct"):
        for path in cgroup_paths(root, "cpu"):
            quota = read_number(path / "cpu.cfs_quota_us")
            period = read_number(path / "cpu.cfs_period_us")
            if quota is not None and quota > 0 and period:
                capacity = min(capacity, math.ceil(quota / period))
    return max(1, capacity)


# === Method: available_memory ===
# Reads available physical memory and applies tighter container limits.
# Inputs: Read-only OS and cgroup counters.
def available_memory():
    values = []
    if os.name == "nt":
        # - Windows exposes available physical bytes.
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (name, ctypes.c_uint64) for name in (
                    "total", "available", "page_total", "page_available",
                    "virtual_total", "virtual_available", "extended",
                )
            ]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            values.append(status.available)
    else:
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    values.append(int(line.split()[1]) * 1024)
                    break
        except (OSError, ValueError):
            pass
    for path in cgroup_paths("/sys/fs/cgroup"):
        maximum, used = read_number(path / "memory.max"), read_number(path / "memory.current")
        if maximum is not None and used is not None:
            values.append(max(0, maximum - used))
    for path in cgroup_paths("/sys/fs/cgroup/memory", "memory"):
        maximum = read_number(path / "memory.limit_in_bytes")
        used = read_number(path / "memory.usage_in_bytes")
        if maximum is not None and used is not None and maximum < 1 << 60:
            values.append(max(0, maximum - used))
    return min(values) if values else None


# === Method: process_budget ===
# Chooses a bounded automatic pool size without claiming a measured optimum.
# Inputs snapshot/requested: Frozen inputs and optional manual process cap.
def process_budget(snapshot, requested=None):
    cpus, memory = cpu_capacity(), available_memory()
    # - Leave headroom for the coordinator.
    cpu_budget = cpus - 1 if cpus >= 4 else cpus
    payload_bytes = len(json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
    cache_entries = min(8192, len(snapshot["employees"]) * len(snapshot["dates"]) * 2)
    # - This is a conservative estimate.
    worker_bytes = 64 * MIB + payload_bytes * 6 + cache_entries * 1024
    memory_budget = MAX_PROCESSES
    if memory is not None:
        reserve = min(512 * MIB, max(64 * MIB, memory // 10))
        memory_budget = max(1, (memory - reserve) // worker_bytes)
    automatic = max(1, min(MAX_PROCESSES, cpu_budget, memory_budget))
    selected = automatic if requested is None else requested
    return dict(processes=selected, selection="auto" if requested is None else "manual",
                available_cpus=cpus, available_memory_bytes=memory,
                estimated_worker_bytes=worker_bytes, recommended_processes=automatic)
