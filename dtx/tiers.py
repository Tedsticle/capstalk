"""Performance tiers: one-click bundles of model and device settings.

The numbers behind these choices come from tests/run_eval.py and tests/bench_mt.py.
"""

TIERS = {
    # Strong NVIDIA card: most accurate speech model.
    "quality": {"model": "large-v3", "device": "cuda",
                "mt_model": "jncraton/m2m100_1.2B-ct2-int8", "mt_device": "cuda",
                "live_preview": False, "pause_ms": 600, "max_segment_s": 14},
    # Any NVIDIA card: about a third of the GPU work and 60% of the VRAM of Quality.
    "balanced": {"model": "large-v3-turbo", "device": "cuda",
                 "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cuda",
                 "live_preview": False, "pause_ms": 600, "max_segment_s": 14},
    # No NVIDIA card: small model on a few low-priority CPU threads.
    "light": {"model": "small", "device": "cpu", "cpu_threads": 4,
              "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
              "live_preview": False, "pause_ms": 800, "max_segment_s": 20},
}

TIER_LABELS = {
    "quality": "Quality",
    "balanced": "Balanced",
    "light": "Light (no GPU)",
}


def has_nvidia_gpu():
    try:
        from .engine import _add_cuda_dll_dirs
        _add_cuda_dll_dirs()
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:  # noqa: BLE001
        return False


def gpu_memory_mb():
    """Total memory of the first NVIDIA GPU in MB, or 0 if unknown."""
    import os
    import subprocess
    try:
        # By full path (the NVIDIA driver puts it in System32), never whatever is found first.
        tool = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")
        out = subprocess.run([tool, "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10,
                             creationflags=0x08000000).stdout
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return 0


def recommended_tier():
    if not has_nvidia_gpu():
        return "light"
    return "quality" if gpu_memory_mb() >= 10000 else "balanced"


def current_tier(cfg):
    """Name of the tier the current settings match, or 'custom'."""
    for name, values in TIERS.items():
        if all(cfg[k] == values[k] for k in ("model", "device")):
            return name
    return "custom"
