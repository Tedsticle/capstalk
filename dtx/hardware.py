"""What this PC can run the speech models on, and which performance mode suits it.

The graphics cards come from what Windows has recorded about them (name, maker, memory). Nothing
here opens another process or touches a game; the only question asked of a library is whether
the speech engine can use an NVIDIA card.
"""
import functools
import os
import re

from .i18n import tr

DISPLAY_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
MAKERS = {"10de": "nvidia", "1002": "amd", "8086": "intel"}

# Memory the card needs to have before a mode is suggested. The speech models take 1.3-3.8 GB of
# it (tests/results); the rest has to stay free for the game. Chosen by judgement, not measured.
QUALITY_MB = 10000
BALANCED_MB = 5500  # cards sold as "6 GB" report a little less
# The experimental mode for AMD and Intel cards takes 1.7 GB of the card (measured on an RX 6700 XT).
# Graphics built into a processor report far less memory of their own than this and are far too
# slow for it (9 s per sentence on the one tried). Also judgement: cards sold as "4 GB" pass.
CARD_MB = 3500


def _maker(device_id):
    found = re.search(r"ven_([0-9a-f]{4})", str(device_id).lower())
    return MAKERS.get(found.group(1), "") if found else ""


def _number(value):
    if isinstance(value, bytes):
        return int.from_bytes(value[:8], "little")
    return int(value or 0)


def cards():
    """Real graphics cards as [{"name", "maker", "memory_mb"}].

    Screen-sharing and remote-desktop tools add pretend cards; those have no maker and are left out.
    """
    found = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, DISPLAY_CLASS) as parent:
            index = 0
            while True:
                try:
                    name = winreg.EnumKey(parent, index)
                except OSError:
                    break
                index += 1
                try:
                    with winreg.OpenKey(parent, name) as key:
                        def value(label):
                            try:
                                return winreg.QueryValueEx(key, label)[0]
                            except OSError:
                                return None
                        maker = _maker(value("MatchingDeviceId") or "")
                        title = value("DriverDesc")
                        if not maker or not title:
                            continue
                        memory = _number(value("HardwareInformation.qwMemorySize")
                                         or value("HardwareInformation.MemorySize"))
                        found.append({"name": str(title), "maker": maker, "memory_mb": memory >> 20})
                except OSError:
                    continue  # some entries under this key are not readable; they are not cards
    except Exception:  # noqa: BLE001
        pass
    return found


def detect(card_list=None, cuda=None):
    """The card the app would use: {"name", "maker", "memory_mb", "cuda"}.

    maker is "nvidia", "amd", "intel" or "" (no card found); cuda says whether the speech engine
    can really use the NVIDIA card (False with a missing or very old driver).
    """
    from . import tiers
    card_list = cards() if card_list is None else card_list
    cuda = tiers.has_nvidia_gpu() if cuda is None else cuda
    nvidia = [c for c in card_list if c["maker"] == "nvidia"]
    if cuda and not nvidia:  # the registry could not be read, but the card is plainly there
        nvidia = [{"name": "NVIDIA", "maker": "nvidia", "memory_mb": 0}]
    pool = nvidia or card_list
    best = dict(max(pool, key=lambda c: c["memory_mb"])) if pool else {"name": "", "maker": "", "memory_mb": 0}
    best["cuda"] = bool(cuda and best["maker"] == "nvidia")
    if best["cuda"] and not best["memory_mb"]:
        best["memory_mb"] = tiers.gpu_memory_mb()
    return best


def other_card(listed=None, shipped=None):
    """The AMD or Intel graphics card the experimental "card" mode would run on, or None.

    None when the strongest card is NVIDIA's (its own modes are better), when there is only
    graphics built into the processor, or when this copy of the app has no DirectML inside.
    `listed`: adapters as dml.adapters() gives them; `shipped`: whether DirectML is inside.
    """
    from . import dml
    if not (dml.shipped() if shipped is None else shipped):
        return None
    best = dml.best_adapter(listed)
    if best and best["vendor"] in ("AMD", "Intel") and best["memory_mb"] >= CARD_MB:
        return best
    return None


@functools.lru_cache(maxsize=1)
def this_pc_card():
    """other_card() for this PC, looked up once: the cards do not change while the app runs."""
    try:
        return other_card()
    except Exception:  # noqa: BLE001
        return None


def processor_threads():
    return os.cpu_count() or 4


def recommend(found, threads=None):
    """Name of the performance mode that suits this PC."""
    from . import tiers
    if found["cuda"]:
        # Memory unknown (0): the middle mode works on every NVIDIA card that can run at all.
        if found["memory_mb"] >= QUALITY_MB:
            return "quality"
        if found["memory_mb"] >= BALANCED_MB or not found["memory_mb"]:
            return "balanced"
    return tiers.processor_tier(processor_threads() if threads is None else threads)


def why(found, tier, other=None):
    """One or two sentences for the person: what was found and what the app will do with it.
    `other`: the card the experimental mode could use (other_card), if there is one."""
    name = found["name"]
    if found["memory_mb"] >= 1000:
        name += f" ({found['memory_mb'] / 1024:.0f} GB)"
    if not found["maker"]:
        return tr("No NVIDIA graphics card found. The app will use the processor.")
    lines = [tr("Graphics card: {}").format(name)]
    if found["maker"] != "nvidia" and other:
        from .tiers import TIER_LABELS
        lines.append(tr("The app will start on the processor. This card can also run the mode “{}”, "
                        "which is more accurate: you can pick it below or later in the main "
                        "window.").format(tr(TIER_LABELS["card"])))
    elif found["maker"] != "nvidia":
        lines.append(tr("The GPU modes need an NVIDIA card for now, so the app will use the processor."))
    elif not found["cuda"]:
        lines.append(tr("The app could not use this card. Updating the NVIDIA driver usually fixes "
                        "that; until then it uses the processor."))
    elif tier not in ("quality", "balanced"):
        lines.append(tr("This card has little memory, so the app will use the processor and leave "
                        "the card to your game."))
    return "\n".join(lines)
