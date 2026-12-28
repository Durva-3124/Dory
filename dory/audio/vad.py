"""dory/audio/vad.py — Voice Activity Detection via Silero VAD (ONNX, no torch).

Model: silero_vad.onnx from snakers4/silero-vad
Inputs:  input [1, N] float32,  state [2, 1, 128] float32,  sr [] int64
Outputs: output [1, 1] float32 (speech probability),  stateN [2, 1, 128] float32

Events emitted by VoiceActivityDetector.process():
  ("speech_start", pre_roll_audio: np.ndarray)
  ("speech_end",   full_segment: np.ndarray)

Parameters (all from config, with defaults matching SPEC.md VOICE-04):
  threshold       float   0.5    speech/silence decision boundary
  pre_roll_ms     int     300    ms of audio prepended before speech_start
  end_silence_ms  int     800    ms of silence before speech_end is emitted
  max_duration_s  int     15     hard cap on utterance length
"""
from __future__ import annotations

import collections
import hashlib
import os
import pathlib
from dataclasses import dataclass, field
from typing import Generator, Literal

import numpy as np

SAMPLE_RATE = 16_000
CHUNK_SAMPLES = 512  # ~32 ms at 16 kHz — validated against model

MODEL_SHA256 = "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"

VADEvent = tuple[Literal["speech_start", "speech_end"], np.ndarray]


def _default_model_path() -> pathlib.Path:
    return pathlib.Path(os.environ["LOCALAPPDATA"]) / "Dory" / "models" / "silero_vad.onnx"


def _verify_model(path: pathlib.Path) -> None:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != MODEL_SHA256:
        raise RuntimeError(
            f"VAD model checksum mismatch at {path}\n"
            f"  got:      {digest}\n"
            f"  expected: {MODEL_SHA256}\n"
            "Run scripts/download_vad_model.py to re-download."
        )


@dataclass
class VADConfig:
    threshold: float = 0.5
    pre_roll_ms: int = 300
    end_silence_ms: int = 800
    max_duration_s: int = 15


class VoiceActivityDetector:
    """Stateful VAD wrapping the Silero ONNX model.

    Usage::

        vad = VoiceActivityDetector()
        for chunk in audio_source.chunks():
            for event, audio in vad.process(chunk):
                if event == "speech_start":
                    ...  # pre-roll audio available
                elif event == "speech_end":
                    ...  # full segment ready for STT
    """

    def __init__(
        self,
        model_path: pathlib.Path | None = None,
        config: VADConfig | None = None,
    ) -> None:
        import onnxruntime as ort  # lazy import — tests can mock before this runs

        path = model_path or _default_model_path()
        _verify_model(path)

        self._cfg = config or VADConfig()
        self._sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._sr = np.array(SAMPLE_RATE, dtype=np.int64)

        pre_roll_chunks = max(1, (self._cfg.pre_roll_ms * SAMPLE_RATE) // (1000 * CHUNK_SAMPLES))
        end_silence_chunks = max(1, (self._cfg.end_silence_ms * SAMPLE_RATE) // (1000 * CHUNK_SAMPLES))
        max_chunks = (self._cfg.max_duration_s * SAMPLE_RATE) // CHUNK_SAMPLES

        self._pre_roll: collections.deque[np.ndarray] = collections.deque(maxlen=pre_roll_chunks)
        self._end_silence_chunks = end_silence_chunks
        self._max_chunks = max_chunks

        self._in_speech = False
        self._silence_count = 0
        self._speech_buf: list[np.ndarray] = []
        self._speech_chunk_count = 0

    # ── public ────────────────────────────────────────────────────────────────

    def process(self, chunk: np.ndarray) -> Generator[VADEvent, None, None]:
        """Feed one chunk (int16 or float32, 1-D) and yield any events."""
        audio_f32 = _to_float32(chunk)
        prob = self._infer(audio_f32)

        if not self._in_speech:
            self._pre_roll.append(chunk.copy())
            if prob >= self._cfg.threshold:
                self._in_speech = True
                self._silence_count = 0
                self._speech_chunk_count = 0
                self._speech_buf = list(self._pre_roll)
                pre_roll_audio = np.concatenate(self._speech_buf)
                yield ("speech_start", pre_roll_audio)
        else:
            self._speech_buf.append(chunk.copy())
            self._speech_chunk_count += 1

            if prob < self._cfg.threshold:
                self._silence_count += 1
            else:
                self._silence_count = 0

            end_by_silence = self._silence_count >= self._end_silence_chunks
            end_by_max = self._speech_chunk_count >= self._max_chunks

            if end_by_silence or end_by_max:
                segment = np.concatenate(self._speech_buf)
                self._reset_speech()
                yield ("speech_end", segment)

    def reset(self) -> None:
        """Reset all state (call between commands or on pipeline restart)."""
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._pre_roll.clear()
        self._reset_speech()

    # ── internal ──────────────────────────────────────────────────────────────

    def _infer(self, audio_f32: np.ndarray) -> float:
        inp = audio_f32.reshape(1, -1)
        out, new_state = self._sess.run(
            None,
            {"input": inp, "state": self._state, "sr": self._sr},
        )
        self._state = new_state
        return float(out[0, 0])

    def _reset_speech(self) -> None:
        self._in_speech = False
        self._silence_count = 0
        self._speech_buf = []
        self._speech_chunk_count = 0


def _to_float32(chunk: np.ndarray) -> np.ndarray:
    if chunk.dtype == np.float32:
        return chunk
    return chunk.astype(np.float32) / 32768.0
