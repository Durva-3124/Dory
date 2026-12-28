"""tests/unit/test_wave2_wake.py — P16 wake word detector tests."""
from __future__ import annotations

import collections
import pathlib
import time
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from dory.audio.wake import (
    CHUNK_SAMPLES,
    EMBEDDING_DIM,
    WAKE_CONTEXT,
    WakeConfig,
    WakeWordDetector,
    _models_dir,
    _verify,
)

MODEL_PATH = _models_dir() / "hello_dory.onnx"
MODELS_AVAILABLE = (
    (_models_dir() / "hello_dory.onnx").exists()
    and (_models_dir() / "melspectrogram.onnx").exists()
    and (_models_dir() / "embedding_model.onnx").exists()
)

skip_no_models = pytest.mark.skipif(
    not MODELS_AVAILABLE,
    reason="Wake word models not present in %LOCALAPPDATA%\\Dory\\models\\",
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_detector(**kwargs: object) -> WakeWordDetector:
    """Create a real WakeWordDetector (requires model files)."""
    cfg = WakeConfig(**kwargs)  # type: ignore[arg-type]
    return WakeWordDetector(config=cfg)


def _inject_high_score(det: WakeWordDetector, score: float = 1.0) -> None:
    """Fill the embedding buffer with dummy embeddings and patch the wake session."""
    for _ in range(WAKE_CONTEXT):
        det._emb_buf.append(np.zeros(EMBEDDING_DIM, dtype=np.float32))

    mock_result = np.array([[score]], dtype=np.float32)
    det._wake_sess.run = MagicMock(return_value=[mock_result])  # type: ignore[method-assign]


# ── checksum verification ─────────────────────────────────────────────────────

def test_verify_bad_checksum_raises(tmp_path: pathlib.Path) -> None:
    bad = tmp_path / "hello_dory.onnx"
    bad.write_bytes(b"not a real model")
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        _verify(bad)


def test_verify_unknown_file_passes(tmp_path: pathlib.Path) -> None:
    """Files not in the SHA-256 table are allowed through."""
    p = tmp_path / "unknown_model.onnx"
    p.write_bytes(b"anything")
    _verify(p)  # should not raise


@skip_no_models
def test_verify_real_models_pass() -> None:
    d = _models_dir()
    for name in ("hello_dory.onnx", "melspectrogram.onnx", "embedding_model.onnx"):
        _verify(d / name)  # must not raise


# ── missing model file ────────────────────────────────────────────────────────

def test_missing_model_raises(tmp_path: pathlib.Path) -> None:
    with pytest.raises(RuntimeError, match="not found"):
        WakeWordDetector(models_dir=tmp_path)


# ── cooldown (VOICE-02) ───────────────────────────────────────────────────────

@skip_no_models
def test_cooldown_suppresses_second_trigger() -> None:
    """Two detections within cooldown_s produce exactly one True."""
    det = _make_detector(threshold=0.01, cooldown_s=10.0)
    _inject_high_score(det, score=1.0)

    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    results = [det.process(chunk) for _ in range(5)]
    assert results.count(True) == 1


@skip_no_models
def test_cooldown_allows_trigger_after_expiry() -> None:
    """After cooldown expires a second trigger is allowed."""
    det = _make_detector(threshold=0.01, cooldown_s=0.05)
    _inject_high_score(det, score=1.0)

    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    first = det.process(chunk)
    assert first is True

    time.sleep(0.1)
    _inject_high_score(det, score=1.0)
    second = det.process(chunk)
    assert second is True


# ── threshold ─────────────────────────────────────────────────────────────────

@skip_no_models
def test_score_below_threshold_no_trigger() -> None:
    det = _make_detector(threshold=0.9, cooldown_s=0.0)
    _inject_high_score(det, score=0.5)
    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    assert det.process(chunk) is False


@skip_no_models
def test_score_at_threshold_triggers() -> None:
    det = _make_detector(threshold=0.5, cooldown_s=0.0)
    _inject_high_score(det, score=0.5)
    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    assert det.process(chunk) is True


# ── reset ─────────────────────────────────────────────────────────────────────

@skip_no_models
def test_reset_clears_buffers() -> None:
    det = _make_detector()
    _inject_high_score(det)
    det.reset()
    assert len(det._emb_buf) == 0
    assert len(det._mel_buf) == 0
    assert det._last_trigger == 0.0


# ── insufficient context produces no trigger ──────────────────────────────────

@skip_no_models
def test_no_trigger_before_full_context() -> None:
    """With an empty embedding buffer, process() must return False."""
    det = _make_detector(threshold=0.01, cooldown_s=0.0)
    # Don't fill the buffer — only feed one chunk
    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    assert det.process(chunk) is False


# ── live model smoke test ─────────────────────────────────────────────────────

@skip_no_models
def test_live_silence_gives_low_score() -> None:
    """Silence should produce a low wake word score."""
    det = _make_detector(threshold=0.5, cooldown_s=0.0)
    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    # Feed enough chunks to fill the context window
    triggered = False
    for _ in range(200):
        if det.process(chunk):
            triggered = True
            break
    assert not triggered, "Silence triggered the wake word detector"
