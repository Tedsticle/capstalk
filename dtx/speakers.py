"""Tell voices apart so each subtitle can be coloured by speaker.

Discord hands us one mixed audio stream with no names attached, so speakers are
recognised by voice: every sentence gets a voice fingerprint (WeSpeaker ResNet34,
a 25 MB ONNX model) and fingerprints are grouped on the fly into Speaker 1, 2, 3…
"""
import os

import numpy as np

MODEL_REPO = "Wespeaker/wespeaker-voxceleb-resnet34-LM"
MODEL_FILE = "voxceleb_resnet34_LM.onnx"
SAMPLE_RATE = 16000


def _mel_filters(n_mels=80, n_fft=512, low=20.0, high=8000.0):
    def mel(f):
        return 1127.0 * np.log(1.0 + f / 700.0)
    points = np.linspace(mel(low), mel(high), n_mels + 2)
    fft_mels = mel(np.arange(n_fft // 2 + 1) * SAMPLE_RATE / n_fft)
    filters = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for i in range(n_mels):
        left, centre, right = points[i], points[i + 1], points[i + 2]
        up = (fft_mels - left) / (centre - left)
        down = (right - fft_mels) / (right - centre)
        filters[i] = np.maximum(0.0, np.minimum(up, down))
    return filters


_FILTERS = _mel_filters()
_WINDOW = np.power(0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 399), 0.85).astype(np.float32)


def fbank(audio):
    """Kaldi-style 80-bin log mel filterbank with mean normalisation: (frames, 80)."""
    audio = audio.astype(np.float32) * 32768.0
    n = 1 + (len(audio) - 400) // 160
    idx = np.arange(400)[None, :] + 160 * np.arange(n)[:, None]
    frames = audio[idx]
    frames = frames - frames.mean(axis=1, keepdims=True)
    frames = np.concatenate((frames[:, :1] * (1 - 0.97), frames[:, 1:] - 0.97 * frames[:, :-1]), axis=1)
    spectrum = np.abs(np.fft.rfft(frames * _WINDOW, n=512, axis=1)) ** 2
    feats = np.log(np.maximum(spectrum @ _FILTERS.T, 1.1920929e-07))
    return (feats - feats.mean(axis=0, keepdims=True)).astype(np.float32)


class SpeakerTracker:
    """Online grouping of sentences by voice."""

    # Measured on FLEURS (tests/eval_speakers.py): 4 s of speech matches its speaker 98% of the
    # time, 1.5 s only about 75%. So only longer sentences may found a new speaker; shorter
    # ones are matched to known voices or left unlabelled.
    def __init__(self, threshold=0.40, max_speakers=12, min_seconds=2.5, on_progress=None):
        self.on_progress = on_progress
        self.threshold = threshold
        self.max_speakers = max_speakers
        self.min_samples = int(min_seconds * SAMPLE_RATE)
        self._session = None
        self.reset()

    def reset(self):
        self._centroids = []
        self._counts = []

    def _load(self):
        if self._session is None:
            import onnxruntime
            from . import downloads
            path = os.path.join(downloads.model_dir(MODEL_REPO, [MODEL_FILE], [MODEL_FILE],
                                                    "voice model", self.on_progress), MODEL_FILE)
            opts = onnxruntime.SessionOptions()
            opts.inter_op_num_threads = 1
            opts.intra_op_num_threads = 2
            opts.log_severity_level = 4
            self._session = onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"],
                                                         sess_options=opts)
            self._input = self._session.get_inputs()[0].name
        return self._session

    def embed(self, audio):
        session = self._load()
        audio = _trim_silence(audio)[-10 * SAMPLE_RATE:]
        feats = fbank(audio)[None, :, :]
        emb = session.run(None, {self._input: feats})[0][0]
        return emb / (np.linalg.norm(emb) + 1e-9)

    def identify(self, audio):
        """Returns a speaker number starting at 1, or 0 when the clip is too short to tell."""
        if len(audio) < self.min_samples // 2:
            return 0
        emb = self.embed(audio)
        long_enough = len(audio) >= self.min_samples
        if self._centroids:
            sims = [float(emb @ (c / (np.linalg.norm(c) + 1e-9))) for c in self._centroids]
            best = int(np.argmax(sims))
            if sims[best] >= self.threshold or len(self._centroids) >= self.max_speakers:
                if long_enough:
                    self._centroids[best] += emb
                    self._counts[best] += 1
                return best + 1
            if not long_enough:
                # Too little audio to found a new speaker on; accept a weaker match or give up.
                return best + 1 if sims[best] >= self.threshold - 0.10 else 0
        elif not long_enough:
            return 0
        self._centroids.append(emb.copy())
        self._counts.append(1)
        return len(self._centroids)


def _trim_silence(audio):
    level = np.abs(audio)
    loud = np.nonzero(level > 0.1 * level.max())[0] if len(audio) and level.max() > 0 else []
    if len(loud) < 2:
        return audio
    return audio[max(0, loud[0] - 800):loud[-1] + 800]
