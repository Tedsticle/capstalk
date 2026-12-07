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
    # No usable NVIDIA card, a processor with cores to spare: about as accurate as Balanced,
    # a second or two later on screen. Low-priority threads, so the game gets the cores first.
    "processor": {"model": "medium", "device": "cpu", "cpu_threads": 4,
                  "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
                  "live_preview": False, "pause_ms": 800, "max_segment_s": 20},
    # Any PC: small model, about 40% of the processor work of the mode above, least accurate.
    "light": {"model": "small", "device": "cpu", "cpu_threads": 4,
              "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
              "live_preview": False, "pause_ms": 800, "max_segment_s": 20},
    # EXPERIMENTAL. An AMD or Intel card (anything DirectX 12, see dml.py): the model of Balanced
    # with its listening half on the card; the writing half and the translation stay on the
    # processor. More accurate than the two processor modes, not lighter: on a 4-core PC in a
    # game it came out a little later than Light (one tester's PC, 2026-12-06: Radeon RX 6700 XT
    # with a Core i7-7700K; figures in the README).
    # Offered only where such a card is found (hardware.other_card); never picked by the detector.
    "card": {"model": "large-v3-turbo", "device": "dml", "cpu_threads": 4,
             "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
             "live_preview": False, "pause_ms": 600, "max_segment_s": 14},
}

TIER_LABELS = {
    "quality": "Quality",
    "balanced": "Balanced",
    "processor": "Processor (no GPU)",
    "light": "Light (no GPU)",
    "card": "AMD / Intel card (experimental)",
}

# What each mode is, in one line; shown wherever a mode is chosen.
TIER_NOTE = ("Quality: most accurate, for strong NVIDIA cards. Balanced: about a third of the GPU work, "
             "slightly less accurate. Processor: needs no graphics card, about as accurate as Balanced, "
             "subtitles appear a little later. Light: the least work for the processor, least accurate.")

# The same for the experimental mode, shown only where that mode is offered.
CARD_NOTE = ("AMD / Intel card (experimental): the big speech model, with its heavy half on your graphics "
             "card. More accurate than Processor and Light. If subtitles come late or your game "
             "stutters, switch back to Light.")

# Logical processors a PC needs before the heavier processor mode is suggested (6 cores with
# two threads each). Chosen by judgement from one very fast processor; not measured on slow ones.
PROCESSOR_THREADS = 12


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


def processor_tier(threads=None):
    """The mode for a PC whose graphics card cannot be used."""
    import os
    threads = (os.cpu_count() or 4) if threads is None else threads
    return "processor" if threads >= PROCESSOR_THREADS else "light"


def current_tier(cfg):
    """Name of the tier the current settings match, or 'custom'."""
    for name, values in TIERS.items():
        if all(cfg[k] == values[k] for k in ("model", "device")):
            return name
    return "custom"


def offered(card, current=None):
    """The modes to list on this PC, in order. `card`: an AMD or Intel card that can run the
    experimental mode was found (hardware.other_card). A mode the settings already use stays
    listed, so nobody's choice vanishes from the list."""
    return [name for name in TIERS if name != "card" or card or current == "card"]
