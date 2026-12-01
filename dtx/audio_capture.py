"""Per-application audio capture using Windows' process-loopback API.

This is the same OS feature OBS uses for "Application Audio Capture". It asks
Windows' audio engine for a copy of what one process tree is playing. It never
opens, reads or injects into any process (not Discord, and certainly not a game).
"""
import ctypes
import os
import threading
import time
from ctypes import POINTER, byref, c_long, c_longlong, c_uint32, c_uint64, c_void_p, wintypes

import comtypes
import numpy as np
import psutil
from comtypes import COMMETHOD, GUID, HRESULT, STDMETHOD, COMObject, IUnknown

from .i18n import tr

SAMPLE_RATE = 16000

AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
AUDCLNT_STREAMFLAGS_EVENTCALLBACK = 0x00040000
AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM = 0x80000000
AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY = 0x08000000
AUDCLNT_BUFFERFLAGS_SILENT = 0x2
VT_BLOB = 65
WAIT_OBJECT_0 = 0


class WAVEFORMATEX(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
        ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
        ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
        ("cbSize", wintypes.WORD),
    ]


class ACTIVATION_PARAMS(ctypes.Structure):
    _fields_ = [
        ("ActivationType", wintypes.DWORD),      # 1 = process loopback
        ("TargetProcessId", wintypes.DWORD),
        ("ProcessLoopbackMode", wintypes.DWORD),  # 0 = include tree, 1 = exclude tree
    ]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", wintypes.USHORT), ("r1", wintypes.USHORT),
        ("r2", wintypes.USHORT), ("r3", wintypes.USHORT),
        ("cbSize", wintypes.ULONG), ("pBlobData", c_void_p),
    ]


class IAudioClient(IUnknown):
    _iid_ = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
    _methods_ = [
        STDMETHOD(HRESULT, "Initialize", [wintypes.DWORD, wintypes.DWORD, c_longlong,
                                          c_longlong, POINTER(WAVEFORMATEX), c_void_p]),
        STDMETHOD(HRESULT, "GetBufferSize", [POINTER(c_uint32)]),
        STDMETHOD(HRESULT, "GetStreamLatency", [POINTER(c_longlong)]),
        STDMETHOD(HRESULT, "GetCurrentPadding", [POINTER(c_uint32)]),
        STDMETHOD(HRESULT, "IsFormatSupported", [wintypes.DWORD, POINTER(WAVEFORMATEX), c_void_p]),
        STDMETHOD(HRESULT, "GetMixFormat", [c_void_p]),
        STDMETHOD(HRESULT, "GetDevicePeriod", [POINTER(c_longlong), POINTER(c_longlong)]),
        STDMETHOD(HRESULT, "Start", []),
        STDMETHOD(HRESULT, "Stop", []),
        STDMETHOD(HRESULT, "Reset", []),
        STDMETHOD(HRESULT, "SetEventHandle", [wintypes.HANDLE]),
        STDMETHOD(HRESULT, "GetService", [POINTER(GUID), c_void_p]),
    ]


class IAudioCaptureClient(IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
    _methods_ = [
        STDMETHOD(HRESULT, "GetBuffer", [POINTER(c_void_p), POINTER(c_uint32),
                                         POINTER(wintypes.DWORD), POINTER(c_uint64),
                                         POINTER(c_uint64)]),
        STDMETHOD(HRESULT, "ReleaseBuffer", [c_uint32]),
        STDMETHOD(HRESULT, "GetNextPacketSize", [POINTER(c_uint32)]),
    ]


class IActivateAudioInterfaceAsyncOperation(IUnknown):
    _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
    _methods_ = [
        STDMETHOD(HRESULT, "GetActivateResult", [POINTER(c_long), POINTER(POINTER(IUnknown))]),
    ]


class IActivateAudioInterfaceCompletionHandler(IUnknown):
    _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
    _methods_ = [
        COMMETHOD([], HRESULT, "ActivateCompleted",
                  (["in"], POINTER(IActivateAudioInterfaceAsyncOperation), "op")),
    ]


class IAgileObject(IUnknown):
    _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}")
    _methods_ = []


class _Handler(COMObject):
    _com_interfaces_ = [IActivateAudioInterfaceCompletionHandler, IAgileObject]

    def __init__(self):
        super().__init__()
        self.done = threading.Event()

    def ActivateCompleted(self, op):
        self.done.set()
        return 0


_mmdevapi = ctypes.OleDLL("mmdevapi")
_ActivateAsync = _mmdevapi.ActivateAudioInterfaceAsync
_ActivateAsync.argtypes = [
    wintypes.LPCWSTR, POINTER(GUID), POINTER(PROPVARIANT),
    POINTER(IActivateAudioInterfaceCompletionHandler),
    POINTER(POINTER(IActivateAudioInterfaceAsyncOperation)),
]
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateEventW.restype = wintypes.HANDLE
_k32.CreateEventW.argtypes = [c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def find_root_pid(exe_name):
    """PID of the top-most process with this exe name (its children are captured too)."""
    exe_name = exe_name.lower()
    stem = exe_name[:-4] if exe_name.endswith(".exe") else exe_name
    candidates = []
    for p in psutil.process_iter(["name", "pid", "ppid"]):
        name = (p.info["name"] or "").lower()
        if name in (exe_name, stem + ".exe"):
            candidates.append(p)
    pids = {p.info["pid"] for p in candidates}
    for p in candidates:
        if p.info["ppid"] not in pids:
            return p.info["pid"]
    return None


def _activate(pid, exclude):
    params = ACTIVATION_PARAMS(1, pid, 1 if exclude else 0)
    pv = PROPVARIANT()
    pv.vt = VT_BLOB
    pv.cbSize = ctypes.sizeof(params)
    pv.pBlobData = ctypes.addressof(params)
    handler = _Handler()
    handler_ptr = handler.QueryInterface(IActivateAudioInterfaceCompletionHandler)
    op = POINTER(IActivateAudioInterfaceAsyncOperation)()
    _ActivateAsync("VAD\\Process_Loopback", byref(IAudioClient._iid_), byref(pv),
                   handler_ptr, byref(op))
    if not handler.done.wait(5):
        raise OSError("Timed out activating audio capture")
    hr = c_long()
    unk = POINTER(IUnknown)()
    op.GetActivateResult(byref(hr), byref(unk))
    if hr.value != 0:
        raise OSError(f"Audio capture activation failed (0x{hr.value & 0xFFFFFFFF:08X})")
    return unk.QueryInterface(IAudioClient)


class AudioCapture:
    """Background thread delivering 16 kHz mono float32 chunks to `on_audio`."""

    def __init__(self, on_audio, on_status, exe_name="Discord.exe", capture_all=False):
        self.on_audio = on_audio
        self.on_status = on_status
        self.exe_name = exe_name
        self.capture_all = capture_all
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="audio-capture", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=3)

    def _run(self):
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        try:
            waiting_reported = False
            while not self._stop.is_set():
                if self.capture_all:
                    pid, exclude, label = os.getpid(), True, tr("all system audio")
                else:
                    pid, exclude, label = find_root_pid(self.exe_name), False, self.exe_name
                if pid is None:
                    if not waiting_reported:
                        self.on_status(tr("Waiting for {} to start…").format(self.exe_name), "waiting")
                        waiting_reported = True
                    self._stop.wait(2)
                    continue
                waiting_reported = False
                try:
                    self._capture(pid, exclude, label)
                except Exception as e:  # noqa: BLE001 - report and retry
                    self.on_status(tr("Audio capture error: {}").format(e), "error")
                    self._stop.wait(3)
        finally:
            comtypes.CoUninitialize()

    def _capture(self, pid, exclude, label):
        client = None
        fmt = None
        last_err = None
        for rate, channels in ((SAMPLE_RATE, 1), (48000, 2), (44100, 2)):
            fmt = WAVEFORMATEX(1, channels, rate, rate * channels * 2, channels * 2, 16, 0)
            try:
                client = _activate(pid, exclude)
                client.Initialize(
                    0,
                    AUDCLNT_STREAMFLAGS_LOOPBACK | AUDCLNT_STREAMFLAGS_EVENTCALLBACK
                    | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY,
                    2_000_000, 0, byref(fmt), None)
                break
            except Exception as e:  # noqa: BLE001
                last_err, client = e, None
        if client is None:
            raise last_err

        event = _k32.CreateEventW(None, False, False, None)
        try:
            client.SetEventHandle(event)
            cap = POINTER(IAudioCaptureClient)()
            client.GetService(byref(IAudioCaptureClient._iid_), byref(cap))
            client.Start()
            self.on_status(tr("Listening to {}").format(label), "listening")
            rate, channels = fmt.nSamplesPerSec, fmt.nChannels
            last_alive_check = time.monotonic()
            while not self._stop.is_set():
                if _k32.WaitForSingleObject(event, 200) != WAIT_OBJECT_0:
                    # Nothing is playing: feed silence so sentence endings are detected.
                    self.on_audio(np.zeros(SAMPLE_RATE // 5, dtype=np.float32))
                else:
                    self._drain(cap, rate, channels)
                now = time.monotonic()
                if not exclude and now - last_alive_check > 3:
                    last_alive_check = now
                    if not psutil.pid_exists(pid):
                        self.on_status(tr("{} closed").format(label), "waiting")
                        return
            client.Stop()
        finally:
            _k32.CloseHandle(event)

    def _drain(self, cap, rate, channels):
        n = c_uint32()
        while True:
            cap.GetNextPacketSize(byref(n))
            if n.value == 0:
                return
            data = c_void_p()
            frames = c_uint32()
            flags = wintypes.DWORD()
            cap.GetBuffer(byref(data), byref(frames), byref(flags), None, None)
            count = frames.value
            if flags.value & AUDCLNT_BUFFERFLAGS_SILENT or not data.value:
                pcm = np.zeros(count * channels, dtype=np.int16)
            else:
                pcm = np.frombuffer(ctypes.string_at(data.value, count * channels * 2),
                                    dtype=np.int16)
            cap.ReleaseBuffer(count)
            audio = pcm.astype(np.float32) / 32768.0
            if channels > 1:
                audio = audio.reshape(-1, channels).mean(axis=1)
            if rate != SAMPLE_RATE:
                audio = _resample(audio, rate)
            if len(audio):
                self.on_audio(audio)


def _resample(audio, rate):
    if rate == 48000:
        usable = len(audio) - len(audio) % 3
        return audio[:usable].reshape(-1, 3).mean(axis=1)
    out_len = int(len(audio) * SAMPLE_RATE / rate)
    return np.interp(np.linspace(0, len(audio) - 1, out_len),
                     np.arange(len(audio)), audio).astype(np.float32)
