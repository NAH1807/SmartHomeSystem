"""Process resource measurements shared by live inference and CSV scoring."""
from threading import Lock
from time import monotonic

import psutil


CPU_COUNT = psutil.cpu_count(logical=True) or 1


def normalized_cpu_percent(cpu_seconds, elapsed_seconds):
    if cpu_seconds is None or not elapsed_seconds or elapsed_seconds < 0:
        return None
    return min(100.0, max(0.0, 100 * cpu_seconds / (elapsed_seconds * CPU_COUNT)))


def rss_bytes(process):
    try:
        return process.memory_info().rss
    except psutil.Error:
        return None


class ProcessTreeUsage:
    """Sample the API process and its capture/decoding and inference children."""

    def __init__(self):
        self.root = psutil.Process()
        self.lock = Lock()
        self.last_sample = None
        self.previous_cpu = {}

    def sample(self):
        with self.lock:
            now = monotonic()
            elapsed = now - self.last_sample["sampled_at"] if self.last_sample else None
            if elapsed is not None and elapsed < 0.75:
                return self.last_sample
            try:
                children = self.root.children(recursive=True)
            except psutil.Error:
                children = []
            current_cpu = {}
            resident = []
            for process in (self.root, *children):
                try:
                    with process.oneshot():
                        memory = rss_bytes(process)
                        if memory is not None:
                            resident.append(memory)
                        cpu = process.cpu_times()
                        current_cpu[process] = cpu.user + cpu.system
                except psutil.Error:
                    continue
            deltas = [max(0.0, seconds - self.previous_cpu[process]) for process, seconds in current_cpu.items()
                      if process in self.previous_cpu]
            self.previous_cpu = current_cpu
            self.last_sample = {"sampled_at": now,
                                "cpu_percent": normalized_cpu_percent(sum(deltas) if deltas else None, elapsed),
                                "rss_bytes": sum(resident) if resident else None}
            return self.last_sample
