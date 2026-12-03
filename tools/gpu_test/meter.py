"""How busy the processor and each graphics card are, sampled once a second while a test runs.

Reads Windows' own performance counters (the numbers Task Manager shows), through pdh.dll.
Only totals and this program's own share are kept: no list of what else is running.
"""
import ctypes
import os
import re
import threading
import time
from ctypes import wintypes

import psutil

PDH_FMT_DOUBLE = 0x00000200
PDH_MORE_DATA = 0x800007D2 - (1 << 32)


class _Value(ctypes.Structure):
    _fields_ = [("status", wintypes.DWORD), ("value", ctypes.c_double)]


class _Item(ctypes.Structure):
    _fields_ = [("name", wintypes.LPWSTR), ("value", _Value)]


class _Counters:
    """One wildcard counter; read() gives {instance name: value}."""

    def __init__(self, path):
        self._pdh = ctypes.WinDLL("pdh")
        self._query = wintypes.HANDLE()
        self._counter = wintypes.HANDLE()
        self.ok = (self._pdh.PdhOpenQueryW(None, 0, ctypes.byref(self._query)) == 0
                   and self._pdh.PdhAddEnglishCounterW(self._query, path, 0, ctypes.byref(self._counter)) == 0)
        if self.ok:
            self._pdh.PdhCollectQueryData(self._query)

    def read(self):
        if not self.ok or self._pdh.PdhCollectQueryData(self._query) != 0:
            return {}
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        self._pdh.PdhGetFormattedCounterArrayW(self._counter, PDH_FMT_DOUBLE, ctypes.byref(size),
                                               ctypes.byref(count), None)
        if not size.value:
            return {}
        buffer = (ctypes.c_byte * size.value)()
        if self._pdh.PdhGetFormattedCounterArrayW(self._counter, PDH_FMT_DOUBLE, ctypes.byref(size),
                                                  ctypes.byref(count), buffer) != 0:
            return {}
        items = ctypes.cast(buffer, ctypes.POINTER(_Item))
        out = {}
        for i in range(count.value):
            if items[i].value.status in (0, 1):  # valid, or new since the last look
                out[items[i].name] = out.get(items[i].name, 0.0) + items[i].value.value
        return out

    def close(self):
        if self.ok:
            self._pdh.PdhCloseQuery(self._query)
            self.ok = False


_LUID = re.compile(r"luid_(0x[0-9A-Fa-f]+_0x[0-9A-Fa-f]+)")
_PID = re.compile(r"pid_(\d+)")
_TYPE = re.compile(r"engtype_(.+)$")


class Meter:
    """meter = Meter(); meter.start(); ...; meter.mark("name") ... numbers = meter.stop()"""

    def __init__(self, interval=1.0):
        self.interval = interval
        self.samples = []  # (time, label, cpu %, own cpu %, {luid: (all %, own %, memory MB, own memory MB)})
        self._label = ""
        self._stop = threading.Event()
        self._thread = None
        self._me = psutil.Process()
        self._pid = str(os.getpid())

    def mark(self, label):
        self._label = label

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self):
        use = _Counters(r"\GPU Engine(*)\Utilization Percentage")
        memory = _Counters(r"\GPU Adapter Memory(*)\Dedicated Usage")
        own_memory = _Counters(r"\GPU Process Memory(*)\Dedicated Usage")
        psutil.cpu_percent(None)
        cores = psutil.cpu_count() or 1
        last_own, last_time = sum(self._me.cpu_times()[:2]), time.monotonic()
        while not self._stop.wait(self.interval):
            now = time.monotonic()
            own = sum(self._me.cpu_times()[:2])
            own_cpu = 100.0 * (own - last_own) / max(1e-6, now - last_time) / cores
            last_own, last_time = own, now
            cards = {}
            totals, mine = {}, {}
            for name, value in use.read().items():
                luid, pid, kind = _LUID.search(name), _PID.search(name), _TYPE.search(name)
                if not (luid and kind):
                    continue
                key = (luid.group(1).lower(), kind.group(1))
                totals[key] = totals.get(key, 0.0) + value
                if pid and pid.group(1) == self._pid:
                    mine[key] = mine.get(key, 0.0) + value
            for (luid, _kind), value in totals.items():  # a card is as busy as its busiest part
                cards.setdefault(luid, [0.0, 0.0, 0.0, 0.0])
                cards[luid][0] = max(cards[luid][0], min(100.0, value))
            for (luid, _kind), value in mine.items():
                cards[luid][1] = max(cards[luid][1], min(100.0, value))
            for name, value in memory.read().items():
                luid = _LUID.search(name)
                if luid:
                    cards.setdefault(luid.group(1).lower(), [0.0, 0.0, 0.0, 0.0])[2] += value / (1 << 20)
            for name, value in own_memory.read().items():
                luid, pid = _LUID.search(name), _PID.search(name)
                if luid and pid and pid.group(1) == self._pid:
                    cards.setdefault(luid.group(1).lower(), [0.0, 0.0, 0.0, 0.0])[3] += value / (1 << 20)
            self.samples.append((now, self._label, psutil.cpu_percent(None), own_cpu,
                                 {k: tuple(round(x, 1) for x in v) for k, v in cards.items()}))
        for counters in (use, memory, own_memory):
            counters.close()

    def summary(self, label):
        """Averages and peaks of the samples taken under this label."""
        rows = [s for s in self.samples if s[1] == label]
        if not rows:
            return {}

        def stat(values):
            values = list(values)
            return {"avg": round(sum(values) / len(values), 1), "max": round(max(values), 1)}

        out = {"seconds": len(rows), "cpu_all": stat(r[2] for r in rows), "cpu_this_test": stat(r[3] for r in rows),
               "cards": {}}
        for luid in sorted({k for r in rows for k in r[4]}):
            get = lambda i: [r[4].get(luid, (0, 0, 0, 0))[i] for r in rows]  # noqa: E731
            out["cards"][luid] = {"busy_all": stat(get(0)), "busy_this_test": stat(get(1)),
                                  "memory_mb_all": stat(get(2)), "memory_mb_this_test": stat(get(3))}
        return out


if __name__ == "__main__":
    m = Meter()
    m.mark("look")
    m.start()
    time.sleep(4)
    m.stop()
    print(m.summary("look"))
