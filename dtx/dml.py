"""The speech model's heavy half on any DirectX 12 graphics card (AMD, Intel, NVIDIA), through DirectML.

EXPERIMENTAL. A Whisper model is two parts: an encoder that listens (nearly all of the work for
the "turbo" model: 32 layers against 4) and a decoder that writes. CTranslate2, which the app
runs both on, can only use NVIDIA cards. Here the encoder runs through ONNX Runtime's DirectML
provider, which every DirectX 12 card supports, and its result is handed to the same CTranslate2
decoder on the processor. Everything after the encoder (language choice, beam search, the tidying
of repeats) is the code the other modes use.

Measured 2026-12-03 on the developer's PC: the encoder's result matches an exact (float32) run
with cosine 0.997 on an NVIDIA card and 0.999 on AMD integrated graphics, and whole sentences come
out word for word like the reference. An RTX 5080 takes 0.06 s per sentence for the encoder; the
small integrated AMD chip takes 9 s, which is no use. What a real AMD card does is not yet known.

It needs the `onnxruntime-directml` package in place of `onnxruntime` (same module name).
"""
import ctypes
import os
from ctypes import wintypes

import numpy as np

from . import downloads

# speech model -> (repository, file) of its encoder as an ONNX file with 16-bit weights
ENCODERS = {
    "large-v3-turbo": ("onnx-community/whisper-large-v3-turbo", "onnx/encoder_model_fp16.onnx"),
}
FRAMES = 3000  # the encoder file takes exactly 30 seconds of sound (100 frames a second)


class _Luid(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class _AdapterDesc1(ctypes.Structure):
    _fields_ = [("Description", wintypes.WCHAR * 128), ("VendorId", wintypes.UINT),
                ("DeviceId", wintypes.UINT), ("SubSysId", wintypes.UINT), ("Revision", wintypes.UINT),
                ("DedicatedVideoMemory", ctypes.c_size_t), ("DedicatedSystemMemory", ctypes.c_size_t),
                ("SharedSystemMemory", ctypes.c_size_t), ("AdapterLuid", _Luid), ("Flags", wintypes.UINT)]


VENDORS = {0x10DE: "NVIDIA", 0x1002: "AMD", 0x1022: "AMD", 0x8086: "Intel", 0x1414: "Microsoft"}


def _method(pointer, index, result, *argtypes):
    """Method number `index` of a COM object (its table of functions is all we need of it)."""
    table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *argtypes)(table[index])


def adapters():
    """The graphics adapters Windows lists, in the order DirectML numbers them:
    [{index, name, vendor, memory_mb, luid, software}]. Opens no other process."""
    found = []
    try:
        dxgi = ctypes.WinDLL("dxgi")
        iid = (ctypes.c_ubyte * 16)(0x78, 0xae, 0x0a, 0x77, 0x6f, 0xf2, 0xba, 0x4d,
                                    0xa8, 0x29, 0x25, 0x3c, 0x83, 0xd1, 0xb3, 0x87)  # IDXGIFactory1
        factory = ctypes.c_void_p()
        dxgi.CreateDXGIFactory1.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        dxgi.CreateDXGIFactory1.restype = ctypes.HRESULT
        dxgi.CreateDXGIFactory1(iid, ctypes.byref(factory))
    except (OSError, AttributeError):
        return found
    try:
        enum = _method(factory, 12, ctypes.c_long, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))
        index = 0
        while True:
            adapter = ctypes.c_void_p()
            if enum(factory, index, ctypes.byref(adapter)) != 0 or not adapter:
                break
            desc = _AdapterDesc1()
            _method(adapter, 10, ctypes.c_long, ctypes.POINTER(_AdapterDesc1))(adapter, ctypes.byref(desc))
            _method(adapter, 2, ctypes.c_ulong)(adapter)  # Release
            found.append({"index": index, "name": desc.Description.strip(),
                          "vendor": VENDORS.get(desc.VendorId, hex(desc.VendorId)),
                          "memory_mb": desc.DedicatedVideoMemory >> 20,
                          # as Windows' performance counters write it
                          "luid": f"0x{desc.AdapterLuid.HighPart & 0xffffffff:08x}_0x{desc.AdapterLuid.LowPart:08x}",
                          "software": bool(desc.Flags & 2) or desc.VendorId == 0x1414})
            index += 1
    finally:
        _method(factory, 2, ctypes.c_ulong)(factory)
    return found


def best_adapter(listed=None):
    """The real graphics card with the most memory of its own, or None."""
    real = [a for a in (adapters() if listed is None else listed) if not a["software"]]
    return max(real, key=lambda a: a["memory_mb"]) if real else None


def shipped(folder=None):
    """True when DirectML.dll sits inside the ONNX Runtime package (`folder`, by default the one
    this app would load): that is the onnxruntime-directml build. Only looks at files, because
    the windows ask this when they open and importing ONNX Runtime takes a moment."""
    if folder is None:
        import importlib.util
        import sys
        try:
            spec = importlib.util.find_spec("onnxruntime")
        except (ImportError, ValueError):
            spec = None
        if spec is not None and spec.origin:
            folder = os.path.dirname(spec.origin)
        elif getattr(sys, "frozen", False):
            folder = os.path.join(getattr(sys, "_MEIPASS", ""), "onnxruntime")
        else:
            return False
    return os.path.isfile(os.path.join(folder, "capi", "DirectML.dll"))


def available():
    """True when the installed ONNX Runtime can use DirectML."""
    try:
        import onnxruntime
        return "DmlExecutionProvider" in onnxruntime.get_available_providers()
    except Exception:  # noqa: BLE001
        return False


def encoder_file(model, label="", on_progress=None):
    """Path of the encoder file for this speech model; downloads it on first use."""
    if model not in ENCODERS:
        raise ValueError(f"no DirectML encoder for the speech model {model}")
    repo, name = ENCODERS[model]
    folder = downloads.model_dir(repo, [name], [name], label, on_progress)
    return os.path.join(folder, *name.split("/"))


class Encoder:
    """Runs the encoder on one graphics adapter. Call it with the sound picture ("features") that
    faster-whisper makes; it returns what CTranslate2's own encoder would have returned."""

    def __init__(self, path, adapter=-1):
        import onnxruntime as ort
        if "DmlExecutionProvider" not in ort.get_available_providers():
            raise RuntimeError("this copy of ONNX Runtime has no DirectML (install onnxruntime-directml)")
        if adapter is None or int(adapter) < 0:
            best = best_adapter()
            if best is None:
                raise RuntimeError("no graphics card found for DirectML")
            adapter = best["index"]
        self.adapter = int(adapter)
        options = ort.SessionOptions()
        options.enable_mem_pattern = False  # DirectML asks for these two
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.log_severity_level = 3
        self._session = ort.InferenceSession(
            path, options, providers=[("DmlExecutionProvider", {"device_id": self.adapter})])
        if "DmlExecutionProvider" not in self._session.get_providers():
            raise RuntimeError("DirectML did not start on this graphics card")
        first = self._session.get_inputs()[0]
        self._input = first.name
        self._type = np.float16 if "float16" in first.type else np.float32
        self._last = (None, None)
        self.runs = 0

    def __call__(self, features):
        import ctranslate2
        features = np.asarray(features, dtype=np.float32)
        if features.ndim == 2:
            features = features[None]
        if features.shape[-1] != FRAMES:  # shorter (never longer) than 30 s: fill with silence
            pad = FRAMES - features.shape[-1]
            features = np.pad(features, ((0, 0), (0, 0), (0, pad)), constant_values=float(features.min()))
        # The app looks at each sentence twice (which language? then: what was said?), with the
        # same sound picture: the second look reuses the first one's result. faster-whisper drops
        # the very last hundredth of a second for the second look, so "the same" allows for two
        # of the 3000 columns to differ.
        before = self._last[0]
        if (before is None or before.shape != features.shape
                or int((before != features).any(axis=(0, 1)).sum()) > 2):
            out = self._session.run(None, {self._input: features.astype(self._type)})[0]
            self._last = (features.copy(), np.ascontiguousarray(out, dtype=np.float32))
            self.runs += 1
        return ctranslate2.StorageView.from_array(self._last[1])


def attach(whisper_model, encoder):
    """Makes a faster-whisper model (loaded on the processor) listen through `encoder`."""
    whisper_model.encode = encoder
    return whisper_model
