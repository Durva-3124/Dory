"""dory/audio/wake.py — Wake word detection via hello_dory.onnx (onnxruntime only).

Feature pipeline (all ONNX, no torch/tensorflow):
  melspectrogram.onnx  : [1, N] float32 (int16 values, NOT normalised) -> [T, 1, frames, 32]
  embedding_model.onnx : [1, 76, 32, 1] float32 -> [1, 1, 1, 96] float32
  hello_dory.onnx      : [1, 16, 96]    float32 -> [1, 1]         float32 (sigmoid)

Model SHA-256 values are pinned; a mismatch raises RuntimeError (VOICE-03).
Cooldown of 2 s after each detection (VOICE-02).
"""
from __future__ import annotations

import collections
import hashlib
import os
import pathlib
import time
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16_000
CHUNK_SAMPLES = 1280          # 80 ms at 16 kHz — minimum for melspectrogram model
MEL_BINS = 32
MEL_FRAMES_PER_EMBEDDING = 76
EMBEDDING_STRIDE = 8
EMBEDDING_DIM = 96
WAKE_CONTEXT = 16             # hello_dory.onnx expects 16 embeddings

# Pinned SHA-256 for each model file
_SHA256 = {
    "melspectrogram.onnx":  "ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f",
    "embedding_model.onnx": "70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f",
    "hello_dory.onnx":      "b3939c719a9071cce072029f3924d700456cd90ce4d39268f145079932421ab5",
}


def _models_dir() -> pathlib.Path:
    return pathlib.Path(os.environ["LOCALAPPDATA"]) / "Dory" / "models"


def _verify(path: pathlib.Path) -> None:
    expected = _SHA256.get(path.name)
    if expected is None:
        return
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected:
        raise RuntimeError(
            f"Wake word model checksum mismatch: {path.name}\n"
            f"  got:      {digest}\n"
            f"  expected: {expected}"
        )


@dataclass
class WakeConfig:
    threshold: float = 0.5
    cooldown_s: float = 2.0


class WakeWordDetector:
    """Streaming wake word detector.

    Feed 1280-sample (80 ms) chunks via process(). Returns True on the first
    chunk that crosses the threshold after the cooldown period.

    Usage::

        detector = WakeWordDetector()
        for chunk in audio_source.chunks():
            if detector.process(chunk):
                # "hello dory" detected
                ...
    """

    def __init__(
        self,
        models_dir: pathlib.Path | None = None,
        config: WakeConfig | None = None,
    ) -> None:
        import onnxruntime as ort

        d = models_dir or _models_dir()
        self._cfg = config or WakeConfig()

        mel_path = d / "melspectrogram.onnx"
        emb_path = d / "embedding_model.onnx"
        wake_path = d / "hello_dory.onnx"

        for p in (mel_path, emb_path, wake_path):
            if not p.exists():
                raise RuntimeError(f"Model file not found: {p}")
            _verify(p)

        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1

        self._mel_sess = ort.InferenceSession(str(mel_path), sess_options=opts, providers=["CPUExecutionProvider"])
        self._emb_sess = ort.InferenceSession(str(emb_path), sess_options=opts, providers=["CPUExecutionProvider"])
        self._wake_sess = ort.InferenceSession(str(wake_path), sess_options=opts, providers=["CPUExecutionProvider"])

        # Rolling buffer of mel frames (shape: [T, 32])
        self._mel_buf: collections.deque[np.ndarray] = collections.deque(
            maxlen=MEL_FRAMES_PER_EMBEDDING + EMBEDDING_STRIDE * (WAKE_CONTEXT - 1)
        )
        # Rolling buffer of embeddings (shape: [96] each)
        self._emb_buf: collections.deque[np.ndarray] = collections.deque(maxlen=WAKE_CONTEXT)

        self._last_trigger: float = 0.0
        self._mel_frames_since_last_embedding: int = 0

    # ── public ────────────────────────────────────────────────────────────────

    def process(self, chunk: np.ndarray) -> bool:
        """Feed one chunk of audio. Returns True if wake word detected."""
        # mel model expects int16 values cast to float32 (NOT normalised to [-1,1])
        audio_f32 = _to_int16_as_float32(chunk).reshape(1, -1)

        # Step 1: mel spectrogram — run on this chunk
        mel_out = self._mel_sess.run(None, {"input": audio_f32})[0]
        # mel_out shape: [T, 1, frames, 32] — squeeze to [frames, 32]
        mel_frames = mel_out.squeeze()  # [frames, 32]
        if mel_frames.ndim == 1:
            mel_frames = mel_frames.reshape(1, MEL_BINS)
        # Apply the same transform openWakeWord uses: x/10 + 2
        mel_frames = (mel_frames / 10.0 + 2.0).astype(np.float32)
        n_new = mel_frames.shape[0]

        for frame in mel_frames:
            self._mel_buf.append(frame)

        self._mel_frames_since_last_embedding += n_new

        # Step 2: produce embeddings — one per EMBEDDING_STRIDE new mel frames
        while (
            self._mel_frames_since_last_embedding >= EMBEDDING_STRIDE
            and len(self._mel_buf) >= MEL_FRAMES_PER_EMBEDDING
        ):
            self._mel_frames_since_last_embedding -= EMBEDDING_STRIDE
            window = np.array(list(self._mel_buf)[-MEL_FRAMES_PER_EMBEDDING:], dtype=np.float32)
            emb_in = window[np.newaxis, :, :, np.newaxis]  # [1, 76, 32, 1]
            emb_out = self._emb_sess.run(None, {"input_1": emb_in})[0]
            self._emb_buf.append(emb_out.reshape(EMBEDDING_DIM))

        # Step 3: score when we have a full context window
        if len(self._emb_buf) < WAKE_CONTEXT:
            return False

        now = time.monotonic()
        if now - self._last_trigger < self._cfg.cooldown_s:
            return False

        context = np.array(list(self._emb_buf), dtype=np.float32).reshape(1, WAKE_CONTEXT, EMBEDDING_DIM)
        score = float(self._wake_sess.run(None, {"x": context})[0][0, 0])

        if score >= self._cfg.threshold:
            self._last_trigger = now
            return True

        return False

    def reset(self) -> None:
        """Clear all buffers and cooldown (call between pipeline restarts)."""
        self._mel_buf.clear()
        self._emb_buf.clear()
        self._last_trigger = 0.0
        self._mel_frames_since_last_embedding = 0


def _to_int16_as_float32(chunk: np.ndarray) -> np.ndarray:
    """Cast audio to float32 in int16 range — openWakeWord mel model convention."""
    if chunk.dtype == np.int16:
        return chunk.astype(np.float32)
    # float32 assumed normalised [-1, 1] — scale to int16 range
    return (chunk * 32768.0).astype(np.float32)
